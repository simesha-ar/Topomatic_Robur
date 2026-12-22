# -*- coding: utf-8 -*-


class ProjectionValidator(object):

    def __init__(self, topology):
        self.topology = topology

    def projection_interpolated_candidates(self,mesh,xy,projected,flips,kinds,margin=0.00005,max_shift=0.0005):
        # Read-only suggestions. Neither donor targets nor mean targets
        # are overwritten. Each row is an independent single-triangle trial.
        candidates=[]
        for i in sorted(flips):
            t=mesh[i][:3]
            for k in t:
                if kinds.get(k)!="interp":continue
                a,b=[j for j in t if j!=k]
                original=self.topology.cross_xy(xy[a],xy[b],xy[k])
                pa,pb,pk=projected[a],projected[b],projected[k]
                dx,dy=pb[0]-pa[0],pb[1]-pa[1]
                length=(dx*dx+dy*dy)**0.5
                if length<=1e-12 or original==0:continue
                nx,ny=-dy/length,dx/length
                signed=self.topology.cross_xy(pa,pb,pk)/length
                goal=margin if original>0 else -margin
                shift=goal-signed
                target=(pk[0]+nx*shift,pk[1]+ny*shift)
                candidates.append((i,k,(a,b),signed,abs(shift),target,abs(shift)<=max_shift))
        return sorted(candidates,key=lambda r:(r[0],r[4],r[1]))

    def log_projection_witnesses(self,mesh,xy,projected,barriers,pairs,flips,degenerate,missing,kinds,log,point_reader=None):
        # A compact but complete one-ring around the flagged vertices.
        crosses=self.topology.projected_boundary_crossings(barriers,projected)
        old_crosses=self.topology.projected_boundary_crossings(barriers,xy)
        old_pairs=set((a,b) for a,b,at in old_crosses)
        new_crosses=[(a,b,at) for a,b,at in crosses if (a,b) not in old_pairs]
        log(u"PROJECTED BOUNDARY CROSSINGS proper: original={0}; target={1}; new={2}".format(len(old_crosses),len(crosses),len(new_crosses)))
        for a,b,at in new_crosses:
            log(u"PROJECTED BOUNDARY CROSS {0} patches={1}; {2} patches={3}; XY={4}".format(a,barriers[a],b,barriers[b],at))
        problem=set(self.topology.conflict_graph(pairs)).union(flips,degenerate)
        points=set(k for i in problem for k in mesh[i][:3])
        points.update(k for e,side,handle in missing for k in e)
        points.update(k for a,b,at in new_crosses for k in a+b)
        incident=dict((k,[]) for k in points);edge_incident=dict((k,[]) for k in points)
        for i,t in mesh.items():
            for k in set(t[:3]).intersection(points):incident[k].append(i)
        for e,tags in barriers.items():
            for k in set(e).intersection(points):edge_incident[k].append((e,tags))
        for k in sorted(points):
            log(u"PROJECTED VERTEX index={0}; type={1}; old XY={2}; target XY={3}; incident triangles={4}; boundaries={5}".format(k,kinds.get(k,"not_in_transfer"),xy[k],projected[k],[(i,mesh[i]) for i in sorted(incident[k])],sorted(edge_incident[k])))
            if point_reader is not None:
                xyz,props=point_reader(k)
                log(u"PROJECTED RAW INDEX={0}; XYZ={1}; Locked={2}; Dynamic={3}; Extended={4}; Situation={5}; Proxy={6}; Removed={7}; Code={8}".format(
                    k,xyz,props[0],props[1],props[2],props[3],props[4],props[5],props[8]))
        candidates=self.projection_interpolated_candidates(mesh,xy,projected,flips,kinds)
        for i,k,e,signed,shift,target,ok in candidates:
            log(u"PROJECTED SUGGESTION triangle={0}; interp={1}; opposite edge={2}; signed distance mm={3:.6f}; correction mm={4:.6f}; candidate XY={5}; within 0.5 mm={6}; NOT APPLIED".format(i,k,e,signed*1000,shift*1000,target,ok))
        for i in sorted(flips):
            if not any(r[0]==i for r in candidates):
                log(u"PROJECTED SUGGESTION triangle={0}; no moved interpolated vertex; local topology or selection needs review".format(i))
        return new_crosses

    def projected_topology(self,mesh,xy,expected,plan,log,kinds=None,point_reader=None,diagnostics=True,known_clean=False,proof=None,problem=None):
        if problem is not None:problem.clear()
        if proof is not None:proof.clear()
        handles,attrs,barriers,empty,old_mesh,q=plan
        projected=dict(xy)
        for k,pos in expected.items():
            if k in projected:projected[k]=pos[:2]
        affected=None
        if known_clean:
            moved=set(k for k in expected if k in xy and xy[k]!=projected[k])
            affected=set(i for i,t in mesh.items() if any(k in moved for k in t[:3]))
            log(u"PROJECTED affected triangles={0} / {1}".format(len(affected),len(mesh)))
        pairs,angles,degenerate=self.topology.mesh_conflicts(mesh,projected,affected=affected)
        missing=self.topology.missing_boundary_sides(mesh,projected,barriers)
        flips=[i for i,t in mesh.items() if self.topology.cross_xy(*(tuple(xy[k] for k in t[:3])))*self.topology.cross_xy(*(tuple(projected[k] for k in t[:3])))<0]
        if problem is not None:
            bad=set(flips).union(degenerate)
            bad.update(i for pair in pairs for i in pair)
            vertices=set(k for i in bad for k in mesh[i][:3])
            vertices.update(k for e,side,handle in missing for k in e)
            crosses=self.topology.projected_boundary_crossings(barriers,projected)
            vertices.update(k for a,b,at in crosses for k in a+b)
            problem.update({"vertices":vertices,"pairs":len(pairs),"flips":len(flips),"missing":len(missing),"crossings":len(crosses)})
        log(u"PROJECTED ORIGINAL triangles={0}; pairs={1}; conflicting triangles={2}; degenerate={3}; flips={4}; missing sides={5}".format(
            len(mesh),len(pairs),len(self.topology.conflict_graph(pairs)),len(degenerate),len(flips),len(missing)))
        for i,j in sorted(pairs):
            log(u"PROJECTED PAIR {0}:{1} {2}:{3}; angle={4:.6f}/{5:.6f}; kinds={6}".format(i,mesh[i],j,mesh[j],angles[i],angles[j],",".join(sorted(pairs[(i,j)]))))
        for i in sorted(degenerate):
            log(u"PROJECTED DEGENERATE {0}: {1}".format(i,mesh[i]))
        for i in sorted(flips):
            log(u"PROJECTED FLIP {0}: {1}".format(i,mesh[i]))
        for e,side,handle in missing:
            log(u"PROJECTED MISSING edge={0}; side={1}; handle={2}".format(e,side,handle))
        if diagnostics and (missing or degenerate or flips or pairs):
            self.log_projection_witnesses(mesh,xy,projected,barriers,pairs,flips,degenerate,missing,kinds or {},log,point_reader)
        if missing or degenerate:
            raise RuntimeError("Projected original mesh has missing boundary sides or degenerate triangles; no point writes")
        removed=[]
        if pairs:
            removed,trials=self.topology.choose_transfer_cleanup(mesh,projected,pairs,angles,barriers,handles,empty,occupied=set(t[3] for t in old_mesh.values()).intersection(handles))
            log(u"PROJECTED CLEAN planned={0}; trials={1}".format(removed,trials))
        removed_ids=set(removed)
        if set(flips)-removed_ids:
            raise RuntimeError("Projected original mesh would retain inverted triangles")
        surviving=dict((i,t) for i,t in mesh.items() if i not in removed_ids)
        edges=self.topology.mesh_edges(surviving,projected)
        labels=self.topology.restore_labels(surviving,edges,barriers,handles,empty)
        labeled=dict((i,t[:3]+(labels[i],)) for i,t in surviving.items())
        if self.topology.patch_boundaries(labeled,edges,handles)!=barriers:
            raise RuntimeError("Projected cleanup would change original patch boundaries")
        # Exact proof is restricted to the simple path: no permanent deletion,
        # no frozen region, unchanged membership and fully checked geometry.
        # The caller additionally checks projected boundary crossings.
        if (proof is not None and not removed_ids and not pairs and not q[0]
                and all(labels[i]==surviving[i][3] for i in surviving)):
            proof["geometry"]=(sorted(surviving.values()),dict(projected))
        log(u"PROJECTED VERIFIED; planned removals="+unicode(removed))
        return removed

    def plan_micro_corrections(self,mesh,xy,expected,plan,kinds,log,max_shift=0.0005,max_trials=12,known_clean=False):
        # Try only selected, included interpolated targets, keeping Z unchanged.
        # A candidate is accepted only after the entire projected mesh passes.
        queue=[(0.0,dict(expected),{})]
        seen=set(); trial=0
        while queue and trial<max_trials:
            queue.sort(key=lambda item:(item[0],sorted(item[2])))
            cost,trial_expected,changes=queue.pop(0)
            key=tuple(sorted(changes.items()))
            if key in seen:continue
            seen.add(key);trial+=1
            projected=dict(xy)
            projected.update((k,v[:2]) for k,v in trial_expected.items() if k in xy)
            log(u"MICRO TRIAL {0}: {1}".format(trial,sorted(changes.items())))
            try:
                removed=self.projected_topology(mesh,xy,trial_expected,plan,lambda v:None,kinds,diagnostics=False,known_clean=known_clean)
                if self.topology.projected_boundary_crossings(plan[2],projected):
                    raise RuntimeError("Projected patch boundaries cross")
                log(u"MICRO VERIFIED: changes={0}; removed={1}".format(sorted(changes.items()),removed))
                return changes,removed
            except Exception as ex:
                log(u"MICRO REJECTED: "+unicode(ex))
            flips=[i for i,t in mesh.items() if self.topology.cross_xy(*(tuple(xy[k] for k in t[:3])))*self.topology.cross_xy(*(tuple(projected[k] for k in t[:3])))<0]
            candidates=self.projection_interpolated_candidates(mesh,xy,projected,flips,kinds,max_shift=max_shift)
            for i,k,e,signed,shift,target,ok in sorted(candidates,key=lambda c:(c[4],c[1],c[0])):
                if not ok or k not in expected or k in changes or kinds.get(k)!="interp":continue
                base=expected[k]
                d=((target[0]-base[0])**2+(target[1]-base[1])**2)**0.5
                if not 0<d<=max_shift:continue
                pos=target+(base[2],)
                new_expected=dict(trial_expected);new_expected[k]=pos
                new_changes=dict(changes);new_changes[k]=pos
                if len(queue)<64:queue.append((cost+d,new_expected,new_changes))
        raise RuntimeError("No fully verified micro-correction within 0.5 mm and trial limit; no model writes")

    def freeze_problem_zones(self,mesh,xy,expected,plan,kinds,log,max_passes=20):
        # No model changes: monotonically remove moves incident to conflicts
        # and recheck the complete projected geometry. Never move a non-donor
        # or delete a triangle in a frozen zone.
        remaining=dict(expected); frozen=set()
        for attempt in range(max_passes):
            problem={}; removed=None
            try:
                removed=self.projected_topology(mesh,xy,remaining,plan,lambda v:None,kinds,
                    diagnostics=False,known_clean=True,problem=problem)
                if not removed and not problem.get("crossings") and not problem.get("vertices"):
                    log(u"ZONE VERIFIED pass={0}; frozen={1}; moving={2}".format(attempt+1,len(frozen),len(remaining)))
                    return frozen,removed
            except Exception as ex:
                log(u"ZONE RECHECK: "+unicode(ex))
            vertices=problem.get("vertices",set())
            blocked=set(remaining).intersection(vertices)
            if not blocked:
                raise RuntimeError("Cannot isolate conflicting zones without changing unselected points")
            frozen.update(blocked)
            for k in blocked:del remaining[k]
            log(u"ZONE FREEZE pass={0}; excluded={1}; indices={2}; issues={3}/{4}/{5}/{6}".format(
                attempt+1,len(blocked),sorted(blocked),problem.get("pairs"),problem.get("flips"),problem.get("missing"),problem.get("crossings")))
        raise RuntimeError("Conflict-zone isolation limit reached; no model writes")
