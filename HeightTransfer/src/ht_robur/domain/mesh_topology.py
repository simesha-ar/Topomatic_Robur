# -*- coding: utf-8 -*-


class MeshTopology(object):

    def triangle_key(self, t):
        return tuple(sorted(t[:3]))

    def mesh_incidence(self, mesh):
        incidence = {}
        for tid,t in mesh.items():
            a,b,c = t[:3]
            for u,v in set((tuple(sorted((a,b))),tuple(sorted((b,c))),tuple(sorted((c,a))))):
                incidence.setdefault((u,v),[]).append(tid)
        return incidence

    def detect_mesh_issues(self, mesh, xy, incidence):
        # Keep every incident triangle for a problematic edge, not just
        # the two triangles first encountered by the strict edge builder.
        bad_edges = set(); bad_triangles = set()
        for edge,tids in incidence.items():
            sides = [0,0]
            for tid in tids:
                a,b,c = mesh[tid][:3]
                if len(set((a,b,c))) != 3:
                    bad_triangles.add(tid); bad_edges.add(edge); continue
                w = next(k for k in (a,b,c) if k not in edge)
                p,q,r = xy[edge[0]],xy[edge[1]],xy[w]
                cross = (q[0]-p[0])*(r[1]-p[1])-(q[1]-p[1])*(r[0]-p[0])
                if cross != cross or abs(cross) == float("inf") or abs(cross) <= 1e-12:
                    bad_triangles.add(tid); bad_edges.add(edge); continue
                sides[0 if cross > 0 else 1] += 1
            if max(sides)>1:
                bad_edges.add(edge)
        for e in bad_edges:
            bad_triangles.update(incidence[e])
        return bad_edges,bad_triangles

    def cross_xy(self,a,b,c):
        return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])

    def min_triangle_angle(self, points):
        from System import Math
        angles = []
        for i in range(3):
            a=points[i]; b=points[(i+1)%3]; c=points[(i+2)%3]
            ux,uy=b[0]-a[0],b[1]-a[1]
            vx,vy=c[0]-a[0],c[1]-a[1]
            if ux==uy==0 or vx==vy==0:return 0.0
            angles.append(Math.Atan2(abs(ux*vy-uy*vx),ux*vx+uy*vy)*180.0/Math.PI)
        return min(angles)

    def positive_overlap(self, a, b, eps=1e-8):
        # SAT for convex triangles, using local-coordinate signed distances.
        # Contact along a vertex/edge alone is not an overlap.
        for poly,other in ((a,b),(b,a)):
            sign=1.0 if self.cross_xy(*poly)>0 else -1.0
            for i in range(3):
                p=poly[i]; q=poly[(i+1)%3]
                dx=q[0]-p[0];dy=q[1]-p[1]
                length=(dx*dx+dy*dy)**0.5
                if length==0:return False
                if max(sign*self.cross_xy(p,q,r) for r in other)<=eps*length:
                    return False
        return True

    def mesh_conflicts(self, mesh, xy, eps=1e-8, affected=None, need_angles=True):
        pairs={}; angles={}; degenerate=set(); boxes=[]; points={}
        for i,t in mesh.items():
            tri=tuple(xy[k] for k in t[:3])
            if len(set(t[:3]))!=3 or abs(self.cross_xy(*tri))<=1e-12:
                degenerate.add(i); angles[i]=0.0; continue
            points[i]=tri
            if need_angles and (affected is None or i in affected):angles[i]=self.min_triangle_angle(tri)
            xs=[p[0] for p in tri]; ys=[p[1] for p in tri]
            boxes.append((min(xs),max(xs),min(ys),max(ys),i))
        incidence=self.mesh_incidence(mesh)
        for e,tids in incidence.items():
            sides=[[],[]]
            for i in tids:
                if i in degenerate:continue
                w=next(k for k in mesh[i][:3] if k not in e)
                side=0 if self.cross_xy(xy[e[0]],xy[e[1]],xy[w])>0 else 1
                sides[side].append(i)
            for side in sides:
                for j,i in enumerate(side):
                    for k in side[j+1:]:
                        if affected is None or i in affected or k in affected:
                            pairs.setdefault(tuple(sorted((i,k))),set()).add("same_side")
        # Broad phase: sweep over X bounding boxes and reject disjoint Y.
        # For a verified conflict-free baseline, only pairs involving a
        # triangle with changed XY can become new conflicts. Use a direct
        # bounding-box scan for small edits, retaining full sweep otherwise.
        if affected is not None and len(affected) <= 24:
            local=[b for b in boxes if b[4] in affected]
            for x0,x1,y0,y1,i in local:
                for a0,a1,b0,b1,j in boxes:
                    if i==j or (j in affected and j<i):continue
                    if ((x0,x1,y0,y1,i)<(a0,a1,b0,b1,j) and x1<=a0+eps) or ((a0,a1,b0,b1,j)<(x0,x1,y0,y1,i) and a1<=x0+eps):continue
                    if min(y1,b1)-max(y0,b0)<=eps:continue
                    if self.positive_overlap(points[i],points[j],eps):
                        pairs.setdefault(tuple(sorted((i,j))),set()).add("overlap")
        else:
            active=[]
            for x0,x1,y0,y1,i in sorted(boxes):
                active=[b for b in active if b[1]>x0+eps]
                for a0,a1,b0,b1,j in active:
                    if affected is not None and i not in affected and j not in affected:continue
                    if min(y1,b1)-max(y0,b0)<=eps:continue
                    if self.positive_overlap(points[i],points[j],eps):
                        pairs.setdefault(tuple(sorted((i,j))),set()).add("overlap")
                active.append((x0,x1,y0,y1,i))
        if need_angles and affected is not None:
            for i,j in pairs:
                for k in (i,j):
                    if k not in angles:angles[k]=self.min_triangle_angle(points[k])
        return pairs,angles,degenerate

    def conflict_graph(self,pairs):
        graph={}
        for i,j in pairs:
            graph.setdefault(i,set()).add(j);graph.setdefault(j,set()).add(i)
        return graph

    def recommend_cleanup(self,mesh,pairs,angles,handles):
        graph=self.conflict_graph(pairs)
        counts={}
        for t in mesh.values():counts[t[3]]=counts.get(t[3],0)+1
        chosen=[]; remaining=dict((i,set(js)) for i,js in graph.items())
        while True:
            eligible=[i for i,js in remaining.items() if js and
                      (mesh[i][3] not in handles or counts[mesh[i][3]]>1)]
            if not eligible:break
            # Current degree first, minimum angle second, unassigned third.
            i=min(eligible,key=lambda j:(-len(remaining[j]),angles[j],
                                         mesh[j][3] in handles,j))
            chosen.append(i);counts[mesh[i][3]]-=1
            for j in remaining[i]:remaining[j].discard(i)
            remaining[i].clear()
        # If both endpoints were selected at different steps, prefer keeping
        # any redundant deletion whose conflicts are already covered.
        kept=set(chosen)
        for i in reversed(chosen):
            if all(j in kept for j in graph[i]):
                kept.remove(i)
        return [i for i in chosen if i in kept]

    def validate_cleanup(self,mesh,pairs,selected,handles):
        graph=self.conflict_graph(pairs)
        selected=set(selected)
        if any(i not in graph or not (graph[i]-selected) for i in selected):
            raise RuntimeError("Each removed triangle must have a retained conflicting neighbour")
        before={};after={}
        for i,t in mesh.items():
            k=t[3];before[k]=before.get(k,0)+1
            if i not in selected:after[k]=after.get(k,0)+1
        if any(before.get(k,0)>0 and after.get(k,0)==0 for k in handles):
            raise RuntimeError("Cannot remove the last triangle of a patch")
        return sum(1 for i,j in pairs if i not in selected and j not in selected)

    def describe_edge(self,mesh,xy,edge,incidence=None):
        if incidence is None:incidence=self.mesh_incidence(mesh)
        result=[]
        a,b=edge
        for i in incidence.get(edge,[]):
            t=mesh[i]
            w=[k for k in t[:3] if k not in edge]
            cross=self.cross_xy(xy[a],xy[b],xy[w[0]]) if len(w)==1 else 0.0
            result.append((i,t,cross))
        return sorted(result)

    def boundary_paths(self,edges,max_nodes=128):
        # Partition every undirected edge into simple open paths. Branches
        # are split; cycles are split into two open paths (no Area contour).
        remaining=set(tuple(sorted(e)) for e in edges)
        adj={}
        for a,b in remaining:
            if a==b:raise RuntimeError("Zero-length boundary edge")
            adj.setdefault(a,set()).add(b);adj.setdefault(b,set()).add(a)
        paths=[]
        def walk(a,b):
            path=[a,b];remaining.discard(tuple(sorted((a,b))))
            while len(adj[path[-1]])==2 and path[-1]!=path[0]:
                u=path[-1]
                nexts=[v for v in sorted(adj[u]) if tuple(sorted((u,v))) in remaining]
                if not nexts:break
                v=nexts[0]
                remaining.remove(tuple(sorted((u,v))));path.append(v)
            return path
        def emit(path):
            if path[0]==path[-1]:
                mid=len(path)//2
                emit(path[:mid+1]);emit(path[mid:]);return
            for i in range(0,len(path)-1,max_nodes-1):
                paths.append(tuple(path[i:i+max_nodes]))
        for a in sorted(adj):
            if len(adj[a])==2:continue
            for b in sorted(adj[a]):
                if tuple(sorted((a,b))) in remaining:emit(walk(a,b))
        while remaining:
            a,b=min(remaining);emit(walk(a,b))
        result=[tuple(sorted((p[i],p[i+1]))) for p in paths for i in range(len(p)-1)]
        if len(result)!=len(set(result)) or set(result)!=set(tuple(sorted(e)) for e in edges):
            raise RuntimeError("Boundary path partition mismatch")
        if any(len(set(p))!=len(p) for p in paths):raise RuntimeError("Repeated node in temporary path")
        return paths

    def missing_boundary_sides(self,mesh,xy,barriers):
        incidence=self.mesh_incidence(mesh)
        missing=[]
        for e,tags in sorted(barriers.items()):
            available=set()
            for i,t,cross in self.describe_edge(mesh,xy,e,incidence):
                if abs(cross)>1e-12:available.add(0 if cross>0 else 1)
            for s,tag in enumerate(tags):
                if tag is not None and s not in available:missing.append((e,s,tag))
        return missing

    def boundary_support(self,mesh,xy,barriers):
        # Required original boundary sides must always keep a triangle;
        # sides originally outside must become empty after cleanup.
        support={}
        for e,tids in self.mesh_incidence(mesh).items():
            if e not in barriers:continue
            for i in tids:
                t=mesh[i]
                if len(set(t[:3]))!=3:continue
                w=next(k for k in t[:3] if k not in e)
                c=self.cross_xy(xy[e[0]],xy[e[1]],xy[w])
                if abs(c)<=1e-12:continue
                support.setdefault((e,0 if c>0 else 1),set()).add(i)
        required=[]; forbidden=set()
        for e,tags in barriers.items():
            for side,tag in enumerate(tags):
                ids=support.get((e,side),set())
                if tag is None:forbidden.update(ids)
                else:
                    if not ids:raise RuntimeError("Boundary side absent before cleanup: "+str((e,side)))
                    required.append(ids)
        return required,forbidden

    def choose_transfer_cleanup(self,mesh,xy,pairs,angles,barriers,handles,empty,max_trials=64,occupied=None):
        graph=self.conflict_graph(pairs)
        required,forced=self.boundary_support(mesh,xy,barriers)
        if not forced.issubset(graph):
            raise RuntimeError("Boundary side needs a non-conflicting triangle removed")
        # Small bounded backtracking: prefer high degree, then smallest angle.
        # When a greedy pick would lose a boundary, try the other endpoint.
        if occupied is None:
            occupied=set(t[3] for t in mesh.values()).intersection(handles)
        stack=[frozenset(forced)]; seen=set(); trials=0; leaves=0; last_error="no admissible candidate"
        node_budget=max_trials*(len(graph)+1)
        while stack and trials<node_budget and leaves<max_trials:
            removed=stack.pop()
            if removed in seen:continue
            seen.add(removed);trials+=1
            if any(ids.issubset(removed) for ids in required):continue
            if any(not (graph[i]-removed) for i in removed):continue
            remaining=[(i,j) for i,j in pairs if i not in removed and j not in removed]
            if remaining:
                degree={}
                for i,j in remaining:
                    degree[i]=degree.get(i,0)+1;degree[j]=degree.get(j,0)+1
                def rank(i):return (-degree[i],angles[i],mesh[i][3] in handles,i)
                # Select a highest-priority vertex's unresolved conflict.
                a=min(degree,key=rank)
                b=min((j for j in graph[a] if j not in removed),key=rank)
                for i in reversed(sorted((a,b),key=rank)):
                    stack.append(removed.union((i,)))
                continue
            leaves+=1
            try:
                self.validate_cleanup(mesh,pairs,removed,handles)
                clean=dict((i,t) for i,t in mesh.items() if i not in removed)
                edges=self.mesh_edges(clean,xy)
                labels=self.restore_labels(clean,edges,barriers,handles,empty)
                labeled=dict((i,t[:3]+(labels[i],)) for i,t in clean.items())
                if self.patch_boundaries(labeled,edges,handles)!=barriers:
                    raise RuntimeError("Cleanup would change original patch boundaries")
                # No empty original patch, including after final label assignment.
                if not occupied.issubset(set(t[3] for t in labeled.values())):
                    raise RuntimeError("Cleanup would leave an empty patch")
                return sorted(removed),trials
            except Exception as ex:last_error=str(ex)
        raise RuntimeError("No boundary-safe cleanup found in {0} trials: {1}".format(trials,last_error))

    def projected_boundary_crossings(self,barriers,xy):
        # Proper intersections of distinct boundary segments, without
        # shared endpoints. Collinear contacts are not classified here.
        boxes=[]
        for e in barriers:
            a,b=xy[e[0]],xy[e[1]]
            boxes.append((min(a[0],b[0]),max(a[0],b[0]),min(a[1],b[1]),max(a[1],b[1]),e))
        active=[];found=[]
        for x0,x1,y0,y1,e in sorted(boxes):
            active=[r for r in active if r[1]>=x0]
            a,b=xy[e[0]],xy[e[1]]
            for l,r,bot,top,f in active:
                if max(y0,bot)>min(y1,top) or len(set(e+f))!=4:continue
                c,d=xy[f[0]],xy[f[1]]
                ca=self.cross_xy(a,b,c);cb=self.cross_xy(a,b,d)
                cc=self.cross_xy(c,d,a);cd=self.cross_xy(c,d,b)
                if ca*cb>=0 or cc*cd>=0:continue
                t=cc/(cc-cd)
                at=(a[0]+t*(b[0]-a[0]),a[1]+t*(b[1]-a[1]))
                e1,e2=sorted((e,f))
                found.append((e1,e2,at))
            active.append((x0,x1,y0,y1,e))
        return sorted(found)

    def quarantine_plan(self, mesh, xy, moving):
        incidence = self.mesh_incidence(mesh)
        bad_edges,bad_triangles = self.detect_mesh_issues(mesh,xy,incidence)
        frozen_keys = set(self.triangle_key(mesh[i]) for i in bad_triangles)
        # Freeze every duplicate of a frozen triangle regardless of index.
        frozen = set(i for i,t in mesh.items() if self.triangle_key(t) in frozen_keys)
        frozen_edges = set(e for e,tids in incidence.items() if any(i in frozen for i in tids))
        # Also monitor the full one-ring at the frozen edges. No edits to
        # these geometric vertices or incident triangle labels are allowed.
        seam = {}
        watch = set()
        for e in frozen_edges:
            ts = [mesh[i] for i in incidence[e]]
            seam[e] = sorted((self.triangle_key(t),t[3]) for t in ts)
            for t in ts:
                watch.update(t[:3])
        if watch.intersection(moving):
            raise RuntimeError("Selected point touches existing ambiguous mesh: "+str(sorted(watch.intersection(moving))))
        frozen_xy = dict((k,xy[k]) for k in watch)
        frozen_records = sorted((self.triangle_key(mesh[i]),mesh[i][3]) for i in frozen)
        return (frozen_keys,seam,frozen_xy,frozen_records,bad_edges)

    def filter_quarantine(self, mesh, xy, q):
        if not q[0]:
            return mesh
        frozen_keys,seam,frozen_xy,frozen_records,bad_edges = q
        incidence = self.mesh_incidence(mesh)
        for k,pos in frozen_xy.items():
            if k not in xy or xy[k] != pos:
                raise RuntimeError("Ambiguous zone vertex changed: "+str(k))
        for e,expected in seam.items():
            actual = sorted((self.triangle_key(mesh[i]),mesh[i][3]) for i in incidence.get(e,[]))
            if actual != expected:
                raise RuntimeError("Ambiguous zone topology/patch changed: "+str(e))
        frozen = dict((i,t) for i,t in mesh.items() if self.triangle_key(t) in frozen_keys)
        if sorted((self.triangle_key(t),t[3]) for t in frozen.values()) != frozen_records:
            raise RuntimeError("Ambiguous zone triangle membership changed")
        return dict((i,t) for i,t in mesh.items() if i not in frozen)

    def mesh_edges(self, mesh, xy):
        # mesh: triangle index -> (A,B,C,patch). Edge sides are defined by
        # sorted point indices, not by orientation of triangle records.
        edges = {}
        for tid, tri in mesh.items():
            a,b,c,patch = tri
            if len(set((a,b,c))) != 3:
                raise RuntimeError("Triangle has duplicate vertices: "+str(tid))
            for u,v,w in ((a,b,c),(b,c,a),(c,a,b)):
                e = (min(u,v),max(u,v))
                p,q,r = xy[e[0]],xy[e[1]],xy[w]
                cross = (q[0]-p[0])*(r[1]-p[1])-(q[1]-p[1])*(r[0]-p[0])
                if cross != cross or abs(cross) == float("inf") or abs(cross) <= 1e-12:
                    raise RuntimeError("Degenerate triangle: "+str(tid))
                side = 0 if cross > 0 else 1
                pair = edges.setdefault(e,[None,None])
                if pair[side] is not None:
                    other = pair[side]
                    a0 = mesh[other]; a1 = mesh[tid]
                    indices = sorted(set(a0[:3]+a1[:3]))
                    coords = [(v,xy[v]) for v in indices]
                    raise RuntimeError("Non-manifold edge: {0}; side={1}; triangles={2}:{3}, {4}:{5}; XY={6}".format(
                        e,side,other,a0,tid,a1,coords))
                pair[side] = tid
        return edges

    def patch_boundaries(self, mesh, edges, handles):
        barriers = {}
        for edge,pair in edges.items():
            tags = tuple(mesh[t][3] if t is not None else None for t in pair)
            if tags[0] != tags[1] and any(tag in handles for tag in tags):
                barriers[edge] = tags
        return barriers

    def restore_labels(self, mesh, edges, barriers, handles, empty):
        # Flood fill components separated by original patch boundaries.
        # Each component must have consistent patch labels on all its sides.
        adjacent = dict((tid,[]) for tid in mesh)
        seeds = {}
        for edge,tags in barriers.items():
            if edge not in edges:
                raise RuntimeError("Boundary edge missing after move: "+str(edge))
            pair = edges[edge]
            for t,tag in zip(pair,tags):
                if (t is None) != (tag is None):
                    raise RuntimeError("Boundary side changed: "+str(edge))
                if t is not None:
                    if t in seeds and seeds[t] != tag:
                        raise RuntimeError("Conflicting patch labels at triangle "+str(t))
                    seeds[t] = tag
        for edge,pair in edges.items():
            a,b = pair
            if edge not in barriers and a is not None and b is not None:
                adjacent[a].append(b)
                adjacent[b].append(a)
        result = {}
        visited = set()
        for first in mesh:
            if first in visited:
                continue
            group = []; stack = [first]; visited.add(first); labels = set()
            while stack:
                t = stack.pop(); group.append(t)
                if t in seeds:
                    labels.add(seeds[t])
                for n in adjacent[t]:
                    if n not in visited:
                        visited.add(n); stack.append(n)
            if len(labels)>1:
                raise RuntimeError("Conflicting region labels")
            if not labels:
                if empty is None or any(mesh[t][3] in handles for t in group):
                    raise RuntimeError("Unseeded patch component")
                label = empty
            else:
                label = next(iter(labels))
            for t in group:
                result[t] = label
        return result

    def triangle_restore_diff(self,actual,desired):
        # Match complete active records, preserving vertex order, patch and flags.
        # Deterministic multiset comparison also handles identical records.
        buckets={}
        for i,t in sorted(desired.items()):buckets.setdefault(t,[]).append(i)
        extras=[];matched=[]
        for i,t in sorted(actual.items()):
            ids=buckets.get(t)
            if ids:ids.pop();matched.append(i)
            else:extras.append(i)
        missing=sorted(i for ids in buckets.values() for i in ids)
        return sorted(extras,reverse=True),missing,matched
