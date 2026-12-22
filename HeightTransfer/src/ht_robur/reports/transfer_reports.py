# -*- coding: utf-8 -*-
from System import Environment
from System.Windows.Forms import MessageBox


class TransferReports(object):

    def read_property_text(self, obj, name):
        try:
            value = getattr(obj, name)

            if value is None:
                return u""

            return unicode(value)

        except Exception:
            return u"N/A"

    def write_csv_row(self, writer, values):

        cells = []

        for value in values:

            if value is None:
                text = u""
            else:
                text = unicode(value)

            text = text.replace(u'"', u'""')
            cells.append(u'"' + text + u'"')

        writer.WriteLine(u";".join(cells))

    def micro_fields(self,r):
        base=r.get("mean_target")
        if base is None:return [False,None,None,None,None,None]
        dx=r["target"][0]-base[0];dy=r["target"][1]-base[1]
        return [True,base[0],base[1],dx,dy,(dx*dx+dy*dy)**0.5*1000]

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
