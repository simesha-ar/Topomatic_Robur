"""Model-free test doubles. These do not simulate actual Robur geometry."""
import ast
import math
import pathlib
import sys
import types
import unittest

path = pathlib.Path(__file__).resolve().parents[1] / 'src' / 'height_transfer.py'
tree = ast.parse(path.read_text(encoding='utf-8'))
cls = next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='HeightTransferModule')
cls.bases = []
names = {'read_edit_state','close_xyz','verify_edit','apply_transaction','can_apply','cleanup_transaction','cleanup_states','triangle_state','read_patch_mesh','patch_properties','verify_patch_objects','undo_command_count','remove_transfer_conflicts','mesh_conflicts','mesh_incidence','cross_xy','min_triangle_angle','positive_overlap','conflict_graph','boundary_support','choose_transfer_cleanup','mesh_edges','restore_labels','patch_boundaries','validate_cleanup','structure_states','structure_edge_index','probe_structure_line','boundary_paths','verify_original_structures','add_temp_boundaries','verify_temp_lines','remove_temp_boundaries','verify_patch_plan','filter_quarantine','triangle_key','temp_line_state','verify_temp_line','configure_temp_detached','ensure_temp_attached','point_value_state','make_point_vertex','write_point_value','projected_topology','projected_boundary_crossings','projection_interpolated_candidates','log_projection_witnesses','missing_boundary_sides','describe_edge','restore_fixed_mesh','verify_fixed_mesh','triangle_restore_diff','capture_patch_plan','quarantine_plan','detect_mesh_issues','copy_report_bundle','no_ht_description','select_unmoved','apply_no_ht_values','semantic_equal','no_ht_expected'}
cls.body = [m for m in cls.body if isinstance(m,ast.FunctionDef) and m.name in names]
ns = {'unicode':str,'xrange':range}
exec(compile(ast.fix_missing_locations(ast.Module(body=[cls],type_ignores=[])),str(path),'exec'),ns)
h = ns['HeightTransferModule']()
sys.modules['System'] = types.SimpleNamespace(Object=types.SimpleNamespace(ReferenceEquals=lambda a,b:a is b),Math=types.SimpleNamespace(Atan2=math.atan2,PI=math.pi))

class Vec:
    def __init__(self,x,y,z): self.X,self.Y,self.Z=x,y,z
class Raw:
    def __init__(self,locked=False):
        self.Vertex=Vec(0,0,100)
        self.IsLocked=locked
        for k in ('IsDynamic','IsExtended','IsSituation','IsProxy','IsRemoved','IsUnconnected','IsDrawLeader','HasExtensiveInformation'):
            setattr(self,k,False)
        self.Code=0; self.Layer=0; self.Sign=0
        self.Number=self.Description=self.ExplorationCode=''
        self.Rotation=0.; self.Scale=1.
    def HasSemantic(self): return False
class Points(list):
    Count=property(len)
class Tx:
    def __init__(self,name): self.Caption=name; self.commands=[]
    def GetAllCommands(self): return self.commands
    def Undo(self):
        for fn in reversed(self.commands): fn()
    def Dispose(self): self.commands=[]
class TM:
    def __init__(self): self.stack=[]; self.history=[]
    UpdateCount=property(lambda self: len(self.stack))
    CurrentTransaction=property(lambda self:self.stack[-1] if self.stack else None)
    CanUndo=property(lambda self: bool(self.history))
    def BeginUpdate(self,name='nested'): self.stack.append(Tx(name))
    def EndUpdate(self):
        t=self.stack.pop()
        if self.stack: self.stack[-1].commands.extend(t.commands)
        elif t.commands: self.history.append(t)
    def GetUndoHistory(self):return reversed(self.history)
class Surface:
    def __init__(self,tm,nested=True):
        self.Points=Points([Raw(),Raw(True),Raw()])
        self.tm=tm;self.nested=nested
        self.StructureLines=Points([object()])
        self.regen_count=0
    def BeginUpdate(self):
        if self.nested:self.tm.BeginUpdate()
    def EndUpdate(self):
        if self.nested:self.tm.EndUpdate()
    def Regen(self): self.regen_count+=1
