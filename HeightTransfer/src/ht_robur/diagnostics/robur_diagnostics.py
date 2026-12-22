# -*- coding: utf-8 -*-
from System.Windows.Forms import MessageBox
from System import Environment, DateTime
from System.IO import Directory, Path, StreamWriter
from System.Text import UTF8Encoding


class RoburDiagnostics(object):

    def __init__(self, host, reports):
        self.host = host
        self.reports = reports

    def inspect_active_surface(self, args):

        surface = self.host.ActiveSurface
        layer = self.host.ActiveSurfaceLayer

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

            self.reports.write_csv_row(writer, headers)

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

                        value = self.reports.read_property_text(
                            obj, name
                        )

                        values.append(value)

                    for name in raw_fields:

                        value = self.reports.read_property_text(
                            raw, name
                        )

                        values.append(value)

                    try:

                        info = point_surface.Points.GetExtensiveInformation(
                            index
                        )

                        values.append(
                            self.reports.read_property_text(info, "Code")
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

                    self.reports.write_csv_row(writer, values)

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

    def inspect_project_surfaces(self, args):

        from robur import get_active_project
        from System.Reflection import BindingFlags

        project = get_active_project()
        surface = self.host.ActiveSurface
        layer = self.host.ActiveSurfaceLayer
        cadview = self.host.CadView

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

    def inspect_models(self, args):

        from robur import get_active_project
        from System.Reflection import BindingFlags
        from System import Environment, DateTime
        from System.IO import Path, Directory, StreamWriter
        from System.Text import UTF8Encoding
        from System.Windows.Forms import MessageBox

        project = get_active_project()
        surface = self.host.ActiveSurface
        cadview = self.host.CadView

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
