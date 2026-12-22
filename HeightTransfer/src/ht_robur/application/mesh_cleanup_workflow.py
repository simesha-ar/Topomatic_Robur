# -*- coding: utf-8 -*-


class MeshCleanupWorkflow(object):

    def __init__(self, host, topology, reports, patches, transactions, dialogs):
        self.host = host
        self.topology = topology
        self.reports = reports
        self.patches = patches
        self.transactions = transactions
        self.dialogs = dialogs

    def inspect_mesh(self,allow_clean):
        from System import Object,DateTime,Environment
        from System.IO import Directory,Path,StreamWriter
        from System.Text import UTF8Encoding
        from System.Windows.Forms import (MessageBox,MessageBoxButtons,MessageBoxIcon,
            MessageBoxDefaultButton,DialogResult)
        from Topomatic.Sfc import TriangleEditor
        source=self.host.ActiveSurface
        if source is None:
            MessageBox.Show(u"Нет активной поверхности");return
        folder=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Desktop),"RoburHeightTransferLogs")
        Directory.CreateDirectory(folder)
        stem=Path.Combine(folder,"mesh_"+DateTime.Now.ToString("yyyyMMdd_HHmmss_fff"))
        writer=StreamWriter(stem+".txt",False,UTF8Encoding(True))
        def log(v):writer.WriteLine(unicode(v));writer.Flush()
        try:
            mesh,xy=self.patches.read_patch_mesh(source)
            handles=set(int(k) for k in source.Patchs.Keys)
            pairs,angles,degenerate=self.topology.mesh_conflicts(mesh,xy)
            graph=self.topology.conflict_graph(pairs)
            chosen=set(self.topology.recommend_cleanup(mesh,pairs,angles,handles))
            log(u"Height Transfer 0.0.34: active triangles={0}; pairs={1}; conflicting triangles={2}; suggested={3}; degenerate={4}".format(len(mesh),len(pairs),len(graph),len(chosen),len(degenerate)))
            for (i,j),kinds in sorted(pairs.items()):
                log(u"PAIR {0} {1}; types={2}; triangles={3} / {4}".format(i,j,",".join(sorted(kinds)),mesh[i],mesh[j]))
            out=StreamWriter(stem+".csv",False,UTF8Encoding(True))
            try:
                self.reports.write_csv_row(out,["Triangle","Patch","A","B","C","ConflictCount","MinAngle_deg","SuggestedRemove","Degenerate","Neighbours","ConflictTypes","XY"])
                for i in sorted(set(graph).union(degenerate)):
                    js=graph.get(i,set())
                    kinds=set()
                    for j in js:kinds.update(pairs[tuple(sorted((i,j)))])
                    self.reports.write_csv_row(out,[i,mesh[i][3]]+list(mesh[i][:3])+[len(js),angles[i],i in chosen,i in degenerate,sorted(js),",".join(sorted(kinds)),[xy[k] for k in mesh[i][:3]]])
            finally:out.Close()
            if not graph:
                MessageBox.Show(u"Пересечений с положительной площадью и рёбер с треугольниками на одной стороне: 0. Вырожденных: {0}.\n{1}.csv".format(len(degenerate),stem));return
            selected=self.dialogs.show_cleanup_dialog(mesh,xy,pairs,angles,chosen,degenerate,allow_clean)
            if not selected:
                MessageBox.Show(u"Модель не изменена. Отчёт: "+stem+".csv");return
            remaining=self.topology.validate_cleanup(mesh,pairs,selected,handles)
            patched=sum(1 for i in selected if mesh[i][3] in handles)
            if MessageBox.Show(u"ЭКСПЕРИМЕНТАЛЬНОЕ УДАЛЕНИЕ. Только на копии проекта.\n"
                u"Будут удалены треугольники: {0}; из них в участках: {1}.\n"
                u"После удаления может измениться геометрия границ участков или появиться пустая область.\n"
                u"Останется конфликтующих пар: {2}. Regen не вызывается. Продолжить?".format(len(selected),patched,remaining),
                u"Height Transfer Mesh",MessageBoxButtons.YesNo,MessageBoxIcon.Warning,MessageBoxDefaultButton.Button2)!=DialogResult.Yes:
                log("Cancelled");return
            cad=self.host.CadView;tm=cad.TransactionManager
            if not Object.ReferenceEquals(source,self.host.ActiveSurface) or source.Owner.ReadOnly or tm is None or not Object.ReferenceEquals(tm,source.TransactionManager) or tm.UpdateCount!=0 or source.IsUpdating:
                raise RuntimeError("Surface or transaction not available for editing")
            log(u"Confirmed removal: "+unicode(selected))
            result,detail=self.transactions.remove_selected_triangles(source,tm,TriangleEditor(source),mesh,xy,selected,log)
            log(u"RESULT "+result+u": "+detail)
            suffix=u"Проверьте геометрию и Ctrl+Z перед сохранением." if result=="APPLIED" else u"Если откат не подтверждён, закройте копию без сохранения."
            MessageBox.Show(result+u"\n"+detail+u"\n"+suffix+u"\n"+stem+u".txt")
        except Exception as ex:
            log(u"ERROR: "+unicode(ex));MessageBox.Show(u"Очистка не завершена: "+unicode(ex)+u"\n"+stem+u".txt")
        finally:writer.Close()