class Editor:
    def __init__(self,s,fail=None,ignore=None,unrecorded=False,change_lock=False):
        self.s=s; self.fail=fail; self.ignore=ignore
        self.unrecorded=unrecorded; self.change_lock=change_lock
    def SetVertex(self,i,v):
        if self.fail==i:raise RuntimeError('injected')
        if self.ignore==i:return
        p=self.s.Points[i]; old=p.Vertex; lock=p.IsLocked
        def undo():p.Vertex=old;p.IsLocked=lock
        if not self.unrecorded:self.s.tm.CurrentTransaction.commands.append(undo)
        p.Vertex=v
        if self.change_lock:p.IsLocked=False
def row(i,locked=False,kind='ordinary'):
    return {'point':{'index':i,'xyz':(0,0,100),'locked':locked,'dynamic':False,'extended':False,
        'situation':False,'proxy':False,'removed':False,'code':'0'},'kind':kind,'target':(0.02,0.01,99.98)}

class Tri:
    def __init__(self,a,b,c,p=0):
        self.A,self.B,self.C,self.Patch=a,b,c,p
        self.IsRemoved=False;self.Flags=0
class Patches(dict):
    Keys=property(lambda self:self.keys())
class FixedPointTests(unittest.TestCase):
    def test_typed_copy_does_not_change_original(self):
        raw=Raw(True);target=Vec(2,3,4)
        value=h.make_point_vertex(raw,target)
        self.assertEqual(raw.Vertex.Z,100)
        self.assertEqual(h.point_value_state(value),((2,3,4),h.point_value_state(raw)[1]))
    def test_native_value_write_and_undo(self):
        tm=TM();s=Surface(tm);tm.BeginUpdate("fixed")
        old=h.read_edit_state(s,1)
        class E:
            def SetValue(self,i,v):
                raw=s.Points[i];tm.CurrentTransaction.commands.append(lambda:s.Points.__setitem__(i,raw));s.Points[i]=v
        h.write_point_value(s,tm,E(),1,Vec(2,3,4),(2,3,4),old,lambda v:None)
        self.assertEqual(h.read_edit_state(s,1),((2,3,4),old[1]))
        tm.EndUpdate();tm.history[-1].Undo()
        self.assertEqual(h.read_edit_state(s,1),old)
    def test_untracked_value_write_refused(self):
        tm=TM();s=Surface(tm);tm.BeginUpdate("fixed")
        class E:
            def SetValue(self,i,v):s.Points[i]=v
        with self.assertRaisesRegex(RuntimeError,"did not record Undo"):
            h.write_point_value(s,tm,E(),0,Vec(2,3,4),(2,3,4),h.read_edit_state(s,0),lambda v:None)

class TempLineVerificationTests(unittest.TestCase):
    class Line(Points):
        def __init__(self,nodes=(4,7379,7),uid=3738,marker="HT_TEMP_BOUNDARY_0"):
            super().__init__(types.SimpleNamespace(Index=i) for i in nodes)
            self.Uid=uid;self.Description=marker
            self.IsClosed=self.IsSituation=self.IsLimitation=False
    def setUp(self):
        self.line=self.Line();self.record=(self.line,(4,7379,7),3738,"HT_TEMP_BOUNDARY_0",False)
        self.logs=[]
    def check_line(self,actual):
        h.verify_temp_line(actual,self.record,0,self.logs.append,"test")
    def test_exact(self):
        self.check_line(self.line)
    def test_reversed(self):
        self.line.reverse()
        self.check_line(self.line)
        self.assertTrue(any("TEMP NORMALIZED" in x for x in self.logs))
    def test_rewrapped_same_uid_and_marker(self):
        self.check_line(self.Line())
    def test_wrong_connectivity_rejected(self):
        with self.assertRaisesRegex(RuntimeError,"Nodes"):
            self.check_line(self.Line((4,7,7379)))
    def test_uid_and_marker_rejected(self):
        with self.assertRaisesRegex(RuntimeError,"UID"):
            self.check_line(self.Line(uid=999))
        with self.assertRaisesRegex(RuntimeError,"Description"):
            self.check_line(self.Line(marker="original"))
    def test_flags_rejected_and_logged(self):
        for flag in ("IsClosed","IsSituation","IsLimitation"):
            line=self.Line();setattr(line,flag,True)
            with self.assertRaisesRegex(RuntimeError,flag):
                self.check_line(line)
            self.assertIn(flag,self.logs[-1])

    def test_complementary_flags_set_situation_last(self):
        class Coupled(self.Line):
            @property
            def IsSituation(self):return self.situation
            @IsSituation.setter
            def IsSituation(self,v):self.situation=bool(v)
            @property
            def IsLimitation(self):return not self.situation
            @IsLimitation.setter
            def IsLimitation(self,v):self.situation=not bool(v)
        line=Coupled()
        self.assertTrue(line.IsSituation)
        limitation=h.configure_temp_detached(line,self.logs.append,True)
        self.assertTrue(limitation)
        self.assertFalse(line.IsSituation)
        h.verify_temp_line(line,(line,(4,7379,7),3738,"HT_TEMP_BOUNDARY_0",True),0,self.logs.append,"test")
    def test_independent_flags(self):
        self.assertFalse(h.configure_temp_detached(self.line,self.logs.append,True))
        self.assertFalse(self.line.IsSituation)
    def test_situation_lines_do_not_cover_boundary(self):
        situ=self.Line();situ.IsSituation=True
        surface=types.SimpleNamespace(StructureLines=Points([situ]))
        self.assertIn((4,7379),h.structure_edge_index(surface))
        self.assertNotIn((4,7379),h.structure_edge_index(surface,True))
    def test_attached_situation_refused_without_undo(self):
        tm=TM();tm.BeginUpdate("outer")
        self.line.IsSituation=True
        with self.assertRaisesRegex(RuntimeError,"did not record Undo"):
            h.ensure_temp_attached(self.line,tm,False,self.logs.append)

