# -*- coding: utf-8 -*-


class TransferTransaction(object):

    def __init__(self, topology, reports, undo, projection, patches, points, boundaries):
        self.topology = topology
        self.reports = reports
        self.undo = undo
        self.projection = projection
        self.patches = patches
        self.points = points
        self.boundaries = boundaries

    def remove_transfer_conflicts(self,source,tm,triangle_editor,patch_plan,log,expected_removals=None):
        # Outer CAD transaction is already open; no commit/Undo here.
        from System import Object
        mesh,xy=self.patches.read_patch_mesh(source)
        handles,attrs,barriers,empty,old_mesh,q=patch_plan
        if q[0]:
            raise RuntimeError("Clean existing ambiguous triangles before the transfer")
        pairs,angles,degenerate=self.topology.mesh_conflicts(mesh,xy)
        log(u"TRANSFER CLEAN scan: pairs={0}, triangles={1}, degenerate={2}".format(
            len(pairs),len(self.topology.conflict_graph(pairs)),len(degenerate)))
        for i,j in sorted(pairs):
            log(u"MESH PAIR {0}:{1} {2}:{3} kinds={4}; angle={5:.6f}/{6:.6f}".format(
                i,mesh[i],j,mesh[j],",".join(sorted(pairs[(i,j)])),angles[i],angles[j]))
        if degenerate:
            raise RuntimeError("New degenerate triangles: "+str(sorted(degenerate)))
        if not pairs:
            if expected_removals:raise RuntimeError("Actual cleanup differs from projected plan")
            return 0
        if triangle_editor is None:raise RuntimeError("TriangleEditor unavailable")
        selected,trials=self.topology.choose_transfer_cleanup(mesh,xy,pairs,angles,barriers,handles,empty,occupied=set(t[3] for t in old_mesh.values()).intersection(handles))
        log(u"TRANSFER CLEAN planned={0}; search trials={1}".format(selected,trials))
        if expected_removals is not None and sorted(mesh[i] for i in selected)!=expected_removals:
            raise RuntimeError("Actual cleanup differs from projected plan")
        states=self.patches.snapshot_triangle_states(source)
        survivors=dict((i,t) for i,t in states.items() if i not in selected)
        outer=tm.CurrentTransaction
        opened=False
        try:
            source.BeginUpdate();opened=True
            if tm.UpdateCount not in (1,2):raise RuntimeError("Unexpected cleanup update depth")
            for i in sorted(selected,reverse=True):
                if self.patches.triangle_state(source.Triangles[i])!=states[i]:
                    raise RuntimeError("Triangle changed before cleanup: "+str(i))
                n=self.undo.undo_command_count(tm)
                triangle_editor.Remove(i)
                delta=self.undo.undo_command_count(tm)-n
                log(u"TRANSFER CLEAN REMOVE index={0}, undo_delta={1}, old={2}".format(i,delta,states[i]))
                if delta<=0:raise RuntimeError("Remove did not record Undo: "+str(i))
            opened=False;source.EndUpdate()
        finally:
            if opened:source.EndUpdate()
        if tm.UpdateCount!=1 or not Object.ReferenceEquals(tm.CurrentTransaction,outer):
            raise RuntimeError("Unexpected transaction state after cleanup")
        if sorted(self.patches.snapshot_triangle_states(source).values())!=sorted(survivors.values()):
            raise RuntimeError("Unexpected surviving triangle changes after cleanup")
        self.patches.verify_patch_objects(source,patch_plan)
        log(u"TRANSFER CLEAN VERIFIED removed="+unicode(len(selected)))
        return len(selected)

    def restore_fixed_mesh(self,source,tm,triangle_editor,desired,raw,log):
        # The same differential restore proved by the detached replay.
        # The caller owns the outer transaction and its rollback.
        from System import Object
        outer=tm.CurrentTransaction
        if tm.UpdateCount!=1 or outer is None or triangle_editor is None:
            raise RuntimeError("Fixed restore needs an outer transaction and TriangleEditor")
        actual=self.patches.snapshot_triangle_states(source)
        extras,missing,matched=self.topology.triangle_restore_diff(actual,desired)
        log(u"FIXED AFTER NATIVE MOVE triangles={0}; keep={1}; remove={2}; add={3}".format(len(actual),len(matched),len(extras),len(missing)))
        log(u"FIXED DIFF REMOVE sample="+unicode(extras[:40]))
        log(u"FIXED DIFF ADD original sample="+unicode(missing[:40]))
        for i in missing:
            if i not in raw or self.patches.triangle_state(raw[i])!=desired[i]:
                raise RuntimeError("Saved triangle record mismatch: "+str(i))
        def verify_depth():
            if tm.UpdateCount!=1 or not Object.ReferenceEquals(tm.CurrentTransaction,outer):
                raise RuntimeError("Unexpected fixed restore transaction depth")
        if extras:
            n=self.undo.undo_command_count(tm)
            opened=False
            try:
                source.BeginUpdate();opened=True
                if tm.UpdateCount not in (1,2):raise RuntimeError("Unexpected fixed removal depth")
                for i in extras:
                    if self.patches.triangle_state(source.Triangles[i])!=actual[i]:
                        raise RuntimeError("Triangle changed before fixed removal: "+str(i))
                    triangle_editor.Remove(i)
                opened=False;source.EndUpdate()
            finally:
                if opened:source.EndUpdate()
            verify_depth()
            surviving=dict((i,actual[i]) for i in matched)
            if sorted(self.patches.snapshot_triangle_states(source).values())!=sorted(surviving.values()):
                raise RuntimeError("Fixed removal modified unexpected records")
            if self.undo.undo_command_count(tm)<=n:raise RuntimeError("Fixed removal did not record Undo")
            log(u"FIXED REMOVAL VERIFIED count="+unicode(len(extras)))
        if missing:
            n=self.undo.undo_command_count(tm)
            opened=False
            try:
                source.BeginUpdate();opened=True
                if tm.UpdateCount not in (1,2):raise RuntimeError("Unexpected fixed addition depth")
                for i in missing:
                    added=triangle_editor.Add(raw[i])
                    if int(added)<0:raise RuntimeError("TriangleEditor.Add rejected original triangle "+str(i))
                opened=False;source.EndUpdate()
            finally:
                if opened:source.EndUpdate()
            verify_depth()
            if self.undo.undo_command_count(tm)<=n:raise RuntimeError("Fixed addition did not record Undo")
            log(u"FIXED ADDITION COMPLETE count="+unicode(len(missing)))
        if sorted(self.patches.snapshot_triangle_states(source).values())!=sorted(desired.values()):
            raise RuntimeError("Restored triangle records differ from approved target")
        log(u"FIXED RESTORATION VERIFIED triangles="+unicode(len(desired)))
        return len(extras),len(missing)

    def verify_fixed_mesh(self,source,desired,patch_plan,snapshot=None,proof=None,log=None):
        # Identity of triangle records and every referenced XY point is
        # stronger than re-running geometry on the exact same inputs.
        if sorted(self.patches.snapshot_triangle_states(source).values())!=sorted(desired.values()):
            raise RuntimeError("Final triangle records differ from approved projection")
        mesh,xy=snapshot if snapshot is not None else self.patches.read_patch_mesh(source)
        if proof is not None and sorted(mesh.values())==proof[0] and xy==proof[1]:
            self.patches.verify_patch_objects(source,patch_plan)
            if log is not None:log(u"FINAL GEOMETRY EXACT MATCH: verified projection; all triangle records and patch objects checked")
            return
        if log is not None:log(u"FINAL GEOMETRY FULL CHECK: exact match unavailable")
        pairs,_,degenerate=self.topology.mesh_conflicts(mesh,xy,need_angles=False)
        if pairs or degenerate:raise RuntimeError("Conflicts in final fixed mesh")
        self.patches.verify_patch_plan(source,patch_plan,snapshot=(mesh,xy))
        if self.topology.projected_boundary_crossings(patch_plan[2],xy):
            raise RuntimeError("Final patch boundaries cross")

    def apply_transfer(self, source, tm, editor, vector_type, rows, regen, log, protect=False, triangle_editor=None, clean=False, temp=False, fixed=False, approved_cleanup=None, checked_source=None):
        # Caller has checked same manager as CAD, no existing transaction.
        from System import Object
        before = {}; expected = {}
        point_count = int(source.Points.Count)
        structure_count = None
        try:
            structure_count = int(source.StructureLines.Count)
        except Exception as ex:
            log(u"StructureLines.Count unavailable: " + unicode(ex))
        log(u"Initial counts: points={0}, structures={1}".format(point_count,structure_count))
        for r in rows:
            p = r["point"]; idx = p["index"]
            if idx in before or not 0 <= idx < point_count:
                raise RuntimeError("Invalid/duplicate source index")
            before[idx] = self.points.read_edit_state(source,idx)
            xyz,props = before[idx]
            if not self.points.coordinates_match(xyz,p["xyz"]) or props[:6] != (
                    p["locked"],p["dynamic"],p["extended"],p["situation"],p["proxy"],p["removed"]) or unicode(props[8]) != p["code"]:
                raise RuntimeError("Source point changed after preview: {0}".format(idx))
            expected[idx] = r["target"]
            if r.get("transfer_mode")=="XY" and expected[idx][2]!=p["xyz"][2]:
                raise RuntimeError("XY-only transfer would change Z: "+str(idx))
            if r.get("mean_target") is not None:
                fields=self.reports.micro_fields(r)
                if (not fixed or r["kind"]!="interp" or r["target"][2]!=r["mean_target"][2]
                        or not 0<fields[-1]<=0.5):
                    raise RuntimeError("Invalid micro-correction")
                log(u"MICRO APPLY index={0}; mean={1}; corrected={2}; shift mm={3}".format(idx,r["mean_target"],r["target"],fields[-1]))
        log(u"TIMING SOURCE SNAPSHOT START")
        snapshot = self.patches.read_patch_mesh(source) if protect and clean else None
        log(u"TIMING SOURCE SNAPSHOT DONE; PATCH PLAN START")
        patch_plan = self.patches.capture_patch_plan(source,log,before.keys(),snapshot) if protect else None
        if patch_plan is not None:
            self.patches.probe_patch_value(source,patch_plan,log)
        log(u"TIMING PATCH PLAN DONE")
        all_before=None;all_expected=None;removed_count=0
        temp_lines=[];original_lines=None;original_refs=None
        if temp and not clean:raise RuntimeError("Temporary boundaries require cleanup and patch protection")
        if fixed and (temp or not clean or not protect or regen):
            raise RuntimeError("Fixed topology requires protection and cleanup, without temporary lines or Regen")
        fixed_records=None;fixed_planned=None;fixed_desired=None;fixed_raw=None;restored_counts=(0,0);geometry_proof=None
        if clean:
            if regen or patch_plan is None:raise RuntimeError("Cleanup requires patch protection without Regen")
            original,original_xy=snapshot
            log(u"TIMING SOURCE CONFLICT CHECK START")
            if checked_source is not None and original==checked_source[0] and original_xy==checked_source[1]:
                log(u"SOURCE GEOMETRY EXACT MATCH: full conflict check from preview remains valid")
            else:
                conflicts,_,degenerate=self.topology.mesh_conflicts(original,original_xy,need_angles=False)
                if conflicts or degenerate:
                    raise RuntimeError("Existing mesh conflicts: run ht_mesh_clean first")
            log(u"TIMING SOURCE CONFLICT CHECK DONE; ALL POINT ATTRIBUTES START")
            all_before=dict((i,self.points.read_edit_state(source,i)) for i in xrange(point_count) if not source.Points[i].IsRemoved)
            all_expected=dict((i,v[0]) for i,v in all_before.items())
            all_expected.update(expected)
            log(u"TIMING ALL POINT ATTRIBUTES DONE; PROJECTION START")
            if fixed:
                try:
                    proof={}
                    planned_ids=self.projection.projected_topology(original,original_xy,expected,patch_plan,log,
                        dict((r["point"]["index"],r["kind"]) for r in rows),lambda k: self.points.read_edit_state(source,k),known_clean=True,proof=proof)
                    fixed_planned=sorted(original[i] for i in planned_ids)
                    projected_xy=dict(original_xy)
                    projected_xy.update((i,v[:2]) for i,v in expected.items() if i in projected_xy)
                    if self.topology.projected_boundary_crossings(patch_plan[2],projected_xy):
                        raise RuntimeError("Projected patch boundaries cross")
                    geometry_proof=proof.get("geometry")
                    if triangle_editor is None:raise RuntimeError("TriangleEditor unavailable")
                    if approved_cleanup is not None and fixed_planned!=approved_cleanup:
                        raise RuntimeError("Projected cleanup differs from approved preview")
                except Exception as projection_error:
                    log(u"PROJECTED PRECHECK FAILED: "+unicode(projection_error))
                    return "PRECHECK_FAILED",before,unicode(projection_error)
                log(u"TIMING PROJECTION DONE; TRIANGLE RECORDS START")
                fixed_records=self.patches.snapshot_triangle_states(source)
                fixed_desired=dict((i,t) for i,t in fixed_records.items() if i not in planned_ids)
                fixed_raw=dict((i,source.Triangles[i]) for i in fixed_desired)
                if set(fixed_records)!=set(original):raise RuntimeError("Original triangle record indices changed")
                log(u"FIXED TARGET triangles={0}; permanent removals={1}".format(len(fixed_desired),planned_ids))
        log(u"TIMING TRIANGLE RECORDS DONE; STRUCTURES START")
        if temp or fixed:
            original_lines=self.boundaries.structure_states(source)
            original_refs=[source.StructureLines[i] for i in xrange(source.StructureLines.Count)]
        def verify_all(coords,extra=0):
            self.points.verify_edit(source,all_before,coords,point_count,structure_count+extra)
            if set(i for i in xrange(source.Points.Count) if not source.Points[i].IsRemoved)!=set(all_before):
                raise RuntimeError("Active point membership changed")
        log(u"TIMING STRUCTURES DONE; NATIVE TRANSACTION START")
        outer = None
        inner_open = False
        committed = False
        try:
            tm.BeginUpdate("Height Transfer 0.0.34")
            outer = tm.CurrentTransaction
            if tm.UpdateCount != 1 or outer is None:
                raise RuntimeError("No named outer transaction")
            if temp:
                temp_lines=self.boundaries.add_temp_boundaries(source,tm,patch_plan,log,original_lines,original_refs)
                verify_all(dict((i,v[0]) for i,v in all_before.items()),len(temp_lines))
            source.BeginUpdate()
            inner_open = True
            log(u"After source.BeginUpdate: depth={0}".format(tm.UpdateCount))
            if tm.UpdateCount not in (1,2):
                raise RuntimeError("Unexpected update depth")
            for r in sorted(rows,key=lambda r: (r["kind"] == "interp",r["point"]["index"])):
                idx = r["point"]["index"]
                target = expected[idx]
                editor.SetVertex(idx,vector_type(*target))
                log(u"SetVertex index={0}, target={1}".format(idx,target))
                # Check immediately, including locked points. Never drop locking.
                xyz,props = self.points.read_edit_state(source,idx)
                if not self.points.coordinates_match(xyz,target) or props != before[idx][1]:
                    raise RuntimeError("SetVertex did not preserve coordinates/attributes: {0}".format(idx))
            if regen:
                source.Regen()
                log("Surface.Regen called once")
            inner_open = False
            log(u"TIMING NATIVE ENDUPDATE START")
            source.EndUpdate()
            log(u"TIMING NATIVE ENDUPDATE DONE")
            if tm.UpdateCount != 1 or not Object.ReferenceEquals(tm.CurrentTransaction,outer):
                raise RuntimeError("Unexpected transaction state after source.EndUpdate")
            if fixed:
                if any(not self.points.coordinates_match(before[i][0],expected[i]) for i in expected) and self.undo.undo_command_count(tm)<=0:
                    raise RuntimeError("Fixed point move did not record Undo")
                # The native editor is allowed to retriangulate; restore the
                # approved original records only after all point moves.
                self.boundaries.verify_original_structures(source,original_lines,original_refs,0,True)
                self.patches.verify_patch_objects(source,patch_plan)
                log(u"TIMING VERIFY ALL POINTS START")
                verify_all(all_expected)
                log(u"TIMING VERIFY ALL POINTS DONE; FIXED RESTORE START")
                restored_counts=self.restore_fixed_mesh(source,tm,triangle_editor,fixed_desired,fixed_raw,log)
                removed_count=len(fixed_planned)
                # Final verification below runs before commit, after all writes.
                log(u"FIXED RESTORATION COMPLETE; original triangles minus {0} permanent removals".format(removed_count))
            if patch_plan is not None and not fixed:
                if temp:
                    self.boundaries.verify_temp_lines(source,original_lines,original_refs,temp_lines,log,"after Move")
                    if not set(patch_plan[2]).issubset(self.boundaries.structure_edge_index(source,True)):
                        raise RuntimeError("Limiting boundary coverage lost after move")
                    m_now,xy_now=self.patches.read_patch_mesh(source)
                    log(u"TEMP AFTER MOVE missing sides="+unicode(len(self.topology.missing_boundary_sides(m_now,xy_now,patch_plan[2]))))
                if clean:
                    removed_count=self.remove_transfer_conflicts(source,tm,triangle_editor,patch_plan,log,fixed_planned)
                    verify_all(all_expected,len(temp_lines))
                try:
                    updates = self.patches.patch_updates(source,patch_plan)
                except Exception:
                    try:
                        fail_mesh,fail_xy=self.patches.read_patch_mesh(source)
                        # Ignore the pre-existing quarantined triangles as in the
                        # patch verifier; report conflicts before rollback.
                        fail_mesh=self.topology.filter_quarantine(fail_mesh,fail_xy,patch_plan[5])
                        pairs,angles,degenerate=self.topology.mesh_conflicts(fail_mesh,fail_xy)
                        chosen=self.topology.recommend_cleanup(fail_mesh,pairs,angles,patch_plan[0])
                        log(u"MESH CONFLICTS before rollback: pairs={0}, triangles={1}, degenerate={2}, proposed={3}".format(
                            len(pairs),len(self.topology.conflict_graph(pairs)),len(degenerate),len(chosen)))
                        for i,j in sorted(pairs):
                            log(u"MESH PAIR {0}:{1} {2}:{3} kinds={4}; angle={5:.6f}/{6:.6f}".format(
                                i,fail_mesh[i],j,fail_mesh[j],",".join(sorted(pairs[(i,j)])),angles[i],angles[j]))
                        log(u"MESH PROPOSED "+unicode(chosen))
                    except Exception as diagnostic_error:
                        log(u"MESH DIAGNOSTIC ERROR: "+unicode(diagnostic_error))
                    raise
                log(u"PATCH REASSIGN triangles={0}".format(len(updates)))
                if updates:
                    if triangle_editor is None:
                        raise RuntimeError("TriangleEditor unavailable")
                    post_mesh,_ = self.patches.read_patch_mesh(source)
                    source.BeginUpdate()
                    inner_open = True
                    log(u"PATCH EDITOR BEGIN depth={0}".format(tm.UpdateCount))
                    if tm.UpdateCount not in (1,2):
                        raise RuntimeError("Unexpected patch update depth")
                    for i,handle,expected_tri in updates:
                        self.patches.write_patch_label(source,tm,i,handle,expected_tri,log,triangle_editor)
                    inner_open = False
                    source.EndUpdate()
                    actual_mesh,_ = self.patches.read_patch_mesh(source)
                    expected_mesh = dict(post_mesh)
                    for i,handle,expected_tri in updates:
                        expected_mesh[i] = expected_tri[:3]+(handle,)
                    if actual_mesh != expected_mesh:
                        raise RuntimeError("Triangle editor changed unexpected geometry or membership")
                if tm.UpdateCount != 1 or not Object.ReferenceEquals(tm.CurrentTransaction,outer):
                    raise RuntimeError("Unexpected transaction state after patch update")
                self.patches.verify_patch_plan(source,patch_plan)
                log("PATCH VERIFIED all original boundaries and patch objects")
            if temp:
                self.boundaries.remove_temp_boundaries(source,tm,patch_plan,log,original_lines,original_refs,temp_lines)
                self.boundaries.verify_original_structures(source,original_lines,original_refs,0,False)
            log(u"TIMING FINAL VERIFY BEFORE COMMIT START")
            self.points.verify_edit(source,before,expected,point_count,structure_count)
            if temp or fixed:self.boundaries.verify_original_structures(source,original_lines,original_refs,0,fixed)
            if clean:
                verify_all(all_expected)
                final_mesh,final_xy=self.patches.read_patch_mesh(source)
                if fixed:self.verify_fixed_mesh(source,fixed_desired,patch_plan,(final_mesh,final_xy),geometry_proof,log)
                else:
                    final_pairs,_,final_deg=self.topology.mesh_conflicts(final_mesh,final_xy,need_angles=False)
                    if final_pairs or final_deg:raise RuntimeError("Conflicts remain after restoring patches")
            commands = sum(1 for c in outer.GetAllCommands())
            log(u"Undo commands in outer transaction: {0}".format(commands))
            if commands == 0:
                raise RuntimeError("Editor did not record undo commands")
            log(u"TIMING FINAL VERIFY BEFORE COMMIT DONE; COMMIT START")
            tm.EndUpdate()
            log(u"TIMING COMMIT DONE; FINAL VERIFY AFTER COMMIT START")
            committed = True
            if tm.UpdateCount != 0:
                raise RuntimeError("Unexpected transaction depth after commit")
            self.points.verify_edit(source,before,expected,point_count,structure_count)
            if patch_plan is not None and not fixed:
                self.patches.verify_patch_plan(source,patch_plan)
            if temp or fixed:self.boundaries.verify_original_structures(source,original_lines,original_refs,0,fixed)
            if clean:
                verify_all(all_expected)
                final_mesh,final_xy=self.patches.read_patch_mesh(source)
                if fixed:self.verify_fixed_mesh(source,fixed_desired,patch_plan,(final_mesh,final_xy),geometry_proof,log)
                else:
                    final_pairs,_,final_deg=self.topology.mesh_conflicts(final_mesh,final_xy,need_angles=False)
                    if final_pairs or final_deg:raise RuntimeError("Conflicts after commit")
            log(u"TIMING FINAL VERIFY AFTER COMMIT DONE")
            log(u"Commit completed; CanUndo={0}".format(tm.CanUndo))
            try:
                for item in tm.GetUndoHistory():
                    log(u"Undo history: "+unicode(item.Caption))
            except Exception as history_error:
                log(u"Undo history read error: "+unicode(history_error))
            if not tm.CanUndo:
                return "COMMITTED_UNVERIFIED",before,u"Undo unavailable after commit"
            detail=u"Координаты и атрибуты проверены; окончательно удалено треугольников: {0}; временных линий: {1}".format(removed_count,len(temp_lines))
            if fixed:detail+=u"; восстановление сетки (удалено/добавлено записей): {0}/{1}".format(*restored_counts)
            return "APPLIED",before,detail
        except Exception as ex:
            log(u"APPLY ERROR: " + unicode(ex))
            if patch_plan is not None and not inner_open:
                try:self.boundaries.log_boundary_diagnostics(source,patch_plan,log)
                except Exception as diagnostic_error:log(u"BOUNDARY DIAGNOSTIC ERROR: "+unicode(diagnostic_error))
            if committed or (outer is not None and tm.UpdateCount == 0):
                return "COMMITTED_UNVERIFIED",before,unicode(ex)
            # Finish the inner update before undoing outer commands, matching
            # Robur's cmd decorator for rollback: Undo, Dispose, EndUpdate.
            try:
                if inner_open:
                    inner_open = False
                    source.EndUpdate()
                if tm.UpdateCount == 1 and outer is not None and Object.ReferenceEquals(tm.CurrentTransaction,outer):
                    outer.Undo()
                    outer.Dispose()
                    tm.EndUpdate()
                elif tm.UpdateCount != 0:
                    raise RuntimeError("Unexpected open transaction; Robur command wrapper will attempt cleanup")
                self.points.verify_edit(source,before,dict((i,before[i][0]) for i in before),point_count,structure_count)
                if patch_plan is not None:
                    self.patches.verify_patch_plan(source,patch_plan,True)
                if clean:
                    verify_all(dict((i,v[0]) for i,v in all_before.items()))
                if temp or fixed:self.boundaries.verify_original_structures(source,original_lines,original_refs,0,True)
                if fixed and sorted(self.patches.snapshot_triangle_states(source).values())!=sorted(fixed_records.values()):
                    raise RuntimeError("Fixed topology rollback triangle records differ")
                log("Rollback: selected coordinates and measured attributes verified")
                return "ROLLED_BACK",before,unicode(ex)
            except Exception as rollback_error:
                log(u"ROLLBACK ERROR: " + unicode(rollback_error))
                return "ROLLBACK_UNVERIFIED",before,unicode(ex)+u" / "+unicode(rollback_error)

    def can_apply(self, count):
        return count > 0

    def remove_selected_triangles(self,source,tm,editor,mesh,xy,selected,log):
        from System import Object
        rows,positions=self.patches.read_patch_mesh(source)
        if rows!=mesh or positions!=xy:raise RuntimeError("Mesh changed since preview")
        real=self.patches.snapshot_triangle_states(source)
        expected=dict((i,v) for i,v in real.items() if i not in selected)
        handles=set(int(k) for k in source.Patchs.Keys)
        attrs=dict((k,(source.Patchs[k],self.patches.patch_properties(source.Patchs[k]))) for k in handles)
        plan=(handles,attrs,None,None,None,None)
        point_count=int(source.Points.Count); lines=int(source.StructureLines.Count)
        before=dict((i,self.points.read_edit_state(source,i)) for i in xrange(point_count) if not source.Points[i].IsRemoved)
        xyz_before=dict((i,v[0]) for i,v in before.items())
        def verify(target):
            # Descending removal permits compacting array indices, but no
            # change to surviving vertex order, labels or flags is accepted.
            if sorted(self.patches.snapshot_triangle_states(source).values())!=sorted(target.values()):
                raise RuntimeError("Unexpected surviving triangle changes")
            self.points.verify_edit(source,before,xyz_before,point_count,lines)
            if set(i for i in xrange(source.Points.Count) if not source.Points[i].IsRemoved)!=set(before):
                raise RuntimeError("Active point membership changed")
            self.patches.verify_patch_objects(source,plan)
        outer=None; inner=False; committed=False
        try:
            tm.BeginUpdate("Height Transfer Mesh Cleanup 0.0.34")
            outer=tm.CurrentTransaction
            if tm.UpdateCount!=1 or outer is None:raise RuntimeError("Missing outer transaction")
            source.BeginUpdate();inner=True
            if tm.UpdateCount not in (1,2):raise RuntimeError("Unexpected update depth")
            for i in sorted(selected,reverse=True):
                t=source.Triangles[i]
                if self.patches.triangle_state(t)!=real[i]:raise RuntimeError("Triangle changed before Remove: "+str(i))
                n=self.undo.undo_command_count(tm)
                editor.Remove(i)
                delta=self.undo.undo_command_count(tm)-n
                log(u"MESH REMOVE index={0}, undo_delta={1}, old={2}".format(i,delta,real[i]))
                if delta<=0:raise RuntimeError("Remove did not record Undo: "+str(i))
            inner=False;source.EndUpdate()
            if tm.UpdateCount!=1 or not Object.ReferenceEquals(tm.CurrentTransaction,outer):
                raise RuntimeError("Unexpected transaction state")
            verify(expected)
            if self.undo.undo_command_count(tm)<=0:raise RuntimeError("No undo commands")
            tm.EndUpdate();committed=True
            verify(expected)
            if tm.UpdateCount!=0 or not tm.CanUndo:
                return "COMMITTED_UNVERIFIED",u"Undo unavailable or transaction still open"
            return "APPLIED",u"Треугольники удалены; оставшиеся треугольники, измеренные свойства точек и участков проверены."
        except Exception as ex:
            log(u"MESH CLEAN ERROR: "+unicode(ex))
            if committed or (outer is not None and tm.UpdateCount==0):
                return "COMMITTED_UNVERIFIED",unicode(ex)
            try:
                if inner:
                    inner=False;source.EndUpdate()
                if tm.UpdateCount==1 and outer is not None and Object.ReferenceEquals(tm.CurrentTransaction,outer):
                    outer.Undo();outer.Dispose();tm.EndUpdate()
                elif tm.UpdateCount!=0:
                    raise RuntimeError("Unexpected open transaction")
                verify(real)
                return "ROLLED_BACK",unicode(ex)
            except Exception as err:
                log(u"MESH ROLLBACK ERROR: "+unicode(err))
                return "ROLLBACK_UNVERIFIED",unicode(ex)+u" / "+unicode(err)
