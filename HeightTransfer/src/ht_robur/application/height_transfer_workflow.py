# -*- coding: utf-8 -*-


class HeightTransferWorkflow(object):

    def __init__(self, host, planner, topology, reports, projection, patches, points, tags, transactions, dialogs):
        self.host = host
        self.planner = planner
        self.topology = topology
        self.reports = reports
        self.projection = projection
        self.patches = patches
        self.points = points
        self.tags = tags
        self.transactions = transactions
        self.dialogs = dialogs

    def apply_preview_plan(self, source, rows, regen, preview_path, protect=True, clean=False, temp=False, fixed=False, approved_cleanup=None, extra_reports=(), checked_source=None):
        from System import Object, DateTime, Environment
        from System.IO import Path, StreamWriter
        from System.Text import UTF8Encoding
        from System.Windows.Forms import (MessageBox,MessageBoxButtons,MessageBoxIcon,
            MessageBoxDefaultButton,DialogResult)
        from Topomatic.Sfc import PointEditor, TriangleEditor
        from Topomatic.Cad.Foundation import Vector3D
        accepted = [r for r in rows if r["include"]]
        tag_rows=[r for r in rows if not r["include"] and not r["point"]["removed"] and not r["point"]["proxy"]]
        if regen and len(list(source.Patchs.Keys)):
            MessageBox.Show(u"Regen запрещён для поверхности с участками: откат в Robur не подтверждён.")
            return
        if not accepted and not tag_rows:
            MessageBox.Show(u"Нет подтверждённых изменений.")
            return
        warning = (u"Защита участков включена." if protect else
            u"ВНИМАНИЕ: защита участков отключена. При переносе границы в участок могут попасть лишние треугольники.")
        if regen:
            warning += u"\nRegen может не поддерживать Undo. Работайте только на копии проекта."
        if clean:
            warning += u"\nПосле переноса могут удаляться конфликтующие треугольники. Если исходные границы участков не сохраняются, операция откатывается. Только на копии."
        if temp:
            warning += u"\nЭксперимент: временные структурные линии на всех исходных границах. Операция может занять больше времени."
        warning+=u"\nТочки без смещения: {0}; выделение и отдельная проверяемая запись no_ht (если поддерживается).".format(len(tag_rows))
        if any(r.get("mean_target") is not None for r in accepted):
            warning += u"\nМикрокоррекция интерполированных: {0} точек, до 0,5 мм только XY.".format(sum(1 for r in accepted if r.get("mean_target") is not None))
        if MessageBox.Show(u"Будут изменены координаты {0} точек. Режим: {1}.\n"
                u"{2}\nПеред записью рекомендуется сохранить резервную копию проекта.\n"
                u"Продолжить?".format(len(accepted),rows[0].get("transfer_mode","XYZ"),warning),u"Height Transfer",
                MessageBoxButtons.YesNo,MessageBoxIcon.Warning,MessageBoxDefaultButton.Button2) != DialogResult.Yes:
            return
        stem = Path.Combine(Path.GetDirectoryName(preview_path),"apply_"+DateTime.Now.ToString("yyyyMMdd_HHmmss_fff"))
        logpath = stem+".txt"; csvpath = stem+".csv"
        writer = StreamWriter(logpath,False,UTF8Encoding(True))
        from System.Diagnostics import Stopwatch
        timer=Stopwatch.StartNew()
        log_errors = []
        def log(value):
            try:
                writer.WriteLine(u"[{0} ms] {1}".format(timer.ElapsedMilliseconds,unicode(value)))
                writer.Flush()
            except Exception as err:
                log_errors.append(unicode(err))
        before = {}; result = "PRECHECK_FAILED"; detail = u""
        try:
            log(u"Height Transfer 0.0.34 / Preview: " + preview_path)
            log(u"Regen={0}; points={1}; ProtectPatches={2}; AutoClean={3}; TempBoundaries={4}; PreserveTopology={5}".format(regen,len(accepted),protect,clean,temp,fixed))
            log(u"TransferMode={0}; MeanZTolerance_m={1}; SpecialAbsZLimit_m={2}; RejectedNeighbors sum={3}".format(rows[0].get("transfer_mode"),rows[0].get("mean_z_tolerance"),rows[0].get("special_abs_limit"),sum(r.get("rejected_neighbors",0) for r in accepted)))
            if log_errors:
                raise RuntimeError("Cannot write apply log")
            cad = self.host.CadView
            if not Object.ReferenceEquals(source,self.host.ActiveSurface):
                raise RuntimeError("Active surface changed")
            if source.Owner.ReadOnly:
                raise RuntimeError("Source model is read-only")
            tm = cad.TransactionManager
            if tm is None or not Object.ReferenceEquals(tm,source.TransactionManager):
                raise RuntimeError("Surface and CAD transaction managers differ")
            if tm.UpdateCount != 0 or source.IsUpdating:
                raise RuntimeError("There is an active update/transaction")
            editor = PointEditor(source)
            if accepted:
                result,before,detail = self.transactions.apply_transfer(source,tm,editor,Vector3D,accepted,regen,log,protect,TriangleEditor(source) if protect else None,clean,temp,fixed,approved_cleanup,checked_source)
            else:
                result="NO_CHANGES";detail=u"Нет точек для изменения XYZ."
            if result in ("APPLIED","NO_CHANGES"):
                tag_status="NO_CHANGES"
                try:
                    values,skips=self.tags.prepare_no_ht_values(source,[r["point"]["index"] for r in tag_rows],log)
                    tag_status,tag_detail=self.tags.apply_no_ht_values(source,tm,editor,values,log)
                    detail+=u"\nno_ht: записано {0}; пропущено {1}; результат {2}.".format(len(values) if tag_status=="APPLIED" else 0,len(skips)+(len(values) if tag_status!="APPLIED" else 0),tag_status)
                    if skips:detail+=u" Причины в TXT."
                    if tag_detail:detail+=u" "+tag_detail
                    if tag_status=="APPLIED":detail+=(u"\nДве отдельные операции Undo: сначала no_ht, затем XYZ." if accepted else u"\nCtrl+Z отменяет маркировку no_ht.")
                    if tag_status=="UNVERIFIED":result="COMMITTED_UNVERIFIED"
                except Exception as tag_error:
                    log(u"NO_HT PREPARATION ERROR: "+unicode(tag_error))
                    detail+=u"\nno_ht не записан: "+unicode(tag_error)
                try:
                    self.tags.select_unmoved(self.host.ActiveSurfaceLayer,source,[r["point"]["index"] for r in tag_rows])
                    cad.Refresh()
                    detail+=u"; выделено без смещения: "+unicode(len(tag_rows))
                except Exception as selection_error:
                    log(u"NO_HT SELECTION ERROR: "+unicode(selection_error))
                    detail+=u"; выделение не подтверждено: "+unicode(selection_error)
        except Exception as ex:
            detail = unicode(ex)
            log(u"ERROR: " + detail)
        finally:
            try:
                writer.Close()
            except Exception as err:
                log_errors.append(unicode(err))
        if log_errors:
            detail += u" / Log I/O error: " + log_errors[0]
        # The CSV describes the actual readback, not just the plan.
        try:
            out = StreamWriter(csvpath,False,UTF8Encoding(True))
            try:
                self.reports.write_csv_row(out,["Version","Result","Index","Type","Regen","ProtectPatches","AutoClean","TempBoundaries","PreserveTopology","OldX","OldY","OldZ",
                    "TargetX","TargetY","TargetZ","ActualX","ActualY","ActualZ","LockedBefore","LockedAfter",
                    "AttributesMatch","Detail","MicroCorrected","MeanTargetX","MeanTargetY","MicroDX_m","MicroDY_m","MicroShift_mm","TransferMode","SpecialAbsZLimit_m","MeanZTolerance_m","RejectedNeighbors","Include","Status","Candidates","Neighbors","OperationResult","ZoneSkipped","ActualDescription"])
                for r in rows:
                    p = r["point"]; idx = p["index"]
                    actual = (None,None,None); lock_after = None; props_match = None; actual_description=None
                    try:
                        actual,props = self.points.read_edit_state(source,idx)
                        lock_after = props[0]
                        actual_description=props[12]
                        if idx in before:
                            props_match = props == before[idx][1]
                    except Exception:
                        pass
                    row_result=result if r["include"] else ("ZONE_SKIPPED" if r.get("zone_skipped") else ("UNCHANGED" if r["target"] is not None else "NOT_CALCULATED"))
                    target=r["target"] if r["include"] else p["xyz"]
                    vals = ["0.0.34",row_result,idx,r["kind"],regen,protect,clean,temp,fixed]+list(p["xyz"])+list(target)+list(actual)+[
                        p["locked"],lock_after,props_match,detail]+self.reports.micro_fields(r)+[r.get("transfer_mode"),r.get("special_abs_limit"),r.get("mean_z_tolerance"),r.get("rejected_neighbors",0),r["include"],r["status"],r["count"],r["neighbors"],result,bool(r.get("zone_skipped")),actual_description]
                    self.reports.write_csv_row(out,["{0:.17g}".format(v) if isinstance(v,float) else v for v in vals])
            finally:
                out.Close()
        except Exception as ex:
            csvpath = u"CSV error: "+unicode(ex)
        from System.IO import File
        calculated,not_calculated,moving,unchanged=self.planner.summarize_plan(rows)
        counts=u"Выделено: {0}; рассчитано: {1}; не рассчитано: {2}; без смещения: {3}; план переноса: {4}.".format(len(rows),calculated,not_calculated,unchanged,moving)
        if result=="APPLIED":
            summary=u"Запись завершена. Для отмены используйте Ctrl+Z.\n"+counts+u"\n"+detail
        elif result=="NO_CHANGES":
            summary=detail+u"\n"+counts
        elif result in ("ROLLED_BACK","PRECHECK_FAILED"):
            summary=u"Запись не завершена: "+result+u"\n"+counts+u"\n"+detail
        else:
            summary=u"ВНИМАНИЕ: состояние модели требует проверки. Не сохраняйте проект. Проверьте Undo или закройте проект без сохранения.\n"+result+u"\n"+counts+u"\n"+detail
        files=[f for f in (csvpath,logpath,preview_path)+tuple(extra_reports) if f and File.Exists(f)]
        if not File.Exists(csvpath):summary+=u"\nCSV не сформирован: "+csvpath
        summary+=u"\nВремя записи и проверок: {0:.2f} с.".format(float(timer.ElapsedMilliseconds)/1000.0)
        self.reports.result_report_dialog(u"Height Transfer — результат",summary,files)

    def mark_selected_points(self,args):
        from System import Object,DateTime,Environment
        from System.IO import Path,Directory,StreamWriter
        from System.Text import UTF8Encoding
        from System.Windows.Forms import MessageBox,MessageBoxButtons,MessageBoxIcon,DialogResult
        from Topomatic.Sfc import PointEditor
        source=self.host.ActiveSurface;layer=self.host.ActiveSurfaceLayer;cad=self.host.CadView
        if source is None or layer is None or cad is None:return
        ids=sorted(set(int(i) for i in layer.GetSelectedPoints()))
        if not ids:MessageBox.Show(u"Выделите только точки, которые нужно отметить no_ht.");return
        if MessageBox.Show(u"Добавить no_ht к описаниям {0} выделенных точек? XYZ не изменяются.".format(len(ids)),u"Height Transfer",MessageBoxButtons.YesNo,MessageBoxIcon.Question)!=DialogResult.Yes:return
        tm=source.TransactionManager
        if source.Owner.ReadOnly or source.IsUpdating or tm.UpdateCount!=0 or not Object.ReferenceEquals(tm,cad.TransactionManager):
            MessageBox.Show(u"Поверхность недоступна для записи.");return
        folder=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Desktop),"RoburHeightTransferLogs")
        Directory.CreateDirectory(folder)
        path=Path.Combine(folder,"tag_apply_"+DateTime.Now.ToString("yyyyMMdd_HHmmss_fff")+".txt")
        writer=StreamWriter(path,False,UTF8Encoding(True))
        def log(v):writer.WriteLine(unicode(v));writer.Flush()
        detail=u""
        try:
            log(u"Height Transfer 0.0.34 / selected tags, no XYZ change")
            log(u"Selected count={0}".format(len(ids)))
            values,skips=self.tags.prepare_no_ht_values(source,ids,log)
            status,reason=self.tags.apply_no_ht_values(source,tm,PointEditor(source),values,log)
            detail=u"Записано: {0}; пропущено: {1}; уже имели no_ht: {2}. Результат: {3}.".format(len(values) if status=="APPLIED" else 0,len(skips)+(len(values) if status!="APPLIED" else 0),len(ids)-len(values)-len(skips),status)
            if reason:detail+=u"\n"+reason
            if status=="UNVERIFIED":detail+=u"\nНе сохраняйте проект до проверки."
            log(detail)
            cad.Refresh()
        except Exception as ex:
            detail=u"Ошибка записи: "+unicode(ex);log(detail)
        finally:writer.Close()
        MessageBox.Show(detail+u"\n"+path)

    def save_projection_diagnostics(self,source,rows,preview_path):
        from System.IO import Path,StreamWriter
        from System.Text import UTF8Encoding
        path=Path.Combine(Path.GetDirectoryName(preview_path),"projection_"+Path.GetFileNameWithoutExtension(preview_path)+".txt")
        writer=StreamWriter(path,False,UTF8Encoding(True))
        def log(v):writer.WriteLine(unicode(v));writer.Flush()
        try:
            accepted=[r for r in rows if r["include"]]
            expected=dict((r["point"]["index"],r["target"]) for r in accepted)
            kinds=dict((r["point"]["index"],r["kind"]) for r in accepted)
            log(u"Height Transfer 0.0.34 / READ ONLY PROJECTED / "+preview_path)
            log(u"Points in transfer: "+unicode(len(expected)))
            for r in accepted:
                idx=r["point"]["index"]
                if not self.points.coordinates_match(self.points.read_edit_state(source,idx)[0],r["point"]["xyz"]):
                    raise RuntimeError("Source point changed after preview: "+str(idx))
            plan=self.patches.capture_patch_plan(source,log,expected.keys())
            if plan is None:raise RuntimeError("No patches on source")
            mesh,xy=self.patches.read_patch_mesh(source)
            pairs,angles,degenerate=self.topology.mesh_conflicts(mesh,xy)
            if pairs or degenerate:raise RuntimeError("Source mesh conflicts; use ht_mesh_check")
            try:
                self.projection.projected_topology(mesh,xy,expected,plan,log,kinds,lambda k: self.points.read_edit_state(source,k))
                log("RESULT PROJECTED_OK / no model writes")
            except Exception as ex:
                log(u"RESULT PROJECTED_FAILED / no model writes: "+unicode(ex))
        except Exception as ex:
            log(u"RESULT DIAGNOSTIC_FAILED / no model writes: "+unicode(ex))
        finally:
            writer.Close()
        return path

    def preview_topology_corrections(self,source,rows,log,radius=25.0,special_limit=-500.0,z_tolerance=0.1,xyz_enabled=True):
        accepted=[r for r in rows if r["include"]]
        expected=dict((r["point"]["index"],r["target"]) for r in accepted)
        kinds=dict((r["point"]["index"],r["kind"]) for r in accepted)
        for r in accepted:
            if not self.points.coordinates_match(self.points.read_edit_state(source,r["point"]["index"])[0],r["point"]["xyz"]):
                raise RuntimeError("Source point changed after preview")
        log(u"TIMING READ SOURCE MESH START")
        mesh,xy=self.patches.read_patch_mesh(source)
        log(u"TIMING READ SOURCE MESH DONE; SOURCE CONFLICT CHECK START")
        pairs,angles,degenerate=self.topology.mesh_conflicts(mesh,xy,need_angles=False)
        log(u"TIMING SOURCE CONFLICT CHECK DONE")
        if pairs or degenerate:raise RuntimeError(u"Исходная сетка: конфликтующих пар {0}, вырожденных треугольников {1}. Сначала выполните ht_mesh_clean.".format(len(pairs),len(degenerate)))
        log(u"TIMING PATCH PLAN START")
        plan=self.patches.capture_patch_plan(source,log,expected.keys(),(mesh,xy))
        log(u"TIMING PATCH PLAN DONE; PROJECTION START")
        frozen=set();recalculated={}
        try:
            changes,removed=self.projection.plan_micro_corrections(mesh,xy,expected,plan,kinds,log,known_clean=True)
        except Exception as ex:
            log(u"MICRO FALLBACK TO ZONE FREEZE: "+unicode(ex))
            changes=None; removed=None
        if changes is None or removed:
            changes={}
            work=[dict(r) for r in rows]
            by_index=dict((r["point"]["index"],r) for r in work)
            for cycle in range(20):
                current=dict((r["point"]["index"],r["target"]) for r in work if r["include"])
                excluded,removed=self.projection.freeze_problem_zones(mesh,xy,current,plan,kinds,log)
                if not excluded:break
                frozen.update(excluded)
                for k in excluded:by_index[k]["include"]=False;recalculated.pop(k,None)
                recalculated.update(self.planner.reaverage_after_freeze(work,radius,special_limit,z_tolerance,xyz_enabled))
                log(u"ZONE REAVERAGE cycle={0}; frozen={1}; recalculated={2}".format(cycle+1,len(frozen),len(recalculated)))
            else:raise RuntimeError("Reaveraging limit reached; no model writes")
        log(u"TIMING PROJECTION DONE")
        return changes,removed,sorted(mesh[i] for i in removed),(mesh,xy),frozen,recalculated

    def run(self, args):
        from robur import get_active_project, getpoint, initget
        from System import Object, Math, Double, OperationCanceledException
        from System.Drawing import Point, Size
        from System.Windows.Forms import (Form, Label, ComboBox, TextBox, CheckBox,
            Button, DialogResult, ComboBoxStyle, FormStartPosition, MessageBox, MessageBoxButtons, MessageBoxIcon, MessageBoxDefaultButton)
        from System.IO import Directory, Path, StreamWriter
        from System.Text import UTF8Encoding
        from System import Environment, DateTime
        project = get_active_project()
        source = self.host.ActiveSurface
        layer = self.host.ActiveSurfaceLayer
        if project is None or source is None or layer is None:
            MessageBox.Show(u"Нет активной поверхности")
            return
        selected = {}
        skipped = 0
        for obj in layer.SelectionSet:
            if obj.GetType().Name != "SurfacePointWrapper" or not Object.ReferenceEquals(obj.Surface, source):
                skipped += 1
                continue
            p = self.points.snapshot_point(source,obj)
            selected[p["index"]] = p
        if not selected:
            MessageBox.Show(u"Предварительно выделите точки исходной поверхности")
            return
        donors = []
        source_name = u"Активная поверхность"
        for pair in project.GetOpenedModels():
            pm = pair.Key
            if pm.ModelType == "dtm" and pm.Model is not None:
                s = pm.Model.Surface
                if s is None:
                    continue
                if Object.ReferenceEquals(s,source) or s.Equals(source) or Object.ReferenceEquals(pm.Model,source.Owner):
                    source_name = unicode(pm.Name)
                else:
                    donors.append((unicode(pm.Name),s))
        if not donors:
            MessageBox.Show(u"Откройте поверхность-донор")
            return
        form = Form(); form.Text = "Height Transfer 0.0.34"
        form.ClientSize = Size(680,595); form.StartPosition = FormStartPosition.CenterScreen
        def field(label, control, y):
            l = Label(); l.Text = label; l.Location = Point(15,y); l.Size = Size(310,26)
            control.Location = Point(335,y); control.Size = Size(330,26)
            form.Controls.Add(l); form.Controls.Add(control)
            return control
        lbl = Label(); lbl.Location = Point(15,9); lbl.Size = Size(650,34)
        lbl.Text = u"Источник: {0} | выделено точек: {1}\nПредварительный расчёт; исходная триангуляция и участки защищены.".format(source_name,len(selected))
        form.Controls.Add(lbl)
        donor = field(u"Поверхность-донор",ComboBox(),55); donor.DropDownStyle = ComboBoxStyle.DropDownList
        for name,s in donors:
            donor.Items.Add(u"{0} ({1})".format(name,s.Points.Count))
        donor.SelectedIndex = 0
        mode = field(u"Режим поиска",ComboBox(),95); mode.DropDownStyle = ComboBoxStyle.DropDownList
        for text in (u"Радиус",u"Точное расстояние",u"Расстояние и единое направление"):
            mode.Items.Add(text)
        mode.SelectedIndex = 0
        code = field(u"Код донора (SurfacePoint.Code)",TextBox(),135); code.Text = "0"
        dist = field(u"Радиус / расстояние, м",TextBox(),175); dist.Text = "0.5"
        tol = field(u"Допуск, м",TextBox(),215); tol.Text = "0.005"
        direction = field(u"Способ задания направления",ComboBox(),255); direction.DropDownStyle = ComboBoxStyle.DropDownList
        direction.Items.Add(u"Угол"); direction.Items.Add(u"Две точки на плане"); direction.SelectedIndex = 0
        angle = field(u"Угол от +X к +Y, градусы",TextBox(),295); angle.Text = "90"
        def check(text,y,value):
            c = CheckBox(); c.Text = text; c.Checked = value; c.Location = Point(15,y); c.Size = Size(650,27)
            form.Controls.Add(c)
            return c
        xyz = field(u"Координаты переноса",ComboBox(),335); xyz.DropDownStyle=ComboBoxStyle.DropDownList
        xyz.Items.Add(u"Перенос только в плане (XY)")
        xyz.Items.Add(u"Перенос в плане и по высоте (XYZ)")
        xyz.SelectedIndex=1
        locked = check(u"Обрабатывать заблокированные (блокировка сохраняется)",375,False)
        situ = check(u"Обрабатывать ситуационные точки",405,False)
        interp = check(u"Рассчитать смещение выделенных интерполированных точек",435,True)
        ir = field(u"Радиус интерполяции, м",TextBox(),470); ir.Text = "25"
        mean_tol = field(u"Допуск отклонения ΔZ от среднего, м",TextBox(),510); mean_tol.Text = "0.10"
        def changed(sender,event):
            tol.Enabled = mode.SelectedIndex != 0
            direction.Enabled = mode.SelectedIndex == 2
            angle.Enabled = mode.SelectedIndex == 2 and direction.SelectedIndex == 0
            ir.Enabled = interp.Checked
        mode.SelectedIndexChanged += changed; direction.SelectedIndexChanged += changed; interp.CheckedChanged += changed
        changed(None,None)
        ok = Button(); ok.Text = u"Рассчитать"; ok.Location = Point(390,550); ok.Size = Size(130,35); ok.DialogResult = DialogResult.OK
        cancel = Button(); cancel.Text = u"Отмена"; cancel.Location = Point(530,550); cancel.Size = Size(135,35); cancel.DialogResult = DialogResult.Cancel
        form.Controls.Add(ok); form.Controls.Add(cancel); form.AcceptButton = ok; form.CancelButton = cancel
        try:
            if form.ShowDialog() != DialogResult.OK:
                return
            m = mode.SelectedIndex; name, ds = donors[donor.SelectedIndex]
            wanted = unicode(code.Text).strip()
            allow_locked = locked.Checked; allow_situation = situ.Checked; interpolate = interp.Checked
            # Locked-in, tested surface protection settings.
            regen=False;protect=True;clean=True;temp=False;fixed=True;micro=True
            xyz_enabled = xyz.SelectedIndex == 1
            two_points = m == 2 and direction.SelectedIndex == 1
            try:
                wanted = unicode(int(wanted))
                d = float(dist.Text.replace(",","."))
                t = float(tol.Text.replace(",",".")) if m else 0.0
                a = float(angle.Text.replace(",",".")) if m == 2 and not two_points else 0.0
                radius_i = float(ir.Text.replace(",",".")) if interpolate else 25.0
                special_limit = -500.0
                z_tolerance = float(mean_tol.Text.replace(",","."))
                for v in (d,t,a,radius_i,d+t,z_tolerance):
                    if Double.IsNaN(v) or Double.IsInfinity(v):
                        raise ValueError()
                if d <= 0 or t < 0 or radius_i <= 0 or z_tolerance < 0:
                    raise ValueError()
            except Exception:
                MessageBox.Show(u"Проверьте целочисленный код, расстояние, допуск, угол, радиус и неотрицательный допуск ΔZ")
                return
        finally:
            form.Dispose()
        if two_points:
            try:
                initget(1)
                first = getpoint(u"Укажите начало направления поиска")
                if first is None:
                    return
                initget(1)
                second = getpoint(u"Укажите конец направления поиска",first)
                if second is None:
                    return
                vx = float(second.X-first.X); vy = float(second.Y-first.Y)
                if vx == 0 and vy == 0:
                    MessageBox.Show(u"Точки направления совпадают")
                    return
                a = Math.Atan2(vy,vx)*180.0/Math.PI
            except OperationCanceledException:
                return
        a = a % 360.0
        dx = d*Math.Cos(a*Math.PI/180.0) if m == 2 else 0.0
        dy = d*Math.Sin(a*Math.PI/180.0) if m == 2 else 0.0
        cell = max(t if m == 2 else d+t,0.001)
        from System.Diagnostics import Stopwatch
        calc_timer=Stopwatch.StartNew()
        donor_rows = []
        errors = 0
        for j in xrange(ds.Points.Count):
            try:
                p = ds.Points[j]
                if p.IsRemoved or p.IsProxy or unicode(p.Code).strip() != wanted:
                    continue
                v = p.Vertex; x,y,z = float(v.X),float(v.Y),float(v.Z)
                if p.IsDynamic and not self.planner.is_special_z(z,special_limit):
                    continue
                if any(Double.IsNaN(q) or Double.IsInfinity(q) for q in (x,y,z)):
                    errors += 1; continue
                donor_rows.append((j,x,y,z))
            except Exception:
                errors += 1
        if errors:
            MessageBox.Show(u"Ошибок чтения доноров: {0}. Расчёт остановлен, чтобы не считать неполную выборку однозначной.".format(errors))
            return
        donor_ms=calc_timer.ElapsedMilliseconds
        calc_timer.Restart()
        guarded = set()
        if protect and len(list(source.Patchs.Keys)):
            try:
                mesh,xy = self.patches.read_patch_mesh(source)
                q = self.topology.quarantine_plan(mesh,xy,())
                guarded = set(q[2]).intersection(selected)
            except Exception as ex:
                MessageBox.Show(u"Не удалось проверить проблемные зоны поверхности: "+unicode(ex))
                return
            if guarded:
                from System.Windows.Forms import MessageBoxButtons, MessageBoxIcon, MessageBoxDefaultButton
                sample = u", ".join(unicode(i) for i in sorted(guarded)[:30])
                if len(guarded)>30:sample+=u", ..."
                if MessageBox.Show(u"Обнаружено {0} выделенных точек в зоне уже существующей неоднозначной сетки.\n"
                    u"Индексы: {1}\n"
                    u"Исключить эти точки из расчёта и продолжить с сохранением участков?\n"
                    u"При изменении защищённой зоны операция всё равно будет отменена.".format(len(guarded),sample),
                    u"Защита участков",MessageBoxButtons.YesNo,MessageBoxIcon.Warning,MessageBoxDefaultButton.Button2)!=DialogResult.Yes:
                    return
        guard_ms=calc_timer.ElapsedMilliseconds
        calc_timer.Restart()
        rows, pending, ambiguous = self.planner.plan_direct_matches(
            selected, guarded, donor_rows, cell, m, d, t, dx, dy,
            allow_locked, allow_situation, interpolate, special_limit, xyz_enabled)
        search_ms=calc_timer.ElapsedMilliseconds
        calc_timer.Restart()
        if ambiguous:
            averaged,unresolved=self.planner.auto_ambiguous_rows(ambiguous,rows,25.0,special_limit,z_tolerance,xyz_enabled)
            rows.extend(averaged);rows.extend(unresolved)
            sample=u", ".join(unicode(r["point"]["index"]) for r in unresolved[:20])
            if len(unresolved)>20:sample+=u", …"
            msg=u"Точек с несколькими донорами: {0}.\nАвтоматически рассчитано: {1}.\nНе рассчитано (останутся на месте): {2}.".format(len(ambiguous),len(averaged),len(unresolved))
            if sample:msg+=u"\nИндексы: "+sample+u"\nПолный список — в итоговом просмотре и отчёте."
            if MessageBox.Show(msg,u"Неоднозначные точки",MessageBoxButtons.OKCancel,MessageBoxIcon.Warning,MessageBoxDefaultButton.Button1)!=DialogResult.OK:
                return
        calc_timer.Restart()
        interpolation, special_count = self.planner.interpolate_pending_points(
            rows, pending, radius_i, special_limit, z_tolerance, xyz_enabled)
        interp_ms=calc_timer.ElapsedMilliseconds
        if interpolation and not self.dialogs.show_plan_dialog(u"Интерполяционные точки",interpolation,False,
            u"Радиус {0} м; допуск ΔZ {1} м. Спец. совпадений исключено: {2}. Отброшено соседей по ΔZ (сумма по точкам): {3}.".format(radius_i,z_tolerance,special_count,sum(r.get("rejected_neighbors",0) for r in interpolation)),False,True):
            return
        rows.extend(interpolation)
        rows.sort(key=lambda r:r["point"]["index"])
        count = sum(1 for r in rows if r["include"])
        from System import Guid
        folder=Path.Combine(Path.GetTempPath(),"HeightTransfer_"+Guid.NewGuid().ToString("N"))
        Directory.CreateDirectory(folder)
        try:
            micro_ready=True;approved_cleanup=None;micro_path=None;checked_source=None
            if micro and count:
                micro_path=Path.Combine(folder,"micro_"+DateTime.Now.ToString("yyyyMMdd_HHmmss_fff")+".txt")
                mw=StreamWriter(micro_path,False,UTF8Encoding(True))
                micro_timer=Stopwatch.StartNew()
                def mlog(v):
                    mw.WriteLine(u"[{0} ms] {1}".format(micro_timer.ElapsedMilliseconds,unicode(v)));mw.Flush()
                mlog(u"PREVIEW STAGES ms: donor_read={0}; quarantine={1}; search={2}; interpolation={3}; donors={4}; selected={5}".format(donor_ms,guard_ms,search_ms,interp_ms,len(donor_rows),len(selected)))
                try:
                    changes,removed,approved_cleanup,checked_source,frozen,recalculated=self.preview_topology_corrections(source,rows,mlog,radius_i,special_limit,z_tolerance,xyz_enabled)
                    by_index=dict((r["point"]["index"],r) for r in rows)
                    for k,(target,n,rejected,include) in recalculated.items():
                        if k in frozen:continue
                        r=by_index[k];r["target"]=target;r["neighbors"]=n;r["rejected_neighbors"]=rejected;r["include"]=include
                        r["delta"]=None if target is None else tuple(target[j]-r["point"]["xyz"][j] for j in range(3))
                        r["status"]+=u" / пересчитано после исключения зоны" if n else u" / после исключения зоны нет опор"
                    for k in frozen:
                        r=by_index[k];r["include"]=False;r["zone_skipped"]=True
                        r["status"]+=u" / проблемная зона: не перемещается"
                    count=sum(1 for r in rows if r["include"])
                    if frozen:
                        if MessageBox.Show(u"Проблемные зоны оставлены без смещения: {0} точек. Остальные проверены: {1}. Продолжить?".format(len(frozen),count),u"Height Transfer",MessageBoxButtons.OKCancel,MessageBoxIcon.Warning,MessageBoxDefaultButton.Button2)!=DialogResult.OK:
                            return
                    lines=[]
                    for k,pos in sorted(changes.items()):
                        base=by_index[k]["target"]
                        d=((pos[0]-base[0])**2+(pos[1]-base[1])**2)**0.5*1000
                        line=u"{0}: {1:.6f} мм; XY: ({2:.9f}, {3:.9f}) -> ({4:.9f}, {5:.9f})".format(k,d,base[0],base[1],pos[0],pos[1])
                        lines.append(line);mlog(line)
                    if changes or removed:
                        prompt=u"Проверена вся проекция. Микрокоррекция точек: {0}; удаление треугольников: {1}.\n{2}\nТреугольники: {3}\nПринять этот расчёт? Модель пока не изменяется.".format(len(changes),len(removed),u"\n".join(lines[:12]),unicode(removed[:30]))
                        if MessageBox.Show(prompt,u"Height Transfer",MessageBoxButtons.YesNo,MessageBoxIcon.Warning,MessageBoxDefaultButton.Button2)!=DialogResult.Yes:
                            mlog("DECLINED / no model writes")
                            return
                    for k,pos in changes.items():
                        r=by_index[k];r["mean_target"]=r["target"];r["target"]=pos
                        r["delta"]=tuple(pos[j]-r["point"]["xyz"][j] for j in range(3))
                        r["status"]+=u" / микрокоррекция XY {0:.6f} мм".format(self.reports.micro_fields(r)[-1])
                    mlog("APPROVED PREVIEW / no model writes")
                except Exception as ex:
                    micro_ready=False;mlog(u"FAILED / no model writes: "+unicode(ex))
                    MessageBox.Show(u"Перенос не прошёл проверку поверхности. Доступен только предварительный отчёт.\n"+unicode(ex))
                finally:mw.Close()
            for r in rows:
                r["transfer_mode"]="XYZ" if xyz_enabled else "XY"
                r["special_abs_limit"]=abs(special_limit)
                r["mean_z_tolerance"]=z_tolerance
            calculated,not_calculated,moving,unchanged=self.planner.summarize_plan(rows)
            action = self.dialogs.show_plan_dialog(u"Итоговый предварительный просмотр",rows,False,
                u"Источник: {0}; донор: {1}; выделено: {2}; рассчитано: {3}; не рассчитано: {4}; без смещения: {5}; к переносу: {6}.".format(source_name,name,len(rows),calculated,not_calculated,unchanged,moving),
                bool(rows) and micro_ready)
            if not action:
                return
            path = Path.Combine(folder,"preview_"+DateTime.Now.ToString("yyyyMMdd_HHmmss_fff")+".csv")
            headers = ["Version","Source","DonorSurface","Mode","DonorCode","Distance_m","Tolerance_m","Angle_deg",
                "SearchDX","SearchDY","InterpolationRadius_m","AllowLocked","AllowSituation","Interpolate","XYZEnabled",
                "Index","Type","Locked","Dynamic","Extended","Situation","Proxy","Removed","Flags","Layer","SourceCode",
                "Include","Status","X","Y","Z","NewX","NewY","NewZ","DeltaX","DeltaY","DeltaZ","PlanShift_m",
                "DonorIndex","DonorX","DonorY","DonorZ","SearchError_m","DonorDistance_m","Candidates","Neighbors","ForceRegen","ProtectPatches","AmbiguousRadius_m","GuardedMesh","SpecialZLimit","SpecialSourceZ","SpecialDonorZ","ExcludedFromMeanSpecial","KeepZeroZ","AutoClean","TempBoundaries","PreserveTopology","MicroEnabled","MicroCorrected","MeanTargetX","MeanTargetY","MicroDX_m","MicroDY_m","MicroShift_mm","TransferMode","SpecialAbsZLimit_m","MeanZTolerance_m","RejectedNeighbors","ZoneSkipped"]
            writer = StreamWriter(path,False,UTF8Encoding(True))
            try:
                self.reports.write_csv_row(writer,headers)
                for r in rows:
                    p = r["point"]; old = p["xyz"]
                    # Export effective plan coordinates: unchecked points are unchanged.
                    new = r["target"] if r["include"] else old
                    delta = tuple(new[k]-old[k] for k in range(3))
                    hit = r["hit"]
                    vals = ["0.0.34",source_name,name,("radius","distance","vector")[m],wanted,d,t,a if m==2 else None,
                        dx,dy,radius_i,allow_locked,allow_situation,interpolate,xyz_enabled,
                        p["index"],r["kind"],p["locked"],p["dynamic"],p["extended"],p["situation"],p["proxy"],p["removed"],p["flags"],p["layer"],p["code"],r["include"],r["status"]]
                    vals.extend(old+new+delta+((delta[0]**2+delta[1]**2)**0.5,))
                    vals.extend([hit[1],hit[2],hit[3],hit[4],hit[0],hit[5]] if hit is not None else [None]*6)
                    vals.extend([r["count"],r["neighbors"],regen,protect,25.0,p["index"] in guarded,
                                 special_limit,self.planner.is_special_z(old[2],special_limit),
                                 self.planner.is_special_z(hit[4],special_limit) if hit is not None else None,
                                 hit is not None and self.planner.has_special_elevation(r,special_limit),
                                 r["kind"]=="interp" and old[2]==0.0,clean,temp,fixed,micro])
                    vals.extend(self.reports.micro_fields(r))
                    vals.extend(["XYZ" if xyz_enabled else "XY",abs(special_limit),z_tolerance,r.get("rejected_neighbors",0),bool(r.get("zone_skipped"))])
                    precise = []
                    for v in vals:
                        precise.append("{0:.17g}".format(v) if isinstance(v,float) else v)
                    self.reports.write_csv_row(writer,precise)
            finally:
                writer.Close()
            if action == "apply" and micro_ready:
                self.apply_preview_plan(source,rows,regen,path,protect,clean,temp,fixed,approved_cleanup,[micro_path] if micro_path else [],checked_source)
                return
            files=[path]
            if micro_path:files.append(micro_path)
            extra=u""
            if fixed and self.transactions.can_apply(count):
                try:files.append(self.save_projection_diagnostics(source,rows,path))
                except Exception as ex:extra=u"\nОшибка диагностики проекции: "+unicode(ex)
            # The preview button already means save: go directly to the
            # destination picker instead of requiring a second Save click.
            while True:
                try:
                    paths=self.reports.choose_report_folder(files)
                    if paths:MessageBox.Show(u"Предварительный расчёт сохранён. Модель не изменена.\n"+u"\n".join(paths)+extra)
                    break
                except Exception as ex:
                    if MessageBox.Show(u"Ошибка сохранения: "+unicode(ex)+u"\nВыбрать другую папку?",u"Height Transfer",MessageBoxButtons.RetryCancel,MessageBoxIcon.Warning)!=DialogResult.Retry:
                        break
        finally:
            # Staging is private to this operation and is not the selected
            # destination. Reports are persisted only by the explicit button.
            try:Directory.Delete(folder,True)
            except Exception:pass