class CleanupTests(unittest.TestCase):
    def setup_mesh(self):
        tm=TM();s=Surface(tm);s.Points.append(Raw())
        for p,(x,y) in zip(s.Points,[(0,0),(2,0),(0,2),(0,.1)]):
            p.Vertex=Vec(x,y,100)
        s.Triangles=Points([Tri(0,1,2),Tri(0,1,3)])
        s.Patchs=Patches()
        return s,tm
    def test_remove_single_undo(self):
        s,tm=self.setup_mesh()
        class E:
            def Remove(self,i):
                t=s.Triangles[i]
                tm.CurrentTransaction.commands.append(lambda:setattr(t,"IsRemoved",False))
                t.IsRemoved=True
        mesh,xy=h.read_patch_mesh(s)
        result,detail=h.cleanup_transaction(s,tm,E(),mesh,xy,[1],lambda v:None)
        self.assertEqual(result,"APPLIED",detail)
        self.assertEqual(len(tm.history),1);self.assertEqual(s.regen_count,0)
        self.assertTrue(s.Triangles[1].IsRemoved)
        tm.history[-1].Undo()
        self.assertFalse(s.Triangles[1].IsRemoved)
    def test_transfer_cleanup_shares_outer_undo(self):
        s,tm=self.setup_mesh()
        patch=types.SimpleNamespace(Code=0,Flags=0,Layer=0,Sign=0,Density=0,Color=0)
        s.Patchs[7]=patch
        s.Triangles[0].Patch=7
        old,xy=h.read_patch_mesh(s)
        original={0:old[0]}
        barriers=h.patch_boundaries(original,h.mesh_edges(original,xy),{7})
        plan=({7},{7:(patch,h.patch_properties(patch))},barriers,0,original,(set(),))
        class E:
            def Remove(self,i):
                t=s.Triangles[i]
                tm.CurrentTransaction.commands.append(lambda:setattr(t,"IsRemoved",False))
                t.IsRemoved=True
        tm.BeginUpdate("outer")
        # Simulate previous point writes recorded in the same outer transaction.
        p=s.Points[0];old_z=p.Vertex.Z
        tm.CurrentTransaction.commands.append(lambda:setattr(p.Vertex,"Z",old_z))
        p.Vertex.Z=99
        removed=h.remove_transfer_conflicts(s,tm,E(),plan,lambda v:None)
        self.assertEqual(removed,1)
        self.assertEqual(tm.UpdateCount,1)
        self.assertEqual(len(tm.history),0)
        tm.EndUpdate()
        self.assertEqual(len(tm.history),1)
        tm.history[-1].Undo()
        self.assertFalse(s.Triangles[1].IsRemoved)
        self.assertEqual(p.Vertex.Z,100)
    def test_structure_line_roundtrip_mock(self):
        s,tm=self.setup_mesh()
        class Node:
            def __init__(self,index):self.Index=index;self.Elevation=0
        class Line(Points):
            def __init__(self):
                super().__init__()
                self.Uid=11;self.Description="";self.LinearCode=self.AreaCode=self.Layer=0
                self.LinearSign=self.AreaSign=self.Density=0
                self.ElevationBehaviour=0;self.IsClosed=self.IsSituation=self.IsLimitation=False
            def Add(self,node):self.append(node)
        class Lines(Points):
            def Add(self,line):
                tm.CurrentTransaction.commands.append(lambda:self.pop())
                line.Uid=11+len(self)
                self.append(line)
            def RemoveAt(self,i):
                old=self.pop(i)
                tm.CurrentTransaction.commands.append(lambda:self.insert(i,old))
        s.StructureLines=Lines()
        old=sys.modules.get("Topomatic.Sfc")
        sys.modules["Topomatic.Sfc"]=types.SimpleNamespace(StructureLine=Line,StructureLineNode=Node)
        try:
            result,detail=h.probe_structure_line(s,tm,(0,1),lambda v:None)
            self.assertEqual(result,"PROBE_OK",detail)
            self.assertEqual(len(s.StructureLines),0)
            self.assertEqual(tm.UpdateCount,0)
            self.assertEqual(len(tm.history),0)
            line=Line();line.Add(Node(0));line.Add(Node(1));s.StructureLines.append(line)
            self.assertEqual(h.structure_edge_index(s),{(0,1):[(0,11)]})
            result,detail=h.probe_structure_line(s,tm,(0,1),lambda v:None)
            self.assertEqual(result,"ALREADY_STRUCTURAL")
            # One original line already covers an edge; the rest of the
            # patch boundary must be covered, then removed in the same Undo.
            s.Triangles[1].IsRemoved=True
            patch=types.SimpleNamespace(Code=0,Flags=0,Layer=0,Sign=0,Density=0,Color=0)
            s.Patchs[7]=patch;s.Triangles[0].Patch=7
            mesh,xy=h.read_patch_mesh(s)
            barriers=h.patch_boundaries(mesh,h.mesh_edges(mesh,xy),{7})
            plan=({7},{7:(patch,h.patch_properties(patch))},barriers,0,mesh,(set(),))
            states=h.structure_states(s);refs=[line]
            tm.BeginUpdate("outer")
            created=h.add_temp_boundaries(s,tm,plan,lambda v:None,states,refs)
            self.assertEqual(len(created),1)
            self.assertEqual(set(h.structure_edge_index(s)),set(barriers))
            self.assertEqual(len(s.StructureLines),2)
            h.remove_temp_boundaries(s,tm,plan,lambda v:None,states,refs,created)
            self.assertEqual(h.structure_states(s),states)
            self.assertIs(s.StructureLines[0],line)
            tm.EndUpdate()
            self.assertEqual(len(tm.history),1)
            tm.history[-1].Undo()
            self.assertEqual(h.structure_states(s),states)

        finally:
            if old is None:sys.modules.pop("Topomatic.Sfc",None)
            else:sys.modules["Topomatic.Sfc"]=old

    def test_untracked_remove_unverified(self):
        s,tm=self.setup_mesh()
        class E:
            def Remove(self,i):s.Triangles[i].IsRemoved=True
        mesh,xy=h.read_patch_mesh(s)
        result,detail=h.cleanup_transaction(s,tm,E(),mesh,xy,[1],lambda v:None)
        self.assertEqual(result,"ROLLBACK_UNVERIFIED",detail)
    def test_unexpected_changes_roll_back(self):
        s,tm=self.setup_mesh()
        class E:
            def Remove(self,i):
                t=s.Triangles[i];other=s.Triangles[0]
                def undo():t.IsRemoved=False;other.Patch=0
                tm.CurrentTransaction.commands.append(undo)
                t.IsRemoved=True;other.Patch=42
        mesh,xy=h.read_patch_mesh(s)
        result,detail=h.cleanup_transaction(s,tm,E(),mesh,xy,[1],lambda v:None)
        self.assertEqual(result,"ROLLED_BACK",detail)
        self.assertFalse(s.Triangles[1].IsRemoved);self.assertEqual(s.Triangles[0].Patch,0)

