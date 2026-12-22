# -*- coding: utf-8 -*-


class StructureBoundaries(object):

    def __init__(self, topology, undo, patches):
        self.topology = topology
        self.undo = undo
        self.patches = patches

    def structure_edge_index(self,source,limiting_only=False):
        edges={}
        for i in xrange(source.StructureLines.Count):
            line=source.StructureLines[i]
            if limiting_only and bool(line.IsSituation):continue
            nodes=[int(line[j].Index) for j in xrange(line.Count)]
            segments=zip(nodes,nodes[1:])
            if line.IsClosed and len(nodes)>2:segments=list(segments)+[(nodes[-1],nodes[0])]
            for a,b in segments:
                if a!=b:edges.setdefault(tuple(sorted((a,b))),[]).append((i,int(line.Uid)))
        return edges

    def verify_original_structures(self,source,states,refs,extra=0,exact=True):
        from System import Object
        if source.StructureLines.Count!=len(states)+extra:raise RuntimeError("Structure line count changed")
        now=self.structure_states(source)[:len(states)]
        for i,(old,new) in enumerate(zip(states,now)):
            if not Object.ReferenceEquals(source.StructureLines[i],refs[i]):raise RuntimeError("Original structure line identity changed")
            if exact:
                if old!=new:raise RuntimeError("Original structure line properties changed: "+str(i))
            else:
                # The native point editor may update node elevation; do not
                # permit changes of attributes or connectivity.
                if old[:-1]!=new[:-1] or tuple(n[0] for n in old[-1])!=tuple(n[0] for n in new[-1]):
                    raise RuntimeError("Original structure line topology/attributes changed: "+str(i))

    def configure_temp_detached(self,line,log,trace=False):
        # The two flags may be aliases/inverses in this API. Set Situation
        # last, AFTER adding nodes, and do not reset Limitation afterward.
        def flags():
            return (bool(line.IsClosed),bool(line.IsSituation),bool(line.IsLimitation))
        if trace:log(u"TEMP FLAGS detached initial="+unicode(flags()))
        line.IsClosed=False
        line.IsLimitation=False
        if trace:log(u"TEMP FLAGS after IsLimitation=False "+unicode(flags()))
        line.IsSituation=False
        if trace:log(u"TEMP FLAGS after IsSituation=False "+unicode(flags()))
        if bool(line.IsSituation):
            # Detached-only alternative; never change original line flags.
            line.IsLimitation=True
            if trace:log(u"TEMP FLAGS after IsLimitation=True "+unicode(flags()))
        if bool(line.IsSituation) or bool(line.IsClosed):
            raise RuntimeError("Cannot create open non-situation temporary line")
        limitation=bool(line.IsLimitation)
        if limitation:
            # Treat a True Limitation as a complementary flag ONLY after
            # proving that the setters on this detached line are coupled.
            line.IsSituation=True
            inverse=(bool(line.IsSituation) and not bool(line.IsLimitation))
            if trace:log(u"TEMP FLAGS inverse check "+unicode(flags()))
            line.IsSituation=False
            if trace:log(u"TEMP FLAGS inverse restored "+unicode(flags()))
            if not inverse or flags()!=(False,False,True):
                raise RuntimeError("Cannot confirm complementary IsLimitation flag")
        return limitation

    def ensure_temp_attached(self,line,tm,limitation,log):
        # Only a just-added temporary object is eligible for this write.
        if bool(line.IsSituation):
            before=self.undo.undo_command_count(tm)
            line.IsSituation=False
            delta=self.undo.undo_command_count(tm)-before
            log(u"TEMP FLAGS attached correction uid={0}; undo_delta={1}; state={2}".format(line.Uid,delta,self.temp_line_state(line)))
            if delta<=0:raise RuntimeError("Attached temporary flag change did not record Undo")
        if (bool(line.IsClosed) or bool(line.IsSituation) or bool(line.IsLimitation)!=limitation):
            raise RuntimeError("Attached line did not retain verified limiting flags: "+unicode(line.Uid))

    def add_temp_boundaries(self,source,tm,patch_plan,log,states,refs):
        from System import Object
        from Topomatic.Sfc import StructureLine,StructureLineNode
        barriers=patch_plan[2]
        all_existing=self.structure_edge_index(source)
        existing=self.structure_edge_index(source,True)
        missing=set(barriers)-set(existing)
        paths=self.topology.boundary_paths(missing)
        situ_only=len(set(barriers).intersection(all_existing)-set(existing))
        log(u"TEMP BOUNDARIES plan: edges={0}; already limiting={1}; situation-only={2}; new edges={3}; open paths={4}".format(
            len(barriers),len(barriers)-len(missing),situ_only,len(missing),len(paths)))
        if not paths:return []
        snapshot=self.patches.snapshot_triangle_states(source)
        outer=tm.CurrentTransaction
        originals=len(states);created=[]
        opened=False
        try:
            source.BeginUpdate();opened=True
            if tm.UpdateCount not in (1,2):raise RuntimeError("Unexpected temporary line update depth")
            for j,path in enumerate(paths):
                line=StructureLine();line.Description="HT_TEMP_BOUNDARY_{0}".format(j)
                for i in path:line.Add(StructureLineNode(i))
                limitation=self.configure_temp_detached(line,log,j<3)
                if tuple(int(line[k].Index) for k in xrange(line.Count))!=path:
                    raise RuntimeError("Detached line node mismatch")
                n=self.undo.undo_command_count(tm)
                source.StructureLines.Add(line)
                delta=self.undo.undo_command_count(tm)-n
                if delta<=0:raise RuntimeError("Temporary line Add did not record Undo")
                if source.StructureLines.Count!=originals+j+1 or not Object.ReferenceEquals(source.StructureLines[originals+j],line):
                    raise RuntimeError("Temporary line identity/count mismatch")
                uid=int(line.Uid)
                marker="HT_TEMP_BOUNDARY_{0}".format(j)
                created.append((line,path,uid,marker,limitation))
                log(u"TEMP ADD uid={0}; nodes={1}; undo_delta={2}".format(uid,path,delta))
                if j<3:
                    log(u"TEMP IMMEDIATE index={0}; {1}".format(j,self.temp_line_state(line)))
                self.ensure_temp_attached(line,tm,limitation,log)
            opened=False;source.EndUpdate()
        finally:
            if opened:source.EndUpdate()
        if tm.UpdateCount!=1 or not Object.ReferenceEquals(tm.CurrentTransaction,outer):raise RuntimeError("Unexpected transaction state after temporary Add")
        self.verify_original_structures(source,states,refs,len(created),True)
        if self.patches.snapshot_triangle_states(source)!=snapshot:raise RuntimeError("Adding temporary lines changed triangle records")
        self.patches.verify_patch_objects(source,patch_plan)
        self.verify_temp_lines(source,states,refs,created,log,"after Add")
        if not set(barriers).issubset(self.structure_edge_index(source,True)):
            raise RuntimeError("Not every boundary became limiting")
        log(u"TEMP ADD VERIFIED count="+unicode(len(created)))
        return created

    def temp_line_state(self,line):
        return (int(line.Uid),unicode(line.Description),
            tuple(int(line[k].Index) for k in xrange(line.Count)),
            bool(line.IsClosed),bool(line.IsSituation),bool(line.IsLimitation))

    def verify_temp_line(self,actual,record,j,log,stage):
        from System import Object
        line,path,uid,marker,expected_limitation=record
        auid,desc,nodes,closed,situation,limitation=self.temp_line_state(actual)
        same=Object.ReferenceEquals(actual,line)
        reversed_nodes=nodes==path[::-1]
        issues=[]
        if auid!=uid:issues.append("UID")
        if desc!=marker:issues.append("Description")
        if nodes!=path and not reversed_nodes:issues.append("Nodes")
        if closed:issues.append("IsClosed")
        if situation:issues.append("IsSituation")
        if limitation!=expected_limitation:issues.append("IsLimitation")
        if issues or not same or reversed_nodes or (j<3 and stage!="before Remove"):
            log(u"TEMP CHECK stage={0}; index={1}; expected_uid={2}; expected_marker={3}; expected_nodes={4}; actual_uid={5}; actual_marker={6}; actual_nodes={7}; ref_equal={8}; IsClosed={9}; IsSituation={10}; IsLimitation={11}; issues={12}".format(
                stage,j,uid,marker,path,auid,desc,nodes,same,closed,situation,limitation,",".join(issues)))
        if issues:
            raise RuntimeError("Temporary line verification failed: index={0}, stage={1}, fields={2}".format(j,stage,",".join(issues)))
        # Orientation and managed wrapper identity do not define the
        # undirected boundary. Both are allowed ONLY with unique recorded
        # UID, exact temporary marker and identical open segment sequence.
        if not same or reversed_nodes:
            log(u"TEMP NORMALIZED stage={0}; index={1}; uid={2}; reversed={3}; ref_equal={4}".format(stage,j,uid,reversed_nodes,same))

    def verify_temp_lines(self,source,states,refs,created,log,stage):
        self.verify_original_structures(source,states,refs,len(created),False)
        ids=[int(source.StructureLines[i].Uid) for i in xrange(source.StructureLines.Count)]
        expected_ids=[r[2] for r in created]
        counts={}
        for uid in ids:counts[uid]=counts.get(uid,0)+1
        if len(set(expected_ids))!=len(expected_ids) or any(counts.get(uid)!=1 for uid in expected_ids):
            raise RuntimeError("Temporary line UID is not unique")
        for j,record in enumerate(created):
            actual=source.StructureLines[len(states)+j]
            self.verify_temp_line(actual,record,j,log,stage)

    def remove_temp_boundaries(self,source,tm,patch_plan,log,states,refs,created):
        from System import Object
        if not created:return
        self.verify_temp_lines(source,states,refs,created,log,"before Remove")
        # Compare original lines immediately before and after the removal.
        current=self.structure_states(source)[:len(states)]
        snapshot=self.patches.snapshot_triangle_states(source)
        outer=tm.CurrentTransaction;opened=False
        try:
            source.BeginUpdate();opened=True
            if tm.UpdateCount not in (1,2):raise RuntimeError("Unexpected temporary removal update depth")
            for j in xrange(len(created)-1,-1,-1):
                line,path,uid,marker,expected_limitation=created[j];i=len(states)+j
                self.verify_temp_line(source.StructureLines[i],created[j],j,log,"before Remove")
                n=self.undo.undo_command_count(tm);source.StructureLines.RemoveAt(i)
                delta=self.undo.undo_command_count(tm)-n
                log(u"TEMP REMOVE nodes={0}; undo_delta={1}".format(path,delta))
                if delta<=0:raise RuntimeError("Temporary line RemoveAt did not record Undo")
            opened=False;source.EndUpdate()
        finally:
            if opened:source.EndUpdate()
        if tm.UpdateCount!=1 or not Object.ReferenceEquals(tm.CurrentTransaction,outer):raise RuntimeError("Unexpected transaction state after temporary Remove")
        self.verify_original_structures(source,current,refs,0,True)
        if self.patches.snapshot_triangle_states(source)!=snapshot:raise RuntimeError("Removing temporary lines changed triangle records")
        self.patches.verify_patch_plan(source,patch_plan)
        log(u"TEMP REMOVE VERIFIED count="+unicode(len(created)))

    def log_boundary_diagnostics(self,source,plan,log):
        handles,attrs,barriers,empty,original,q=plan
        mesh,xy=self.patches.read_patch_mesh(source)
        missing=self.topology.missing_boundary_sides(mesh,xy,barriers)
        old_inc=self.topology.mesh_incidence(original);new_inc=self.topology.mesh_incidence(mesh)
        line_edges=self.structure_edge_index(source)
        log(u"BOUNDARY DIAGNOSTIC missing sides={0}".format(len(missing)))
        for e,side,tag in missing:
            log(u"BOUNDARY MISSING edge={0}; side={1}; patch={2}; structural lines={3}; old triangles={4}; new triangles={5}; new XY={6}".format(
                e,side,tag,line_edges.get(e,[]),[(i,original[i]) for i in old_inc.get(e,[])],
                self.topology.describe_edge(mesh,xy,e,new_inc),[(k,xy.get(k)) for k in e]))

    def structure_states(self,source):
        rows=[]
        for i in xrange(source.StructureLines.Count):
            line=source.StructureLines[i]
            rows.append((int(line.Uid),unicode(line.Description),int(line.LinearCode),int(line.AreaCode),
                int(line.Layer),int(line.LinearSign),int(line.AreaSign),unicode(line.ElevationBehaviour),
                bool(line.IsClosed),bool(line.IsSituation),bool(line.IsLimitation),int(line.Density),
                tuple((int(line[j].Index),unicode(line[j].Elevation)) for j in xrange(line.Count))))
        return rows
