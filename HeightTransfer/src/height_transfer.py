# -*- coding: utf-8 -*-
# Height Transfer v0.0.34

import System
import Topomatic
import clr

from robur import *

clr.AddReference("System.Windows.Forms")

from System.Windows.Forms import MessageBox
from System import Environment, DateTime
from System.IO import Directory, Path, StreamWriter
from System.Text import UTF8Encoding


class HeightTransferModule(PyModule):

    def safe_value(self, obj, name):
        try:
            value = getattr(obj, name)

            if value is None:
                return u""

            return unicode(value)

        except Exception:
            return u"N/A"

    def write_row(self, writer, values):

        cells = []

        for value in values:

            if value is None:
                text = u""
            else:
                text = unicode(value)

            text = text.replace(u'"', u'""')
            cells.append(u'"' + text + u'"')

        writer.WriteLine(u";".join(cells))

    @cmd("ht_test")
    def act_test(self, args):

        MessageBox.Show(
            "Height Transfer v0.0.34: OK",
            "Robur Plugin"
        )

    @cmd("ht_info")
    def act_info(self, args):

        surface = self.ActiveSurface
        layer = self.ActiveSurfaceLayer

        if surface is None or layer is None:
            MessageBox.Show(
                u"Нет активной поверхности"
            )
            return

        ss = layer.SelectionSet
        selection_count = ss.Count

        desktop = Environment.GetFolderPath(
            Environment.SpecialFolder.Desktop
        )

        folder = Path.Combine(
            desktop,
            "RoburHeightTransferLogs"
        )

        Directory.CreateDirectory(folder)

        timestamp = DateTime.Now.ToString(
            "yyyyMMdd_HHmmss_fff"
        )

        path = Path.Combine(
            folder,
            "points_" + timestamp + ".csv"
        )

        error_path = Path.Combine(
            folder,
            "errors_" + timestamp + ".txt"
        )

        wrapper_fields = [
            "Number",
            "ObjectCode",
            "ExplorationCode",
            "Description",
            "Extended",
            "Locked",
            "Situation",
            "BasePoint",
            "Layer"
        ]

        raw_fields = [
            "Code",
            "Flags",
            "IsDynamic",
            "IsSituation",
            "IsExtended",
            "IsLocked",
            "IsProxy",
            "IsRemoved",
            "IsUnconnected",
            "IsSelected",
            "HasExtensiveInformation",
            "HasSemantic"
        ]

        headers = [
            "Index",
            "X",
            "Y",
            "Z"
        ]

        headers += wrapper_fields
        headers += raw_fields

        headers += [
            "InformationCode",
            "RawProperties"
        ]

        processed = 0
        skipped = 0
        errors = 0

        error_messages = []
        skipped_objects = {}

        writer = StreamWriter(
            path,
            False,
            UTF8Encoding(True)
        )

        try:

            self.write_row(writer, headers)

            for obj in ss:

                index = -1

                try:

                    if obj.GetType().Name != "SurfacePointWrapper":

                        type_name = unicode(obj.GetType().FullName)

                        if type_name not in skipped_objects:
                            skipped_objects[type_name] = 0

                        skipped_objects[type_name] += 1

                        skipped += 1
                        continue

                    index = obj.Index
                    vertex = obj.Vertex

                    point_surface = obj.Surface
                    raw = point_surface.Points[index]

                    values = [
                        index,
                        vertex.X,
                        vertex.Y,
                        vertex.Z
                    ]

                    for name in wrapper_fields:

                        value = self.safe_value(
                            obj, name
                        )

                        values.append(value)

                    for name in raw_fields:

                        value = self.safe_value(
                            raw, name
                        )

                        values.append(value)

                    try:

                        info = point_surface.Points.GetExtensiveInformation(
                            index
                        )

                        values.append(
                            self.safe_value(info, "Code")
                        )

                    except Exception:
                        values.append(u"N/A")

                    properties = []

                    for name in sorted(dir(raw)):

                        if not name.startswith("_"):
                            properties.append(name)

                    values.append(
                        u", ".join(properties)
                    )

                    self.write_row(writer, values)

                    processed += 1

                except Exception as ex:

                    errors += 1

                    error_messages.append(
                        u"Index {0}: {1}".format(
                            index,
                            unicode(ex)
                        )
                    )

        finally:
            writer.Close()

        if errors > 0:

            error_writer = StreamWriter(
                error_path,
                False,
                UTF8Encoding(True)
            )

            try:

                for message in error_messages:
                    error_writer.WriteLine(message)

            finally:
                error_writer.Close()

        message = (
            u"Диагностика завершена.\n\n"
            u"Версия плагина: 0.0.34\n"
            u"Всего точек: {0}\n"
            u"Выделено объектов: {1}\n"
            u"Обработано точек: {2}\n"
            u"Пропущено объектов: {3}\n"
            u"Ошибок: {4}\n\n"
            u"Отчёт сохранён:\n{5}"
        ).format(
            surface.Points.Count,
            selection_count,
            processed,
            skipped,
            errors,
            path
        )

        if errors > 0:

            message += (
                u"\n\nЖурнал ошибок:\n" + error_path
            )
        if skipped > 0:

            message += u"\n\nТипы пропущенных объектов:\n"

            for type_name in skipped_objects:
            
                message += u"\n{0}: {1}".format(
                    type_name,
                    skipped_objects[type_name]
                )

        MessageBox.Show(
            message,
            "Height Transfer Diagnostics"
        )


    @cmd("ht_surfaces")
    def act_surfaces(self, args):

        from robur import get_active_project
        from System.Reflection import BindingFlags

        project = get_active_project()
        surface = self.ActiveSurface
        layer = self.ActiveSurfaceLayer
        cadview = self.CadView

        if project is None:
            MessageBox.Show(u"Нет активного проекта")
            return

        desktop = Environment.GetFolderPath(
            Environment.SpecialFolder.Desktop
        )

        folder = Path.Combine(
            desktop,
            "RoburHeightTransferLogs"
        )

        Directory.CreateDirectory(folder)

        timestamp = DateTime.Now.ToString(
            "yyyyMMdd_HHmmss_fff"
        )

        path = Path.Combine(
            folder,
            "project_api_" + timestamp + ".txt"
        )

        objects = [
            ("Project", project),
            ("ActiveSurface", surface),
            ("ActiveSurfaceLayer", layer),
            ("CadView", cadview)
        ]

        if cadview is not None:
            objects.append(
                ("TransactionManager",
                 cadview.TransactionManager)
            )

        flags = (
            BindingFlags.Public |
            BindingFlags.Instance
        )

        writer = StreamWriter(
            path,
            False,
            UTF8Encoding(True)
        )

        try:

            writer.WriteLine(
                "Height Transfer v0.0.34"
            )

            for title, obj in objects:

                writer.WriteLine("")
                writer.WriteLine("=" * 70)
                writer.WriteLine(title)
                writer.WriteLine("=" * 70)

                if obj is None:
                    writer.WriteLine("None")
                    continue

                obj_type = obj.GetType()

                writer.WriteLine(
                    "Type: " + unicode(obj_type.FullName)
                )

                writer.WriteLine("")
                writer.WriteLine("PROPERTIES:")

                for prop in obj_type.GetProperties(flags):

                    writer.WriteLine(
                        u"{0} : {1} | Read={2} | Write={3}".format(
                            prop.Name,
                            prop.PropertyType.FullName,
                            prop.CanRead,
                            prop.CanWrite
                        )
                    )

                writer.WriteLine("")
                writer.WriteLine("METHODS:")

                for method in obj_type.GetMethods(flags):

                    if method.IsSpecialName:
                        continue

                    writer.WriteLine(
                        unicode(method.ToString())
                    )

                writer.WriteLine("")
                writer.WriteLine("FIELDS:")

                for field in obj_type.GetFields(flags):

                    writer.WriteLine(
                        u"{0} : {1}".format(
                            field.Name,
                            field.FieldType.FullName
                        )
                    )

        finally:
            writer.Close()

        MessageBox.Show(
            u"Диагностика проекта завершена.\n\n"
            u"Отчёт сохранён:\n" + path,
            "Height Transfer v0.0.34"
        )


    @cmd("ht_models")
    def act_models(self, args):

        from robur import get_active_project
        from System.Reflection import BindingFlags
        from System import Environment, DateTime
        from System.IO import Path, Directory, StreamWriter
        from System.Text import UTF8Encoding
        from System.Windows.Forms import MessageBox

        project = get_active_project()
        surface = self.ActiveSurface
        cadview = self.CadView

        if project is None:
            MessageBox.Show(u"Нет активного проекта")
            return

        folder = Path.Combine(
            Environment.GetFolderPath(
                Environment.SpecialFolder.Desktop
            ),
            "RoburHeightTransferLogs"
        )

        Directory.CreateDirectory(folder)

        path = Path.Combine(
            folder,
            "models_api_" +
            DateTime.Now.ToString("yyyyMMdd_HHmmss_fff") +
            ".txt"
        )

        flags = (
            BindingFlags.Public |
            BindingFlags.Instance
        )

        writer = StreamWriter(
            path, False, UTF8Encoding(True)
        )

        def log(value):
            writer.WriteLine(unicode(value))

        def inspect_object(title, obj):

            log("")
            log("=" * 70)
            log(title)
            log("=" * 70)

            if obj is None:
                log("None")
                return

            obj_type = obj.GetType()

            log("Type: " + unicode(obj_type.FullName))

            log("")
            log("PROPERTIES:")

            for prop in obj_type.GetProperties(flags):

                log(u"{0} : {1} | Read={2} | Write={3}".format(
                    prop.Name,
                    prop.PropertyType.FullName,
                    prop.CanRead,
                    prop.CanWrite
                ))

                # Read only simple descriptive properties.

                if prop.Name in (
                    "Name",
                    "Title",
                    "Alias",
                    "Caption",
                    "Id",
                    "ModelId",
                    "ModelType",
                    "Uri",
                    "FileName",
                    "Count"
                ):

                    if (
                        prop.CanRead and
                        prop.GetIndexParameters().Length == 0
                    ):
                        try:
                            value = prop.GetValue(obj, None)
                            log(u"    Value: " + unicode(value))
                        except Exception as ex:
                            log(u"    Error: " + unicode(ex))

            log("")
            log("METHODS:")

            for method in obj_type.GetMethods(flags):

                if not method.IsSpecialName:
                    log(method.ToString())

        model_count = 0
        opened_count = 0
        window_count = 0
        layer_count = 0

        try:

            log("Height Transfer v0.0.34")

            log("")
            log("PROJECT MODELS")

            try:

                for pair in project.GetModelIds():

                    model_count += 1

                    log("")
                    log("Model ID: " + unicode(pair.Key))

                    inspect_object(
                        "ProjectModel " + str(model_count),
                        pair.Value
                    )

            except Exception as ex:
                log("GetModelIds ERROR: " + unicode(ex))

            log("")
            log("OPENED MODELS")

            try:

                for pair in project.GetOpenedModels():

                    opened_count += 1

                    inspect_object(
                        "OpenedModel " + str(opened_count),
                        pair.Key
                    )

                    inspect_object(
                        "EditorResult " + str(opened_count),
                        pair.Value
                    )

            except Exception as ex:
                log("GetOpenedModels ERROR: " + unicode(ex))

            log("")
            log("PROJECT WINDOWS")

            try:

                for window in project.GetWindows():

                    window_count += 1

                    inspect_object(
                        "Window " + str(window_count),
                        window
                    )

            except Exception as ex:
                log("GetWindows ERROR: " + unicode(ex))

            log("")
            log("CADVIEW LAYERS")

            if cadview is not None:

                try:

                    for layer in cadview.GetLayers():

                        layer_count += 1

                        inspect_object(
                            "Layer " + str(layer_count),
                            layer
                        )

                except Exception as ex:
                    log("GetLayers ERROR: " + unicode(ex))

            if surface is not None:

                inspect_object(
                    "Surface.Owner",
                    surface.Owner
                )

                inspect_object(
                    "Surface.Points",
                    surface.Points
                )

                inspect_object(
                    "Surface.PointIndexer",
                    surface.PointIndexer
                )

                inspect_object(
                    "Surface.StructureLines",
                    surface.StructureLines
                )

                inspect_object(
                    "Surface.TransactionManager",
                    surface.TransactionManager
                )

            if cadview is not None:

                tm = cadview.TransactionManager

                if tm is not None:

                    inspect_object(
                        "CurrentTransaction",
                        tm.CurrentTransaction
                    )

            log("")
            log("SUMMARY")
            log("Models: " + str(model_count))
            log("Opened models: " + str(opened_count))
            log("Windows: " + str(window_count))
            log("Layers: " + str(layer_count))

        finally:
            writer.Close()

        MessageBox.Show(
            u"Диагностика завершена.\n\n"
            u"Версия: 0.0.34\n"
            u"Моделей проекта: {0}\n"
            u"Открытых моделей: {1}\n"
            u"Окон проекта: {2}\n"
            u"Слоёв: {3}\n\n"
            u"Отчёт:\n{4}".format(
                model_count,
                opened_count,
                window_count,
                layer_count,
                path
            ),
            "Height Transfer Diagnostics"
        )


    @cmd("ht_donor")
    def act_donor(self, args):

        from robur import get_active_project
        from System import Object
        from System.Drawing import Point, Size
        from System.Windows.Forms import (
            Form, Label, ComboBox, Button,
            DialogResult, ComboBoxStyle,
            FormStartPosition, FormBorderStyle,
            MessageBox
        )

        project = get_active_project()
        source = self.ActiveSurface

        if project is None or source is None:
            MessageBox.Show(
                u"Нет активной поверхности."
            )
            return

        donors = []
        source_name = u"Активная поверхность"
        errors = []

        for pair in project.GetOpenedModels():

            pm = pair.Key

            if pm.ModelType != "dtm":
                continue

            try:

                model = pm.Model

                if model is None:
                    errors.append(
                        unicode(pm.Name) + ": Model is None"
                    )
                    continue

                surface = model.Surface

                if surface is None:
                    continue

                same_surface = (
                    Object.ReferenceEquals(surface, source)
                    or surface.Equals(source)
                    or Object.ReferenceEquals(
                        model, source.Owner
                    )
                )

                if same_surface:
                    source_name = unicode(pm.Name)
                    continue

                donors.append(
                    (unicode(pm.Name), surface)
                )

            except Exception as ex:
                errors.append(
                    unicode(pm.Name) + ": " + unicode(ex)
                )

        if len(donors) == 0:

            MessageBox.Show(
                u"Не найдены доступные поверхности-доноры.\n"
                u"Откройте вторую поверхность.\n\n"
                + u"\n".join(errors)
            )
            return

        form = Form()
        form.Text = "Height Transfer v0.0.34"
        form.ClientSize = Size(520, 250)
        form.StartPosition = FormStartPosition.CenterScreen
        form.FormBorderStyle = FormBorderStyle.FixedDialog
        form.MaximizeBox = False
        form.MinimizeBox = False

        source_label = Label()
        source_label.Location = Point(20, 20)
        source_label.Size = Size(480, 25)
        source_label.Text = u"Исходная поверхность:"

        source_value = Label()
        source_value.Location = Point(20, 50)
        source_value.Size = Size(480, 25)
        source_value.Text = source_name

        donor_label = Label()
        donor_label.Location = Point(20, 90)
        donor_label.Size = Size(480, 25)
        donor_label.Text = u"Поверхность-донор:"

        combo = ComboBox()
        combo.Location = Point(20, 120)
        combo.Size = Size(480, 28)
        combo.DropDownStyle = ComboBoxStyle.DropDownList

        for name, surface in donors:

            combo.Items.Add(
                u"{0} ({1} точек)".format(
                    name,
                    surface.Points.Count
                )
            )

        combo.SelectedIndex = 0

        btn_ok = Button()
        btn_ok.Text = u"Проверить"
        btn_ok.Location = Point(250, 190)
        btn_ok.Size = Size(120, 35)
        btn_ok.DialogResult = DialogResult.OK

        btn_cancel = Button()
        btn_cancel.Text = u"Отмена"
        btn_cancel.Location = Point(380, 190)
        btn_cancel.Size = Size(120, 35)
        btn_cancel.DialogResult = DialogResult.Cancel

        form.Controls.Add(source_label)
        form.Controls.Add(source_value)
        form.Controls.Add(donor_label)
        form.Controls.Add(combo)
        form.Controls.Add(btn_ok)
        form.Controls.Add(btn_cancel)

        form.AcceptButton = btn_ok
        form.CancelButton = btn_cancel

        try:

            result = form.ShowDialog()

            if result != DialogResult.OK:
                return

            index = combo.SelectedIndex

            if index < 0:
                return

            donor_name, donor_surface = donors[index]

            MessageBox.Show(
                u"Поверхность-донор получена.\n\n"
                u"Источник: {0}\n"
                u"Точек источника: {1}\n\n"
                u"Донор: {2}\n"
                u"Точек донора: {3}\n\n"
                u"Изменения не выполнялись.".format(
                    source_name,
                    source.Points.Count,
                    donor_name,
                    donor_surface.Points.Count
                ),
                "Height Transfer v0.0.34"
            )

        finally:
            form.Dispose()


    # Pure calculation helpers. No external Python modules required.
    def cell_key(self, x, y, cell):
        return (int(x // cell), int(y // cell))

    def make_buckets(self, rows, cell):
        buckets = {}
        for row in rows:
            key = self.cell_key(row[1], row[2], cell)
            buckets.setdefault(key, []).append(row)
        return buckets

    def nearby(self, buckets, cell, x, y):
        kx, ky = self.cell_key(x, y, cell)
        result = []
        for ix in range(kx-1, kx+2):
            for iy in range(ky-1, ky+2):
                result.extend(buckets.get((ix, iy), []))
        return result

    def find_matches(self, point, buckets, cell, mode, d, t, dx, dy):
        x, y = point["xyz"][:2]
        tx, ty = (x+dx, y+dy) if mode == 2 else (x,y)
        hits = []
        for j, px, py, pz in self.nearby(buckets, cell, tx, ty):
            r = ((px-tx)**2+(py-ty)**2)**0.5
            error = abs(r-d) if mode == 1 else r
            if (mode == 0 and r <= d) or (mode != 0 and error <= t):
                actual = ((px-x)**2+(py-y)**2)**0.5
                hits.append((error,j,px,py,pz,actual))
        hits.sort()
        return hits

    def proposed_xyz(self, old, hit, mode, xyz_enabled, count):
        # A caller supplies a donor only after unique matching or explicit
        # manual selection. The coordinate mode is independent of search mode.
        return (hit[2],hit[3],hit[4] if xyz_enabled else old[2])

    def mean_shift_details(self,xyz,buckets,cell,radius,z_tolerance=None):
        rows=[r for r in self.nearby(buckets,cell,xyz[0],xyz[1])
              if (r[1]-xyz[0])**2+(r[2]-xyz[1])**2<=radius**2]
        initial=len(rows)
        if not initial:return None,0,0
        if z_tolerance is not None:
            if z_tolerance<0 or z_tolerance!=z_tolerance or z_tolerance==float("inf"):
                raise ValueError("Invalid mean delta Z tolerance")
            # Robust seed: a single gross outlier must not drag the mean
            # away from all the valid local anchors.
            zs=sorted(r[5] for r in rows);mid=len(zs)//2
            center=zs[mid] if len(zs)%2 else (zs[mid-1]+zs[mid])/2.0
            rows=[r for r in rows if abs(r[5]-center)<=z_tolerance+1e-12]
            # Recompute the arithmetic mean and enforce the tolerance against
            # the final mean, removing complete XYZ vectors, not only Z.
            while rows:
                center=sum(r[5] for r in rows)/float(len(rows))
                kept=[r for r in rows if abs(r[5]-center)<=z_tolerance+1e-12]
                if len(kept)==len(rows):break
                rows=kept
        n=len(rows)
        if not n:return None,0,initial
        return tuple(sum(r[3+k] for r in rows)/float(n) for k in range(3)),n,initial-n

    def mean_shift(self,xyz,buckets,cell,radius,z_tolerance=None):
        shift,n,rejected=self.mean_shift_details(xyz,buckets,cell,radius,z_tolerance)
        return shift,n

    def classify(self, p, allow_locked, allow_situation, interpolate, special_limit=-500.0):
        if p["removed"] or p["proxy"]:
            return "skip", u"Удалена/прокси"
        if p["locked"] and not allow_locked:
            return "skip", u"Заблокирована: пропуск"
        if p["situation"] and not allow_situation:
            return "skip", u"Ситуационная: пропуск"
        # Enabled locked points are ordinary, even if other flags are present.
        if p["locked"]:
            return "ordinary", u"Обычная"
        # Marked source points need an actual donor, never inferred height.
        if self.is_special_z(p["xyz"][2],special_limit):
            return "ordinary", u"Специальная отметка: поиск донора"
        if p["dynamic"] and p["extended"]:
            if interpolate:
                return "interp", u"Кандидат интерполяции"
            return "skip", u"Интерполяция отключена"
        # A single Dynamic or Extended flag no longer blocks donor search.
        return "ordinary", u"Обычная"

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
                "flags":unicode(raw.Flags), "layer":self.safe_value(obj,"Layer")}

    def is_special_z(self, z, special_limit=-500.0):
        return abs(z) >= abs(special_limit)

    def special_anchor(self, r, special_limit=-500.0):
        # Exclude all three delta components if either endpoint is marked.
        return (self.is_special_z(r["point"]["xyz"][2],special_limit) or
                (r["hit"] is not None and self.is_special_z(r["hit"][4],special_limit)))

    def direct_anchors(self, rows, special_limit=-500.0, unique_only=False, xyz_enabled=True):
        anchors = []
        for r in rows:
            if r["kind"] != "ordinary" or r["hit"] is None or self.special_anchor(r,special_limit):
                continue
            if unique_only and r["count"] != 1:
                continue
            # Preserve the existing policy: unique zero displacement is a
            # known observation for resolving ambiguity, not interpolation.
            if r["include"] or (unique_only and r["delta"] == (0.0,0.0,0.0)):
                p = r["point"]
                delta=r["delta"]
                # Even in XY-only mode, use the actual donor elevation
                # difference for screening outliers; never apply it to Z.
                if not xyz_enabled:delta=delta[:2]+(r["hit"][4]-p["xyz"][2],)
                anchors.append((p["index"],p["xyz"][0],p["xyz"][1])+delta)
        return anchors

    def unique_anchors(self, rows, special_limit=-500.0, xyz_enabled=True):
        return self.direct_anchors(rows,special_limit,True,xyz_enabled)

    def needs_special_choice(self,p,hits,special_limit=-500.0):
        return self.is_special_z(p["xyz"][2],special_limit) or any(
            self.is_special_z(h[4],special_limit) for h in hits)

    def split_ambiguous(self, pending, unique_rows, radius=25.0, special_limit=-500.0,z_tolerance=None,xyz_enabled=True):
        buckets = self.make_buckets(self.unique_anchors(unique_rows,special_limit,xyz_enabled),radius)
        averaged = []; unresolved = []
        for p,hits in pending:
            # A marked candidate cannot be replaced with a normal averaged Z.
            if self.needs_special_choice(p,hits,special_limit):
                unresolved.append((p,hits)); continue
            shift,n,rejected = self.mean_shift_details(p["xyz"],buckets,radius,radius,z_tolerance)
            if n:
                target = (p["xyz"][0]+shift[0],p["xyz"][1]+shift[1],
                    p["xyz"][2]+shift[2] if xyz_enabled else p["xyz"][2])
                r=self.plan_row(p,"ordinary",u"Несколько доноров: среднее "+(u"XYZ" if xyz_enabled else u"XY"),target,count=len(hits),neighbors=n)
                r["rejected_neighbors"]=rejected
                if rejected:r["status"]+=u" / исключено по ΔZ: "+unicode(rejected)
                averaged.append(r)
            else:
                unresolved.append((p,hits))
        return averaged,unresolved

    def auto_ambiguous_rows(self,pending,unique_rows,radius,special_limit,z_tolerance,xyz_enabled):
        averaged,unresolved=self.split_ambiguous(pending,unique_rows,radius,special_limit,z_tolerance,xyz_enabled)
        skipped=[]
        for p,hits in unresolved:
            reason=(u"Несколько доноров: специальная отметка, однозначный донор не определён"
                if self.needs_special_choice(p,hits,special_limit) else
                u"Несколько доноров: нет допустимых однозначных соседей")
            skipped.append(self.plan_row(p,"ordinary",reason,count=len(hits)))
        return averaged,skipped

    def plan_counts(self,rows):
        # A calculated zero displacement differs from a point with no solution.
        calculated=sum(1 for r in rows if r["target"] is not None)
        moving=sum(1 for r in rows if r["include"])
        return calculated,len(rows)-calculated,moving,calculated-moving

    def interpolation_target(self, xyz, shift, xyz_enabled=True):
        if shift is None:
            return None
        return (xyz[0]+shift[0],xyz[1]+shift[1],xyz[2] if xyz[2]==0.0 or not xyz_enabled else xyz[2]+shift[2])

    def mark_special_row(self, row, special_limit):
        if row["hit"] is not None and self.special_anchor(row,special_limit):
            row["status"] += u" / спец. отметка: вне усреднения"
        return row

    def candidate_bounds(self,p,hits):
        pts = [p["xyz"][:2]]+[(h[2],h[3]) for h in hits]
        x0=min(q[0] for q in pts); x1=max(q[0] for q in pts)
        y0=min(q[1] for q in pts); y1=max(q[1] for q in pts)
        pad=max(0.10,0.2*max(x1-x0,y1-y0))
        return x0-pad,y0-pad,x1+pad,y1+pad

    def show_donor_batch(self, pending):
        # One modal window, no surface writes or selection mutations.
        from System.Drawing import Point, Size, Color, Pen, Brushes
        from System.Windows.Forms import (Form, Label, ComboBox, ComboBoxStyle,
            Button, DialogResult, FormStartPosition, MessageBox, Panel,
            MessageBoxButtons, MessageBoxIcon, MessageBoxDefaultButton)
        from Topomatic.Cad.Foundation import BoundingBox2D, Vector2D
        cad = self.CadView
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
            x0,y0,x1,y1=self.candidate_bounds(p,hits)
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
                x0,y0,x1,y1=self.candidate_bounds(p,hits)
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

    def plan_row(self, p, kind, status, target=None, hit=None, count=0, neighbors=0):
        old = p["xyz"]
        delta = None
        if target is not None:
            delta = tuple(target[k]-old[k] for k in range(3))
        return {"point":p,"kind":kind,"status":status,"target":target,
                "delta":delta,"hit":hit,"count":count,"neighbors":neighbors,
                "include":target is not None and any(v != 0.0 for v in delta)}

    def table_dialog(self, title, rows, selectable, note, allow_apply=False, continue_only=False):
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

    def triangle_key(self, t):
        return tuple(sorted(t[:3]))

    def mesh_incidence(self, mesh):
        incidence = {}
        for tid,t in mesh.items():
            a,b,c = t[:3]
            for u,v in set((tuple(sorted((a,b))),tuple(sorted((b,c))),tuple(sorted((c,a))))):
                incidence.setdefault((u,v),[]).append(tid)
        return incidence

    def detect_mesh_issues(self, mesh, xy, incidence):
        # Keep every incident triangle for a problematic edge, not just
        # the two triangles first encountered by the strict edge builder.
        bad_edges = set(); bad_triangles = set()
        for edge,tids in incidence.items():
            sides = [0,0]
            for tid in tids:
                a,b,c = mesh[tid][:3]
                if len(set((a,b,c))) != 3:
                    bad_triangles.add(tid); bad_edges.add(edge); continue
                w = next(k for k in (a,b,c) if k not in edge)
                p,q,r = xy[edge[0]],xy[edge[1]],xy[w]
                cross = (q[0]-p[0])*(r[1]-p[1])-(q[1]-p[1])*(r[0]-p[0])
                if cross != cross or abs(cross) == float("inf") or abs(cross) <= 1e-12:
                    bad_triangles.add(tid); bad_edges.add(edge); continue
                sides[0 if cross > 0 else 1] += 1
            if max(sides)>1:
                bad_edges.add(edge)
        for e in bad_edges:
            bad_triangles.update(incidence[e])
        return bad_edges,bad_triangles

    def cross_xy(self,a,b,c):
        return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])

    def min_triangle_angle(self, points):
        from System import Math
        angles = []
        for i in range(3):
            a=points[i]; b=points[(i+1)%3]; c=points[(i+2)%3]
            ux,uy=b[0]-a[0],b[1]-a[1]
            vx,vy=c[0]-a[0],c[1]-a[1]
            if ux==uy==0 or vx==vy==0:return 0.0
            angles.append(Math.Atan2(abs(ux*vy-uy*vx),ux*vx+uy*vy)*180.0/Math.PI)
        return min(angles)

    def positive_overlap(self, a, b, eps=1e-8):
        # SAT for convex triangles, using local-coordinate signed distances.
        # Contact along a vertex/edge alone is not an overlap.
        for poly,other in ((a,b),(b,a)):
            sign=1.0 if self.cross_xy(*poly)>0 else -1.0
            for i in range(3):
                p=poly[i]; q=poly[(i+1)%3]
                dx=q[0]-p[0];dy=q[1]-p[1]
                length=(dx*dx+dy*dy)**0.5
                if length==0:return False
                if max(sign*self.cross_xy(p,q,r) for r in other)<=eps*length:
                    return False
        return True

    def mesh_conflicts(self, mesh, xy, eps=1e-8, affected=None, need_angles=True):
        pairs={}; angles={}; degenerate=set(); boxes=[]; points={}
        for i,t in mesh.items():
            tri=tuple(xy[k] for k in t[:3])
            if len(set(t[:3]))!=3 or abs(self.cross_xy(*tri))<=1e-12:
                degenerate.add(i); angles[i]=0.0; continue
            points[i]=tri
            if need_angles and (affected is None or i in affected):angles[i]=self.min_triangle_angle(tri)
            xs=[p[0] for p in tri]; ys=[p[1] for p in tri]
            boxes.append((min(xs),max(xs),min(ys),max(ys),i))
        incidence=self.mesh_incidence(mesh)
        for e,tids in incidence.items():
            sides=[[],[]]
            for i in tids:
                if i in degenerate:continue
                w=next(k for k in mesh[i][:3] if k not in e)
                side=0 if self.cross_xy(xy[e[0]],xy[e[1]],xy[w])>0 else 1
                sides[side].append(i)
            for side in sides:
                for j,i in enumerate(side):
                    for k in side[j+1:]:
                        if affected is None or i in affected or k in affected:
                            pairs.setdefault(tuple(sorted((i,k))),set()).add("same_side")
        # Broad phase: sweep over X bounding boxes and reject disjoint Y.
        # For a verified conflict-free baseline, only pairs involving a
        # triangle with changed XY can become new conflicts. Use a direct
        # bounding-box scan for small edits, retaining full sweep otherwise.
        if affected is not None and len(affected) <= 24:
            local=[b for b in boxes if b[4] in affected]
            for x0,x1,y0,y1,i in local:
                for a0,a1,b0,b1,j in boxes:
                    if i==j or (j in affected and j<i):continue
                    if ((x0,x1,y0,y1,i)<(a0,a1,b0,b1,j) and x1<=a0+eps) or ((a0,a1,b0,b1,j)<(x0,x1,y0,y1,i) and a1<=x0+eps):continue
                    if min(y1,b1)-max(y0,b0)<=eps:continue
                    if self.positive_overlap(points[i],points[j],eps):
                        pairs.setdefault(tuple(sorted((i,j))),set()).add("overlap")
        else:
            active=[]
            for x0,x1,y0,y1,i in sorted(boxes):
                active=[b for b in active if b[1]>x0+eps]
                for a0,a1,b0,b1,j in active:
                    if affected is not None and i not in affected and j not in affected:continue
                    if min(y1,b1)-max(y0,b0)<=eps:continue
                    if self.positive_overlap(points[i],points[j],eps):
                        pairs.setdefault(tuple(sorted((i,j))),set()).add("overlap")
                active.append((x0,x1,y0,y1,i))
        if need_angles and affected is not None:
            for i,j in pairs:
                for k in (i,j):
                    if k not in angles:angles[k]=self.min_triangle_angle(points[k])
        return pairs,angles,degenerate

    def conflict_graph(self,pairs):
        graph={}
        for i,j in pairs:
            graph.setdefault(i,set()).add(j);graph.setdefault(j,set()).add(i)
        return graph

    def recommend_cleanup(self,mesh,pairs,angles,handles):
        graph=self.conflict_graph(pairs)
        counts={}
        for t in mesh.values():counts[t[3]]=counts.get(t[3],0)+1
        chosen=[]; remaining=dict((i,set(js)) for i,js in graph.items())
        while True:
            eligible=[i for i,js in remaining.items() if js and
                      (mesh[i][3] not in handles or counts[mesh[i][3]]>1)]
            if not eligible:break
            # Current degree first, minimum angle second, unassigned third.
            i=min(eligible,key=lambda j:(-len(remaining[j]),angles[j],
                                         mesh[j][3] in handles,j))
            chosen.append(i);counts[mesh[i][3]]-=1
            for j in remaining[i]:remaining[j].discard(i)
            remaining[i].clear()
        # If both endpoints were selected at different steps, prefer keeping
        # any redundant deletion whose conflicts are already covered.
        kept=set(chosen)
        for i in reversed(chosen):
            if all(j in kept for j in graph[i]):
                kept.remove(i)
        return [i for i in chosen if i in kept]

    def validate_cleanup(self,mesh,pairs,selected,handles):
        graph=self.conflict_graph(pairs)
        selected=set(selected)
        if any(i not in graph or not (graph[i]-selected) for i in selected):
            raise RuntimeError("Each removed triangle must have a retained conflicting neighbour")
        before={};after={}
        for i,t in mesh.items():
            k=t[3];before[k]=before.get(k,0)+1
            if i not in selected:after[k]=after.get(k,0)+1
        if any(before.get(k,0)>0 and after.get(k,0)==0 for k in handles):
            raise RuntimeError("Cannot remove the last triangle of a patch")
        return sum(1 for i,j in pairs if i not in selected and j not in selected)

    def describe_edge(self,mesh,xy,edge,incidence=None):
        if incidence is None:incidence=self.mesh_incidence(mesh)
        result=[]
        a,b=edge
        for i in incidence.get(edge,[]):
            t=mesh[i]
            w=[k for k in t[:3] if k not in edge]
            cross=self.cross_xy(xy[a],xy[b],xy[w[0]]) if len(w)==1 else 0.0
            result.append((i,t,cross))
        return sorted(result)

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

    def boundary_paths(self,edges,max_nodes=128):
        # Partition every undirected edge into simple open paths. Branches
        # are split; cycles are split into two open paths (no Area contour).
        remaining=set(tuple(sorted(e)) for e in edges)
        adj={}
        for a,b in remaining:
            if a==b:raise RuntimeError("Zero-length boundary edge")
            adj.setdefault(a,set()).add(b);adj.setdefault(b,set()).add(a)
        paths=[]
        def walk(a,b):
            path=[a,b];remaining.discard(tuple(sorted((a,b))))
            while len(adj[path[-1]])==2 and path[-1]!=path[0]:
                u=path[-1]
                nexts=[v for v in sorted(adj[u]) if tuple(sorted((u,v))) in remaining]
                if not nexts:break
                v=nexts[0]
                remaining.remove(tuple(sorted((u,v))));path.append(v)
            return path
        def emit(path):
            if path[0]==path[-1]:
                mid=len(path)//2
                emit(path[:mid+1]);emit(path[mid:]);return
            for i in range(0,len(path)-1,max_nodes-1):
                paths.append(tuple(path[i:i+max_nodes]))
        for a in sorted(adj):
            if len(adj[a])==2:continue
            for b in sorted(adj[a]):
                if tuple(sorted((a,b))) in remaining:emit(walk(a,b))
        while remaining:
            a,b=min(remaining);emit(walk(a,b))
        result=[tuple(sorted((p[i],p[i+1]))) for p in paths for i in range(len(p)-1)]
        if len(result)!=len(set(result)) or set(result)!=set(tuple(sorted(e)) for e in edges):
            raise RuntimeError("Boundary path partition mismatch")
        if any(len(set(p))!=len(p) for p in paths):raise RuntimeError("Repeated node in temporary path")
        return paths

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
            before=self.undo_command_count(tm)
            line.IsSituation=False
            delta=self.undo_command_count(tm)-before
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
        paths=self.boundary_paths(missing)
        situ_only=len(set(barriers).intersection(all_existing)-set(existing))
        log(u"TEMP BOUNDARIES plan: edges={0}; already limiting={1}; situation-only={2}; new edges={3}; open paths={4}".format(
            len(barriers),len(barriers)-len(missing),situ_only,len(missing),len(paths)))
        if not paths:return []
        snapshot=self.cleanup_states(source)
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
                n=self.undo_command_count(tm)
                source.StructureLines.Add(line)
                delta=self.undo_command_count(tm)-n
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
        if self.cleanup_states(source)!=snapshot:raise RuntimeError("Adding temporary lines changed triangle records")
        self.verify_patch_objects(source,patch_plan)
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
        snapshot=self.cleanup_states(source)
        outer=tm.CurrentTransaction;opened=False
        try:
            source.BeginUpdate();opened=True
            if tm.UpdateCount not in (1,2):raise RuntimeError("Unexpected temporary removal update depth")
            for j in xrange(len(created)-1,-1,-1):
                line,path,uid,marker,expected_limitation=created[j];i=len(states)+j
                self.verify_temp_line(source.StructureLines[i],created[j],j,log,"before Remove")
                n=self.undo_command_count(tm);source.StructureLines.RemoveAt(i)
                delta=self.undo_command_count(tm)-n
                log(u"TEMP REMOVE nodes={0}; undo_delta={1}".format(path,delta))
                if delta<=0:raise RuntimeError("Temporary line RemoveAt did not record Undo")
            opened=False;source.EndUpdate()
        finally:
            if opened:source.EndUpdate()
        if tm.UpdateCount!=1 or not Object.ReferenceEquals(tm.CurrentTransaction,outer):raise RuntimeError("Unexpected transaction state after temporary Remove")
        self.verify_original_structures(source,current,refs,0,True)
        if self.cleanup_states(source)!=snapshot:raise RuntimeError("Removing temporary lines changed triangle records")
        self.verify_patch_plan(source,patch_plan)
        log(u"TEMP REMOVE VERIFIED count="+unicode(len(created)))

    def missing_boundary_sides(self,mesh,xy,barriers):
        incidence=self.mesh_incidence(mesh)
        missing=[]
        for e,tags in sorted(barriers.items()):
            available=set()
            for i,t,cross in self.describe_edge(mesh,xy,e,incidence):
                if abs(cross)>1e-12:available.add(0 if cross>0 else 1)
            for s,tag in enumerate(tags):
                if tag is not None and s not in available:missing.append((e,s,tag))
        return missing

    def log_boundary_diagnostics(self,source,plan,log):
        handles,attrs,barriers,empty,original,q=plan
        mesh,xy=self.read_patch_mesh(source)
        missing=self.missing_boundary_sides(mesh,xy,barriers)
        old_inc=self.mesh_incidence(original);new_inc=self.mesh_incidence(mesh)
        line_edges=self.structure_edge_index(source)
        log(u"BOUNDARY DIAGNOSTIC missing sides={0}".format(len(missing)))
        for e,side,tag in missing:
            log(u"BOUNDARY MISSING edge={0}; side={1}; patch={2}; structural lines={3}; old triangles={4}; new triangles={5}; new XY={6}".format(
                e,side,tag,line_edges.get(e,[]),[(i,original[i]) for i in old_inc.get(e,[])],
                self.describe_edge(mesh,xy,e,new_inc),[(k,xy.get(k)) for k in e]))

    def boundary_support(self,mesh,xy,barriers):
        # Required original boundary sides must always keep a triangle;
        # sides originally outside must become empty after cleanup.
        support={}
        for e,tids in self.mesh_incidence(mesh).items():
            if e not in barriers:continue
            for i in tids:
                t=mesh[i]
                if len(set(t[:3]))!=3:continue
                w=next(k for k in t[:3] if k not in e)
                c=self.cross_xy(xy[e[0]],xy[e[1]],xy[w])
                if abs(c)<=1e-12:continue
                support.setdefault((e,0 if c>0 else 1),set()).add(i)
        required=[]; forbidden=set()
        for e,tags in barriers.items():
            for side,tag in enumerate(tags):
                ids=support.get((e,side),set())
                if tag is None:forbidden.update(ids)
                else:
                    if not ids:raise RuntimeError("Boundary side absent before cleanup: "+str((e,side)))
                    required.append(ids)
        return required,forbidden

    def choose_transfer_cleanup(self,mesh,xy,pairs,angles,barriers,handles,empty,max_trials=64,occupied=None):
        graph=self.conflict_graph(pairs)
        required,forced=self.boundary_support(mesh,xy,barriers)
        if not forced.issubset(graph):
            raise RuntimeError("Boundary side needs a non-conflicting triangle removed")
        # Small bounded backtracking: prefer high degree, then smallest angle.
        # When a greedy pick would lose a boundary, try the other endpoint.
        if occupied is None:
            occupied=set(t[3] for t in mesh.values()).intersection(handles)
        stack=[frozenset(forced)]; seen=set(); trials=0; leaves=0; last_error="no admissible candidate"
        node_budget=max_trials*(len(graph)+1)
        while stack and trials<node_budget and leaves<max_trials:
            removed=stack.pop()
            if removed in seen:continue
            seen.add(removed);trials+=1
            if any(ids.issubset(removed) for ids in required):continue
            if any(not (graph[i]-removed) for i in removed):continue
            remaining=[(i,j) for i,j in pairs if i not in removed and j not in removed]
            if remaining:
                degree={}
                for i,j in remaining:
                    degree[i]=degree.get(i,0)+1;degree[j]=degree.get(j,0)+1
                def rank(i):return (-degree[i],angles[i],mesh[i][3] in handles,i)
                # Select a highest-priority vertex's unresolved conflict.
                a=min(degree,key=rank)
                b=min((j for j in graph[a] if j not in removed),key=rank)
                for i in reversed(sorted((a,b),key=rank)):
                    stack.append(removed.union((i,)))
                continue
            leaves+=1
            try:
                self.validate_cleanup(mesh,pairs,removed,handles)
                clean=dict((i,t) for i,t in mesh.items() if i not in removed)
                edges=self.mesh_edges(clean,xy)
                labels=self.restore_labels(clean,edges,barriers,handles,empty)
                labeled=dict((i,t[:3]+(labels[i],)) for i,t in clean.items())
                if self.patch_boundaries(labeled,edges,handles)!=barriers:
                    raise RuntimeError("Cleanup would change original patch boundaries")
                # No empty original patch, including after final label assignment.
                if not occupied.issubset(set(t[3] for t in labeled.values())):
                    raise RuntimeError("Cleanup would leave an empty patch")
                return sorted(removed),trials
            except Exception as ex:last_error=str(ex)
        raise RuntimeError("No boundary-safe cleanup found in {0} trials: {1}".format(trials,last_error))

    def projected_boundary_crossings(self,barriers,xy):
        # Proper intersections of distinct boundary segments, without
        # shared endpoints. Collinear contacts are not classified here.
        boxes=[]
        for e in barriers:
            a,b=xy[e[0]],xy[e[1]]
            boxes.append((min(a[0],b[0]),max(a[0],b[0]),min(a[1],b[1]),max(a[1],b[1]),e))
        active=[];found=[]
        for x0,x1,y0,y1,e in sorted(boxes):
            active=[r for r in active if r[1]>=x0]
            a,b=xy[e[0]],xy[e[1]]
            for l,r,bot,top,f in active:
                if max(y0,bot)>min(y1,top) or len(set(e+f))!=4:continue
                c,d=xy[f[0]],xy[f[1]]
                ca=self.cross_xy(a,b,c);cb=self.cross_xy(a,b,d)
                cc=self.cross_xy(c,d,a);cd=self.cross_xy(c,d,b)
                if ca*cb>=0 or cc*cd>=0:continue
                t=cc/(cc-cd)
                at=(a[0]+t*(b[0]-a[0]),a[1]+t*(b[1]-a[1]))
                e1,e2=sorted((e,f))
                found.append((e1,e2,at))
            active.append((x0,x1,y0,y1,e))
        return sorted(found)

    def projection_interpolated_candidates(self,mesh,xy,projected,flips,kinds,margin=0.00005,max_shift=0.0005):
        # Read-only suggestions. Neither donor targets nor mean targets
        # are overwritten. Each row is an independent single-triangle trial.
        candidates=[]
        for i in sorted(flips):
            t=mesh[i][:3]
            for k in t:
                if kinds.get(k)!="interp":continue
                a,b=[j for j in t if j!=k]
                original=self.cross_xy(xy[a],xy[b],xy[k])
                pa,pb,pk=projected[a],projected[b],projected[k]
                dx,dy=pb[0]-pa[0],pb[1]-pa[1]
                length=(dx*dx+dy*dy)**0.5
                if length<=1e-12 or original==0:continue
                nx,ny=-dy/length,dx/length
                signed=self.cross_xy(pa,pb,pk)/length
                goal=margin if original>0 else -margin
                shift=goal-signed
                target=(pk[0]+nx*shift,pk[1]+ny*shift)
                candidates.append((i,k,(a,b),signed,abs(shift),target,abs(shift)<=max_shift))
        return sorted(candidates,key=lambda r:(r[0],r[4],r[1]))

    def log_projection_witnesses(self,mesh,xy,projected,barriers,pairs,flips,degenerate,missing,kinds,log,point_reader=None):
        # A compact but complete one-ring around the flagged vertices.
        crosses=self.projected_boundary_crossings(barriers,projected)
        old_crosses=self.projected_boundary_crossings(barriers,xy)
        old_pairs=set((a,b) for a,b,at in old_crosses)
        new_crosses=[(a,b,at) for a,b,at in crosses if (a,b) not in old_pairs]
        log(u"PROJECTED BOUNDARY CROSSINGS proper: original={0}; target={1}; new={2}".format(len(old_crosses),len(crosses),len(new_crosses)))
        for a,b,at in new_crosses:
            log(u"PROJECTED BOUNDARY CROSS {0} patches={1}; {2} patches={3}; XY={4}".format(a,barriers[a],b,barriers[b],at))
        problem=set(self.conflict_graph(pairs)).union(flips,degenerate)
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
        pairs,angles,degenerate=self.mesh_conflicts(mesh,projected,affected=affected)
        missing=self.missing_boundary_sides(mesh,projected,barriers)
        flips=[i for i,t in mesh.items() if self.cross_xy(*(tuple(xy[k] for k in t[:3])))*self.cross_xy(*(tuple(projected[k] for k in t[:3])))<0]
        if problem is not None:
            bad=set(flips).union(degenerate)
            bad.update(i for pair in pairs for i in pair)
            vertices=set(k for i in bad for k in mesh[i][:3])
            vertices.update(k for e,side,handle in missing for k in e)
            crosses=self.projected_boundary_crossings(barriers,projected)
            vertices.update(k for a,b,at in crosses for k in a+b)
            problem.update({"vertices":vertices,"pairs":len(pairs),"flips":len(flips),"missing":len(missing),"crossings":len(crosses)})
        log(u"PROJECTED ORIGINAL triangles={0}; pairs={1}; conflicting triangles={2}; degenerate={3}; flips={4}; missing sides={5}".format(
            len(mesh),len(pairs),len(self.conflict_graph(pairs)),len(degenerate),len(flips),len(missing)))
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
            removed,trials=self.choose_transfer_cleanup(mesh,projected,pairs,angles,barriers,handles,empty,occupied=set(t[3] for t in old_mesh.values()).intersection(handles))
            log(u"PROJECTED CLEAN planned={0}; trials={1}".format(removed,trials))
        removed_ids=set(removed)
        if set(flips)-removed_ids:
            raise RuntimeError("Projected original mesh would retain inverted triangles")
        surviving=dict((i,t) for i,t in mesh.items() if i not in removed_ids)
        edges=self.mesh_edges(surviving,projected)
        labels=self.restore_labels(surviving,edges,barriers,handles,empty)
        labeled=dict((i,t[:3]+(labels[i],)) for i,t in surviving.items())
        if self.patch_boundaries(labeled,edges,handles)!=barriers:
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
                if self.projected_boundary_crossings(plan[2],projected):
                    raise RuntimeError("Projected patch boundaries cross")
                log(u"MICRO VERIFIED: changes={0}; removed={1}".format(sorted(changes.items()),removed))
                return changes,removed
            except Exception as ex:
                log(u"MICRO REJECTED: "+unicode(ex))
            flips=[i for i,t in mesh.items() if self.cross_xy(*(tuple(xy[k] for k in t[:3])))*self.cross_xy(*(tuple(projected[k] for k in t[:3])))<0]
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

    def reaverage_after_freeze(self,rows,radius,special_limit,z_tolerance,xyz_enabled):
        # Recompute only previously included averaged rows from the surviving
        # direct moves. Never revive a frozen point or a previous no-donor row.
        normal=self.make_buckets(self.direct_anchors(rows,special_limit,False,xyz_enabled),radius)
        unique=self.make_buckets(self.direct_anchors(rows,special_limit,True,xyz_enabled),25.0)
        updated={}
        for r in rows:
            if not r["include"]:continue
            if r["kind"]=="interp":cell=radius;buckets=normal
            elif r["kind"]=="ordinary" and r["hit"] is None and r["count"]>1:cell=25.0;buckets=unique
            else:continue
            old=r["point"]["xyz"]
            shift,n,rejected=self.mean_shift_details(old,buckets,cell,cell,z_tolerance)
            if r["kind"]=="interp":target=self.interpolation_target(old,shift,xyz_enabled)
            else:target=None if shift is None else (old[0]+shift[0],old[1]+shift[1],old[2]+shift[2] if xyz_enabled else old[2])
            r["target"]=target;r["delta"]=None if target is None else tuple(target[j]-old[j] for j in range(3))
            r["include"]=target is not None and any(v!=0.0 for v in r["delta"])
            r["neighbors"]=n;r["rejected_neighbors"]=rejected
            updated[r["point"]["index"]]=(target,n,rejected,r["include"])
        return updated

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

    def micro_fields(self,r):
        base=r.get("mean_target")
        if base is None:return [False,None,None,None,None,None]
        dx=r["target"][0]-base[0];dy=r["target"][1]-base[1]
        return [True,base[0],base[1],dx,dy,(dx*dx+dy*dy)**0.5*1000]

    def remove_transfer_conflicts(self,source,tm,triangle_editor,patch_plan,log,expected_removals=None):
        # Outer CAD transaction is already open; no commit/Undo here.
        from System import Object
        mesh,xy=self.read_patch_mesh(source)
        handles,attrs,barriers,empty,old_mesh,q=patch_plan
        if q[0]:
            raise RuntimeError("Clean existing ambiguous triangles before the transfer")
        pairs,angles,degenerate=self.mesh_conflicts(mesh,xy)
        log(u"TRANSFER CLEAN scan: pairs={0}, triangles={1}, degenerate={2}".format(
            len(pairs),len(self.conflict_graph(pairs)),len(degenerate)))
        for i,j in sorted(pairs):
            log(u"MESH PAIR {0}:{1} {2}:{3} kinds={4}; angle={5:.6f}/{6:.6f}".format(
                i,mesh[i],j,mesh[j],",".join(sorted(pairs[(i,j)])),angles[i],angles[j]))
        if degenerate:
            raise RuntimeError("New degenerate triangles: "+str(sorted(degenerate)))
        if not pairs:
            if expected_removals:raise RuntimeError("Actual cleanup differs from projected plan")
            return 0
        if triangle_editor is None:raise RuntimeError("TriangleEditor unavailable")
        selected,trials=self.choose_transfer_cleanup(mesh,xy,pairs,angles,barriers,handles,empty,occupied=set(t[3] for t in old_mesh.values()).intersection(handles))
        log(u"TRANSFER CLEAN planned={0}; search trials={1}".format(selected,trials))
        if expected_removals is not None and sorted(mesh[i] for i in selected)!=expected_removals:
            raise RuntimeError("Actual cleanup differs from projected plan")
        states=self.cleanup_states(source)
        survivors=dict((i,t) for i,t in states.items() if i not in selected)
        outer=tm.CurrentTransaction
        opened=False
        try:
            source.BeginUpdate();opened=True
            if tm.UpdateCount not in (1,2):raise RuntimeError("Unexpected cleanup update depth")
            for i in sorted(selected,reverse=True):
                if self.triangle_state(source.Triangles[i])!=states[i]:
                    raise RuntimeError("Triangle changed before cleanup: "+str(i))
                n=self.undo_command_count(tm)
                triangle_editor.Remove(i)
                delta=self.undo_command_count(tm)-n
                log(u"TRANSFER CLEAN REMOVE index={0}, undo_delta={1}, old={2}".format(i,delta,states[i]))
                if delta<=0:raise RuntimeError("Remove did not record Undo: "+str(i))
            opened=False;source.EndUpdate()
        finally:
            if opened:source.EndUpdate()
        if tm.UpdateCount!=1 or not Object.ReferenceEquals(tm.CurrentTransaction,outer):
            raise RuntimeError("Unexpected transaction state after cleanup")
        if sorted(self.cleanup_states(source).values())!=sorted(survivors.values()):
            raise RuntimeError("Unexpected surviving triangle changes after cleanup")
        self.verify_patch_objects(source,patch_plan)
        log(u"TRANSFER CLEAN VERIFIED removed="+unicode(len(selected)))
        return len(selected)

    def quarantine_plan(self, mesh, xy, moving):
        incidence = self.mesh_incidence(mesh)
        bad_edges,bad_triangles = self.detect_mesh_issues(mesh,xy,incidence)
        frozen_keys = set(self.triangle_key(mesh[i]) for i in bad_triangles)
        # Freeze every duplicate of a frozen triangle regardless of index.
        frozen = set(i for i,t in mesh.items() if self.triangle_key(t) in frozen_keys)
        frozen_edges = set(e for e,tids in incidence.items() if any(i in frozen for i in tids))
        # Also monitor the full one-ring at the frozen edges. No edits to
        # these geometric vertices or incident triangle labels are allowed.
        seam = {}
        watch = set()
        for e in frozen_edges:
            ts = [mesh[i] for i in incidence[e]]
            seam[e] = sorted((self.triangle_key(t),t[3]) for t in ts)
            for t in ts:
                watch.update(t[:3])
        if watch.intersection(moving):
            raise RuntimeError("Selected point touches existing ambiguous mesh: "+str(sorted(watch.intersection(moving))))
        frozen_xy = dict((k,xy[k]) for k in watch)
        frozen_records = sorted((self.triangle_key(mesh[i]),mesh[i][3]) for i in frozen)
        return (frozen_keys,seam,frozen_xy,frozen_records,bad_edges)

    def filter_quarantine(self, mesh, xy, q):
        if not q[0]:
            return mesh
        frozen_keys,seam,frozen_xy,frozen_records,bad_edges = q
        incidence = self.mesh_incidence(mesh)
        for k,pos in frozen_xy.items():
            if k not in xy or xy[k] != pos:
                raise RuntimeError("Ambiguous zone vertex changed: "+str(k))
        for e,expected in seam.items():
            actual = sorted((self.triangle_key(mesh[i]),mesh[i][3]) for i in incidence.get(e,[]))
            if actual != expected:
                raise RuntimeError("Ambiguous zone topology/patch changed: "+str(e))
        frozen = dict((i,t) for i,t in mesh.items() if self.triangle_key(t) in frozen_keys)
        if sorted((self.triangle_key(t),t[3]) for t in frozen.values()) != frozen_records:
            raise RuntimeError("Ambiguous zone triangle membership changed")
        return dict((i,t) for i,t in mesh.items() if i not in frozen)

    def mesh_edges(self, mesh, xy):
        # mesh: triangle index -> (A,B,C,patch). Edge sides are defined by
        # sorted point indices, not by orientation of triangle records.
        edges = {}
        for tid, tri in mesh.items():
            a,b,c,patch = tri
            if len(set((a,b,c))) != 3:
                raise RuntimeError("Triangle has duplicate vertices: "+str(tid))
            for u,v,w in ((a,b,c),(b,c,a),(c,a,b)):
                e = (min(u,v),max(u,v))
                p,q,r = xy[e[0]],xy[e[1]],xy[w]
                cross = (q[0]-p[0])*(r[1]-p[1])-(q[1]-p[1])*(r[0]-p[0])
                if cross != cross or abs(cross) == float("inf") or abs(cross) <= 1e-12:
                    raise RuntimeError("Degenerate triangle: "+str(tid))
                side = 0 if cross > 0 else 1
                pair = edges.setdefault(e,[None,None])
                if pair[side] is not None:
                    other = pair[side]
                    a0 = mesh[other]; a1 = mesh[tid]
                    indices = sorted(set(a0[:3]+a1[:3]))
                    coords = [(v,xy[v]) for v in indices]
                    raise RuntimeError("Non-manifold edge: {0}; side={1}; triangles={2}:{3}, {4}:{5}; XY={6}".format(
                        e,side,other,a0,tid,a1,coords))
                pair[side] = tid
        return edges

    def patch_boundaries(self, mesh, edges, handles):
        barriers = {}
        for edge,pair in edges.items():
            tags = tuple(mesh[t][3] if t is not None else None for t in pair)
            if tags[0] != tags[1] and any(tag in handles for tag in tags):
                barriers[edge] = tags
        return barriers

    def restore_labels(self, mesh, edges, barriers, handles, empty):
        # Flood fill components separated by original patch boundaries.
        # Each component must have consistent patch labels on all its sides.
        adjacent = dict((tid,[]) for tid in mesh)
        seeds = {}
        for edge,tags in barriers.items():
            if edge not in edges:
                raise RuntimeError("Boundary edge missing after move: "+str(edge))
            pair = edges[edge]
            for t,tag in zip(pair,tags):
                if (t is None) != (tag is None):
                    raise RuntimeError("Boundary side changed: "+str(edge))
                if t is not None:
                    if t in seeds and seeds[t] != tag:
                        raise RuntimeError("Conflicting patch labels at triangle "+str(t))
                    seeds[t] = tag
        for edge,pair in edges.items():
            a,b = pair
            if edge not in barriers and a is not None and b is not None:
                adjacent[a].append(b)
                adjacent[b].append(a)
        result = {}
        visited = set()
        for first in mesh:
            if first in visited:
                continue
            group = []; stack = [first]; visited.add(first); labels = set()
            while stack:
                t = stack.pop(); group.append(t)
                if t in seeds:
                    labels.add(seeds[t])
                for n in adjacent[t]:
                    if n not in visited:
                        visited.add(n); stack.append(n)
            if len(labels)>1:
                raise RuntimeError("Conflicting region labels")
            if not labels:
                if empty is None or any(mesh[t][3] in handles for t in group):
                    raise RuntimeError("Unseeded patch component")
                label = empty
            else:
                label = next(iter(labels))
            for t in group:
                result[t] = label
        return result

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
        q = self.quarantine_plan(mesh,xy,moving)
        log(u"PATCH QUARANTINE edges={0}, triangles={1}, guarded vertices={2}".format(
            len(q[4]),len(q[3]),len(q[2])))
        for edge in sorted(q[4])[:20]:
            log(u"PATCH AMBIGUOUS EDGE "+unicode(edge))
        mesh = self.filter_quarantine(mesh,xy,q)
        edges = self.mesh_edges(mesh,xy)
        barriers = self.patch_boundaries(mesh,edges,handles)
        labels = self.restore_labels(mesh,edges,barriers,handles,empty)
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

    def undo_command_count(self, tm):
        tx = tm.CurrentTransaction
        if tx is None:
            raise RuntimeError("No current transaction for patch write")
        return sum(1 for c in tx.GetAllCommands())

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
        n0 = self.undo_command_count(tm)
        try:
            if triangle_editor is None:
                source.Triangles[index] = tri
            else:
                triangle_editor.SetValue(index,tri)
            actual = self.triangle_state(source.Triangles[index])
            n1 = self.undo_command_count(tm)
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
            if self.undo_command_count(tm) <= n0:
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
        mesh = self.filter_quarantine(mesh,xy,q)
        edges = self.mesh_edges(mesh,xy)
        labels = self.restore_labels(mesh,edges,barriers,handles,empty)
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
        mesh = self.filter_quarantine(mesh,xy,q)
        edges = self.mesh_edges(mesh,xy)
        actual_barriers = self.patch_boundaries(mesh,edges,handles)
        if actual_barriers != barriers:
            missing = sorted(set(barriers)-set(actual_barriers))
            extra = sorted(set(actual_barriers)-set(barriers))
            changed = sorted(k for k in set(barriers).intersection(actual_barriers) if barriers[k] != actual_barriers[k])
            raise RuntimeError("Restored patch boundary mismatch: missing={0} {1}; extra={2} {3}; changed={4} {5}".format(
                len(missing),missing[:8],len(extra),extra[:8],len(changed),
                [(k,barriers[k],actual_barriers[k]) for k in changed[:8]]))
        labels = self.restore_labels(mesh,edges,barriers,handles,empty)
        if any(labels[i] != mesh[i][3] for i in mesh):
            raise RuntimeError("Restored triangle membership mismatch")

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
        if not self.close_xyz(xyz,expected) or props!=old[1]:
            raise RuntimeError("Typed point copy mismatch: "+str(index))
        if self.read_edit_state(source,index)!=old:
            raise RuntimeError("Source point changed before SetValue: "+str(index))
        n=self.undo_command_count(tm)
        editor.SetValue(index,value)
        delta=self.undo_command_count(tm)-n
        log(u"POINT SETVALUE index={0}; target={1}; undo_delta={2}".format(index,expected,delta))
        actual=self.read_edit_state(source,index)
        if not self.close_xyz(actual[0],expected) or actual[1]!=old[1]:
            raise RuntimeError("PointEditor.SetValue readback mismatch: "+str(index))
        if delta<=0:raise RuntimeError("PointEditor.SetValue did not record Undo: "+str(index))

    def close_xyz(self, a, b):
        return all(abs(a[k]-b[k]) <= 0.000001 for k in range(3))

    def verify_edit(self, source, before, expected, point_count, structure_count, expected_attrs=None):
        if source.Points.Count != point_count:
            raise RuntimeError("Point count changed")
        if structure_count is not None and source.StructureLines.Count != structure_count:
            raise RuntimeError("Structure line count changed")
        for idx in before:
            xyz,props = self.read_edit_state(source,idx)
            if not self.close_xyz(xyz,expected[idx]):
                raise RuntimeError("XYZ mismatch at point {0}: {1} != {2}".format(idx,xyz,expected[idx]))
            wanted=expected_attrs.get(idx,before[idx][1]) if expected_attrs is not None else before[idx][1]
            if props != wanted:
                raise RuntimeError("Point attributes changed at index {0}".format(idx))

    def restore_fixed_mesh(self,source,tm,triangle_editor,desired,raw,log):
        # The same differential restore proved by the detached replay.
        # The caller owns the outer transaction and its rollback.
        from System import Object
        outer=tm.CurrentTransaction
        if tm.UpdateCount!=1 or outer is None or triangle_editor is None:
            raise RuntimeError("Fixed restore needs an outer transaction and TriangleEditor")
        actual=self.cleanup_states(source)
        extras,missing,matched=self.triangle_restore_diff(actual,desired)
        log(u"FIXED AFTER NATIVE MOVE triangles={0}; keep={1}; remove={2}; add={3}".format(len(actual),len(matched),len(extras),len(missing)))
        log(u"FIXED DIFF REMOVE sample="+unicode(extras[:40]))
        log(u"FIXED DIFF ADD original sample="+unicode(missing[:40]))
        for i in missing:
            if i not in raw or self.triangle_state(raw[i])!=desired[i]:
                raise RuntimeError("Saved triangle record mismatch: "+str(i))
        def verify_depth():
            if tm.UpdateCount!=1 or not Object.ReferenceEquals(tm.CurrentTransaction,outer):
                raise RuntimeError("Unexpected fixed restore transaction depth")
        if extras:
            n=self.undo_command_count(tm)
            opened=False
            try:
                source.BeginUpdate();opened=True
                if tm.UpdateCount not in (1,2):raise RuntimeError("Unexpected fixed removal depth")
                for i in extras:
                    if self.triangle_state(source.Triangles[i])!=actual[i]:
                        raise RuntimeError("Triangle changed before fixed removal: "+str(i))
                    triangle_editor.Remove(i)
                opened=False;source.EndUpdate()
            finally:
                if opened:source.EndUpdate()
            verify_depth()
            surviving=dict((i,actual[i]) for i in matched)
            if sorted(self.cleanup_states(source).values())!=sorted(surviving.values()):
                raise RuntimeError("Fixed removal modified unexpected records")
            if self.undo_command_count(tm)<=n:raise RuntimeError("Fixed removal did not record Undo")
            log(u"FIXED REMOVAL VERIFIED count="+unicode(len(extras)))
        if missing:
            n=self.undo_command_count(tm)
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
            if self.undo_command_count(tm)<=n:raise RuntimeError("Fixed addition did not record Undo")
            log(u"FIXED ADDITION COMPLETE count="+unicode(len(missing)))
        if sorted(self.cleanup_states(source).values())!=sorted(desired.values()):
            raise RuntimeError("Restored triangle records differ from approved target")
        log(u"FIXED RESTORATION VERIFIED triangles="+unicode(len(desired)))
        return len(extras),len(missing)

    def verify_fixed_mesh(self,source,desired,patch_plan,snapshot=None,proof=None,log=None):
        # Identity of triangle records and every referenced XY point is
        # stronger than re-running geometry on the exact same inputs.
        if sorted(self.cleanup_states(source).values())!=sorted(desired.values()):
            raise RuntimeError("Final triangle records differ from approved projection")
        mesh,xy=snapshot if snapshot is not None else self.read_patch_mesh(source)
        if proof is not None and sorted(mesh.values())==proof[0] and xy==proof[1]:
            self.verify_patch_objects(source,patch_plan)
            if log is not None:log(u"FINAL GEOMETRY EXACT MATCH: verified projection; all triangle records and patch objects checked")
            return
        if log is not None:log(u"FINAL GEOMETRY FULL CHECK: exact match unavailable")
        pairs,_,degenerate=self.mesh_conflicts(mesh,xy,need_angles=False)
        if pairs or degenerate:raise RuntimeError("Conflicts in final fixed mesh")
        self.verify_patch_plan(source,patch_plan,snapshot=(mesh,xy))
        if self.projected_boundary_crossings(patch_plan[2],xy):
            raise RuntimeError("Final patch boundaries cross")

    def apply_transaction(self, source, tm, editor, vector_type, rows, regen, log, protect=False, triangle_editor=None, clean=False, temp=False, fixed=False, approved_cleanup=None, checked_source=None):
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
            before[idx] = self.read_edit_state(source,idx)
            xyz,props = before[idx]
            if not self.close_xyz(xyz,p["xyz"]) or props[:6] != (
                    p["locked"],p["dynamic"],p["extended"],p["situation"],p["proxy"],p["removed"]) or unicode(props[8]) != p["code"]:
                raise RuntimeError("Source point changed after preview: {0}".format(idx))
            expected[idx] = r["target"]
            if r.get("transfer_mode")=="XY" and expected[idx][2]!=p["xyz"][2]:
                raise RuntimeError("XY-only transfer would change Z: "+str(idx))
            if r.get("mean_target") is not None:
                fields=self.micro_fields(r)
                if (not fixed or r["kind"]!="interp" or r["target"][2]!=r["mean_target"][2]
                        or not 0<fields[-1]<=0.5):
                    raise RuntimeError("Invalid micro-correction")
                log(u"MICRO APPLY index={0}; mean={1}; corrected={2}; shift mm={3}".format(idx,r["mean_target"],r["target"],fields[-1]))
        log(u"TIMING SOURCE SNAPSHOT START")
        snapshot = self.read_patch_mesh(source) if protect and clean else None
        log(u"TIMING SOURCE SNAPSHOT DONE; PATCH PLAN START")
        patch_plan = self.capture_patch_plan(source,log,before.keys(),snapshot) if protect else None
        if patch_plan is not None:
            self.probe_patch_value(source,patch_plan,log)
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
                conflicts,_,degenerate=self.mesh_conflicts(original,original_xy,need_angles=False)
                if conflicts or degenerate:
                    raise RuntimeError("Existing mesh conflicts: run ht_mesh_clean first")
            log(u"TIMING SOURCE CONFLICT CHECK DONE; ALL POINT ATTRIBUTES START")
            all_before=dict((i,self.read_edit_state(source,i)) for i in xrange(point_count) if not source.Points[i].IsRemoved)
            all_expected=dict((i,v[0]) for i,v in all_before.items())
            all_expected.update(expected)
            log(u"TIMING ALL POINT ATTRIBUTES DONE; PROJECTION START")
            if fixed:
                try:
                    proof={}
                    planned_ids=self.projected_topology(original,original_xy,expected,patch_plan,log,
                        dict((r["point"]["index"],r["kind"]) for r in rows),lambda k: self.read_edit_state(source,k),known_clean=True,proof=proof)
                    fixed_planned=sorted(original[i] for i in planned_ids)
                    projected_xy=dict(original_xy)
                    projected_xy.update((i,v[:2]) for i,v in expected.items() if i in projected_xy)
                    if self.projected_boundary_crossings(patch_plan[2],projected_xy):
                        raise RuntimeError("Projected patch boundaries cross")
                    geometry_proof=proof.get("geometry")
                    if triangle_editor is None:raise RuntimeError("TriangleEditor unavailable")
                    if approved_cleanup is not None and fixed_planned!=approved_cleanup:
                        raise RuntimeError("Projected cleanup differs from approved preview")
                except Exception as projection_error:
                    log(u"PROJECTED PRECHECK FAILED: "+unicode(projection_error))
                    return "PRECHECK_FAILED",before,unicode(projection_error)
                log(u"TIMING PROJECTION DONE; TRIANGLE RECORDS START")
                fixed_records=self.cleanup_states(source)
                fixed_desired=dict((i,t) for i,t in fixed_records.items() if i not in planned_ids)
                fixed_raw=dict((i,source.Triangles[i]) for i in fixed_desired)
                if set(fixed_records)!=set(original):raise RuntimeError("Original triangle record indices changed")
                log(u"FIXED TARGET triangles={0}; permanent removals={1}".format(len(fixed_desired),planned_ids))
        log(u"TIMING TRIANGLE RECORDS DONE; STRUCTURES START")
        if temp or fixed:
            original_lines=self.structure_states(source)
            original_refs=[source.StructureLines[i] for i in xrange(source.StructureLines.Count)]
        def verify_all(coords,extra=0):
            self.verify_edit(source,all_before,coords,point_count,structure_count+extra)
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
                temp_lines=self.add_temp_boundaries(source,tm,patch_plan,log,original_lines,original_refs)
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
                xyz,props = self.read_edit_state(source,idx)
                if not self.close_xyz(xyz,target) or props != before[idx][1]:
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
                if any(not self.close_xyz(before[i][0],expected[i]) for i in expected) and self.undo_command_count(tm)<=0:
                    raise RuntimeError("Fixed point move did not record Undo")
                # The native editor is allowed to retriangulate; restore the
                # approved original records only after all point moves.
                self.verify_original_structures(source,original_lines,original_refs,0,True)
                self.verify_patch_objects(source,patch_plan)
                log(u"TIMING VERIFY ALL POINTS START")
                verify_all(all_expected)
                log(u"TIMING VERIFY ALL POINTS DONE; FIXED RESTORE START")
                restored_counts=self.restore_fixed_mesh(source,tm,triangle_editor,fixed_desired,fixed_raw,log)
                removed_count=len(fixed_planned)
                # Final verification below runs before commit, after all writes.
                log(u"FIXED RESTORATION COMPLETE; original triangles minus {0} permanent removals".format(removed_count))
            if patch_plan is not None and not fixed:
                if temp:
                    self.verify_temp_lines(source,original_lines,original_refs,temp_lines,log,"after Move")
                    if not set(patch_plan[2]).issubset(self.structure_edge_index(source,True)):
                        raise RuntimeError("Limiting boundary coverage lost after move")
                    m_now,xy_now=self.read_patch_mesh(source)
                    log(u"TEMP AFTER MOVE missing sides="+unicode(len(self.missing_boundary_sides(m_now,xy_now,patch_plan[2]))))
                if clean:
                    removed_count=self.remove_transfer_conflicts(source,tm,triangle_editor,patch_plan,log,fixed_planned)
                    verify_all(all_expected,len(temp_lines))
                try:
                    updates = self.patch_updates(source,patch_plan)
                except Exception:
                    try:
                        fail_mesh,fail_xy=self.read_patch_mesh(source)
                        # Ignore the pre-existing quarantined triangles as in the
                        # patch verifier; report conflicts before rollback.
                        fail_mesh=self.filter_quarantine(fail_mesh,fail_xy,patch_plan[5])
                        pairs,angles,degenerate=self.mesh_conflicts(fail_mesh,fail_xy)
                        chosen=self.recommend_cleanup(fail_mesh,pairs,angles,patch_plan[0])
                        log(u"MESH CONFLICTS before rollback: pairs={0}, triangles={1}, degenerate={2}, proposed={3}".format(
                            len(pairs),len(self.conflict_graph(pairs)),len(degenerate),len(chosen)))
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
                    post_mesh,_ = self.read_patch_mesh(source)
                    source.BeginUpdate()
                    inner_open = True
                    log(u"PATCH EDITOR BEGIN depth={0}".format(tm.UpdateCount))
                    if tm.UpdateCount not in (1,2):
                        raise RuntimeError("Unexpected patch update depth")
                    for i,handle,expected_tri in updates:
                        self.write_patch_label(source,tm,i,handle,expected_tri,log,triangle_editor)
                    inner_open = False
                    source.EndUpdate()
                    actual_mesh,_ = self.read_patch_mesh(source)
                    expected_mesh = dict(post_mesh)
                    for i,handle,expected_tri in updates:
                        expected_mesh[i] = expected_tri[:3]+(handle,)
                    if actual_mesh != expected_mesh:
                        raise RuntimeError("Triangle editor changed unexpected geometry or membership")
                if tm.UpdateCount != 1 or not Object.ReferenceEquals(tm.CurrentTransaction,outer):
                    raise RuntimeError("Unexpected transaction state after patch update")
                self.verify_patch_plan(source,patch_plan)
                log("PATCH VERIFIED all original boundaries and patch objects")
            if temp:
                self.remove_temp_boundaries(source,tm,patch_plan,log,original_lines,original_refs,temp_lines)
                self.verify_original_structures(source,original_lines,original_refs,0,False)
            log(u"TIMING FINAL VERIFY BEFORE COMMIT START")
            self.verify_edit(source,before,expected,point_count,structure_count)
            if temp or fixed:self.verify_original_structures(source,original_lines,original_refs,0,fixed)
            if clean:
                verify_all(all_expected)
                final_mesh,final_xy=self.read_patch_mesh(source)
                if fixed:self.verify_fixed_mesh(source,fixed_desired,patch_plan,(final_mesh,final_xy),geometry_proof,log)
                else:
                    final_pairs,_,final_deg=self.mesh_conflicts(final_mesh,final_xy,need_angles=False)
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
            self.verify_edit(source,before,expected,point_count,structure_count)
            if patch_plan is not None and not fixed:
                self.verify_patch_plan(source,patch_plan)
            if temp or fixed:self.verify_original_structures(source,original_lines,original_refs,0,fixed)
            if clean:
                verify_all(all_expected)
                final_mesh,final_xy=self.read_patch_mesh(source)
                if fixed:self.verify_fixed_mesh(source,fixed_desired,patch_plan,(final_mesh,final_xy),geometry_proof,log)
                else:
                    final_pairs,_,final_deg=self.mesh_conflicts(final_mesh,final_xy,need_angles=False)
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
                try:self.log_boundary_diagnostics(source,patch_plan,log)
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
                self.verify_edit(source,before,dict((i,before[i][0]) for i in before),point_count,structure_count)
                if patch_plan is not None:
                    self.verify_patch_plan(source,patch_plan,True)
                if clean:
                    verify_all(dict((i,v[0]) for i,v in all_before.items()))
                if temp or fixed:self.verify_original_structures(source,original_lines,original_refs,0,True)
                if fixed and sorted(self.cleanup_states(source).values())!=sorted(fixed_records.values()):
                    raise RuntimeError("Fixed topology rollback triangle records differ")
                log("Rollback: selected coordinates and measured attributes verified")
                return "ROLLED_BACK",before,unicode(ex)
            except Exception as rollback_error:
                log(u"ROLLBACK ERROR: " + unicode(rollback_error))
                return "ROLLBACK_UNVERIFIED",before,unicode(ex)+u" / "+unicode(rollback_error)

    def can_apply(self, count):
        return count > 0

    def copy_report_bundle(self,files,folder):
        from System.IO import File,Path
        # Do not silently overwrite an earlier report, and validate every
        # source/destination before writing any file.
        pairs=[];names=set()
        for src in files:
            if not src or not File.Exists(src):raise RuntimeError("Report source missing")
            name=Path.GetFileName(src)
            key=unicode(name).lower()
            if key in names:raise RuntimeError("Duplicate report filename")
            names.add(key)
            dst=Path.Combine(folder,name)
            if File.Exists(dst):raise RuntimeError(u"Файл уже существует: "+dst)
            pairs.append((src,dst))
        written=[]
        try:
            for src,dst in pairs:
                File.Copy(src,dst,False)
                written.append(dst)
        except Exception as ex:
            raise RuntimeError(u"Не удалось сохранить весь отчёт. Записано файлов: {0}. {1}".format(len(written),unicode(ex)))
        return written

    def choose_report_folder(self,files):
        from System.Windows.Forms import FolderBrowserDialog,DialogResult
        dialog=FolderBrowserDialog()
        dialog.Description=u"Выберите папку для сохранения отчёта Height Transfer (CSV и TXT)"
        dialog.ShowNewFolderButton=True
        dialog.SelectedPath=Environment.GetFolderPath(Environment.SpecialFolder.Desktop)
        try:
            if dialog.ShowDialog()!=DialogResult.OK:return None
            return self.copy_report_bundle(files,dialog.SelectedPath)
        finally:dialog.Dispose()

    def result_report_dialog(self,title,summary,files):
        from System.Drawing import Point,Size
        from System.Windows.Forms import Form,TextBox,Button,DialogResult,FormStartPosition,ScrollBars,Label
        form=Form();form.Text=title;form.ClientSize=Size(690,280);form.StartPosition=FormStartPosition.CenterScreen
        box=TextBox();box.Multiline=True;box.ReadOnly=True;box.ScrollBars=ScrollBars.Vertical
        box.Location=Point(12,12);box.Size=Size(666,188);box.Text=summary
        status=Label();status.Location=Point(12,205);status.Size=Size(666,29)
        status.Text=u"Отчёт не сохранён. При закрытии временные отчёты удаляются."
        save=Button();save.Text=u"Сохранить отчёт…";save.Location=Point(340,238);save.Size=Size(200,33)
        close=Button();close.Text=u"Закрыть";close.Location=Point(550,238);close.Size=Size(128,33);close.DialogResult=DialogResult.OK
        def export(sender,event):
            try:
                paths=self.choose_report_folder(files)
                if paths:
                    status.Text=u"Сохранено файлов: {0}".format(len(paths))
                    MessageBox.Show(u"Отчёт сохранён:\n"+u"\n".join(paths))
            except Exception as ex:
                MessageBox.Show(u"Ошибка сохранения отчёта: "+unicode(ex))
        save.Click+=export
        form.Controls.Add(box);form.Controls.Add(status);form.Controls.Add(save);form.Controls.Add(close)
        form.CancelButton=close
        try:form.ShowDialog()
        finally:form.Dispose()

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
        raw=surface.Points[index];old=self.point_value_state(raw)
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
            if self.read_edit_state(surface,index)!=old:raise RuntimeError("Detaching copied info changed live point")
        prop=info.GetType().GetProperty("Description")
        if prop is None or prop.GetSetMethod(False) is None:raise RuntimeError("Native Description setter unavailable")
        previous_semantic=getattr(raw,"Semantic",None)
        if not self.semantic_equal(previous_semantic,getattr(copied,"Semantic",None)):
            raise RuntimeError("Native Clone semantic data differ")
        prop.SetValue(info,self.no_ht_description(old[1][12]),None)
        new=self.point_value_state(copied)
        if new!=self.no_ht_expected(old,new,previous_semantic is None):
            raise RuntimeError("Native description copy changed unrelated attributes")
        if not self.semantic_equal(previous_semantic,getattr(copied,"Semantic",None)):
            raise RuntimeError("Native description copy changed semantic data")
        if self.read_edit_state(surface,index)!=old:raise RuntimeError("Native copy unexpectedly changed source")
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
            state=self.read_edit_state(source,i)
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
                    if self.read_edit_state(clone,i)!=state:raise RuntimeError("Detached point attributes differ")
                    scratch_values[i]=self.native_description_copy(clone,i,getter)
                except Exception as ex:
                    skipped[i]=unicode(ex);log(u"NO_HT SKIP {0}: {1}".format(i,ex))
            if scratch_values:
                before=dict((j,self.read_edit_state(clone,j)) for j in xrange(clone.Points.Count) if not clone.Points[j].IsRemoved)
                records=self.cleanup_states(clone);lines=self.structure_states(clone)
                patches=dict((int(k),self.patch_properties(clone.Patchs[k])) for k in clone.Patchs.Keys)
                pc=int(clone.Points.Count);sc=int(clone.StructureLines.Count)
                status,detail=self.apply_no_ht_values(clone,ctm,PointEditor(clone),scratch_values,log,True)
                if status!="APPLIED":raise RuntimeError("Detached native no_ht write failed: "+str(detail))
                ctm.Undo()
                self.verify_edit(clone,before,dict((j,v[0]) for j,v in before.items()),pc,sc)
                if self.cleanup_states(clone)!=records or self.structure_states(clone)!=lines or dict((int(k),self.patch_properties(clone.Patchs[k])) for k in clone.Patchs.Keys)!=patches:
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
            if self.read_edit_state(source,i)!=state:raise RuntimeError("Live source unexpectedly changed during native preparation")
        return values,skipped

    def apply_no_ht_values(self,source,tm,editor,values,log,detached_probe=False):
        # Independent undo group. Do not call tm.Undo() on the previous
        # geometry transaction, even if tagging fails.
        from System import Object
        if not values:return "NO_CHANGES",u""
        if tm.UpdateCount!=0 or source.IsUpdating:raise RuntimeError("Active update before no_ht")
        pc=int(source.Points.Count);sc=int(source.StructureLines.Count)
        before=dict((i,self.read_edit_state(source,i)) for i in xrange(pc) if not source.Points[i].IsRemoved)
        coords=dict((i,v[0]) for i,v in before.items())
        records=self.cleanup_states(source);structures=self.structure_states(source)
        patch_attrs=dict((int(k),self.patch_properties(source.Patchs[k])) for k in source.Patchs.Keys)
        wanted={};semantics={}
        for i,(old,raw,new) in values.items():
            if before.get(i)!=old or self.point_value_state(raw)!=new or new[0]!=old[0]:
                raise RuntimeError("Prepared no_ht value is stale")
            semantic=getattr(source.Points[i],"Semantic",None);semantics[i]=semantic
            if new!=self.no_ht_expected(old,new,semantic is None) or not self.semantic_equal(semantic,getattr(raw,"Semantic",None)):
                raise RuntimeError("Unexpected no_ht attribute change")
            wanted[i]=new[1]
        def verify(attrs):
            self.verify_edit(source,before,coords,pc,sc,attrs)
            if any(not self.semantic_equal(getattr(source.Points[i],"Semantic",None),v) for i,v in semantics.items()):
                raise RuntimeError("no_ht changed semantic data")
            if any(self.read_edit_state(source,i)[0]!=xyz for i,xyz in coords.items()):raise RuntimeError("no_ht changed exact XYZ")
            if self.cleanup_states(source)!=records or self.structure_states(source)!=structures:
                raise RuntimeError("no_ht changed mesh or structures")
            if dict((int(k),self.patch_properties(source.Patchs[k])) for k in source.Patchs.Keys)!=patch_attrs:
                raise RuntimeError("no_ht changed patch attributes")
        outer=None;committed=False;inner=False
        try:
            tm.BeginUpdate("Height Transfer no_ht")
            outer=tm.CurrentTransaction
            if tm.UpdateCount!=1 or outer is None:raise RuntimeError("No no_ht transaction")
            source.BeginUpdate();inner=True
            if tm.UpdateCount not in (1,2):raise RuntimeError("Unexpected no_ht source update depth")
            for i,(old,raw,new) in sorted(values.items()):
                n=self.undo_command_count(tm)
                editor.SetValue(i,raw)
                if self.read_edit_state(source,i)!=new or self.undo_command_count(tm)<=n:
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

    def apply_preview(self, source, rows, regen, preview_path, protect=True, clean=False, temp=False, fixed=False, approved_cleanup=None, extra_reports=(), checked_source=None):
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
            cad = self.CadView
            if not Object.ReferenceEquals(source,self.ActiveSurface):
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
                result,before,detail = self.apply_transaction(source,tm,editor,Vector3D,accepted,regen,log,protect,TriangleEditor(source) if protect else None,clean,temp,fixed,approved_cleanup,checked_source)
            else:
                result="NO_CHANGES";detail=u"Нет точек для изменения XYZ."
            if result in ("APPLIED","NO_CHANGES"):
                tag_status="NO_CHANGES"
                try:
                    values,skips=self.prepare_no_ht_values(source,[r["point"]["index"] for r in tag_rows],log)
                    tag_status,tag_detail=self.apply_no_ht_values(source,tm,editor,values,log)
                    detail+=u"\nno_ht: записано {0}; пропущено {1}; результат {2}.".format(len(values) if tag_status=="APPLIED" else 0,len(skips)+(len(values) if tag_status!="APPLIED" else 0),tag_status)
                    if skips:detail+=u" Причины в TXT."
                    if tag_detail:detail+=u" "+tag_detail
                    if tag_status=="APPLIED":detail+=(u"\nДве отдельные операции Undo: сначала no_ht, затем XYZ." if accepted else u"\nCtrl+Z отменяет маркировку no_ht.")
                    if tag_status=="UNVERIFIED":result="COMMITTED_UNVERIFIED"
                except Exception as tag_error:
                    log(u"NO_HT PREPARATION ERROR: "+unicode(tag_error))
                    detail+=u"\nno_ht не записан: "+unicode(tag_error)
                try:
                    self.select_unmoved(self.ActiveSurfaceLayer,source,[r["point"]["index"] for r in tag_rows])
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
                self.write_row(out,["Version","Result","Index","Type","Regen","ProtectPatches","AutoClean","TempBoundaries","PreserveTopology","OldX","OldY","OldZ",
                    "TargetX","TargetY","TargetZ","ActualX","ActualY","ActualZ","LockedBefore","LockedAfter",
                    "AttributesMatch","Detail","MicroCorrected","MeanTargetX","MeanTargetY","MicroDX_m","MicroDY_m","MicroShift_mm","TransferMode","SpecialAbsZLimit_m","MeanZTolerance_m","RejectedNeighbors","Include","Status","Candidates","Neighbors","OperationResult","ZoneSkipped","ActualDescription"])
                for r in rows:
                    p = r["point"]; idx = p["index"]
                    actual = (None,None,None); lock_after = None; props_match = None; actual_description=None
                    try:
                        actual,props = self.read_edit_state(source,idx)
                        lock_after = props[0]
                        actual_description=props[12]
                        if idx in before:
                            props_match = props == before[idx][1]
                    except Exception:
                        pass
                    row_result=result if r["include"] else ("ZONE_SKIPPED" if r.get("zone_skipped") else ("UNCHANGED" if r["target"] is not None else "NOT_CALCULATED"))
                    target=r["target"] if r["include"] else p["xyz"]
                    vals = ["0.0.34",row_result,idx,r["kind"],regen,protect,clean,temp,fixed]+list(p["xyz"])+list(target)+list(actual)+[
                        p["locked"],lock_after,props_match,detail]+self.micro_fields(r)+[r.get("transfer_mode"),r.get("special_abs_limit"),r.get("mean_z_tolerance"),r.get("rejected_neighbors",0),r["include"],r["status"],r["count"],r["neighbors"],result,bool(r.get("zone_skipped")),actual_description]
                    self.write_row(out,["{0:.17g}".format(v) if isinstance(v,float) else v for v in vals])
            finally:
                out.Close()
        except Exception as ex:
            csvpath = u"CSV error: "+unicode(ex)
        from System.IO import File
        calculated,not_calculated,moving,unchanged=self.plan_counts(rows)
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
        self.result_report_dialog(u"Height Transfer — результат",summary,files)

    @cmd("ht_tag_selected")
    def act_tag_selected(self,args):
        from System import Object,DateTime,Environment
        from System.IO import Path,Directory,StreamWriter
        from System.Text import UTF8Encoding
        from System.Windows.Forms import MessageBox,MessageBoxButtons,MessageBoxIcon,DialogResult
        from Topomatic.Sfc import PointEditor
        source=self.ActiveSurface;layer=self.ActiveSurfaceLayer;cad=self.CadView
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
            values,skips=self.prepare_no_ht_values(source,ids,log)
            status,reason=self.apply_no_ht_values(source,tm,PointEditor(source),values,log)
            detail=u"Записано: {0}; пропущено: {1}; уже имели no_ht: {2}. Результат: {3}.".format(len(values) if status=="APPLIED" else 0,len(skips)+(len(values) if status!="APPLIED" else 0),len(ids)-len(values)-len(skips),status)
            if reason:detail+=u"\n"+reason
            if status=="UNVERIFIED":detail+=u"\nНе сохраняйте проект до проверки."
            log(detail)
            cad.Refresh()
        except Exception as ex:
            detail=u"Ошибка записи: "+unicode(ex);log(detail)
        finally:writer.Close()
        MessageBox.Show(detail+u"\n"+path)

    @cmd("ht_tag_probe")
    def act_tag_probe(self,args):
        # Only writes to an independent, in-memory copy; never changes
        # active point metadata, flags, selection, or triangulation.
        from System import Object,Activator,Array,Environment,DateTime
        from System.IO import Directory,Path,StreamWriter,MemoryStream
        from System.Text import UTF8Encoding
        from System.Reflection import BindingFlags
        from System.Windows.Forms import MessageBox
        from Topomatic.Sfc import PointEditor
        source=self.ActiveSurface;layer=self.ActiveSurfaceLayer;cad=self.CadView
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
        old=dict((i,self.read_edit_state(source,i)) for i in selected)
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
                log(u"\nPOINT "+unicode(i));before=self.read_edit_state(clone,i)
                if before!=old[i]:log(u"DETACHED POINT DIFFERS: "+unicode(before));continue
                try:
                    raw=clone.Points[i];copied=raw.Clone()
                    original_value,original_info=ref_info(raw)
                    raw_copy,info=ref_info(copied)
                    if info is None:raise RuntimeError("GetExtensiveInformation returned null")
                    dump("Runtime extensive info",info.GetType())
                    log(u"INFO SAME REFERENCE={0}; raw clone state={1}".format(Object.ReferenceEquals(original_info,info),self.point_value_state(raw_copy)))
                    if hasattr(raw,"Semantic") and raw.HasSemantic():
                        sem=raw.Semantic;newsem=raw_copy.Semantic
                        log(u"SEMANTIC SAME REFERENCE={0}; original={1}; copy={2}".format(Object.ReferenceEquals(sem,newsem),sem,newsem))
                        if sem is not None:dump("Semantic runtime",sem.GetType())
                    if original_info is not None and Object.ReferenceEquals(original_info,info):
                        raise RuntimeError("Raw.Clone shares extensive metadata; unsafe to edit")
                    if info.GetType().IsValueType:raise RuntimeError("Extensive metadata is value type; no confirmed copy-back")
                    prop=info.GetType().GetProperty("Description");field=info.GetType().GetField("Description")
                    desc=self.no_ht_description(before[1][12])
                    if desc==before[1][12]:raise RuntimeError("Select a point without no_ht")
                    if prop is not None and prop.GetSetMethod(False) is not None:
                        prop.SetValue(info,desc,None)
                    elif field is not None and not field.IsInitOnly:
                        field.SetValue(info,desc)
                    else:raise RuntimeError("Public writable Description not found")
                    after=self.point_value_state(raw_copy)
                    log(u"CANDIDATE={0}".format(after))
                    wanted=list(before[1]);wanted[12]=desc;wanted[16]=after[1][16]
                    if after!=(before[0],tuple(wanted)):raise RuntimeError("Candidate readback differs")
                    if self.read_edit_state(clone,i)!=before:raise RuntimeError("Editing cloned metadata changed detached original")
                    # Reuse the guarded native value writer on this copy;
                    # also exercise rollback with the previously proved mesh path.
                    mesh_before=self.cleanup_states(clone);lines_before=self.structure_states(clone)
                    status,detail=self.apply_no_ht_values(clone,ctm,PointEditor(clone),{i:(before,raw_copy,after)},log,True)
                    log(u"NATIVE STATUS={0}: {1}".format(status,detail))
                    if status!="APPLIED":continue
                    ctm.Undo()
                    if self.read_edit_state(clone,i)!=before:raise RuntimeError("Detached Undo state mismatch")
                    if self.cleanup_states(clone)!=mesh_before or self.structure_states(clone)!=lines_before:raise RuntimeError("Detached Undo mesh/structures mismatch")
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
                    state=self.read_edit_state(vs,i)
                    if state!=old[i]:log(u"VIEW POINT DIFFERS: "+unicode(i));continue
                    desc=self.no_ht_description(state[1][12])
                    if desc==state[1][12]:continue
                    view_tm.BeginUpdate("HT detached wrapper probe")
                    tx=view_tm.CurrentTransaction
                    try:
                        w=SurfacePointWrapper(view_layer,i)
                        n=self.undo_command_count(view_tm)
                        log(u"VIEW WRAPPER BEFORE index={0}; description={1}".format(i,w.Description))
                        w.Description=desc
                        actual=self.read_edit_state(vs,i);after_n=self.undo_command_count(view_tm)
                        changed=[(j,state[1][j],actual[1][j]) for j in xrange(len(state[1])) if state[1][j]!=actual[1][j]]
                        log(u"VIEW WRAPPER AFTER index={0}; wrapper={1}; raw={2}; undo delta={3}; changed={4}".format(i,w.Description,actual,after_n-n,changed))
                    except Exception as ex:error("VIEW WRAPPER WRITE ERROR",ex)
                    finally:
                        if view_tm.UpdateCount==1 and Object.ReferenceEquals(view_tm.CurrentTransaction,tx):
                            tx.Undo();tx.Dispose();view_tm.EndUpdate()
                            log(u"VIEW WRAPPER UNDO index={0}; exact state restored={1}; actual={2}".format(i,self.read_edit_state(vs,i)==state,self.read_edit_state(vs,i)))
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
                unchanged=all(self.read_edit_state(source,i)==state for i,state in old.items())
                log(u"LIVE POINTS UNCHANGED={0}; SELECTION UNCHANGED={1}".format(unchanged,selected==sorted(set(int(i) for i in layer.GetSelectedPoints()))))
            except Exception as ex:error("FINAL CHECK ERROR",ex)
            writer.Close()
        MessageBox.Show(u"Диагностика завершена. Рабочая модель не редактировалась.\nОтчёт: "+path)

    @cmd("ht_edit_api")
    def act_edit_api(self, args):
        # Read-only metadata discovery. No editor instances, update loops,
        # transactions or model mutations are invoked.
        from System import AppDomain, Environment, DateTime, Object
        from System.Reflection import BindingFlags, ReflectionTypeLoadException
        from System.IO import Directory, Path, StreamWriter
        from System.Text import UTF8Encoding
        from System.Windows.Forms import MessageBox

        source = self.ActiveSurface
        layer = self.ActiveSurfaceLayer
        cad = self.CadView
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

    @cmd("ht_patch_api")
    def act_patch_api(self, args):
        # Read-only metadata discovery. No editor instances, update loops,
        # transactions or model mutations are invoked.
        from System import AppDomain, Environment, DateTime, Object
        from System.Reflection import BindingFlags, ReflectionTypeLoadException
        from System.IO import Directory, Path, StreamWriter
        from System.Text import UTF8Encoding
        from System.Windows.Forms import MessageBox

        source = self.ActiveSurface
        layer = self.ActiveSurfaceLayer
        cad = self.CadView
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

    def cleanup_states(self,source):
        states={}
        for i in xrange(source.Triangles.Count):
            t=source.Triangles[i]
            if not t.IsRemoved:states[i]=self.triangle_state(t)
        return states

    def cleanup_transaction(self,source,tm,editor,mesh,xy,selected,log):
        from System import Object
        rows,positions=self.read_patch_mesh(source)
        if rows!=mesh or positions!=xy:raise RuntimeError("Mesh changed since preview")
        real=self.cleanup_states(source)
        expected=dict((i,v) for i,v in real.items() if i not in selected)
        handles=set(int(k) for k in source.Patchs.Keys)
        attrs=dict((k,(source.Patchs[k],self.patch_properties(source.Patchs[k]))) for k in handles)
        plan=(handles,attrs,None,None,None,None)
        point_count=int(source.Points.Count); lines=int(source.StructureLines.Count)
        before=dict((i,self.read_edit_state(source,i)) for i in xrange(point_count) if not source.Points[i].IsRemoved)
        xyz_before=dict((i,v[0]) for i,v in before.items())
        def verify(target):
            # Descending removal permits compacting array indices, but no
            # change to surviving vertex order, labels or flags is accepted.
            if sorted(self.cleanup_states(source).values())!=sorted(target.values()):
                raise RuntimeError("Unexpected surviving triangle changes")
            self.verify_edit(source,before,xyz_before,point_count,lines)
            if set(i for i in xrange(source.Points.Count) if not source.Points[i].IsRemoved)!=set(before):
                raise RuntimeError("Active point membership changed")
            self.verify_patch_objects(source,plan)
        outer=None; inner=False; committed=False
        try:
            tm.BeginUpdate("Height Transfer Mesh Cleanup 0.0.34")
            outer=tm.CurrentTransaction
            if tm.UpdateCount!=1 or outer is None:raise RuntimeError("Missing outer transaction")
            source.BeginUpdate();inner=True
            if tm.UpdateCount not in (1,2):raise RuntimeError("Unexpected update depth")
            for i in sorted(selected,reverse=True):
                t=source.Triangles[i]
                if self.triangle_state(t)!=real[i]:raise RuntimeError("Triangle changed before Remove: "+str(i))
                n=self.undo_command_count(tm)
                editor.Remove(i)
                delta=self.undo_command_count(tm)-n
                log(u"MESH REMOVE index={0}, undo_delta={1}, old={2}".format(i,delta,real[i]))
                if delta<=0:raise RuntimeError("Remove did not record Undo: "+str(i))
            inner=False;source.EndUpdate()
            if tm.UpdateCount!=1 or not Object.ReferenceEquals(tm.CurrentTransaction,outer):
                raise RuntimeError("Unexpected transaction state")
            verify(expected)
            if self.undo_command_count(tm)<=0:raise RuntimeError("No undo commands")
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

    def mesh_cleanup_dialog(self,mesh,xy,pairs,angles,chosen,degenerate,allow_clean):
        from System import Array,Object
        from System.Drawing import Size
        from System.Windows.Forms import (Form,Label,Button,DialogResult,DataGridView,
            DataGridViewCheckBoxColumn,DataGridViewAutoSizeColumnsMode,DockStyle,
            FormStartPosition,FlowLayoutPanel,FlowDirection,DataGridViewColumnSortMode,
            DataGridViewDataErrorContexts)
        from Topomatic.Cad.Foundation import BoundingBox2D,Vector2D
        graph=self.conflict_graph(pairs)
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
                self.CadView.ZoomBound(BoundingBox2D(Vector2D(x0-pad,y0-pad),Vector2D(x1+pad,y1+pad)),False)
                self.CadView.Refresh()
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

    def run_mesh_check(self,allow_clean):
        from System import Object,DateTime,Environment
        from System.IO import Directory,Path,StreamWriter
        from System.Text import UTF8Encoding
        from System.Windows.Forms import (MessageBox,MessageBoxButtons,MessageBoxIcon,
            MessageBoxDefaultButton,DialogResult)
        from Topomatic.Sfc import TriangleEditor
        source=self.ActiveSurface
        if source is None:
            MessageBox.Show(u"Нет активной поверхности");return
        folder=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Desktop),"RoburHeightTransferLogs")
        Directory.CreateDirectory(folder)
        stem=Path.Combine(folder,"mesh_"+DateTime.Now.ToString("yyyyMMdd_HHmmss_fff"))
        writer=StreamWriter(stem+".txt",False,UTF8Encoding(True))
        def log(v):writer.WriteLine(unicode(v));writer.Flush()
        try:
            mesh,xy=self.read_patch_mesh(source)
            handles=set(int(k) for k in source.Patchs.Keys)
            pairs,angles,degenerate=self.mesh_conflicts(mesh,xy)
            graph=self.conflict_graph(pairs)
            chosen=set(self.recommend_cleanup(mesh,pairs,angles,handles))
            log(u"Height Transfer 0.0.34: active triangles={0}; pairs={1}; conflicting triangles={2}; suggested={3}; degenerate={4}".format(len(mesh),len(pairs),len(graph),len(chosen),len(degenerate)))
            for (i,j),kinds in sorted(pairs.items()):
                log(u"PAIR {0} {1}; types={2}; triangles={3} / {4}".format(i,j,",".join(sorted(kinds)),mesh[i],mesh[j]))
            out=StreamWriter(stem+".csv",False,UTF8Encoding(True))
            try:
                self.write_row(out,["Triangle","Patch","A","B","C","ConflictCount","MinAngle_deg","SuggestedRemove","Degenerate","Neighbours","ConflictTypes","XY"])
                for i in sorted(set(graph).union(degenerate)):
                    js=graph.get(i,set())
                    kinds=set()
                    for j in js:kinds.update(pairs[tuple(sorted((i,j)))])
                    self.write_row(out,[i,mesh[i][3]]+list(mesh[i][:3])+[len(js),angles[i],i in chosen,i in degenerate,sorted(js),",".join(sorted(kinds)),[xy[k] for k in mesh[i][:3]]])
            finally:out.Close()
            if not graph:
                MessageBox.Show(u"Пересечений с положительной площадью и рёбер с треугольниками на одной стороне: 0. Вырожденных: {0}.\n{1}.csv".format(len(degenerate),stem));return
            selected=self.mesh_cleanup_dialog(mesh,xy,pairs,angles,chosen,degenerate,allow_clean)
            if not selected:
                MessageBox.Show(u"Модель не изменена. Отчёт: "+stem+".csv");return
            remaining=self.validate_cleanup(mesh,pairs,selected,handles)
            patched=sum(1 for i in selected if mesh[i][3] in handles)
            if MessageBox.Show(u"ЭКСПЕРИМЕНТАЛЬНОЕ УДАЛЕНИЕ. Только на копии проекта.\n"
                u"Будут удалены треугольники: {0}; из них в участках: {1}.\n"
                u"После удаления может измениться геометрия границ участков или появиться пустая область.\n"
                u"Останется конфликтующих пар: {2}. Regen не вызывается. Продолжить?".format(len(selected),patched,remaining),
                u"Height Transfer Mesh",MessageBoxButtons.YesNo,MessageBoxIcon.Warning,MessageBoxDefaultButton.Button2)!=DialogResult.Yes:
                log("Cancelled");return
            cad=self.CadView;tm=cad.TransactionManager
            if not Object.ReferenceEquals(source,self.ActiveSurface) or source.Owner.ReadOnly or tm is None or not Object.ReferenceEquals(tm,source.TransactionManager) or tm.UpdateCount!=0 or source.IsUpdating:
                raise RuntimeError("Surface or transaction not available for editing")
            log(u"Confirmed removal: "+unicode(selected))
            result,detail=self.cleanup_transaction(source,tm,TriangleEditor(source),mesh,xy,selected,log)
            log(u"RESULT "+result+u": "+detail)
            suffix=u"Проверьте геометрию и Ctrl+Z перед сохранением." if result=="APPLIED" else u"Если откат не подтверждён, закройте копию без сохранения."
            MessageBox.Show(result+u"\n"+detail+u"\n"+suffix+u"\n"+stem+u".txt")
        except Exception as ex:
            log(u"ERROR: "+unicode(ex));MessageBox.Show(u"Очистка не завершена: "+unicode(ex)+u"\n"+stem+u".txt")
        finally:writer.Close()

    def structure_states(self,source):
        rows=[]
        for i in xrange(source.StructureLines.Count):
            line=source.StructureLines[i]
            rows.append((int(line.Uid),unicode(line.Description),int(line.LinearCode),int(line.AreaCode),
                int(line.Layer),int(line.LinearSign),int(line.AreaSign),unicode(line.ElevationBehaviour),
                bool(line.IsClosed),bool(line.IsSituation),bool(line.IsLimitation),int(line.Density),
                tuple((int(line[j].Index),unicode(line[j].Elevation)) for j in xrange(line.Count))))
        return rows

    def probe_structure_line(self,source,tm,edge,log):
        from System import Object
        from Topomatic.Sfc import StructureLine,StructureLineNode
        mesh,xy=self.read_patch_mesh(source)
        line_edges=self.structure_edge_index(source,True)
        if edge in line_edges:
            return "ALREADY_STRUCTURAL",u"Это ребро уже является сегментом ограничивающей линии; дублировать его нельзя."
        if edge not in self.mesh_incidence(mesh):
            return "PRECHECK_FAILED",u"В исходной модели нет указанного ребра."
        states=self.cleanup_states(source);structures=self.structure_states(source)
        line_refs=[source.StructureLines[i] for i in xrange(source.StructureLines.Count)]
        point_count=int(source.Points.Count);line_count=len(structures)
        before=dict((i,self.read_edit_state(source,i)) for i in xrange(point_count) if not source.Points[i].IsRemoved)
        coords=dict((i,v[0]) for i,v in before.items())
        handles=set(int(k) for k in source.Patchs.Keys)
        attrs=dict((k,(source.Patchs[k],self.patch_properties(source.Patchs[k]))) for k in handles)
        plan=(handles,attrs,None,None,None,None)
        def verify(extra):
            if self.cleanup_states(source)!=states:raise RuntimeError("Triangle records changed during line probe")
            self.verify_edit(source,before,coords,point_count,line_count+extra)
            if set(i for i in xrange(source.Points.Count) if not source.Points[i].IsRemoved)!=set(before):
                raise RuntimeError("Active point membership changed")
            self.verify_patch_objects(source,plan)
            now=self.structure_states(source)
            if now[:line_count]!=structures:raise RuntimeError("Original structure lines changed")
            for i,line in enumerate(line_refs):
                if not Object.ReferenceEquals(source.StructureLines[i],line):raise RuntimeError("Original line object changed")
        outer=None;opened=False
        try:
            # Construct only a detached two-node line. No new point creation.
            line=StructureLine()
            line.Description="HT_TEMP_EDGE_PROBE"
            for i in edge:line.Add(StructureLineNode(i))
            limitation=self.configure_temp_detached(line,log,True)
            if line.Count!=2 or tuple(int(line[i].Index) for i in range(2))!=edge:
                raise RuntimeError("Detached line nodes mismatch")
            log(u"EDGE PROBE detached line nodes="+unicode(edge))
            tm.BeginUpdate("Height Transfer Edge Probe 0.0.34")
            outer=tm.CurrentTransaction
            if tm.UpdateCount!=1 or outer is None:raise RuntimeError("Missing outer transaction")
            source.BeginUpdate();opened=True
            n=self.undo_command_count(tm)
            source.StructureLines.Add(line)
            delta=self.undo_command_count(tm)-n
            log(u"EDGE PROBE ADD undo_delta="+unicode(delta))
            if delta<=0:raise RuntimeError("StructureLines.Add did not record Undo")
            self.ensure_temp_attached(line,tm,limitation,log)
            opened=False;source.EndUpdate()
            if tm.UpdateCount!=1 or not Object.ReferenceEquals(tm.CurrentTransaction,outer):raise RuntimeError("Unexpected update state after Add")
            verify(1)
            added=source.StructureLines[line_count]
            if not Object.ReferenceEquals(added,line):raise RuntimeError("Added line identity mismatch")
            if tuple(int(added[j].Index) for j in xrange(added.Count))!=edge:raise RuntimeError("Added line nodes mismatch")
            self.verify_temp_line(added,(line,edge,int(line.Uid),"HT_TEMP_EDGE_PROBE",limitation),0,log,"probe after Add")
            if edge not in self.structure_edge_index(source,True):raise RuntimeError("Probe edge is not limiting")
            log(u"EDGE PROBE ADD VERIFIED limiting uid="+unicode(added.Uid))
            source.BeginUpdate();opened=True
            n=self.undo_command_count(tm)
            source.StructureLines.RemoveAt(line_count)
            delta=self.undo_command_count(tm)-n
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

    @cmd("ht_edge_probe")
    def act_edge_probe(self,args):
        from System import Object,DateTime,Environment
        from System.IO import Directory,Path,StreamWriter
        from System.Text import UTF8Encoding
        from System.Drawing import Point,Size
        from System.Windows.Forms import (Form,Label,TextBox,CheckBox,Button,DialogResult,
            FormStartPosition,MessageBox,MessageBoxButtons,MessageBoxIcon,MessageBoxDefaultButton)
        source=self.ActiveSurface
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
            mesh,xy=self.read_patch_mesh(source)
            records=self.describe_edge(mesh,xy,edge)
            links=self.structure_edge_index(source).get(edge,[])
            limiting=self.structure_edge_index(source,True).get(edge,[])
            log(u"Height Transfer 0.0.34 / EDGE "+unicode(edge))
            log(u"Edge triangles="+unicode(records));log(u"Structure lines (index, UID)="+unicode(links))
            log(u"Limiting lines (index, UID)="+unicode(limiting))
            for i in edge:log(u"Point {0}: {1}".format(i,self.read_edit_state(source,i)))
            if do_test and not limiting and records:
                if MessageBox.Show(u"Только на копии проекта. Будет испытано добавление и удаление одной структурной линии без переноса точек. Продолжить?",
                    u"Edge probe",MessageBoxButtons.YesNo,MessageBoxIcon.Warning,MessageBoxDefaultButton.Button2)!=DialogResult.Yes:return
                cad=self.CadView;tm=cad.TransactionManager
                if not Object.ReferenceEquals(source,self.ActiveSurface) or source.Owner.ReadOnly or tm is None or not Object.ReferenceEquals(tm,source.TransactionManager) or tm.UpdateCount!=0 or source.IsUpdating:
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

    @cmd("ht_mesh_check")
    def act_mesh_check(self,args):
        self.run_mesh_check(False)

    @cmd("ht_mesh_clean")
    def act_mesh_clean(self,args):
        self.run_mesh_check(True)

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
                if not self.close_xyz(self.read_edit_state(source,idx)[0],r["point"]["xyz"]):
                    raise RuntimeError("Source point changed after preview: "+str(idx))
            plan=self.capture_patch_plan(source,log,expected.keys())
            if plan is None:raise RuntimeError("No patches on source")
            mesh,xy=self.read_patch_mesh(source)
            pairs,angles,degenerate=self.mesh_conflicts(mesh,xy)
            if pairs or degenerate:raise RuntimeError("Source mesh conflicts; use ht_mesh_check")
            try:
                self.projected_topology(mesh,xy,expected,plan,log,kinds,lambda k: self.read_edit_state(source,k))
                log("RESULT PROJECTED_OK / no model writes")
            except Exception as ex:
                log(u"RESULT PROJECTED_FAILED / no model writes: "+unicode(ex))
        except Exception as ex:
            log(u"RESULT DIAGNOSTIC_FAILED / no model writes: "+unicode(ex))
        finally:
            writer.Close()
        return path

    def micro_preview(self,source,rows,log,radius=25.0,special_limit=-500.0,z_tolerance=0.1,xyz_enabled=True):
        accepted=[r for r in rows if r["include"]]
        expected=dict((r["point"]["index"],r["target"]) for r in accepted)
        kinds=dict((r["point"]["index"],r["kind"]) for r in accepted)
        for r in accepted:
            if not self.close_xyz(self.read_edit_state(source,r["point"]["index"])[0],r["point"]["xyz"]):
                raise RuntimeError("Source point changed after preview")
        log(u"TIMING READ SOURCE MESH START")
        mesh,xy=self.read_patch_mesh(source)
        log(u"TIMING READ SOURCE MESH DONE; SOURCE CONFLICT CHECK START")
        pairs,angles,degenerate=self.mesh_conflicts(mesh,xy,need_angles=False)
        log(u"TIMING SOURCE CONFLICT CHECK DONE")
        if pairs or degenerate:raise RuntimeError(u"Исходная сетка: конфликтующих пар {0}, вырожденных треугольников {1}. Сначала выполните ht_mesh_clean.".format(len(pairs),len(degenerate)))
        log(u"TIMING PATCH PLAN START")
        plan=self.capture_patch_plan(source,log,expected.keys(),(mesh,xy))
        log(u"TIMING PATCH PLAN DONE; PROJECTION START")
        frozen=set();recalculated={}
        try:
            changes,removed=self.plan_micro_corrections(mesh,xy,expected,plan,kinds,log,known_clean=True)
        except Exception as ex:
            log(u"MICRO FALLBACK TO ZONE FREEZE: "+unicode(ex))
            changes=None; removed=None
        if changes is None or removed:
            changes={}
            work=[dict(r) for r in rows]
            by_index=dict((r["point"]["index"],r) for r in work)
            for cycle in range(20):
                current=dict((r["point"]["index"],r["target"]) for r in work if r["include"])
                excluded,removed=self.freeze_problem_zones(mesh,xy,current,plan,kinds,log)
                if not excluded:break
                frozen.update(excluded)
                for k in excluded:by_index[k]["include"]=False;recalculated.pop(k,None)
                recalculated.update(self.reaverage_after_freeze(work,radius,special_limit,z_tolerance,xyz_enabled))
                log(u"ZONE REAVERAGE cycle={0}; frozen={1}; recalculated={2}".format(cycle+1,len(frozen),len(recalculated)))
            else:raise RuntimeError("Reaveraging limit reached; no model writes")
        log(u"TIMING PROJECTION DONE")
        return changes,removed,sorted(mesh[i] for i in removed),(mesh,xy),frozen,recalculated

    def parse_preview_record(self,line):
        # The plugin writes every CSV field quoted, doubled internal quotes.
        # Reject malformed records instead of guessing at coordinates.
        result=[];i=0
        while i<len(line):
            if line[i]!=u'"':raise RuntimeError("Expected quoted CSV field")
            i+=1;chars=[]
            while True:
                if i>=len(line):raise RuntimeError("Unterminated CSV field")
                c=line[i];i+=1
                if c==u'"':
                    if i<len(line) and line[i]==u'"':chars.append(c);i+=1
                    else:break
                else:chars.append(c)
            result.append(u"".join(chars))
            if i==len(line):break
            if line[i]!=u";":raise RuntimeError("Expected CSV separator")
            i+=1
            if i==len(line):raise RuntimeError("Trailing CSV separator")
        return result

    def replay_preview_targets(self,path,source):
        from System.IO import StreamReader
        reader=StreamReader(path)
        expected={};kinds={};seen=set()
        try:
            headers=self.parse_preview_record(reader.ReadLine())
            required=["Index","Type","Include","X","Y","Z","NewX","NewY","NewZ","Locked","SourceCode"]
            if len(set(headers))!=len(headers) or not set(required).issubset(headers):
                raise RuntimeError("Not a Height Transfer preview CSV")
            while not reader.EndOfStream:
                cells=self.parse_preview_record(reader.ReadLine())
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
                xyz,props=self.read_edit_state(source,k)
                if not self.close_xyz(xyz,old) or props[5] or props[0]!=(d["Locked"]=="True") or unicode(props[8])!=d["SourceCode"]:
                    raise RuntimeError("Preview does not match active source point "+str(k))
                expected[k]=pos;kinds[k]=d["Type"]
        finally:reader.Close()
        if not expected:raise RuntimeError("Preview has no included points")
        return expected,kinds

    def triangle_restore_diff(self,actual,desired):
        # Match complete active records, preserving vertex order, patch and flags.
        # Deterministic multiset comparison also handles identical records.
        buckets={}
        for i,t in sorted(desired.items()):buckets.setdefault(t,[]).append(i)
        extras=[];matched=[]
        for i,t in sorted(actual.items()):
            ids=buckets.get(t)
            if ids:ids.pop();matched.append(i)
            else:extras.append(i)
        missing=sorted(i for ids in buckets.values() for i in ids)
        return sorted(extras,reverse=True),missing,matched

    def detached_replay(self,source,expected,kinds,log):
        from System import Object,Activator
        from System.IO import MemoryStream
        from Topomatic.Sfc import PointEditor,TriangleEditor
        from Topomatic.Cad.Foundation import Vector3D
        point_count=int(source.Points.Count)
        lines=self.structure_states(source)
        before=dict((i,self.read_edit_state(source,i)) for i in xrange(point_count))
        initial=self.cleanup_states(source)
        patch_attrs=dict((int(k),self.patch_properties(source.Patchs[k])) for k in source.Patchs.Keys)
        plan=self.capture_patch_plan(source,log,expected.keys())
        if plan is None:raise RuntimeError("No source patches")
        mesh,xy=self.read_patch_mesh(source)
        pairs,angles,deg=self.mesh_conflicts(mesh,xy)
        if pairs or deg:raise RuntimeError("Original mesh contains conflicts")
        removed=self.projected_topology(mesh,xy,expected,plan,log,kinds,diagnostics=False)
        desired=dict((i,t) for i,t in initial.items() if i not in removed)
        log(u"REPLAY TARGET triangles={0}; removal={1}; points={2}".format(len(desired),removed,len(expected)))
        def check_state(surface,coords,records,exact_indices=False):
            if surface.Points.Count!=point_count:raise RuntimeError("Point count mismatch")
            for i,(old,props) in before.items():
                xyz,actual_props=self.read_edit_state(surface,i)
                if not self.close_xyz(xyz,coords.get(i,old)) or actual_props!=props:
                    raise RuntimeError("Point state mismatch at "+str(i))
            states=self.cleanup_states(surface)
            if sorted(states.values())!=sorted(records.values()) or (exact_indices and states!=records):
                raise RuntimeError("Triangle record mismatch")
            if self.structure_states(surface)!=lines:raise RuntimeError("Structure records mismatch")
            if dict((int(k),self.patch_properties(surface.Patchs[k])) for k in surface.Patchs.Keys)!=patch_attrs:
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
            clone_plan=self.capture_patch_plan(clone,log,expected.keys())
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
            actual=self.cleanup_states(clone)
            extras,missing,matched=self.triangle_restore_diff(actual,desired)
            log(u"AFTER NATIVE MOVE triangles={0}; keep={1}; remove={2}; add={3}".format(len(actual),len(matched),len(extras),len(missing)))
            log(u"DIFF REMOVE sample="+unicode(extras[:40]))
            log(u"DIFF ADD original sample="+unicode(missing[:40]))
            # First verify the point and structure state before touching triangles.
            check_state(clone,expected,actual)
            if extras or missing:
                n=self.undo_command_count(tm)
                clone.BeginUpdate();inner=True
                for i in extras:
                    if self.triangle_state(clone.Triangles[i])!=actual[i]:raise RuntimeError("Triangle changed before detached removal: "+str(i))
                    te.Remove(i)
                inner=False;clone.EndUpdate()
                surviving=dict((i,actual[i]) for i in matched)
                if sorted(self.cleanup_states(clone).values())!=sorted(surviving.values()):
                    raise RuntimeError("Detached removal modified unexpected records")
                if extras and self.undo_command_count(tm)<=n:raise RuntimeError("Removal did not record Undo")
                log("DETACHED REMOVAL VERIFIED")
                n=self.undo_command_count(tm)
                clone.BeginUpdate();inner=True
                for i in missing:
                    added=te.Add(raw[i])
                    if int(added)<0:raise RuntimeError("TriangleEditor.Add rejected original triangle "+str(i))
                inner=False;clone.EndUpdate()
                if missing and self.undo_command_count(tm)<=n:raise RuntimeError("Addition did not record Undo")
                log("DETACHED ADDITION COMPLETE")
            check_state(clone,expected,desired)
            self.verify_patch_plan(clone,clone_plan)
            final_mesh,final_xy=self.read_patch_mesh(clone)
            pairs,angles,deg=self.mesh_conflicts(final_mesh,final_xy)
            if pairs or deg or self.projected_boundary_crossings(plan[2],final_xy):
                raise RuntimeError("Conflict after detached restoration")
            log(u"DETACHED FINAL VERIFIED; triangles={0}; pairs=0; degenerate=0; boundaries preserved".format(len(final_mesh)))
            if tm.UpdateCount!=1 or not Object.ReferenceEquals(tm.CurrentTransaction,outer) or self.undo_command_count(tm)<=0:
                raise RuntimeError("Detached transaction is not undoable")
            tm.EndUpdate();opened=False
            check_state(clone,expected,desired)
            self.verify_patch_plan(clone,clone_plan)
            if not tm.CanUndo:raise RuntimeError("Detached commit cannot Undo")
            tm.Undo()
            check_state(clone,{},initial)
            self.verify_patch_plan(clone,clone_plan,True)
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
            self.verify_patch_plan(source,plan,True)
            log("ACTIVE SOURCE UNCHANGED")
        return result

    @cmd("ht_replay_probe")
    def act_replay_probe(self,args):
        from System.Windows.Forms import OpenFileDialog,DialogResult
        source=self.ActiveSurface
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

    @cmd("ht_transfer")
    def act_transfer(self, args):
        from robur import get_active_project, getpoint, initget
        from System import Object, Math, Double, OperationCanceledException
        from System.Drawing import Point, Size
        from System.Windows.Forms import (Form, Label, ComboBox, TextBox, CheckBox,
            Button, DialogResult, ComboBoxStyle, FormStartPosition, MessageBox, MessageBoxButtons, MessageBoxIcon, MessageBoxDefaultButton)
        from System.IO import Directory, Path, StreamWriter
        from System.Text import UTF8Encoding
        from System import Environment, DateTime
        project = get_active_project()
        source = self.ActiveSurface
        layer = self.ActiveSurfaceLayer
        if project is None or source is None or layer is None:
            MessageBox.Show(u"Нет активной поверхности")
            return
        selected = {}
        skipped = 0
        for obj in layer.SelectionSet:
            if obj.GetType().Name != "SurfacePointWrapper" or not Object.ReferenceEquals(obj.Surface, source):
                skipped += 1
                continue
            p = self.snapshot_point(source,obj)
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
                if p.IsDynamic and not self.is_special_z(z,special_limit):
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
                mesh,xy = self.read_patch_mesh(source)
                q = self.quarantine_plan(mesh,xy,())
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
        buckets = self.make_buckets(donor_rows,cell)
        rows = []; pending = []; ambiguous = []
        for i in sorted(selected):
            p = selected[i]
            if i in guarded:
                rows.append(self.plan_row(p,"skip",u"Защищённая неоднозначная зона сетки")); continue
            kind,status = self.classify(p,allow_locked,allow_situation,interpolate,special_limit)
            if kind == "interp":
                pending.append(p); continue
            if kind == "skip":
                rows.append(self.plan_row(p,kind,status)); continue
            hits = self.find_matches(p,buckets,cell,m,d,t,dx,dy)
            hit = None
            if len(hits) == 1:
                hit = hits[0]; status = u"Один донор"
            elif len(hits) > 1:
                ambiguous.append((p,hits)); continue
            else:
                status = u"Не найден"
            target = self.proposed_xyz(p["xyz"],hit,m,xyz_enabled,len(hits)) if hit is not None else None
            rows.append(self.mark_special_row(self.plan_row(p,kind,status,target,hit,len(hits)),special_limit))
        search_ms=calc_timer.ElapsedMilliseconds
        calc_timer.Restart()
        if ambiguous:
            averaged,unresolved=self.auto_ambiguous_rows(ambiguous,rows,25.0,special_limit,z_tolerance,xyz_enabled)
            rows.extend(averaged);rows.extend(unresolved)
            sample=u", ".join(unicode(r["point"]["index"]) for r in unresolved[:20])
            if len(unresolved)>20:sample+=u", …"
            msg=u"Точек с несколькими донорами: {0}.\nАвтоматически рассчитано: {1}.\nНе рассчитано (останутся на месте): {2}.".format(len(ambiguous),len(averaged),len(unresolved))
            if sample:msg+=u"\nИндексы: "+sample+u"\nПолный список — в итоговом просмотре и отчёте."
            if MessageBox.Show(msg,u"Неоднозначные точки",MessageBoxButtons.OKCancel,MessageBoxIcon.Warning,MessageBoxDefaultButton.Button1)!=DialogResult.OK:
                return
        calc_timer.Restart()
        anchors = self.direct_anchors(rows,special_limit,False,xyz_enabled)
        special_count = sum(1 for r in rows if r["include"] and r["hit"] is not None and self.special_anchor(r,special_limit))
        anchor_buckets = self.make_buckets(anchors,radius_i)
        interpolation = []
        for p in pending:
            shift,n,rejected = self.mean_shift_details(p["xyz"],anchor_buckets,radius_i,radius_i,z_tolerance)
            target = self.interpolation_target(p["xyz"],shift,xyz_enabled)
            status = (u"Среднее смещение XY; Z=0 сохранена" if p["xyz"][2]==0.0 else (u"Среднее смещение XYZ" if xyz_enabled else u"Среднее смещение XY; Z сохранена")) if n else u"Нет допустимых соседей"
            if rejected:status+=u" / исключено по ΔZ: "+unicode(rejected)
            r=self.plan_row(p,"interp",status,target,neighbors=n)
            r["rejected_neighbors"]=rejected
            interpolation.append(r)
        interp_ms=calc_timer.ElapsedMilliseconds
        if interpolation and not self.table_dialog(u"Интерполяционные точки",interpolation,False,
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
                    changes,removed,approved_cleanup,checked_source,frozen,recalculated=self.micro_preview(source,rows,mlog,radius_i,special_limit,z_tolerance,xyz_enabled)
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
                        r["status"]+=u" / микрокоррекция XY {0:.6f} мм".format(self.micro_fields(r)[-1])
                    mlog("APPROVED PREVIEW / no model writes")
                except Exception as ex:
                    micro_ready=False;mlog(u"FAILED / no model writes: "+unicode(ex))
                    MessageBox.Show(u"Перенос не прошёл проверку поверхности. Доступен только предварительный отчёт.\n"+unicode(ex))
                finally:mw.Close()
            for r in rows:
                r["transfer_mode"]="XYZ" if xyz_enabled else "XY"
                r["special_abs_limit"]=abs(special_limit)
                r["mean_z_tolerance"]=z_tolerance
            calculated,not_calculated,moving,unchanged=self.plan_counts(rows)
            action = self.table_dialog(u"Итоговый предварительный просмотр",rows,False,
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
                self.write_row(writer,headers)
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
                                 special_limit,self.is_special_z(old[2],special_limit),
                                 self.is_special_z(hit[4],special_limit) if hit is not None else None,
                                 hit is not None and self.special_anchor(r,special_limit),
                                 r["kind"]=="interp" and old[2]==0.0,clean,temp,fixed,micro])
                    vals.extend(self.micro_fields(r))
                    vals.extend(["XYZ" if xyz_enabled else "XY",abs(special_limit),z_tolerance,r.get("rejected_neighbors",0),bool(r.get("zone_skipped"))])
                    precise = []
                    for v in vals:
                        precise.append("{0:.17g}".format(v) if isinstance(v,float) else v)
                    self.write_row(writer,precise)
            finally:
                writer.Close()
            if action == "apply" and micro_ready:
                self.apply_preview(source,rows,regen,path,protect,clean,temp,fixed,approved_cleanup,[micro_path] if micro_path else [],checked_source)
                return
            files=[path]
            if micro_path:files.append(micro_path)
            extra=u""
            if fixed and self.can_apply(count):
                try:files.append(self.save_projection_diagnostics(source,rows,path))
                except Exception as ex:extra=u"\nОшибка диагностики проекции: "+unicode(ex)
            # The preview button already means save: go directly to the
            # destination picker instead of requiring a second Save click.
            while True:
                try:
                    paths=self.choose_report_folder(files)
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


def initialize():
    return HeightTransferModule().register("Height Transfer")