class FixedRestoreTests(unittest.TestCase):
    def setup_case(self):
        ht=ns['HeightTransferModule'](); tm=TM();s=Surface(tm)
        s.StructureLines=Points([])
        for p,(x,y) in zip(s.Points,[(0,0),(2,0),(0,2)]):p.Vertex=Vec(x,y,100)
        t=Tri(0,1,2,7);s.Triangles=Points([t])
        patch=types.SimpleNamespace(Code=3,Flags=0,Layer=0,Sign=0,Density=0,Color=0)
        s.Patchs=Patches({7:patch})
        original,xy=ht.read_patch_mesh(s)
        barriers=ht.patch_boundaries(original,ht.mesh_edges(original,xy),{7})
        plan=({7},{7:(patch,ht.patch_properties(patch))},barriers,0,original,(set(),))
        ht.capture_patch_plan=lambda *args:plan
        ht.probe_patch_value=lambda *args:None
        ht.log_boundary_diagnostics=lambda *args:None
        class PE(Editor):
            def SetVertex(self,i,v):
                super().SetVertex(i,v)
                old=s.Triangles[0]
                tm.CurrentTransaction.commands.append(lambda:s.Triangles.__setitem__(0,old))
                s.Triangles[0]=Tri(0,1,2,0)
        class TE:
            fail=False
            no_undo=False
            def Remove(self,i):
                t=s.Triangles[i]
                tm.CurrentTransaction.commands.append(lambda:setattr(t,"IsRemoved",False))
                t.IsRemoved=True
            def Add(self,t):
                if self.fail:return -1
                if not self.no_undo:tm.CurrentTransaction.commands.append(lambda:s.Triangles.pop())
                s.Triangles.append(t);return len(s.Triangles)-1
        return ht,s,tm,PE(s),TE()
    def test_apply_restores_and_single_undo(self):
        ht,s,tm,pe,te=self.setup_case();old=ht.cleanup_states(s)
        result,before,detail=ht.apply_transaction(s,tm,pe,Vec,[row(0)],False,lambda v:None,True,te,True,False,True,[])
        self.assertEqual(result,"APPLIED",detail)
        self.assertEqual(sorted(ht.cleanup_states(s).values()),sorted(old.values()))
        self.assertEqual(ht.read_edit_state(s,0)[0],row(0)["target"])
        self.assertEqual(len(tm.history),1)
        self.assertEqual(s.regen_count,0)
        tm.history[-1].Undo()
        self.assertEqual(ht.cleanup_states(s),old)
        self.assertEqual(ht.read_edit_state(s,0)[0],(0,0,100))
    def test_add_error_rolls_back_whole_batch(self):
        ht,s,tm,pe,te=self.setup_case();old=ht.cleanup_states(s);te.fail=True
        result,before,detail=ht.apply_transaction(s,tm,pe,Vec,[row(0)],False,lambda v:None,True,te,True,False,True,[])
        self.assertEqual(result,"ROLLED_BACK",detail)
        self.assertEqual(ht.cleanup_states(s),old)
        self.assertEqual(ht.read_edit_state(s,0)[0],(0,0,100))
        self.assertEqual(tm.UpdateCount,0)
    def test_untracked_add_not_reported_success(self):
        ht,s,tm,pe,te=self.setup_case();te.no_undo=True
        result,before,detail=ht.apply_transaction(s,tm,pe,Vec,[row(0)],False,lambda v:None,True,te,True,False,True,[])
        self.assertEqual(result,"ROLLBACK_UNVERIFIED",detail)
    def test_restore_plan_changed_before_writing(self):
        ht,s,tm,pe,te=self.setup_case();old=ht.cleanup_states(s)
        result,before,detail=ht.apply_transaction(s,tm,pe,Vec,[row(0)],False,lambda v:None,True,te,True,False,True,[(0,1,2,7)])
        self.assertEqual(result,"PRECHECK_FAILED",detail)
        self.assertEqual(ht.cleanup_states(s),old)
        self.assertEqual(ht.read_edit_state(s,0)[0],(0,0,100))

