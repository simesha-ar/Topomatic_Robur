# -*- coding: utf-8 -*-


class PointTagging(object):

    def __init__(self, undo, patches, points, boundaries):
        self.undo = undo
        self.patches = patches
        self.points = points
        self.boundaries = boundaries

    def no_ht_description(self,old):
        old=unicode(old or u"")
        return old if old==u"no_ht" or old.startswith(u"no_ht ") else (u"no_ht "+old if old else u"no_ht")

    def select_unmoved(self,layer,source,indices):
        # Actual public SurfaceSelectionSet API, discovered in 0.0.34.
        wanted=set(int(i) for i in indices);ss=layer.SelectionSet
        original=set(int(i) for i in layer.GetSelectedPoints())
        for k in wanted:
            if k<0 or k>=source.Points.Count or source.Points[k].IsRemoved:
                raise RuntimeError("Invalid selected point index: "+str(k))
        def set_points(items):
            ss.BeginSelect()
            try:
                ss.ClearSelectedPoints()
                for k in sorted(items):ss.SelectPoint(k,True)
            finally:ss.EndSelect()
            if set(int(k) for k in layer.GetSelectedPoints())!=items:
                raise RuntimeError("Selection readback differs")
        try:set_points(wanted)
        except Exception:
            try:set_points(original)
            except Exception:pass
            raise

    def semantic_equal(self,a,b):
        from System import Object
        if Object.ReferenceEquals(a,b):return True
        if a is None or b is None:return False
        # Do not assume HasSemantic means a real semantic dataset.
        try:return bool(a.Equals(b))
        except Exception:return False

    def no_ht_expected(self,old,new,no_semantic):
        expected=list(old[1]);expected[12]=self.no_ht_description(old[1][12])
        expected[16]=bool(old[1][16] or new[1][16])
        # Robur HasSemantic() is also true for plain description metadata.
        # It may become true when the previously absent info is allocated.
        if no_semantic:expected[17]=bool(old[1][17] or new[1][17])
        return (old[0],tuple(expected))

    def native_description_copy(self,surface,index,getter,forbid_manager=None):
        from System import Object,Array
        raw=surface.Points[index];old=self.points.point_value_state(raw)
        def ref_info(value):
            args=Array[Object]([value])
            info=getter.Invoke(None,args)
            return args[0],info
        orig_value,orig_info=ref_info(raw)
        copied,info=ref_info(raw.Clone())
        if info is None or info.GetType().IsValueType:raise RuntimeError("Native extensive metadata unavailable")
        if orig_info is not None and Object.ReferenceEquals(orig_info,info):
            raise RuntimeError("Native Clone shares extensive metadata")
        # A detached extensive info object must not record Undo in the
        # active CAD manager during preparation.
        if forbid_manager is not None and info.Owner is not None and Object.ReferenceEquals(info.TransactionManager,forbid_manager):
            # It is an independent info object (proven by the reference
            # check above); detach that copy only, never the source info.
            info.Owner=None
            if info.Owner is not None:raise RuntimeError("Copied info still attached to live transaction manager")
            if self.points.read_edit_state(surface,index)!=old:raise RuntimeError("Detaching copied info changed live point")
        prop=info.GetType().GetProperty("Description")
        if prop is None or prop.GetSetMethod(False) is None:raise RuntimeError("Native Description setter unavailable")
        previous_semantic=getattr(raw,"Semantic",None)
        if not self.semantic_equal(previous_semantic,getattr(copied,"Semantic",None)):
            raise RuntimeError("Native Clone semantic data differ")
        prop.SetValue(info,self.no_ht_description(old[1][12]),None)
        new=self.points.point_value_state(copied)
        if new!=self.no_ht_expected(old,new,previous_semantic is None):
            raise RuntimeError("Native description copy changed unrelated attributes")
        if not self.semantic_equal(previous_semantic,getattr(copied,"Semantic",None)):
            raise RuntimeError("Native description copy changed semantic data")
        if self.points.read_edit_state(surface,index)!=old:raise RuntimeError("Native copy unexpectedly changed source")
        return (old,copied,new)

    def prepare_no_ht_values(self,source,indices,log):
        # The static ref API and native SetValue/Undo were validated in
        # Robur 16.0.66.3 on actual ordinary and locked points.
        from System import Object,Activator
        from System.Reflection import BindingFlags
        from System.IO import MemoryStream
        from Topomatic.Sfc import PointEditor
        values={};skipped={};old={}
        for i in sorted(set(indices)):
            state=self.points.read_edit_state(source,i)
            if self.no_ht_description(state[1][12])==state[1][12]:continue
            if state[1][4] or state[1][5]:
                skipped[i]=u"Proxy или удалённая точка";continue
            old[i]=state
        if not old:return values,skipped
        flags=BindingFlags.Public | BindingFlags.Static
        methods=[m for m in source.Points.GetType().GetMethods(flags) if m.Name=="GetExtensiveInformation" and len(m.GetParameters())==1 and m.GetParameters()[0].ParameterType.IsByRef]
        if len(methods)!=1:raise RuntimeError("Unique native extensive information API unavailable")
        getter=methods[0]
        ms=MemoryStream();model=None
        owner=source.Owner;live_tm=source.TransactionManager
        scratch_values={}
        try:
            source.SaveToStreamSfcx(ms);ms.Position=0
            model=Activator.CreateInstance(owner.GetType());ctm=Activator.CreateInstance(live_tm.GetType())
            if Object.ReferenceEquals(model,owner) or Object.ReferenceEquals(ctm,live_tm):raise RuntimeError("Detached identity failed")
            model.SetTransactionManager(ctm);clone=model.Surface
            if Object.ReferenceEquals(clone,source) or not Object.ReferenceEquals(clone.TransactionManager,ctm):raise RuntimeError("Detached manager failed")
            clone.LoadFromStream(ms)
            if not Object.ReferenceEquals(clone.TransactionManager,ctm) or ctm.UpdateCount!=0 or clone.Points.Count!=source.Points.Count:raise RuntimeError("Detached load mismatch")
            for i,state in sorted(old.items()):
                try:
                    if self.points.read_edit_state(clone,i)!=state:raise RuntimeError("Detached point attributes differ")
                    scratch_values[i]=self.native_description_copy(clone,i,getter)
                except Exception as ex:
                    skipped[i]=unicode(ex);log(u"NO_HT SKIP {0}: {1}".format(i,ex))
            if scratch_values:
                before=dict((j,self.points.read_edit_state(clone,j)) for j in xrange(clone.Points.Count) if not clone.Points[j].IsRemoved)
                records=self.patches.snapshot_triangle_states(clone);lines=self.boundaries.structure_states(clone)
                patches=dict((int(k),self.patches.patch_properties(clone.Patchs[k])) for k in clone.Patchs.Keys)
                pc=int(clone.Points.Count);sc=int(clone.StructureLines.Count)
                status,detail=self.apply_no_ht_values(clone,ctm,PointEditor(clone),scratch_values,log,True)
                if status!="APPLIED":raise RuntimeError("Detached native no_ht write failed: "+str(detail))
                ctm.Undo()
                self.points.verify_edit(clone,before,dict((j,v[0]) for j,v in before.items()),pc,sc)
                if self.patches.snapshot_triangle_states(clone)!=records or self.boundaries.structure_states(clone)!=lines or dict((int(k),self.patches.patch_properties(clone.Patchs[k])) for k in clone.Patchs.Keys)!=patches:
                    raise RuntimeError("Detached native no_ht Undo changed topology")
                log(u"NO_HT DETACHED NATIVE UNDO VERIFIED count="+unicode(len(scratch_values)))
                for i,(state,raw,new) in sorted(scratch_values.items()):
                    try:
                        # Generate values from original points, not from a
                        # different model, to preserve hidden metadata.
                        candidate=self.native_description_copy(source,i,getter,live_tm)
                        if candidate[0]!=state or candidate[2]!=new:raise RuntimeError("Live copy differs from validated detached copy")
                        values[i]=candidate
                    except Exception as ex:
                        skipped[i]=unicode(ex);log(u"NO_HT LIVE COPY SKIP {0}: {1}".format(i,ex))
            log(u"NO_HT PREPARED {0}; skipped={1}".format(len(values),len(skipped)))
        except Exception as ex:
            log(u"NO_HT DETACHED ERROR: "+unicode(ex))
            skipped.update((i,unicode(ex)) for i in old);values={}
        finally:
            try:
                if model is not None and not Object.ReferenceEquals(model,owner):model.Dispose()
            except Exception as ex:log(u"NO_HT DETACHED DISPOSE: "+unicode(ex))
            ms.Dispose()
        for i,state in old.items():
            if self.points.read_edit_state(source,i)!=state:raise RuntimeError("Live source unexpectedly changed during native preparation")
        return values,skipped

    def apply_no_ht_values(self,source,tm,editor,values,log,detached_probe=False):
        # Independent undo group. Do not call tm.Undo() on the previous
        # geometry transaction, even if tagging fails.
        from System import Object
        if not values:return "NO_CHANGES",u""
        if tm.UpdateCount!=0 or source.IsUpdating:raise RuntimeError("Active update before no_ht")
        pc=int(source.Points.Count);sc=int(source.StructureLines.Count)
        before=dict((i,self.points.read_edit_state(source,i)) for i in xrange(pc) if not source.Points[i].IsRemoved)
        coords=dict((i,v[0]) for i,v in before.items())
        records=self.patches.snapshot_triangle_states(source);structures=self.boundaries.structure_states(source)
        patch_attrs=dict((int(k),self.patches.patch_properties(source.Patchs[k])) for k in source.Patchs.Keys)
        wanted={};semantics={}
        for i,(old,raw,new) in values.items():
            if before.get(i)!=old or self.points.point_value_state(raw)!=new or new[0]!=old[0]:
                raise RuntimeError("Prepared no_ht value is stale")
            semantic=getattr(source.Points[i],"Semantic",None);semantics[i]=semantic
            if new!=self.no_ht_expected(old,new,semantic is None) or not self.semantic_equal(semantic,getattr(raw,"Semantic",None)):
                raise RuntimeError("Unexpected no_ht attribute change")
            wanted[i]=new[1]
        def verify(attrs):
            self.points.verify_edit(source,before,coords,pc,sc,attrs)
            if any(not self.semantic_equal(getattr(source.Points[i],"Semantic",None),v) for i,v in semantics.items()):
                raise RuntimeError("no_ht changed semantic data")
            if any(self.points.read_edit_state(source,i)[0]!=xyz for i,xyz in coords.items()):raise RuntimeError("no_ht changed exact XYZ")
            if self.patches.snapshot_triangle_states(source)!=records or self.boundaries.structure_states(source)!=structures:
                raise RuntimeError("no_ht changed mesh or structures")
            if dict((int(k),self.patches.patch_properties(source.Patchs[k])) for k in source.Patchs.Keys)!=patch_attrs:
                raise RuntimeError("no_ht changed patch attributes")
        outer=None;committed=False;inner=False
        try:
            tm.BeginUpdate("Height Transfer no_ht")
            outer=tm.CurrentTransaction
            if tm.UpdateCount!=1 or outer is None:raise RuntimeError("No no_ht transaction")
            source.BeginUpdate();inner=True
            if tm.UpdateCount not in (1,2):raise RuntimeError("Unexpected no_ht source update depth")
            for i,(old,raw,new) in sorted(values.items()):
                n=self.undo.undo_command_count(tm)
                editor.SetValue(i,raw)
                if self.points.read_edit_state(source,i)!=new or self.undo.undo_command_count(tm)<=n:
                    raise RuntimeError("no_ht SetValue/readback/Undo failed: "+str(i))
            inner=False;source.EndUpdate()
            if tm.UpdateCount!=1 or not Object.ReferenceEquals(tm.CurrentTransaction,outer):raise RuntimeError("Unexpected no_ht outer transaction")
            verify(wanted)
            tm.EndUpdate();committed=True
            verify(wanted)
            if tm.UpdateCount!=0 or not tm.CanUndo:raise RuntimeError("no_ht commit Undo unavailable")
            log(u"NO_HT COMMITTED {0}".format(len(values)))
            return "APPLIED",u""
        except Exception as ex:
            log(u"NO_HT ERROR: "+unicode(ex))
            try:
                if inner:
                    inner=False;source.EndUpdate()
                if committed or tm.UpdateCount==0:raise RuntimeError("no_ht transaction already closed")
                if tm.UpdateCount!=1 or not Object.ReferenceEquals(tm.CurrentTransaction,outer):raise RuntimeError("Unexpected no_ht transaction")
                outer.Undo();outer.Dispose();tm.EndUpdate()
                verify(None)
                log(u"NO_HT ROLLBACK VERIFIED; coordinates from geometry commit retained")
                return "ROLLED_BACK",unicode(ex)
            except Exception as err:
                log(u"NO_HT ROLLBACK UNVERIFIED: "+unicode(err))
                return "UNVERIFIED",unicode(ex)+u" / "+unicode(err)
