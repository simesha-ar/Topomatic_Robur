# -*- coding: utf-8 -*-


class PatchEditor(object):

    def __init__(self, topology, undo):
        self.topology = topology
        self.undo = undo

    def read_patch_mesh(self, source):
        mesh = {}; xy = {}
        for i in xrange(source.Triangles.Count):
            t = source.Triangles[i]
            if t.IsRemoved:
                continue
            a,b,c = int(t.A),int(t.B),int(t.C)
            for k in (a,b,c):
                if k not in xy:
                    if not 0 <= k < source.Points.Count:
                        raise RuntimeError("Triangle point index out of bounds")
                    p = source.Points[k]
                    if p.IsRemoved:
                        raise RuntimeError("Triangle refers to removed point")
                    v = p.Vertex; xy[k] = (float(v.X),float(v.Y))
            mesh[i] = (a,b,c,int(t.Patch))
        return mesh,xy

    def patch_properties(self, p):
        return (int(p.Code),unicode(p.Flags),int(p.Layer),int(p.Sign),int(p.Density),p.Color)

    def capture_patch_plan(self, source, log, moving=(), snapshot=None):
        handles = set(int(k) for k in source.Patchs.Keys)
        mesh,xy = snapshot if snapshot is not None else self.read_patch_mesh(source)
        if not handles:
            log("No surface patches; preserve original unassigned triangulation")
        attrs = dict((k,(source.Patchs[k],self.patch_properties(source.Patchs[k]))) for k in handles)
        empties = set(t[3] for t in mesh.values() if t[3] not in handles)
        if len(empties)>1:
            raise RuntimeError("Unexpected multiple unassigned patch values: "+str(empties))
        empty = next(iter(empties)) if empties else None
        old_mesh = mesh
        q = self.topology.quarantine_plan(mesh,xy,moving)
        log(u"PATCH QUARANTINE edges={0}, triangles={1}, guarded vertices={2}".format(
            len(q[4]),len(q[3]),len(q[2])))
        for edge in sorted(q[4])[:20]:
            log(u"PATCH AMBIGUOUS EDGE "+unicode(edge))
        mesh = self.topology.filter_quarantine(mesh,xy,q)
        edges = self.topology.mesh_edges(mesh,xy)
        barriers = self.topology.patch_boundaries(mesh,edges,handles)
        labels = self.topology.restore_labels(mesh,edges,barriers,handles,empty)
        if any(labels[i] != mesh[i][3] for i in mesh):
            raise RuntimeError("Original patch topology cannot be reconstructed")
        log(u"PATCH PLAN handles={0}, triangles={1}, boundary edges={2}, unassigned={3}".format(
            len(handles),len(mesh),len(barriers),empty))
        return (handles,attrs,barriers,empty,old_mesh,q)

    def verify_patch_objects(self, source, plan):
        from System import Object
        handles,attrs,barriers,empty,old_mesh,q = plan
        if set(int(k) for k in source.Patchs.Keys) != handles:
            raise RuntimeError("Patch handles changed")
        for k in handles:
            p = source.Patchs[k]
            if not Object.ReferenceEquals(p,attrs[k][0]) or self.patch_properties(p) != attrs[k][1]:
                raise RuntimeError("Patch object or attributes changed: "+str(k))

    def triangle_state(self, t):
        return (int(t.A),int(t.B),int(t.C),int(t.Patch),unicode(t.Flags),bool(t.IsRemoved))

    def typed_patch_value(self, tri, handle):
        # CLR SurfaceTriangle is a struct. Compile a tiny typed .NET method
        # equivalent to C#: SurfaceTriangle F(SurfaceTriangle t,int h) {
        #     t.Patch=h; return t;
        # } No file, external compiler, SDK or model mutation is involved.
        from System import Array, Type, Object, Int32, Byte
        from System.Reflection.Emit import DynamicMethod, OpCodes
        import clr
        t = tri.GetType()
        field = t.GetField("Patch")
        if not t.IsValueType or field is None or field.IsInitOnly or field.FieldType.FullName != "System.Int32":
            raise RuntimeError("Unexpected SurfaceTriangle.Patch CLR field")
        if not hasattr(self,"_ht_patch_method"):
            method = DynamicMethod("HT_CopyTriangleWithPatch",t,
                Array[Type]([t,clr.GetClrType(Int32)]))
            il = method.GetILGenerator()
            il.Emit(OpCodes.Ldarga_S,Byte(0))
            il.Emit(OpCodes.Ldarg_1)
            il.Emit(OpCodes.Stfld,field)
            il.Emit(OpCodes.Ldarg_0)
            il.Emit(OpCodes.Ret)
            self._ht_patch_method = method
        return self._ht_patch_method.Invoke(None,Array[Object]([tri,Int32(handle)]))

    def make_patch_value(self, tri, handle):
        old = self.triangle_state(tri)
        goal = old[:3]+(handle,)+old[4:]
        # Always use the typed path for real CLR structs, not IronPython
        # field assignment on a boxed value. Plain objects are test doubles.
        if hasattr(tri,"GetType"):
            value = self.typed_patch_value(tri,handle)
        else:
            tri.Patch = handle
            value = tri
        if self.triangle_state(value) != goal:
            raise RuntimeError("Typed Patch value mismatch: expected {0}, actual {1}".format(
                goal,self.triangle_state(value)))
        return value

    def probe_patch_value(self, source, plan, log):
        # Verify the typed helper against an actual struct before entering Undo.
        if plan is None:
            return
        handles,attrs,barriers,empty,mesh,q = plan
        if not mesh or not handles:
            return
        index = next(iter(mesh))
        orig = self.triangle_state(source.Triangles[index])
        alternate = next((k for k in sorted(handles) if k != orig[3]),None)
        if alternate is None:
            alternate = 0 if orig[3] != 0 else 1
        trial = self.make_patch_value(source.Triangles[index],alternate)
        if self.triangle_state(source.Triangles[index]) != orig:
            raise RuntimeError("Local Patch probe unexpectedly changed surface")
        log(u"PATCH VALUE PROBE index={0} old={1} local={2}; source unchanged".format(
            index,orig[3],self.triangle_state(trial)[3]))

    def write_patch_label(self, source, tm, index, handle, expected, log, triangle_editor=None):
        # TriangleEditor is preferable to the public array indexer, whose
        # direct setter was proven not to record Undo on Robur 16.0.66.3.
        # The CLR helper now supplies the correctly patched value type.
        original = source.Triangles[index]
        old = self.triangle_state(original)
        if old[:4] != expected or old[5]:
            raise RuntimeError("Triangle changed before patch write: "+str(index))
        if old[3] == handle:
            return
        tri = self.make_patch_value(source.Triangles[index],handle)
        goal = old[:3]+(handle,)+old[4:]
        n0 = self.undo.undo_command_count(tm)
        try:
            if triangle_editor is None:
                source.Triangles[index] = tri
            else:
                triangle_editor.SetValue(index,tri)
            actual = self.triangle_state(source.Triangles[index])
            n1 = self.undo.undo_command_count(tm)
            method = "TriangleEditor.SetValue" if triangle_editor is not None else "array"
            log(u"PATCH WRITE index={0} old={1} target={2} actual={3} undo_delta={4} method={5}".format(
                index,old[3],handle,actual[3],n1-n0,method))
            if actual != goal:
                raise RuntimeError("Triangle editor readback mismatch: expected {0}; actual {1}".format(goal,actual))
            if n1 <= n0:
                raise RuntimeError("Triangle editor did not record Undo: "+str(index))
        except Exception:
            # If no Undo command was recorded, immediately restore the original
            # value by the public array setter (proven writable in pre5)
            # before outer rollback. Verify.
            if self.undo.undo_command_count(tm) <= n0:
                if self.triangle_state(source.Triangles[index]) != old:
                    source.Triangles[index] = original
                    if self.triangle_state(source.Triangles[index]) != old:
                        raise RuntimeError("Untracked patch write could not be restored: "+str(index))
                    log(u"PATCH WRITE untracked change restored: "+str(index))
            raise

    def patch_updates(self, source, plan):
        self.verify_patch_objects(source,plan)
        handles,attrs,barriers,empty,old_mesh,q = plan
        mesh,xy = self.read_patch_mesh(source)
        mesh = self.topology.filter_quarantine(mesh,xy,q)
        edges = self.topology.mesh_edges(mesh,xy)
        labels = self.topology.restore_labels(mesh,edges,barriers,handles,empty)
        return [(i,labels[i],mesh[i]) for i in sorted(mesh) if mesh[i][3] != labels[i]]

    def verify_patch_plan(self, source, plan, rollback=False, snapshot=None):
        self.verify_patch_objects(source,plan)
        handles,attrs,barriers,empty,old_mesh,q = plan
        mesh,xy = snapshot if snapshot is not None else self.read_patch_mesh(source)
        if rollback:
            oldset = sorted((tuple(sorted(t[:3])),t[3]) for t in old_mesh.values())
            newset = sorted((tuple(sorted(t[:3])),t[3]) for t in mesh.values())
            if oldset != newset:
                raise RuntimeError("Rollback triangle topology/patch mismatch")
        mesh = self.topology.filter_quarantine(mesh,xy,q)
        edges = self.topology.mesh_edges(mesh,xy)
        actual_barriers = self.topology.patch_boundaries(mesh,edges,handles)
        if actual_barriers != barriers:
            missing = sorted(set(barriers)-set(actual_barriers))
            extra = sorted(set(actual_barriers)-set(barriers))
            changed = sorted(k for k in set(barriers).intersection(actual_barriers) if barriers[k] != actual_barriers[k])
            raise RuntimeError("Restored patch boundary mismatch: missing={0} {1}; extra={2} {3}; changed={4} {5}".format(
                len(missing),missing[:8],len(extra),extra[:8],len(changed),
                [(k,barriers[k],actual_barriers[k]) for k in changed[:8]]))
        labels = self.topology.restore_labels(mesh,edges,barriers,handles,empty)
        if any(labels[i] != mesh[i][3] for i in mesh):
            raise RuntimeError("Restored triangle membership mismatch")

    def snapshot_triangle_states(self,source):
        states={}
        for i in xrange(source.Triangles.Count):
            t=source.Triangles[i]
            if not t.IsRemoved:states[i]=self.triangle_state(t)
        return states