class UnassignedSurfaceTests(unittest.TestCase):
    def test_plan_without_patches(self):
        ht=ns['HeightTransferModule']();tm=TM();s=Surface(tm);s.Patchs=Patches()
        for p,(x,y) in zip(s.Points,[(0,0),(2,0),(0,2)]):p.Vertex=Vec(x,y,100)
        s.Triangles=Points([Tri(0,1,2,0)])
        plan=ht.capture_patch_plan(s,lambda v:None)
        self.assertEqual(plan[0],set())
        self.assertEqual(plan[2],{})
        self.assertEqual(plan[3],0)
        mesh,xy=ht.read_patch_mesh(s)
        self.assertEqual(ht.projected_topology(mesh,xy,{0:(.01,.01,100)},plan,lambda v:None),[])
    def test_xy_only_apply_guard(self):
        ht=ns['HeightTransferModule']();tm=TM();s=Surface(tm)
        r=row(0);r["transfer_mode"]="XY"
        with self.assertRaisesRegex(RuntimeError,"XY-only"):
            ht.apply_transaction(s,tm,Editor(s),Vec,[r],False,lambda v:None)
        self.assertEqual(tm.UpdateCount,0)
        self.assertEqual(ht.read_edit_state(s,0)[0],(0,0,100))

class ReportExportTests(unittest.TestCase):
    def setUp(self):
        import tempfile,shutil,os
        self.temp=tempfile.TemporaryDirectory()
        self.base=pathlib.Path(self.temp.name);self.dest=self.base/"out";self.dest.mkdir()
        self.a=self.base/"a.csv";self.b=self.base/"b.txt"
        self.a.write_text("csv");self.b.write_text("txt")
        self.orig=sys.modules.get("System.IO")
        def copy(src,dst,over):
            if not over and pathlib.Path(dst).exists():raise FileExistsError(dst)
            shutil.copyfile(src,dst)
        sys.modules["System.IO"]=types.SimpleNamespace(
            File=types.SimpleNamespace(Exists=lambda p:pathlib.Path(p).is_file(),Copy=copy),
            Path=types.SimpleNamespace(GetFileName=lambda p:os.path.basename(p),Combine=os.path.join))
    def tearDown(self):
        if self.orig is None:sys.modules.pop("System.IO",None)
        else:sys.modules["System.IO"]=self.orig
        self.temp.cleanup()
    def test_copy_reports(self):
        result=h.copy_report_bundle([str(self.a),str(self.b)],str(self.dest))
        self.assertEqual(len(result),2)
        self.assertEqual((self.dest/"a.csv").read_text(),"csv")
        self.assertEqual((self.dest/"b.txt").read_text(),"txt")
    def test_no_overwrite_preflight(self):
        (self.dest/"b.txt").write_text("existing")
        with self.assertRaises(RuntimeError):h.copy_report_bundle([str(self.a),str(self.b)],str(self.dest))
        self.assertFalse((self.dest/"a.csv").exists())
        self.assertEqual((self.dest/"b.txt").read_text(),"existing")
    def test_missing_source_preflight(self):
        with self.assertRaises(RuntimeError):h.copy_report_bundle([str(self.a),str(self.base/"missing")],str(self.dest))
        self.assertEqual(list(self.dest.iterdir()),[])

