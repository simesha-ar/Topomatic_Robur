# -*- coding: utf-8 -*-


class SurfacePointEditor(object):

    def __init__(self, reports, undo):
        self.reports = reports
        self.undo = undo

    def snapshot_point(self, source, obj):
        from System import Double
        raw = source.Points[obj.Index]
        v = obj.Vertex
        xyz = (float(v.X),float(v.Y),float(v.Z))
        for q in xyz:
            if Double.IsNaN(q) or Double.IsInfinity(q):
                raise ValueError("Non-finite source coordinate")
        return {"index":int(obj.Index), "xyz":xyz, "locked":bool(raw.IsLocked or obj.Locked),
                "dynamic":bool(raw.IsDynamic), "extended":bool(raw.IsExtended),
                "removed":bool(raw.IsRemoved), "proxy":bool(raw.IsProxy),
                "situation":bool(raw.IsSituation), "code":unicode(raw.Code),
                "flags":unicode(raw.Flags), "layer":self.reports.read_property_text(obj,"Layer")}

    def read_edit_state(self, source, index):
        return self.point_value_state(source.Points[index])

    def point_value_state(self,raw):
        v = raw.Vertex
        xyz = (float(v.X),float(v.Y),float(v.Z))
        # Deliberately omit transient Selected/Highlighted/StatesCached flags.
        properties = (bool(raw.IsLocked),bool(raw.IsDynamic),bool(raw.IsExtended),
            bool(raw.IsSituation),bool(raw.IsProxy),bool(raw.IsRemoved),
            bool(raw.IsUnconnected),bool(raw.IsDrawLeader),int(raw.Code),
            int(raw.Layer),int(raw.Sign),unicode(raw.Number),unicode(raw.Description),
            unicode(raw.ExplorationCode),float(raw.Rotation),float(raw.Scale),
            bool(raw.HasExtensiveInformation),bool(raw.HasSemantic()))
        return xyz,properties

    def make_point_vertex(self,raw,vertex):
        if not hasattr(raw,"GetType"):
            # Only for Python test doubles.
            import copy
            value=copy.copy(raw);value.Vertex=vertex
            return value
        from System import Array,Type,Object,Byte
        from System.Reflection.Emit import DynamicMethod,OpCodes
        t=raw.GetType();v=vertex.GetType();field=t.GetField("Vertex")
        if not t.IsValueType or field is None or field.IsInitOnly or field.FieldType!=v:
            raise RuntimeError("Unexpected SurfacePoint.Vertex CLR field")
        if not hasattr(self,"_ht_vertex_method"):
            method=DynamicMethod("HT_CopyPointWithVertex",t,Array[Type]([t,v]))
            il=method.GetILGenerator()
            il.Emit(OpCodes.Ldarga_S,Byte(0))
            il.Emit(OpCodes.Ldarg_1)
            il.Emit(OpCodes.Stfld,field)
            il.Emit(OpCodes.Ldarg_0)
            il.Emit(OpCodes.Ret)
            self._ht_vertex_method=method
        return self._ht_vertex_method.Invoke(None,Array[Object]([raw,vertex]))

    def write_point_value(self,source,tm,editor,index,vertex,expected,old,log):
        value=self.make_point_vertex(source.Points[index],vertex)
        xyz,props=self.point_value_state(value)
        if not self.coordinates_match(xyz,expected) or props!=old[1]:
            raise RuntimeError("Typed point copy mismatch: "+str(index))
        if self.read_edit_state(source,index)!=old:
            raise RuntimeError("Source point changed before SetValue: "+str(index))
        n=self.undo.undo_command_count(tm)
        editor.SetValue(index,value)
        delta=self.undo.undo_command_count(tm)-n
        log(u"POINT SETVALUE index={0}; target={1}; undo_delta={2}".format(index,expected,delta))
        actual=self.read_edit_state(source,index)
        if not self.coordinates_match(actual[0],expected) or actual[1]!=old[1]:
            raise RuntimeError("PointEditor.SetValue readback mismatch: "+str(index))
        if delta<=0:raise RuntimeError("PointEditor.SetValue did not record Undo: "+str(index))

    def coordinates_match(self, a, b):
        return all(abs(a[k]-b[k]) <= 0.000001 for k in range(3))

    def verify_edit(self, source, before, expected, point_count, structure_count, expected_attrs=None):
        if source.Points.Count != point_count:
            raise RuntimeError("Point count changed")
        if structure_count is not None and source.StructureLines.Count != structure_count:
            raise RuntimeError("Structure line count changed")
        for idx in before:
            xyz,props = self.read_edit_state(source,idx)
            if not self.coordinates_match(xyz,expected[idx]):
                raise RuntimeError("XYZ mismatch at point {0}: {1} != {2}".format(idx,xyz,expected[idx]))
            wanted=expected_attrs.get(idx,before[idx][1]) if expected_attrs is not None else before[idx][1]
            if props != wanted:
                raise RuntimeError("Point attributes changed at index {0}".format(idx))
