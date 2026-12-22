# -*- coding: utf-8 -*-
from System.Windows.Forms import MessageBox
from System import Environment, DateTime
from System.IO import Directory, Path, StreamWriter
from System.Text import UTF8Encoding


class TransferReplay(object):

    def __init__(self, host, topology, reports, undo, projection, patches, points, boundaries):
        self.host = host
        self.topology = topology
        self.reports = reports
        self.undo = undo
        self.projection = projection
        self.patches = patches
        self.points = points
        self.boundaries = boundaries

    def replay_preview_targets(self,path,source):
        from System.IO import StreamReader
        reader=StreamReader(path)
        expected={};kinds={};seen=set()
        try:
            headers=self.reports.parse_preview_record(reader.ReadLine())
            required=["Index","Type","Include","X","Y","Z","NewX","NewY","NewZ","Locked","SourceCode"]
            if len(set(headers))!=len(headers) or not set(required).issubset(headers):
                raise RuntimeError("Not a Height Transfer preview CSV")
            while not reader.EndOfStream:
                cells=self.reports.parse_preview_record(reader.ReadLine())
                if len(cells)!=len(headers):raise RuntimeError("CSV field count differs")
                d=dict(zip(headers,cells))
                k=int(d["Index"])
                if k in seen or not 0<=k<source.Points.Count:raise RuntimeError("Duplicate/out of range preview index")
                seen.add(k)
                if d["Include"] not in ("True","False"):raise RuntimeError("Invalid Include value")
                if d["Include"]=="False":continue
                if d["Type"] not in ("ordinary","interp"):raise RuntimeError("Invalid included point type")
                old=tuple(float(d[a].replace(",",".")) for a in "XYZ")
                pos=tuple(float(d["New"+a].replace(",",".")) for a in "XYZ")
                if any(v!=v or abs(v)==float("inf") for v in old+pos):raise RuntimeError("Nonfinite CSV coordinate")
                xyz,props=self.points.read_edit_state(source,k)
                if not self.points.coordinates_match(xyz,old) or props[5] or props[0]!=(d["Locked"]=="True") or unicode(props[8])!=d["SourceCode"]:
                    raise RuntimeError("Preview does not match active source point "+str(k))
                expected[k]=pos;kinds[k]=d["Type"]
        finally:reader.Close()
        if not expected:raise RuntimeError("Preview has no included points")
        return expected,kinds

    def detached_replay(self,source,expected,kinds,log):
        from System import Object,Activator
        from System.IO import MemoryStream
        from Topomatic.Sfc import PointEditor,TriangleEditor
        from Topomatic.Cad.Foundation import Vector3D
        point_count=int(source.Points.Count)
        lines=self.boundaries.structure_states(source)
        before=dict((i,self.points.read_edit_state(source,i)) for i in xrange(point_count))
        initial=self.patches.snapshot_triangle_states(source)
        patch_attrs=dict((int(k),self.patches.patch_properties(source.Patchs[k])) for k in source.Patchs.Keys)
        plan=self.patches.capture_patch_plan(source,log,expected.keys())
        if plan is None:raise RuntimeError("No source patches")
        mesh,xy=self.patches.read_patch_mesh(source)
        pairs,angles,deg=self.topology.mesh_conflicts(mesh,xy)
        if pairs or deg:raise RuntimeError("Original mesh contains conflicts")
        removed=self.projection.projected_topology(mesh,xy,expected,plan,log,kinds,diagnostics=False)
        desired=dict((i,t) for i,t in initial.items() if i not in removed)
        log(u"REPLAY TARGET triangles={0}; removal={1}; points={2}".format(len(desired),removed,len(expected)))
        def check_state(surface,coords,records,exact_indices=False):
            if surface.Points.Count!=point_count:raise RuntimeError("Point count mismatch")
            for i,(old,props) in before.items():
                xyz,actual_props=self.points.read_edit_state(surface,i)
                if not self.points.coordinates_match(xyz,coords.get(i,old)) or actual_props!=props:
                    raise RuntimeError("Point state mismatch at "+str(i))
            states=self.patches.snapshot_triangle_states(surface)
            if sorted(states.values())!=sorted(records.values()) or (exact_indices and states!=records):
                raise RuntimeError("Triangle record mismatch")
            if self.boundaries.structure_states(surface)!=lines:raise RuntimeError("Structure records mismatch")
            if dict((int(k),self.patches.patch_properties(surface.Patchs[k])) for k in surface.Patchs.Keys)!=patch_attrs:
                raise RuntimeError("Patch attributes mismatch")
        ms=MemoryStream();model=None;tm=None;opened=False;inner=False
        result="PROBE_FAILED"
        try:
            source.SaveToStreamSfcx(ms);ms.Position=0
            log(u"SNAPSHOT bytes="+unicode(ms.Length))
            # IronPython may not expose the Dtm namespace although the
            # application has already loaded the CLR types. Resolve them
            # directly from the live instances, then construct NEW objects.
            owner=source.Owner
            live_tm=source.TransactionManager
            if owner is None or live_tm is None:
                raise RuntimeError("Source owner or transaction manager unavailable")
            model_type=owner.GetType()
            manager_type=live_tm.GetType()
            log(u"RUNTIME MODEL TYPE: "+unicode(model_type.AssemblyQualifiedName))
            log(u"RUNTIME MANAGER TYPE: "+unicode(manager_type.AssemblyQualifiedName))
            if model_type.FullName!="Topomatic.Dtm.TerrainModel":
                raise RuntimeError("Unexpected source owner type: "+unicode(model_type.FullName))
            if manager_type.FullName!="Topomatic.FoundationClasses.Undo.TransactionManager":
                raise RuntimeError("Unexpected transaction manager type: "+unicode(manager_type.FullName))
            model=Activator.CreateInstance(model_type)
            if Object.ReferenceEquals(model,owner):
                model=None
                raise RuntimeError("New model is not independent")
            tm=Activator.CreateInstance(manager_type)
            if Object.ReferenceEquals(tm,live_tm):
                tm=None
                raise RuntimeError("New transaction manager is not independent")
            model.SetTransactionManager(tm)
            clone=model.Surface
            if Object.ReferenceEquals(source,clone) or not Object.ReferenceEquals(clone.TransactionManager,tm) or Object.ReferenceEquals(source.TransactionManager,tm):
                raise RuntimeError("Independent transaction manager not verified")
            clone.LoadFromStream(ms)
            if not Object.ReferenceEquals(clone.TransactionManager,tm) or tm.UpdateCount!=0:
                raise RuntimeError("Unexpected detached transaction manager after load")
            check_state(clone,{},initial,True)
            log("DETACHED SNAPSHOT VERIFIED")
            raw=dict((i,clone.Triangles[i]) for i in desired)
            clone_plan=self.patches.capture_patch_plan(clone,log,expected.keys())
            pe=PointEditor(clone);te=TriangleEditor(clone)
            tm.BeginUpdate("Height Transfer detached topology experiment");opened=True
            outer=tm.CurrentTransaction
            if tm.UpdateCount!=1 or outer is None:raise RuntimeError("No detached transaction")
            clone.BeginUpdate();inner=True
            for n,k in enumerate(sorted(expected,key=lambda i:(kinds[i]=="interp",i))):
                pe.SetVertex(k,Vector3D(*expected[k]))
                if (n+1)%1000==0:log(u"DETACHED MOVE {0}/{1}".format(n+1,len(expected)))
            inner=False;clone.EndUpdate()
            if tm.UpdateCount!=1 or not Object.ReferenceEquals(tm.CurrentTransaction,outer):raise RuntimeError("Detached move transaction depth mismatch")
            actual=self.patches.snapshot_triangle_states(clone)
            extras,missing,matched=self.topology.triangle_restore_diff(actual,desired)
            log(u"AFTER NATIVE MOVE triangles={0}; keep={1}; remove={2}; add={3}".format(len(actual),len(matched),len(extras),len(missing)))
            log(u"DIFF REMOVE sample="+unicode(extras[:40]))
            log(u"DIFF ADD original sample="+unicode(missing[:40]))
            # First verify the point and structure state before touching triangles.
            check_state(clone,expected,actual)
            if extras or missing:
                n=self.undo.undo_command_count(tm)
                clone.BeginUpdate();inner=True
                for i in extras:
                    if self.patches.triangle_state(clone.Triangles[i])!=actual[i]:raise RuntimeError("Triangle changed before detached removal: "+str(i))
                    te.Remove(i)
                inner=False;clone.EndUpdate()
                surviving=dict((i,actual[i]) for i in matched)
                if sorted(self.patches.snapshot_triangle_states(clone).values())!=sorted(surviving.values()):
                    raise RuntimeError("Detached removal modified unexpected records")
                if extras and self.undo.undo_command_count(tm)<=n:raise RuntimeError("Removal did not record Undo")
                log("DETACHED REMOVAL VERIFIED")
                n=self.undo.undo_command_count(tm)
                clone.BeginUpdate();inner=True
                for i in missing:
                    added=te.Add(raw[i])
                    if int(added)<0:raise RuntimeError("TriangleEditor.Add rejected original triangle "+str(i))
                inner=False;clone.EndUpdate()
                if missing and self.undo.undo_command_count(tm)<=n:raise RuntimeError("Addition did not record Undo")
                log("DETACHED ADDITION COMPLETE")
            check_state(clone,expected,desired)
            self.patches.verify_patch_plan(clone,clone_plan)
            final_mesh,final_xy=self.patches.read_patch_mesh(clone)
            pairs,angles,deg=self.topology.mesh_conflicts(final_mesh,final_xy)
            if pairs or deg or self.topology.projected_boundary_crossings(plan[2],final_xy):
                raise RuntimeError("Conflict after detached restoration")
            log(u"DETACHED FINAL VERIFIED; triangles={0}; pairs=0; degenerate=0; boundaries preserved".format(len(final_mesh)))
            if tm.UpdateCount!=1 or not Object.ReferenceEquals(tm.CurrentTransaction,outer) or self.undo.undo_command_count(tm)<=0:
                raise RuntimeError("Detached transaction is not undoable")
            tm.EndUpdate();opened=False
            check_state(clone,expected,desired)
            self.patches.verify_patch_plan(clone,clone_plan)
            if not tm.CanUndo:raise RuntimeError("Detached commit cannot Undo")
            tm.Undo()
            check_state(clone,{},initial)
            self.patches.verify_patch_plan(clone,clone_plan,True)
            log("DETACHED UNDO VERIFIED")
            result="DETACHED_OK"
        except Exception as ex:
            log(u"PROBE FAILED: "+unicode(ex))
        finally:
            # Release only the newly constructed detached objects.
            try:
                if inner:clone.EndUpdate()
                if opened and tm.UpdateCount==1:tm.EndUpdate()
            except Exception as ex:log(u"DETACHED TRANSACTION CLOSE: "+unicode(ex))
            try:
                if model is not None:model.Dispose()
            except Exception as ex:log(u"DETACHED DISPOSE: "+unicode(ex))
            ms.Dispose()
            # Verify the original active source remained untouched.
            check_state(source,{},initial,True)
            self.patches.verify_patch_plan(source,plan,True)
            log("ACTIVE SOURCE UNCHANGED")
        return result

    def replay_on_detached_surface(self,args):
        from System.Windows.Forms import OpenFileDialog,DialogResult
        source=self.host.ActiveSurface
        if source is None:
            MessageBox.Show(u"Откройте исходную поверхность");return
        dialog=OpenFileDialog()
        dialog.Title=u"Выберите ранее сохранённый preview CSV"
        dialog.Filter=u"Height Transfer preview (preview_*.csv)|preview_*.csv|CSV (*.csv)|*.csv"
        folder=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Desktop),"RoburHeightTransferLogs")
        Directory.CreateDirectory(folder);dialog.InitialDirectory=folder
        try:
            if dialog.ShowDialog()!=DialogResult.OK:return
            path=dialog.FileName
        finally:dialog.Dispose()
        out=Path.Combine(folder,"replay_probe_"+DateTime.Now.ToString("yyyyMMdd_HHmmss_fff")+".txt")
        writer=StreamWriter(out,False,UTF8Encoding(True))
        def log(v):writer.WriteLine(unicode(v));writer.Flush()
        try:
            log(u"Height Transfer 0.0.34 / DETACHED REPLAY / "+path)
            expected,kinds=self.replay_preview_targets(path,source)
            result=self.detached_replay(source,expected,kinds,log)
            log("RESULT "+result)
            MessageBox.Show(u"Диагностика на отдельной поверхности: "+result+u"\n"+out)
        except Exception as ex:
            log(u"ERROR: "+unicode(ex));MessageBox.Show(u"Диагностика остановлена: "+unicode(ex)+u"\n"+out)
        finally:writer.Close()