class ApplyTests(unittest.TestCase):
    def run_apply(self,rows,regen=False,nested=True,**kw):
        tm=TM();s=Surface(tm,nested);e=Editor(s,**kw)
        result,before,detail=h.apply_transaction(s,tm,e,Vec,rows,regen,lambda x:None)
        return result,s,tm
    def test_apply_count(self):
        for count in (1,10,11,305,100000):
            self.assertTrue(h.can_apply(count))
        self.assertFalse(h.can_apply(0))

    def test_large_batch_single_undo_mock(self):
        tm=TM(); s=Surface(tm); s.Points=Points([Raw(i%2==0) for i in range(305)])
        rows=[row(i,i%2==0) for i in range(305)]
        result,before,detail=h.apply_transaction(s,tm,Editor(s),Vec,rows,False,lambda x:None)
        self.assertEqual(result,'APPLIED',detail)
        self.assertEqual(len(tm.history),1)
        self.assertTrue(all(p.Vertex.X==0.02 and p.IsLocked==(i%2==0) for i,p in enumerate(s.Points)))
        tm.history[-1].Undo()
        self.assertTrue(all(p.Vertex.X==0 and p.Vertex.Z==100 and p.IsLocked==(i%2==0) for i,p in enumerate(s.Points)))

    def test_apply_and_single_undo(self):
        result,s,tm=self.run_apply([row(0),row(1,True)])
        self.assertEqual(result,'APPLIED')
        self.assertEqual(s.Points[1].Vertex.X,.02)
        self.assertTrue(s.Points[1].IsLocked)
        self.assertEqual(len(tm.history),1)
        self.assertEqual(tm.UpdateCount,0)
        self.assertEqual(s.regen_count,0)
        tm.history[-1].Undo()
        self.assertEqual(s.Points[1].Vertex.Z,100)
        self.assertTrue(s.Points[1].IsLocked)
    def test_non_nested_update_and_regen(self):
        result,s,tm=self.run_apply([row(0)],regen=True,nested=False)
        self.assertEqual(result,'APPLIED');self.assertEqual(s.regen_count,1)
    def test_partial_error_rolls_back(self):
        result,s,tm=self.run_apply([row(0),row(1,True)],fail=1)
        self.assertEqual(result,'ROLLED_BACK')
        self.assertEqual(s.Points[0].Vertex.X,0)
        self.assertEqual(len(tm.history),0);self.assertEqual(tm.UpdateCount,0)
    def test_locked_refusal_rolls_back(self):
        result,s,tm=self.run_apply([row(0),row(1,True)],ignore=1)
        self.assertEqual(result,'ROLLED_BACK');self.assertEqual(s.Points[0].Vertex.X,0)
    def test_lock_changed_rolls_back(self):
        result,s,tm=self.run_apply([row(1,True)],change_lock=True)
        self.assertEqual(result,'ROLLED_BACK');self.assertTrue(s.Points[1].IsLocked)
    def test_unrecorded_mutation_not_reported_as_success(self):
        result,s,tm=self.run_apply([row(0)],unrecorded=True)
        self.assertEqual(result,'ROLLBACK_UNVERIFIED')
    def test_stale_preview_refused(self):
        tm=TM();s=Surface(tm);s.Points[0].Vertex.X=.01
        with self.assertRaises(RuntimeError):
            h.apply_transaction(s,tm,Editor(s),Vec,[row(0)],False,lambda x:None)
        self.assertEqual(tm.UpdateCount,0)

