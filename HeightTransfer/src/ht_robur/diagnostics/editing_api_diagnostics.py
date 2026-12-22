# -*- coding: utf-8 -*-


class EditingApiDiagnostics(object):

    def __init__(self, host, topology, undo, patches, points, boundaries, tags):
        self.host = host
        self.topology = topology
        self.undo = undo
        self.patches = patches
        self.points = points
        self.boundaries = boundaries
        self.tags = tags

    def probe_point_descriptions(self,args):
        # Only writes to an independent, in-memory copy; never changes
        # active point metadata, flags, selection, or triangulation.
        from System import Object,Activator,Array,Environment,DateTime
        from System.IO import Directory,Path,StreamWriter,MemoryStream
        from System.Text import UTF8Encoding
        from System.Reflection import BindingFlags
        from System.Windows.Forms import MessageBox
        from Topomatic.Sfc import PointEditor
        source=self.host.ActiveSurface;layer=self.host.ActiveSurfaceLayer;cad=self.host.CadView
        if source is None or layer is None or cad is None:
            MessageBox.Show(u"Откройте поверхность и выделите 1–3 точки.");return
        selected=sorted(set(int(i) for i in layer.GetSelectedPoints()))
        if not selected or len(selected)>3:
            MessageBox.Show(u"Выделите только 1–3 точки (например, замороженную и обычную).");return
        if source.IsUpdating or source.TransactionManager.UpdateCount!=0:
            MessageBox.Show(u"Закончите активную команду Robur.");return
        folder=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Desktop),"RoburHeightTransferLogs")
        Directory.CreateDirectory(folder)
        path=Path.Combine(folder,"tag_probe_"+DateTime.Now.ToString("yyyyMMdd_HHmmss_fff")+".txt")
        writer=StreamWriter(path,False,UTF8Encoding(True))
        def log(v):writer.WriteLine(unicode(v));writer.Flush()
        flags=BindingFlags.Public | BindingFlags.Instance | BindingFlags.Static
        seen=set()
        def dump(name,t):
            if t is None:log(name+": None");return
            log(u"TYPE {0}: {1}".format(name,t.AssemblyQualifiedName))
            if unicode(t.AssemblyQualifiedName) in seen:return
            seen.add(unicode(t.AssemblyQualifiedName))
            for c in t.GetConstructors(flags):log(u"CTOR "+unicode(c))
            for p in t.GetProperties(flags):log(u"PROP {0}; public setter={1}".format(p,p.GetSetMethod(False) is not None))
            for f in t.GetFields(flags):log(u"FIELD {0}; readonly={1}".format(f,f.IsInitOnly))
            for m in t.GetMethods(flags):
                if not m.IsSpecialName:log(u"METHOD {0}; static={1}".format(m,m.IsStatic))
        def error(name,ex):
            log(u"{0}: {1}".format(name,ex))
            if hasattr(ex,"ToString"):log(ex.ToString())
            else:log(unicode(ex))
        old=dict((i,self.points.read_edit_state(source,i)) for i in selected)
        ms=MemoryStream();model=None;ctm=None;clone=None;view_model=None;view_layer=None;view_cad=None;view_tm=None
        owner=source.Owner;live_tm=source.TransactionManager
        try:
            log(u"Height Transfer 0.0.34 / detached tag probe")
            log(u"SELECTED: "+unicode(selected))
            for i in selected:log(u"LIVE {0}: {1}".format(i,old[i]))
            for name,obj in (("Layer selection",layer.SelectionSet),("CAD selection",cad.SelectionSet),("Layer",layer),("CAD",cad)):
                try:dump(name,obj.GetType())
                except Exception as ex:error(name,ex)
            methods=[m for m in source.Points.GetType().GetMethods(flags) if m.Name=="GetExtensiveInformation"]
            for m in methods:
                log(u"INFO API: "+unicode(m))
                dump("ExtensiveInformation",m.ReturnType)
            static=[m for m in methods if m.IsStatic and len(m.GetParameters())==1 and m.GetParameters()[0].ParameterType.IsByRef]
            if len(static)!=1:raise RuntimeError("Unique static ref SurfacePoint API unavailable")
            getter=static[0]
            source.SaveToStreamSfcx(ms);ms.Position=0
            model=Activator.CreateInstance(owner.GetType());ctm=Activator.CreateInstance(live_tm.GetType())
            if Object.ReferenceEquals(model,owner) or Object.ReferenceEquals(ctm,live_tm):raise RuntimeError("Detached identity failed")
            model.SetTransactionManager(ctm);clone=model.Surface
            if Object.ReferenceEquals(clone,source) or not Object.ReferenceEquals(clone.TransactionManager,ctm):raise RuntimeError("Detached manager failed")
            clone.LoadFromStream(ms)
            if not Object.ReferenceEquals(clone.TransactionManager,ctm) or ctm.UpdateCount!=0:raise RuntimeError("Detached load manager failed")
            def ref_info(raw):
                args=Array[Object]([raw])
                info=getter.Invoke(None,args)
                return args[0],info
            for i in selected:
                log(u"\nPOINT "+unicode(i));before=self.points.read_edit_state(clone,i)
                if before!=old[i]:log(u"DETACHED POINT DIFFERS: "+unicode(before));continue
                try:
                    raw=clone.Points[i];copied=raw.Clone()
                    original_value,original_info=ref_info(raw)
                    raw_copy,info=ref_info(copied)
                    if info is None:raise RuntimeError("GetExtensiveInformation returned null")
                    dump("Runtime extensive info",info.GetType())
                    log(u"INFO SAME REFERENCE={0}; raw clone state={1}".format(Object.ReferenceEquals(original_info,info),self.points.point_value_state(raw_copy)))
                    if hasattr(raw,"Semantic") and raw.HasSemantic():
                        sem=raw.Semantic;newsem=raw_copy.Semantic
                        log(u"SEMANTIC SAME REFERENCE={0}; original={1}; copy={2}".format(Object.ReferenceEquals(sem,newsem),sem,newsem))
                        if sem is not None:dump("Semantic runtime",sem.GetType())
                    if original_info is not None and Object.ReferenceEquals(original_info,info):
                        raise RuntimeError("Raw.Clone shares extensive metadata; unsafe to edit")
                    if info.GetType().IsValueType:raise RuntimeError("Extensive metadata is value type; no confirmed copy-back")
                    prop=info.GetType().GetProperty("Description");field=info.GetType().GetField("Description")
                    desc=self.tags.no_ht_description(before[1][12])
                    if desc==before[1][12]:raise RuntimeError("Select a point without no_ht")
                    if prop is not None and prop.GetSetMethod(False) is not None:
                        prop.SetValue(info,desc,None)
                    elif field is not None and not field.IsInitOnly:
                        field.SetValue(info,desc)
                    else:raise RuntimeError("Public writable Description not found")
                    after=self.points.point_value_state(raw_copy)
                    log(u"CANDIDATE={0}".format(after))
                    wanted=list(before[1]);wanted[12]=desc;wanted[16]=after[1][16]
                    if after!=(before[0],tuple(wanted)):raise RuntimeError("Candidate readback differs")
                    if self.points.read_edit_state(clone,i)!=before:raise RuntimeError("Editing cloned metadata changed detached original")
                    # Reuse the guarded native value writer on this copy;
                    # also exercise rollback with the previously proved mesh path.
                    mesh_before=self.patches.snapshot_triangle_states(clone);lines_before=self.boundaries.structure_states(clone)
                    status,detail=self.tags.apply_no_ht_values(clone,ctm,PointEditor(clone),{i:(before,raw_copy,after)},log,True)
                    log(u"NATIVE STATUS={0}: {1}".format(status,detail))
                    if status!="APPLIED":continue
                    ctm.Undo()
                    if self.points.read_edit_state(clone,i)!=before:raise RuntimeError("Detached Undo state mismatch")
                    if self.patches.snapshot_triangle_states(clone)!=mesh_before or self.boundaries.structure_states(clone)!=lines_before:raise RuntimeError("Detached Undo mesh/structures mismatch")
                    log("NATIVE DESCRIPTION AND UNDO VERIFIED")
                except Exception as ex:error("POINT PROBE ERROR",ex)
                if ctm.UpdateCount!=0:
                    log("Detached update still active; stop");break
            # A second independent surface has its own CadView, because
            # SurfacePointWrapper.Description may require layer.CadView.
            # No view is shown and we do not attach to the live editor.
            try:
                from Topomatic.Sfc.Layer.Wrappers import SurfacePointWrapper
                view_model=Activator.CreateInstance(owner.GetType())
                view_tm=Activator.CreateInstance(live_tm.GetType())
                if (Object.ReferenceEquals(view_model,owner) or Object.ReferenceEquals(view_model,model)
                    or Object.ReferenceEquals(view_tm,live_tm) or Object.ReferenceEquals(view_tm,ctm)):
                    raise RuntimeError("Independent view model not verified")
                view_model.SetTransactionManager(view_tm);vs=view_model.Surface
                if Object.ReferenceEquals(vs,source) or not Object.ReferenceEquals(vs.TransactionManager,view_tm):raise RuntimeError("Detached view surface mismatch")
                ms.Position=0;vs.LoadFromStream(ms)
                view_cad=Activator.CreateInstance(cad.GetType())
                view_layer=Activator.CreateInstance(layer.GetType())
                if Object.ReferenceEquals(view_cad,cad) or Object.ReferenceEquals(view_layer,layer):raise RuntimeError("Independent view not verified")
                view_cad.TransactionManager=view_tm;view_layer.Surface=vs;view_cad.AddLayer(view_layer)
                if (not Object.ReferenceEquals(view_layer.CadView,view_cad) or not Object.ReferenceEquals(view_layer.Surface,vs)
                    or not Object.ReferenceEquals(vs.TransactionManager,view_tm)):
                    raise RuntimeError("Detached CadView binding mismatch")
                log("DETACHED CAD VIEW BOUND")
                for i in selected:
                    state=self.points.read_edit_state(vs,i)
                    if state!=old[i]:log(u"VIEW POINT DIFFERS: "+unicode(i));continue
                    desc=self.tags.no_ht_description(state[1][12])
                    if desc==state[1][12]:continue
                    view_tm.BeginUpdate("HT detached wrapper probe")
                    tx=view_tm.CurrentTransaction
                    try:
                        w=SurfacePointWrapper(view_layer,i)
                        n=self.undo.undo_command_count(view_tm)
                        log(u"VIEW WRAPPER BEFORE index={0}; description={1}".format(i,w.Description))
                        w.Description=desc
                        actual=self.points.read_edit_state(vs,i);after_n=self.undo.undo_command_count(view_tm)
                        changed=[(j,state[1][j],actual[1][j]) for j in xrange(len(state[1])) if state[1][j]!=actual[1][j]]
                        log(u"VIEW WRAPPER AFTER index={0}; wrapper={1}; raw={2}; undo delta={3}; changed={4}".format(i,w.Description,actual,after_n-n,changed))
                    except Exception as ex:error("VIEW WRAPPER WRITE ERROR",ex)
                    finally:
                        if view_tm.UpdateCount==1 and Object.ReferenceEquals(view_tm.CurrentTransaction,tx):
                            tx.Undo();tx.Dispose();view_tm.EndUpdate()
                            log(u"VIEW WRAPPER UNDO index={0}; exact state restored={1}; actual={2}".format(i,self.points.read_edit_state(vs,i)==state,self.points.read_edit_state(vs,i)))
                        else:
                            log("Unexpected view transaction state; stop")
                    if view_tm.UpdateCount!=0:break
            except Exception as ex:error("DETACHED CAD VIEW PROBE ERROR",ex)
        except Exception as ex:error("PROBE ERROR",ex)
        finally:
            try:
                if view_cad is not None and not Object.ReferenceEquals(view_cad,cad):view_cad.Dispose()
            except Exception as ex:error("DETACHED VIEW DISPOSE ERROR",ex)
            try:
                if view_model is not None and not Object.ReferenceEquals(view_model,owner) and not Object.ReferenceEquals(view_model,model):view_model.Dispose()
            except Exception as ex:error("DETACHED VIEW MODEL DISPOSE ERROR",ex)
            try:
                if model is not None and not Object.ReferenceEquals(model,owner):model.Dispose()
                ms.Dispose()
                unchanged=all(self.points.read_edit_state(source,i)==state for i,state in old.items())
                log(u"LIVE POINTS UNCHANGED={0}; SELECTION UNCHANGED={1}".format(unchanged,selected==sorted(set(int(i) for i in layer.GetSelectedPoints()))))
            except Exception as ex:error("FINAL CHECK ERROR",ex)
            writer.Close()
        MessageBox.Show(u"Диагностика завершена. Рабочая модель не редактировалась.\nОтчёт: "+path)

    def inspect_edit_api(self, args):
        # Read-only metadata discovery. No editor instances, update loops,
        # transactions or model mutations are invoked.
        from System import AppDomain, Environment, DateTime, Object
        from System.Reflection import BindingFlags, ReflectionTypeLoadException
        from System.IO import Directory, Path, StreamWriter
        from System.Text import UTF8Encoding
        from System.Windows.Forms import MessageBox

        source = self.host.ActiveSurface
        layer = self.host.ActiveSurfaceLayer
        cad = self.host.CadView
        if source is None or layer is None or cad is None:
            MessageBox.Show(u"Откройте активную поверхность и выделите точку")
            return

        folder = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Desktop),
                              "RoburHeightTransferLogs")
        Directory.CreateDirectory(folder)
        path = Path.Combine(folder, "edit_api_" + DateTime.Now.ToString("yyyyMMdd_HHmmss_fff") + ".txt")
        writer = StreamWriter(path, False, UTF8Encoding(True))
        flags = BindingFlags.Public | BindingFlags.Instance | BindingFlags.Static
        seen = set()
        def log(value):
            writer.WriteLine(unicode(value))
        def dump_type(title, t):
            if t is None:
                log(title + ": None")
                return
            log(u"\n=== {0}: {1} ===".format(title,t.FullName))
            log(u"Assembly: {0}; IsValueType={1}; IsPublic={2}".format(
                t.Assembly.FullName,t.IsValueType,t.IsPublic))
            key = unicode(t.AssemblyQualifiedName)
            if key in seen:
                log("Already listed")
                return
            seen.add(key)
            try:
                for c in t.GetConstructors(flags):
                    log(u"CTOR {0} | {1}".format(c.ToString(),u", ".join(
                        unicode(p.Name) for p in c.GetParameters())))
                for p in t.GetProperties(flags):
                    log(u"PROP {0} | Read={1} Write={2} PublicSetter={3}".format(
                        p.ToString(),p.CanRead,p.CanWrite,p.GetSetMethod(False) is not None))
                for f in t.GetFields(flags):
                    log(u"FIELD {0} | ReadOnly={1}".format(f.ToString(),f.IsInitOnly))
                for m in t.GetMethods(flags):
                    if not m.IsSpecialName:
                        log(u"METHOD {0} | args: {1} | static={2} | declared={3}".format(
                            m.ToString(),u", ".join(unicode(p.Name) for p in m.GetParameters()),
                            m.IsStatic,m.DeclaringType.FullName))
            except Exception as ex:
                log(u"Reflection ERROR: " + unicode(ex))

        def dump_object(title, obj):
            dump_type(title, obj.GetType() if obj is not None else None)

        try:
            log("Height Transfer 0.0.34 / read-only edit API")
            dump_object("ActiveSurface",source)
            dump_object("SurfaceOwner",source.Owner)
            dump_object("SurfaceLayer",layer)
            dump_object("PointCollection",source.Points)
            dump_object("CadView",cad)
            tm = cad.TransactionManager
            dump_object("TransactionManager",tm)
            if tm is not None:
                log(u"TransactionManager.UpdateCount={0}".format(tm.UpdateCount))
                prop = tm.GetType().GetProperty("CurrentTransaction")
                if prop is not None:
                    dump_type("CurrentTransaction declared type",prop.PropertyType)
                try:
                    dump_object("CurrentTransaction",tm.CurrentTransaction)
                except Exception as ex:
                    log(u"CurrentTransaction getter ERROR: " + unicode(ex))
            for obj in (source,tm):
                if obj is None:
                    continue
                try:
                    for m in obj.GetType().GetMethods(flags):
                        if m.Name in ("BeginUpdateLoop","BeginUpdate","BeginTransaction","CreateTransaction","GetPointEditor"):
                            dump_type("Return type of " + unicode(m.Name),m.ReturnType)
                except Exception as ex:
                    log(u"Update return type ERROR: " + unicode(ex))
            # One selected point is enough to get the actual wrapper/raw types.
            for obj in layer.SelectionSet:
                if obj.GetType().Name == "SurfacePointWrapper" and Object.ReferenceEquals(obj.Surface,source):
                    raw = source.Points[obj.Index]
                    log(u"Selected sample Index={0} Flags={1}".format(obj.Index,raw.Flags))
                    dump_object("Selected wrapper",obj)
                    dump_object("Raw point",raw)
                    dump_object("Wrapper Vertex",obj.Vertex)
                    dump_object("Raw Vertex",raw.Vertex)
                    try:
                        dump_object("Vertex.Pos",raw.Vertex.Pos)
                    except Exception as ex:
                        log(u"Vertex.Pos ERROR: " + unicode(ex))
                    break
            else:
                log("No selected SurfacePointWrapper. Select a point and run again.")

            # Only inspect already-loaded Topomatic assemblies, not arbitrary DLLs.
            names = ("pointeditor","surfaceeditor","transaction","updateloop","icommand","undoobject")
            for asm in AppDomain.CurrentDomain.GetAssemblies():
                if not unicode(asm.GetName().Name).lower().startswith("topomatic"):
                    continue
                log(u"\nSCAN " + unicode(asm.FullName))
                try:
                    types = asm.GetTypes()
                except ReflectionTypeLoadException as ex:
                    types = ex.Types
                    log(u"Partial type scan: " + unicode(ex.Message))
                except Exception as ex:
                    log(u"Assembly scan ERROR: " + unicode(ex))
                    continue
                for t in types:
                    if t is None:
                        continue
                    lowername = unicode(t.Name).lower()
                    if any(n in lowername for n in names) or (
                            "editor" in lowername and "sfc" in unicode(t.Namespace).lower()):
                        dump_type("Discovered",t)
            log("\nEND / No model changes")
        except Exception as ex:
            log(u"DIAGNOSTIC ERROR: " + unicode(ex))
        finally:
            writer.Close()
        MessageBox.Show(u"Диагностика API завершена. Модель не изменена.\nОтчёт: " + path)

    def inspect_patch_api(self, args):
        # Read-only metadata discovery. No editor instances, update loops,
        # transactions or model mutations are invoked.
        from System import AppDomain, Environment, DateTime, Object
        from System.Reflection import BindingFlags, ReflectionTypeLoadException
        from System.IO import Directory, Path, StreamWriter
        from System.Text import UTF8Encoding
        from System.Windows.Forms import MessageBox

        source = self.host.ActiveSurface
        layer = self.host.ActiveSurfaceLayer
        cad = self.host.CadView
        if source is None or layer is None or cad is None:
            MessageBox.Show(u"Откройте активную поверхность и выделите участок поверхности")
            return

        folder = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Desktop),
                              "RoburHeightTransferLogs")
        Directory.CreateDirectory(folder)
        path = Path.Combine(folder, "patch_api_" + DateTime.Now.ToString("yyyyMMdd_HHmmss_fff") + ".txt")
        writer = StreamWriter(path, False, UTF8Encoding(True))
        flags = BindingFlags.Public | BindingFlags.Instance | BindingFlags.Static
        seen = set()
        def log(value):
            writer.WriteLine(unicode(value))
        def dump_type(title, t):
            if t is None:
                log(title + ": None")
                return
            log(u"\n=== {0}: {1} ===".format(title,t.FullName))
            log(u"Assembly: {0}; IsValueType={1}; IsPublic={2}".format(
                t.Assembly.FullName,t.IsValueType,t.IsPublic))
            key = unicode(t.AssemblyQualifiedName)
            if key in seen:
                log("Already listed")
                return
            seen.add(key)
            try:
                for c in t.GetConstructors(flags):
                    log(u"CTOR {0} | {1}".format(c.ToString(),u", ".join(
                        unicode(p.Name) for p in c.GetParameters())))
                for p in t.GetProperties(flags):
                    log(u"PROP {0} | Read={1} Write={2} PublicSetter={3}".format(
                        p.ToString(),p.CanRead,p.CanWrite,p.GetSetMethod(False) is not None))
                for f in t.GetFields(flags):
                    log(u"FIELD {0} | ReadOnly={1}".format(f.ToString(),f.IsInitOnly))
                for m in t.GetMethods(flags):
                    if not m.IsSpecialName:
                        log(u"METHOD {0} | args: {1} | static={2} | declared={3}".format(
                            m.ToString(),u", ".join(unicode(p.Name) for p in m.GetParameters()),
                            m.IsStatic,m.DeclaringType.FullName))
            except Exception as ex:
                log(u"Reflection ERROR: " + unicode(ex))

        def dump_object(title, obj):
            dump_type(title, obj.GetType() if obj is not None else None)

        def dump_sample(title, obj):
            if obj is None:
                log(title+": None")
                return
            t = obj.GetType()
            dump_type(title,t)
            # Read only scalar public properties, no methods or setters.
            for p in t.GetProperties(flags):
                try:
                    pt = p.PropertyType
                    if p.CanRead and p.GetIndexParameters().Length == 0 and (
                            pt.IsPrimitive or pt.IsEnum or pt.FullName == "System.String"):
                        getter = p.GetGetMethod(False)
                        if getter is not None and not getter.IsStatic:
                            log(u"VALUE {0}={1}".format(p.Name,p.GetValue(obj,None)))
                except Exception as ex:
                    log(u"VALUE ERROR {0}: {1}".format(p.Name,ex))
            for f in t.GetFields(flags):
                try:
                    ft = f.FieldType
                    if not f.IsStatic and (ft.IsPrimitive or ft.IsEnum or ft.FullName == "System.String"):
                        log(u"FIELD VALUE {0}={1}".format(f.Name,f.GetValue(obj)))
                except Exception as ex:
                    log(u"FIELD ERROR {0}: {1}".format(f.Name,ex))

        try:
            log("Height Transfer 0.0.34 / read-only patch API")
            dump_object("Source",source)
            dump_object("Layer",layer)
            for title, collection in (("Patchs",source.Patchs),("Triangles",source.Triangles),
                    ("StructureLines",source.StructureLines)):
                dump_object(title,collection)
                try:
                    log(u"{0}.Count={1}".format(title,collection.Count))
                    if collection.Count > 0:
                        dump_sample(title+" sample index 0",collection[0])
                except Exception as ex:
                    log(u"Collection sample ERROR: "+unicode(ex))
            try:
                indexes = list(layer.GetSelectedPatches())
                log(u"Selected patches: {0}".format(indexes))
                for idx in indexes[:5]:
                    dump_sample("Selected patch "+str(idx),source.Patchs[idx])
            except Exception as ex:
                log(u"Selected patches ERROR: "+unicode(ex))
            try:
                for obj in layer.SelectionSet:
                    name = unicode(obj.GetType().Name).lower()
                    if any(x in name for x in ("patch","contour","structureline","triangle")):
                        dump_sample("Selected wrapper",obj)
            except Exception as ex:
                log(u"Wrapper ERROR: "+unicode(ex))

            keys = ("patch","triangle","structureline","contour")
            methodkeys = ("patch","contour","structureline","triangle","polygon")
            for asm in AppDomain.CurrentDomain.GetAssemblies():
                asmname = unicode(asm.GetName().Name).lower()
                if not asmname.startswith("topomatic") or not ("sfc" in asmname or "dtm" in asmname):
                    continue
                log(u"\nSCAN "+unicode(asm.FullName))
                try:
                    types = asm.GetTypes()
                except ReflectionTypeLoadException as ex:
                    types = ex.Types
                    log(u"Partial type scan: "+unicode(ex.Message))
                except Exception as ex:
                    log(u"Assembly scan ERROR: "+unicode(ex))
                    continue
                for t in types:
                    if t is None:
                        continue
                    tn = unicode(t.Name).lower()
                    if any(k in tn for k in keys):
                        dump_type("Discovered",t)
                    elif t.IsPublic:
                        try:
                            for m in t.GetMethods(flags):
                                if not m.IsSpecialName and any(k in unicode(m.Name).lower() for k in methodkeys):
                                    log(u"RELATED {0}: {1} | args: {2}".format(t.FullName,m.ToString(),
                                        u", ".join(unicode(p.Name) for p in m.GetParameters())))
                        except Exception as ex:
                            log(u"Method scan ERROR: "+unicode(ex))
            log("\nEND / No model changes")
        except Exception as ex:
            log(u"DIAGNOSTIC ERROR: "+unicode(ex))
        finally:
            writer.Close()
        MessageBox.Show(u"Диагностика участков завершена. Модель не изменена.\nОтчёт: "+path)

    def probe_structure_line(self,source,tm,edge,log):
        from System import Object
        from Topomatic.Sfc import StructureLine,StructureLineNode
        mesh,xy=self.patches.read_patch_mesh(source)
        line_edges=self.boundaries.structure_edge_index(source,True)
        if edge in line_edges:
            return "ALREADY_STRUCTURAL",u"Это ребро уже является сегментом ограничивающей линии; дублировать его нельзя."
        if edge not in self.topology.mesh_incidence(mesh):
            return "PRECHECK_FAILED",u"В исходной модели нет указанного ребра."
        states=self.patches.snapshot_triangle_states(source);structures=self.boundaries.structure_states(source)
        line_refs=[source.StructureLines[i] for i in xrange(source.StructureLines.Count)]
        point_count=int(source.Points.Count);line_count=len(structures)
        before=dict((i,self.points.read_edit_state(source,i)) for i in xrange(point_count) if not source.Points[i].IsRemoved)
        coords=dict((i,v[0]) for i,v in before.items())
        handles=set(int(k) for k in source.Patchs.Keys)
        attrs=dict((k,(source.Patchs[k],self.patches.patch_properties(source.Patchs[k]))) for k in handles)
        plan=(handles,attrs,None,None,None,None)
        def verify(extra):
            if self.patches.snapshot_triangle_states(source)!=states:raise RuntimeError("Triangle records changed during line probe")
            self.points.verify_edit(source,before,coords,point_count,line_count+extra)
            if set(i for i in xrange(source.Points.Count) if not source.Points[i].IsRemoved)!=set(before):
                raise RuntimeError("Active point membership changed")
            self.patches.verify_patch_objects(source,plan)
            now=self.boundaries.structure_states(source)
            if now[:line_count]!=structures:raise RuntimeError("Original structure lines changed")
            for i,line in enumerate(line_refs):
                if not Object.ReferenceEquals(source.StructureLines[i],line):raise RuntimeError("Original line object changed")
        outer=None;opened=False
        try:
            # Construct only a detached two-node line. No new point creation.
            line=StructureLine()
            line.Description="HT_TEMP_EDGE_PROBE"
            for i in edge:line.Add(StructureLineNode(i))
            limitation=self.boundaries.configure_temp_detached(line,log,True)
            if line.Count!=2 or tuple(int(line[i].Index) for i in range(2))!=edge:
                raise RuntimeError("Detached line nodes mismatch")
            log(u"EDGE PROBE detached line nodes="+unicode(edge))
            tm.BeginUpdate("Height Transfer Edge Probe 0.0.34")
            outer=tm.CurrentTransaction
            if tm.UpdateCount!=1 or outer is None:raise RuntimeError("Missing outer transaction")
            source.BeginUpdate();opened=True
            n=self.undo.undo_command_count(tm)
            source.StructureLines.Add(line)
            delta=self.undo.undo_command_count(tm)-n
            log(u"EDGE PROBE ADD undo_delta="+unicode(delta))
            if delta<=0:raise RuntimeError("StructureLines.Add did not record Undo")
            self.boundaries.ensure_temp_attached(line,tm,limitation,log)
            opened=False;source.EndUpdate()
            if tm.UpdateCount!=1 or not Object.ReferenceEquals(tm.CurrentTransaction,outer):raise RuntimeError("Unexpected update state after Add")
            verify(1)
            added=source.StructureLines[line_count]
            if not Object.ReferenceEquals(added,line):raise RuntimeError("Added line identity mismatch")
            if tuple(int(added[j].Index) for j in xrange(added.Count))!=edge:raise RuntimeError("Added line nodes mismatch")
            self.boundaries.verify_temp_line(added,(line,edge,int(line.Uid),"HT_TEMP_EDGE_PROBE",limitation),0,log,"probe after Add")
            if edge not in self.boundaries.structure_edge_index(source,True):raise RuntimeError("Probe edge is not limiting")
            log(u"EDGE PROBE ADD VERIFIED limiting uid="+unicode(added.Uid))
            source.BeginUpdate();opened=True
            n=self.undo.undo_command_count(tm)
            source.StructureLines.RemoveAt(line_count)
            delta=self.undo.undo_command_count(tm)-n
            log(u"EDGE PROBE REMOVE undo_delta="+unicode(delta))
            if delta<=0:raise RuntimeError("StructureLines.RemoveAt did not record Undo")
            opened=False;source.EndUpdate()
            if tm.UpdateCount!=1 or not Object.ReferenceEquals(tm.CurrentTransaction,outer):raise RuntimeError("Unexpected update state after Remove")
            verify(0)
            log("EDGE PROBE REMOVE VERIFIED")
            outer.Undo();outer.Dispose();tm.EndUpdate()
            verify(0)
            log("EDGE PROBE UNDO VERIFIED")
            return "PROBE_OK",u"Временная линия добавлена и удалена; оба действия регистрировали Undo, исходное состояние проверено."
        except Exception as ex:
            log(u"EDGE PROBE ERROR: "+unicode(ex))
            try:
                if opened:
                    opened=False;source.EndUpdate()
                if tm.UpdateCount==1 and outer is not None and Object.ReferenceEquals(tm.CurrentTransaction,outer):
                    outer.Undo();outer.Dispose();tm.EndUpdate()
                elif tm.UpdateCount!=0:raise RuntimeError("Unexpected open transaction")
                verify(0)
                return "ROLLED_BACK",unicode(ex)
            except Exception as err:
                log(u"EDGE PROBE ROLLBACK ERROR: "+unicode(err))
                return "ROLLBACK_UNVERIFIED",unicode(ex)+u" / "+unicode(err)

    def probe_boundary_edges(self,args):
        from System import Object,DateTime,Environment
        from System.IO import Directory,Path,StreamWriter
        from System.Text import UTF8Encoding
        from System.Drawing import Point,Size
        from System.Windows.Forms import (Form,Label,TextBox,CheckBox,Button,DialogResult,
            FormStartPosition,MessageBox,MessageBoxButtons,MessageBoxIcon,MessageBoxDefaultButton)
        source=self.host.ActiveSurface
        if source is None:MessageBox.Show(u"Нет активной поверхности");return
        form=Form();form.Text=u"Height Transfer — диагностика границы"
        form.ClientSize=Size(520,175);form.StartPosition=FormStartPosition.CenterScreen
        label=Label();label.Location=Point(12,10);label.Size=Size(490,22);label.Text=u"Индексы двух вершин исходного ребра:"
        a=TextBox();a.Location=Point(12,40);a.Size=Size(235,25);a.Text="2431"
        b=TextBox();b.Location=Point(260,40);b.Size=Size(235,25);b.Text="4532"
        test=CheckBox();test.Location=Point(12,76);test.Size=Size(495,28);test.Text=u"Проверить добавление и удаление временной линии (копия)"
        ok=Button();ok.Text=u"Проверить";ok.Location=Point(250,119);ok.Size=Size(120,34);ok.DialogResult=DialogResult.OK
        cancel=Button();cancel.Text=u"Отмена";cancel.Location=Point(380,119);cancel.Size=Size(120,34);cancel.DialogResult=DialogResult.Cancel
        for c in (label,a,b,test,ok,cancel):form.Controls.Add(c)
        form.AcceptButton=ok;form.CancelButton=cancel
        try:
            if form.ShowDialog()!=DialogResult.OK:return
            try:
                edge=tuple(sorted((int(a.Text),int(b.Text))))
                if edge[0]==edge[1] or edge[0]<0 or edge[1]>=source.Points.Count:raise ValueError()
            except Exception:MessageBox.Show(u"Неверные индексы точек");return
            do_test=test.Checked
        finally:form.Dispose()
        folder=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Desktop),"RoburHeightTransferLogs")
        Directory.CreateDirectory(folder)
        path=Path.Combine(folder,"edge_"+DateTime.Now.ToString("yyyyMMdd_HHmmss_fff")+".txt")
        writer=StreamWriter(path,False,UTF8Encoding(True))
        def log(v):writer.WriteLine(unicode(v));writer.Flush()
        try:
            mesh,xy=self.patches.read_patch_mesh(source)
            records=self.topology.describe_edge(mesh,xy,edge)
            links=self.boundaries.structure_edge_index(source).get(edge,[])
            limiting=self.boundaries.structure_edge_index(source,True).get(edge,[])
            log(u"Height Transfer 0.0.34 / EDGE "+unicode(edge))
            log(u"Edge triangles="+unicode(records));log(u"Structure lines (index, UID)="+unicode(links))
            log(u"Limiting lines (index, UID)="+unicode(limiting))
            for i in edge:log(u"Point {0}: {1}".format(i,self.points.read_edit_state(source,i)))
            if do_test and not limiting and records:
                if MessageBox.Show(u"Только на копии проекта. Будет испытано добавление и удаление одной структурной линии без переноса точек. Продолжить?",
                    u"Edge probe",MessageBoxButtons.YesNo,MessageBoxIcon.Warning,MessageBoxDefaultButton.Button2)!=DialogResult.Yes:return
                cad=self.host.CadView;tm=cad.TransactionManager
                if not Object.ReferenceEquals(source,self.host.ActiveSurface) or source.Owner.ReadOnly or tm is None or not Object.ReferenceEquals(tm,source.TransactionManager) or tm.UpdateCount!=0 or source.IsUpdating:
                    raise RuntimeError("Surface or transaction not available")
                result,detail=self.probe_structure_line(source,tm,edge,log)
            else:
                result="READ_ONLY"
                detail=u"Треугольников у ребра: {0}; структурных линий: {1}. Модель не изменена.".format(len(records),len(links))
                if do_test and limiting:detail+=u" Ребро уже ограничивающее, проба добавления пропущена."
            log(u"RESULT "+result+u": "+detail)
            MessageBox.Show(result+u"\n"+detail+u"\n"+path+(u"\nНе сохраняйте копию при непроверенном откате." if result=="ROLLBACK_UNVERIFIED" else u""))
        except Exception as ex:
            log(u"ERROR: "+unicode(ex));MessageBox.Show(u"Диагностика не завершена: "+unicode(ex)+u"\n"+path)
        finally:writer.Close()
