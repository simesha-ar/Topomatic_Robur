# -*- coding: utf-8 -*-
from System.Windows.Forms import MessageBox


class TransferDialogs(object):

    def __init__(self, host, planner, topology):
        self.host = host
        self.planner = planner
        self.topology = topology

    def show_donor_batch(self, pending):
        # One modal window, no surface writes or selection mutations.
        from System.Drawing import Point, Size, Color, Pen, Brushes
        from System.Windows.Forms import (Form, Label, ComboBox, ComboBoxStyle,
            Button, DialogResult, FormStartPosition, MessageBox, Panel,
            MessageBoxButtons, MessageBoxIcon, MessageBoxDefaultButton)
        from Topomatic.Cad.Foundation import BoundingBox2D, Vector2D
        cad = self.host.CadView
        form=Form(); form.Text=u"Ручной выбор доноров — {0} точек".format(len(pending))
        form.ClientSize=Size(700,360); form.StartPosition=FormStartPosition.Manual
        form.Location=Point(20,60)
        def label(y,h):
            c=Label(); c.Location=Point(12,y); c.Size=Size(676,h); form.Controls.Add(c); return c
        def combo(y):
            c=ComboBox(); c.Location=Point(12,y); c.Size=Size(676,28)
            c.DropDownStyle=ComboBoxStyle.DropDownList; c.DropDownHeight=300
            form.Controls.Add(c); return c
        def button(text,x,y,w):
            c=Button(); c.Text=text; c.Location=Point(x,y); c.Size=Size(w,32); form.Controls.Add(c); return c
        progress=label(10,25); point_box=combo(38); details=label(70,34); donor_box=combo(106)
        pane=Panel(); pane.Location=Point(12,140); pane.Size=Size(350,145); pane.BackColor=Color.FromArgb(35,47,55)
        form.Controls.Add(pane)
        legend=Label(); legend.Location=Point(375,148); legend.Size=Size(310,130)
        legend.Text=u"Голубая — исходная точка\nСерая — кандидат\nЖёлтая — выбранный донор\nСхема XY; совпадающие XY различайте по Z."
        form.Controls.Add(legend)
        prev=button(u"Назад",12,295,75); nxt=button(u"Далее",92,295,75)
        zoom=button(u"Зум",172,295,75)
        skip=button(u"Пропустить оставшиеся",252,295,175)
        ok=button(u"Готово",432,295,120); cancel=button(u"Отмена расчёта",557,295,131)
        cancel.DialogResult=DialogResult.Cancel; form.CancelButton=cancel
        state={"index":-1,"loading":False,"cad_error":None,"cad_paint":False}
        choices={}
        try:
            old_bounds=cad.ViewBounds
        except Exception:
            old_bounds=None
        def current():
            i=state["index"]
            if i<0: return None,None
            return pending[i]
        def markers():
            p,hits=current()
            if p is None: return []
            h=choices.get(state["index"])
            pts=[(p["xyz"][:2],0)]
            pts.extend(((v[2],v[3]),1) for v in hits)
            if h is not None: pts.append(((h[2],h[3]),2))
            return pts
        def paint_markers(g,project):
            # GDI overlay, never write flags or coordinates into either surface.
            colors=(Color.DeepSkyBlue,Color.LightGray,Color.Yellow)
            for xy,kind in markers():
                x,y=project(xy); size=14 if kind==2 else (10 if kind==0 else 6)
                pen=Pen(colors[kind],3 if kind==2 else 1.5)
                try:
                    g.DrawEllipse(pen,float(x-size/2.0),float(y-size/2.0),float(size),float(size))
                    if kind==2:
                        g.DrawLine(pen,float(x-9),float(y),float(x+9),float(y))
                        g.DrawLine(pen,float(x),float(y-9),float(x),float(y+9))
                finally: pen.Dispose()
        def pane_paint(sender,event):
            p,hits=current()
            if p is None:return
            x0,y0,x1,y1=self.planner.candidate_bounds(p,hits)
            scale=min((pane.Width-20)/(x1-x0),(pane.Height-20)/(y1-y0))
            paint_markers(event.Graphics,lambda xy:(pane.Width/2.0+(xy[0]-(x0+x1)/2)*scale,pane.Height/2.0-(xy[1]-(y0+y1)/2)*scale))
        def cad_project(xy):
            v=cad.ProjectPoint(Vector2D(*xy))
            return float(v.X),float(v.Y)
        def cad_paint(sender,event):
            try: paint_markers(event.Graphics,cad_project)
            except Exception as ex: state["cad_error"]=unicode(ex)
        def redraw():
            pane.Invalidate()
            try:
                cad.Refresh()
                # Some CAD renderers do not raise WinForms Paint. Draw a
                # temporary client overlay as well, refreshed on each choice.
                g=cad.CreateGraphics()
                try: paint_markers(g,cad_project)
                finally: g.Dispose()
            except Exception as ex:
                state["cad_error"]=unicode(ex)
            if state["cad_error"]:
                legend.Text=u"Голубая — исходная; жёлтая — выбранная.\nПодсветка CAD недоступна: используйте схему XY."
        def focus():
            p,hits=current()
            if p is None:return
            try:
                x0,y0,x1,y1=self.planner.candidate_bounds(p,hits)
                cad.ZoomBound(BoundingBox2D(Vector2D(x0,y0),Vector2D(x1,y1)),False)
            except Exception as ex: state["cad_error"]=unicode(ex)
            redraw()
        def update():
            i=state["index"]
            progress.Text=u"Точка {0} из {1} | решено {2} | осталось {3}".format(i+1,len(pending),len(choices),len(pending)-len(choices))
            prev.Enabled=i>0; nxt.Enabled=i<len(pending)-1
            ok.Enabled=len(choices)==len(pending)
        def point_changed(sender,event):
            i=point_box.SelectedIndex
            if i<0:return
            state["index"]=i; state["loading"]=True
            p,hits=pending[i]
            details.Text=u"#{0}: X={1:.3f}, Y={2:.3f}, Z={3:.3f} | кандидатов: {4}".format(p["index"],p["xyz"][0],p["xyz"][1],p["xyz"][2],len(hits))
            donor_box.Items.Clear()
            donor_box.Items.Add(u"— Выберите донора —")
            donor_box.Items.Add(u"Оставить точку без изменений")
            for err,j,x,y,z,r in hits:
                donor_box.Items.Add(u"#{0}  Z={1:.3f}  ΔZ={2:+.4f}  L={3:.4f}  ошибка={4:.4f}  X={5:.3f} Y={6:.3f}".format(j,z,z-p["xyz"][2],r,err,x,y))
            donor_box.SelectedIndex=(0 if i not in choices else (1 if choices[i] is None else hits.index(choices[i])+2))
            state["loading"]=False
            update(); focus()
        def donor_changed(sender,event):
            if state["loading"]:return
            i=state["index"]; j=donor_box.SelectedIndex
            if i<0:return
            if j<=0: choices.pop(i,None)
            else: choices[i]=None if j==1 else pending[i][1][j-2]
            update(); redraw()
        def previous(sender,event):point_box.SelectedIndex=state["index"]-1
        def next_point(sender,event):point_box.SelectedIndex=state["index"]+1
        def zoom_click(sender,event):focus()
        def skip_rest(sender,event):
            n=len(pending)-len(choices)
            if n and MessageBox.Show(u"Оставить без изменений {0} ещё не разобранных точек?".format(n),u"Выбор доноров",MessageBoxButtons.YesNo,MessageBoxIcon.Warning,MessageBoxDefaultButton.Button2)!=DialogResult.Yes:return
            for i in range(len(pending)):
                if i not in choices:choices[i]=None
            point_changed(None,None)
        for p,hits in pending:point_box.Items.Add(u"Точка #{0} — {1} кандидатов".format(p["index"],len(hits)))
        pane.Paint+=pane_paint
        point_box.SelectedIndexChanged+=point_changed; donor_box.SelectedIndexChanged+=donor_changed
        prev.Click+=previous; nxt.Click+=next_point; zoom.Click+=zoom_click; skip.Click+=skip_rest
        ok.DialogResult=DialogResult.OK; ok.Enabled=False
        try:
            try: cad.Paint+=cad_paint; state["cad_paint"]=True
            except Exception: pass
            point_box.SelectedIndex=0
            if form.ShowDialog()!=DialogResult.OK or len(choices)!=len(pending):return None
            return [choices[i] for i in range(len(pending))]
        finally:
            if state["cad_paint"]:
                try:cad.Paint-=cad_paint
                except Exception:pass
            try:
                if old_bounds is not None:cad.ZoomBound(old_bounds,False)
                cad.Refresh()
            except Exception:pass
            form.Dispose()

    def show_plan_dialog(self, title, rows, selectable, note, allow_apply=False, continue_only=False):
        from System import Array, Object
        from System.Drawing import Size
        from System.Windows.Forms import (Form, Label, Button, DialogResult, DataGridView,
            DataGridViewCheckBoxColumn, DataGridViewAutoSizeColumnsMode, FormStartPosition,
            DockStyle, FlowLayoutPanel, FlowDirection, DataGridViewColumnSortMode)
        form = Form(); form.Text = title
        form.ClientSize = Size(1250,560); form.StartPosition = FormStartPosition.CenterScreen
        grid = DataGridView()
        grid.Dock = DockStyle.Fill; grid.AllowUserToAddRows = False
        grid.AllowUserToDeleteRows = False; grid.RowHeadersVisible = False
        grid.AutoSizeColumnsMode = DataGridViewAutoSizeColumnsMode.DisplayedCells
        if selectable:
            ck = DataGridViewCheckBoxColumn(); ck.Name = "Use"; ck.HeaderText = u"Учесть"
            grid.Columns.Add(ck)
        columns = [u"Индекс",u"Тип",u"Блок.",u"Учтена",u"Статус",u"X исход.",u"Y исход.",u"Z исход.",
                   u"X новая",u"Y новая",u"Z новая",u"ΔX, м",u"ΔY, м",u"ΔZ, м",u"Донор",u"Кандидаты",u"Соседи"]
        for k in range(len(columns)):
            grid.Columns.Add("C"+str(k),columns[k])
        if selectable:
            grid.Columns["C3"].Visible = False
        for col in grid.Columns:
            col.ReadOnly = not (selectable and col.Name == "Use")
            col.SortMode = DataGridViewColumnSortMode.NotSortable
        for r in rows:
            p = r["point"]
            vals = []
            if selectable:
                vals.append(bool(r["include"]))
            vals.extend([str(p["index"]),r["kind"],str(p["locked"]),u"Да" if r["include"] else u"Нет",r["status"]])
            target = r["target"] if selectable or r["include"] else p["xyz"]
            delta = r["delta"] if selectable or r["include"] else (0.0,0.0,0.0)
            for seq in (p["xyz"],target,delta):
                if seq is None:
                    vals.extend(["","",""])
                else:
                    for v in seq:
                        vals.append("{0:.6f}".format(v))
            vals.extend([str(r["hit"][1]) if r["hit"] is not None else "",str(r["count"]),str(r["neighbors"])])
            idx = grid.Rows.Add(Array[Object](vals))
            if selectable and not r["include"]:
                grid.Rows[idx].Cells[0].ReadOnly = True
        label = Label(); label.Text = note; label.Height = 54; label.Dock = DockStyle.Top
        panel = FlowLayoutPanel(); panel.Dock = DockStyle.Bottom; panel.Height = 48
        panel.FlowDirection = FlowDirection.RightToLeft
        ok = Button(); ok.Text = u"Продолжить" if continue_only else (u"Подтвердить" if selectable else u"Сохранить расчёт")
        ok.Size = Size(160,34); ok.DialogResult = DialogResult.OK
        cancel = Button(); cancel.Text = u"Отмена"; cancel.Size = Size(120,34); cancel.DialogResult = DialogResult.Cancel
        panel.Controls.Add(ok); panel.Controls.Add(cancel)
        if allow_apply and not selectable:
            apply = Button(); apply.Text = u"Применить"
            apply.Size = Size(170,34); apply.DialogResult = DialogResult.Yes
            panel.Controls.Add(apply)
        form.Controls.Add(grid); form.Controls.Add(label); form.Controls.Add(panel)
        if selectable:
            from System.Windows.Forms import DataGridViewDataErrorContexts
            def commit_check(sender,event):
                if grid.IsCurrentCellDirty:
                    grid.CommitEdit(DataGridViewDataErrorContexts.Commit)
            grid.CurrentCellDirtyStateChanged += commit_check
        form.CancelButton = cancel
        try:
            result = form.ShowDialog()
            if allow_apply and result == DialogResult.Yes:
                return "apply"
            if result != DialogResult.OK:
                return False
            if selectable:
                grid.EndEdit()
                for i in range(len(rows)):
                    if rows[i]["include"] and not bool(grid.Rows[i].Cells[0].Value):
                        rows[i]["include"] = False
                        rows[i]["status"] += u" / исключена пользователем"
            return True
        finally:
            form.Dispose()

    def show_cleanup_dialog(self,mesh,xy,pairs,angles,chosen,degenerate,allow_clean):
        from System import Array,Object
        from System.Drawing import Size
        from System.Windows.Forms import (Form,Label,Button,DialogResult,DataGridView,
            DataGridViewCheckBoxColumn,DataGridViewAutoSizeColumnsMode,DockStyle,
            FormStartPosition,FlowLayoutPanel,FlowDirection,DataGridViewColumnSortMode,
            DataGridViewDataErrorContexts)
        from Topomatic.Cad.Foundation import BoundingBox2D,Vector2D
        graph=self.topology.conflict_graph(pairs)
        candidates=sorted(graph,key=lambda i:(i not in chosen,-len(graph[i]),angles[i],i))
        form=Form();form.Text=u"Height Transfer — пересечения треугольников"
        form.ClientSize=Size(1100,550);form.StartPosition=FormStartPosition.CenterScreen
        grid=DataGridView();grid.Dock=DockStyle.Fill;grid.AllowUserToAddRows=False
        grid.AllowUserToDeleteRows=False;grid.RowHeadersVisible=False
        grid.AutoSizeColumnsMode=DataGridViewAutoSizeColumnsMode.DisplayedCells
        ck=DataGridViewCheckBoxColumn();ck.Name="Remove";ck.HeaderText=u"Удалить";ck.ReadOnly=not allow_clean
        grid.Columns.Add(ck)
        for key,title in (("T",u"Треугольник"),("P",u"Участок"),("C",u"Конфликтов"),("A",u"Мин. угол, град."),("V",u"Вершины"),("N",u"Соседи"),("R",u"Рекомендация")):
            grid.Columns.Add(key,title)
        for col in grid.Columns:
            col.SortMode=DataGridViewColumnSortMode.NotSortable
            if col.Name!="Remove":col.ReadOnly=True
        for i in candidates:
            vals=[i in chosen,str(i),str(mesh[i][3]),str(len(graph[i])),
                "{0:.6f}".format(angles[i]),str(mesh[i][:3]),str(sorted(graph[i])),u"Удалить" if i in chosen else u"Оставить"]
            grid.Rows.Add(Array[Object](vals))
        label=Label();label.Dock=DockStyle.Top;label.Height=56
        label.Text=u"Конфликтующих треугольников: {0}; пар: {1}; рекомендовано: {2}; вырожденных (только отчёт): {3}.".format(len(candidates),len(pairs),len(chosen),len(degenerate))
        panel=FlowLayoutPanel();panel.Dock=DockStyle.Bottom;panel.Height=48;panel.FlowDirection=FlowDirection.RightToLeft
        close=Button();close.Text=u"Закрыть";close.Size=Size(115,34);close.DialogResult=DialogResult.Cancel
        zoom=Button();zoom.Text=u"Зум к треугольнику";zoom.Size=Size(180,34)
        panel.Controls.Add(close);panel.Controls.Add(zoom)
        if allow_clean:
            apply=Button();apply.Text=u"Удалить отмеченные";apply.Size=Size(190,34);apply.DialogResult=DialogResult.OK
            panel.Controls.Add(apply)
        def zoom_click(sender,event):
            if grid.CurrentCell is None:return
            i=candidates[grid.CurrentCell.RowIndex]
            pts=[xy[k] for k in mesh[i][:3]]
            x0=min(p[0] for p in pts);x1=max(p[0] for p in pts)
            y0=min(p[1] for p in pts);y1=max(p[1] for p in pts)
            pad=max(.1,.2*max(x1-x0,y1-y0))
            try:
                self.host.CadView.ZoomBound(BoundingBox2D(Vector2D(x0-pad,y0-pad),Vector2D(x1+pad,y1+pad)),False)
                self.host.CadView.Refresh()
                # Move the dialog to a corner so the plan is visible.
                from System.Drawing import Point
                from System.Windows.Forms import FormStartPosition
                form.Location=Point(10,10)
            except Exception as ex:MessageBox.Show(unicode(ex))
        def commit_check(sender,event):
            if grid.IsCurrentCellDirty:grid.CommitEdit(DataGridViewDataErrorContexts.Commit)
        zoom.Enabled=bool(candidates);zoom.Click+=zoom_click
        grid.CurrentCellDirtyStateChanged+=commit_check
        form.Controls.Add(grid);form.Controls.Add(label);form.Controls.Add(panel);form.CancelButton=close
        try:
            if form.ShowDialog()!=DialogResult.OK or not allow_clean:return None
            grid.EndEdit()
            return [i for k,i in enumerate(candidates) if bool(grid.Rows[k].Cells[0].Value)]
        finally:form.Dispose()