if __name__=='__main__':unittest.main(verbosity=2)

class NoHTTests(FixedRestoreTests):
    def test_exact_projection_fast_verification_and_undo(self):
        ht,s,tm,pe,te=self.setup_case();logs=[];snap=ht.read_patch_mesh(s)
        result,before,detail=ht.apply_transaction(s,tm,pe,Vec,[row(0)],False,logs.append,True,te,True,False,True,[],snap)
        self.assertEqual(result,"APPLIED",detail)
        self.assertEqual(sum("FINAL GEOMETRY EXACT MATCH" in x for x in logs),2)
        self.assertTrue(any("SOURCE GEOMETRY EXACT MATCH" in x for x in logs))
        tm.history[-1].Undo()
        self.assertEqual(ht.read_patch_mesh(s),snap)
    def test_final_geometry_mismatch_runs_full_check(self):
        ht,s,tm,pe,te=self.setup_case();logs=[];mesh,xy=ht.read_patch_mesh(s)
        bad=dict(xy);bad[0]=(0.000001,0.)
        ht.verify_fixed_mesh(s,ht.cleanup_states(s),ht.capture_patch_plan(s,logs.append),(mesh,xy),(sorted(mesh.values()),bad),logs.append)
        self.assertTrue(any("FULL CHECK" in x for x in logs))
    def test_no_ht_separate_undo(self):
        import copy
        ht,s,tm,pe,te=self.setup_case();s.IsUpdating=False
        s.Points[1].Description="existing"
        old=ht.read_edit_state(s,1)
        result,before,detail=ht.apply_transaction(s,tm,pe,Vec,[row(0)],False,lambda v:None,True,te,True,False,True,[])
        self.assertEqual(result,"APPLIED",detail)
        new=copy.copy(s.Points[1]);new.Description="no_ht existing"
        class E:
            def SetValue(self,i,v):
                raw=s.Points[i];tm.CurrentTransaction.commands.append(lambda:s.Points.__setitem__(i,raw));s.Points[i]=v
        status,detail=ht.apply_no_ht_values(s,tm,E(),{1:(old,new,ht.point_value_state(new))},lambda v:None)
        self.assertEqual(status,"APPLIED",detail)
        self.assertEqual(s.Points[1].Description,"no_ht existing")
        self.assertEqual(len(tm.history),2)
        tm.history[-1].Undo()
        self.assertEqual(ht.read_edit_state(s,1),old)
        self.assertEqual(ht.read_edit_state(s,0)[0],row(0)["target"])
        tm.history[0].Undo()
        self.assertEqual(ht.read_edit_state(s,0)[0],(0,0,100))
    def test_failed_tag_does_not_undo_coordinates(self):
        import copy
        ht,s,tm,pe,te=self.setup_case();s.IsUpdating=False
        result,before,detail=ht.apply_transaction(s,tm,pe,Vec,[row(0)],False,lambda v:None,True,te,True,False,True,[])
        self.assertEqual(result,"APPLIED",detail)
        old=ht.read_edit_state(s,1);new=copy.copy(s.Points[1]);new.Description="no_ht"
        class E:
            def SetValue(self,i,v):raise RuntimeError("tag error")
        status,detail=ht.apply_no_ht_values(s,tm,E(),{1:(old,new,ht.point_value_state(new))},lambda v:None)
        self.assertEqual(status,"ROLLED_BACK",detail)
        self.assertEqual(ht.read_edit_state(s,1),old)
        self.assertEqual(ht.read_edit_state(s,0)[0],row(0)["target"])
        self.assertEqual(len(tm.history),1)

    def test_description_metadata_allocation_preserves_other_attributes(self):
        ht,s,tm,pe,te=self.setup_case();s.IsUpdating=False
        import copy
        old=ht.read_edit_state(s,1);new=copy.copy(s.Points[1]);new.Description="no_ht"
        new.HasExtensiveInformation=True;new.HasSemantic=lambda: True
        class E:
            def SetValue(self,i,v):
                raw=s.Points[i];tm.CurrentTransaction.commands.append(lambda:s.Points.__setitem__(i,raw));s.Points[i]=v
        status,detail=ht.apply_no_ht_values(s,tm,E(),{1:(old,new,ht.point_value_state(new))},lambda v:None)
        self.assertEqual(status,"APPLIED",detail)
        self.assertTrue(s.Points[1].IsLocked)
        self.assertEqual(s.Points[1].Description,"no_ht")
        tm.history[-1].Undo()
        self.assertEqual(ht.read_edit_state(s,1),old)

    def test_native_selection_replaces_only_point_selection(self):
        ht,s,tm,pe,te=self.setup_case()
        class SS:
            def __init__(self):self.points={0,2};self.depth=0
            def BeginSelect(self):self.depth+=1
            def EndSelect(self):self.depth-=1
            def ClearSelectedPoints(self):self.points.clear()
            def SelectPoint(self,i,on):
                if on:self.points.add(i)
        ss=SS();layer=types.SimpleNamespace(SelectionSet=ss,GetSelectedPoints=lambda:list(ss.points))
        ht.select_unmoved(layer,s,[1])
        self.assertEqual(ss.points,{1})
        self.assertEqual(ss.depth,0)
    def test_native_selection_restores_on_failure(self):
        ht,s,tm,pe,te=self.setup_case()
        class SS:
            def __init__(self):self.points={0,2}
            def BeginSelect(self):pass
            def EndSelect(self):pass
            def ClearSelectedPoints(self):self.points.clear()
            def SelectPoint(self,i,on):
                if i==1:raise RuntimeError("selection failure")
                if on:self.points.add(i)
        ss=SS();layer=types.SimpleNamespace(SelectionSet=ss,GetSelectedPoints=lambda:list(ss.points))
        with self.assertRaises(RuntimeError):ht.select_unmoved(layer,s,[1])
        self.assertEqual(ss.points,{0,2})

    def test_has_semantic_true_with_no_dataset_is_not_rejected(self):
        import copy
        ht,s,tm,pe,te=self.setup_case();s.IsUpdating=False
        s.Points[1].Semantic=None;s.Points[1].HasSemantic=lambda:True
        s.Points[1].Description="existing";old=ht.read_edit_state(s,1)
        new=copy.copy(s.Points[1]);new.Description="no_ht existing"
        class E:
            def SetValue(self,i,v):
                raw=s.Points[i];tm.CurrentTransaction.commands.append(lambda:s.Points.__setitem__(i,raw));s.Points[i]=v
        status,detail=ht.apply_no_ht_values(s,tm,E(),{1:(old,new,ht.point_value_state(new))},lambda v:None)
        self.assertEqual(status,"APPLIED",detail)
        self.assertEqual(s.Points[1].Description,"no_ht existing")
    def test_actual_semantic_loss_is_rejected(self):
        import copy
        ht,s,tm,pe,te=self.setup_case();s.IsUpdating=False
        s.Points[1].Semantic=object();s.Points[1].HasSemantic=lambda:True
        old=ht.read_edit_state(s,1);new=copy.copy(s.Points[1]);new.Description="no_ht";new.Semantic=None
        with self.assertRaises(RuntimeError):
            ht.apply_no_ht_values(s,tm,None,{1:(old,new,ht.point_value_state(new))},lambda v:None)
        self.assertEqual(ht.read_edit_state(s,1),old)
