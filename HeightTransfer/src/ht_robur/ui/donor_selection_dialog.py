# -*- coding: utf-8 -*-


class DonorSelectionDialog(object):

    def __init__(self, host):
        self.host = host

    def select_donor_surface(self, args):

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
        source = self.host.ActiveSurface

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
