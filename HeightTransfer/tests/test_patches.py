"""Pure topology tests; no Robur required."""
import ast
import pathlib
import unittest
p=pathlib.Path(__file__).resolve().parents[1]/'src'/'height_transfer.py'
tree=ast.parse(p.read_text(encoding='utf-8'))
cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='HeightTransferModule')
cls.bases=[]
cls.body=[m for m in cls.body if isinstance(m,ast.FunctionDef) and m.name in ('mesh_edges','patch_boundaries','restore_labels','triangle_key','mesh_incidence','detect_mesh_issues','quarantine_plan','filter_quarantine','triangle_state','undo_command_count','write_patch_label','typed_patch_value','make_patch_value','probe_patch_value','cross_xy','min_triangle_angle','positive_overlap','mesh_conflicts','conflict_graph','recommend_cleanup','validate_cleanup','boundary_support','choose_transfer_cleanup','describe_edge','missing_boundary_sides','boundary_paths','projected_topology','projected_boundary_crossings','projection_interpolated_candidates','log_projection_witnesses','plan_micro_corrections','micro_fields','parse_preview_record','triangle_restore_diff','freeze_problem_zones','no_ht_description')]
ns={"unicode":str}
exec(compile(ast.fix_missing_locations(ast.Module(body=[cls],type_ignores=[])),str(p),'exec'),ns)
h=ns['HeightTransferModule']()

class BoundaryPathsTests(unittest.TestCase):
    def assert_partition(self,edges,limit=128):
        paths=h.boundary_paths(edges,limit)
        walked=[tuple(sorted((p[i],p[i+1]))) for p in paths for i in range(len(p)-1)]
        self.assertEqual(len(walked),len(set(walked)))
        self.assertEqual(set(walked),set(tuple(sorted(e)) for e in edges))
        self.assertTrue(all(2<=len(p)<=limit and len(set(p))==len(p) for p in paths))
        return paths
    def test_closed_cycle(self):
        self.assertEqual(len(self.assert_partition({(0,1),(1,2),(2,0)})),2)
    def test_branch_and_disjoint_cycle(self):
        self.assert_partition({(0,1),(1,2),(1,3),(3,4),(4,1),(5,6),(6,7),(7,5)})
    def test_split_long_path(self):
        self.assertEqual(len(self.assert_partition({(i,i+1) for i in range(300)},128)),3)
    def test_empty(self):
        self.assertEqual(self.assert_partition(set()),[])

class CleanupGeometryTests(unittest.TestCase):
    def setUp(self):
        import math,sys,types
        self.old=sys.modules.get("System")
        sys.modules["System"]=types.SimpleNamespace(Math=types.SimpleNamespace(Atan2=math.atan2,PI=math.pi))
    def tearDown(self):
        import sys
        if self.old is None:sys.modules.pop("System",None)
        else:sys.modules["System"]=self.old
    def test_adjacent_touch_only(self):
        xy={0:(0,0),1:(2,0),2:(0,2),3:(2,-2),4:(-2,0),5:(-2,-2)}
        mesh={0:(0,1,2,7),1:(1,0,3,7),2:(0,4,5,0)}
        pairs,angles,deg=h.mesh_conflicts(mesh,xy)
        self.assertEqual(pairs,{})
        self.assertEqual(deg,set())
        self.assertAlmostEqual(angles[0],45)
    def test_overlap_without_shared_vertices_and_containment(self):
        xy={0:(0,0),1:(4,0),2:(0,4),3:(1,1),4:(2,1),5:(1,2),6:(3,-1),7:(3,3),8:(5,0)}
        mesh={0:(0,1,2,7),1:(3,4,5,0),2:(6,7,8,0)}
        pairs,angles,deg=h.mesh_conflicts(mesh,xy)
        self.assertEqual(pairs,{(0,1):{"overlap"},(0,2):{"overlap"}})
        self.assertEqual(h.recommend_cleanup(mesh,pairs,angles,set()),[0])
    def test_same_side_and_min_angle(self):
        xy={0:(0,0),1:(4,0),2:(0,4),3:(0,.1)}
        mesh={0:(0,1,2,7),1:(0,1,3,0)}
        pairs,angles,deg=h.mesh_conflicts(mesh,xy)
        self.assertEqual(pairs,{(0,1):{"overlap","same_side"}})
        self.assertEqual(h.recommend_cleanup(mesh,pairs,angles,{7}),[1])
        self.assertEqual(h.validate_cleanup(mesh,pairs,[1],{7}),0)
        with self.assertRaises(RuntimeError):h.validate_cleanup(mesh,pairs,[0],{7})
        with self.assertRaises(RuntimeError):h.validate_cleanup(mesh,pairs,[0,1],set())
    def test_transfer_cleanup_preserves_original_patch_side(self):
        xy={0:(0,0),1:(4,0),2:(0,.1),3:(0,4)}
        original={0:(0,1,2,7)}
        barriers=h.patch_boundaries(original,h.mesh_edges(original,xy),{7})
        mesh=dict(original);mesh[1]=(0,1,3,0)
        pairs,angles,deg=h.mesh_conflicts(mesh,xy)
        self.assertLess(angles[0],angles[1])
        selected,trials=h.choose_transfer_cleanup(mesh,xy,pairs,angles,barriers,{7},0)
        self.assertEqual(selected,[1])
        self.assertGreaterEqual(trials,2)
    def test_transfer_cleanup_refuses_missing_boundary(self):
        xy={0:(0,0),1:(4,0),2:(0,.1),3:(0,4),4:(4,4)}
        original={0:(0,1,2,7)}
        barriers=h.patch_boundaries(original,h.mesh_edges(original,xy),{7})
        mesh={1:(0,1,3,0),2:(0,1,4,0)}
        pairs,angles,deg=h.mesh_conflicts(mesh,xy)
        with self.assertRaises(RuntimeError):h.choose_transfer_cleanup(mesh,xy,pairs,angles,barriers,{7},0)
    def test_many_conflicts_not_limited_to_64_removals(self):
        xy={};original={};mesh={}
        for i in range(70):
            x=i*10
            xy.update({4*i:(x,0),4*i+1:(x+4,0),4*i+2:(x,.1),4*i+3:(x,4)})
            original[2*i]=(4*i,4*i+1,4*i+2,7)
            mesh[2*i]=original[2*i];mesh[2*i+1]=(4*i,4*i+1,4*i+3,0)
        barriers=h.patch_boundaries(original,h.mesh_edges(original,xy),{7})
        pairs,angles,deg=h.mesh_conflicts(mesh,xy)
        selected,trials=h.choose_transfer_cleanup(mesh,xy,pairs,angles,barriers,{7},0)
        self.assertEqual(selected,list(range(1,140,2)))
    def test_missing_boundary_side_even_when_edge_exists(self):
        xy={0:(0,0),1:(2,0),2:(0,2),3:(2,-2),4:(2,2)}
        original={0:(0,1,2,7),1:(1,0,3,0)}
        barriers=h.patch_boundaries(original,h.mesh_edges(original,xy),{7})
        new={0:(0,1,2,7),2:(0,1,4,0)}
        self.assertIn(((0,1),1,0),h.missing_boundary_sides(new,xy,barriers))
        records=h.describe_edge(new,xy,(0,1))
        self.assertEqual(len(records),2)
        self.assertTrue(all(x[2]>0 for x in records))
    def test_missing_edge_both_sides(self):
        xy={0:(0,0),1:(2,0),2:(0,2),3:(2,-2)}
        original={0:(0,1,2,7),1:(1,0,3,0)}
        barriers=h.patch_boundaries(original,h.mesh_edges(original,xy),{7})
        missing=h.missing_boundary_sides({},xy,barriers)
        self.assertIn(((0,1),0,7),missing)
        self.assertIn(((0,1),1,0),missing)
    def test_degenerate_only_report(self):
        xy={0:(0,0),1:(1,0),2:(2,0),3:(0,2)}
        mesh={0:(0,1,2,0),1:(0,1,3,7)}
        pairs,angles,deg=h.mesh_conflicts(mesh,xy)
        self.assertEqual(deg,{0});self.assertEqual(pairs,{})
        self.assertEqual(h.recommend_cleanup(mesh,pairs,angles,{7}),[])
    def test_large_world_coordinates(self):
        a=[(2246430.266,476217.06),(2246430.263,476215.464),(2246423.073,476119.718)]
        b=[a[0],a[1],(2246420.307,476220.064)]
        self.assertTrue(h.positive_overlap(a,b))
        self.assertTrue(h.positive_overlap(a,list(reversed(b))))
    def test_greedy_does_not_remove_both(self):
        mesh={i:(0,1,2,0) for i in range(3)}
        pairs={(0,1):{"overlap"},(1,2):{"overlap"},(0,2):{"overlap"}}
        chosen=h.recommend_cleanup(mesh,pairs,{0:2,1:3,2:4},set())
        self.assertEqual(len(chosen),2)
        self.assertEqual(h.validate_cleanup(mesh,pairs,chosen,set()),0)

class PatchTests(unittest.TestCase):
    def plan(self,mesh,xy,handles):
        e=h.mesh_edges(mesh,xy)
        return h.patch_boundaries(mesh,e,handles)
    def restore(self,mesh,xy,barriers,handles,empty=0):
        return h.restore_labels(mesh,h.mesh_edges(mesh,xy),barriers,handles,empty)
    def test_adjacent_regions(self):
        xy={0:(0,0),1:(1,0),2:(1,1),3:(0,1)}
        mesh={0:(0,1,2,7),1:(0,2,3,8)}
        b=self.plan(mesh,xy,{7,8})
        wrong={0:(0,1,2,8),1:(0,2,3,8)}
        self.assertEqual(self.restore(wrong,xy,b,{7,8}),{0:7,1:8})
    def test_retriangulate_inside_patch(self):
        xy={0:(0,0),1:(1,0),2:(1,1),3:(0,1)}
        mesh={0:(0,1,2,7),1:(0,2,3,7)}
        b=self.plan(mesh,xy,{7})
        new={4:(0,1,3,0),5:(1,2,3,0)}
        self.assertEqual(self.restore(new,xy,b,{7}),{4:7,5:7})
    def test_missing_boundary(self):
        xy={0:(0,0),1:(1,0),2:(1,1),3:(0,1)}
        mesh={0:(0,1,2,7),1:(0,2,3,8)}
        b=self.plan(mesh,xy,{7,8})
        with self.assertRaises(RuntimeError):
            self.restore({4:(0,1,3,7),5:(1,2,3,8)},xy,b,{7,8})
    def test_hole_and_outside(self):
        xy={0:(0,0),1:(3,0),2:(3,3),3:(0,3),4:(1,1),5:(2,1),6:(2,2),7:(1,2)}
        mesh={}
        for i in range(4):
            j=(i+1)%4
            mesh[2*i]=(i,j,4+j,7);mesh[2*i+1]=(i,4+j,4+i,7)
        mesh[8]=(4,5,6,0);mesh[9]=(4,6,7,0)
        b=self.plan(mesh,xy,{7})
        wrong={i:(*v[:3],7) for i,v in mesh.items()}
        self.assertEqual(self.restore(wrong,xy,b,{7}),{i:v[3] for i,v in mesh.items()})
    def test_disconnected_unassigned(self):
        xy={0:(0,0),1:(1,0),2:(0,1),3:(5,5),4:(6,5),5:(5,6)}
        mesh={0:(0,1,2,7),1:(3,4,5,0)}
        b=self.plan(mesh,xy,{7})
        self.assertEqual(self.restore(mesh,xy,b,{7}),{0:7,1:0})
    def test_nonmanifold(self):
        xy={0:(0,0),1:(1,0),2:(0,1),3:(.5,.5)}
        with self.assertRaises(RuntimeError):h.mesh_edges({0:(0,1,2,7),1:(0,1,3,8)},xy)
    def test_moved_shared_edge(self):
        xy={0:(0,0),1:(1,0),2:(1,1),3:(0,1)}
        mesh={0:(0,1,2,7),1:(0,2,3,8)}
        b=self.plan(mesh,xy,{7,8})
        xy[0]=(.01,.02);xy[2]=(1.01,1.02)
        self.assertEqual(self.restore(mesh,xy,b,{7,8}),{0:7,1:8})

class QuarantineTests(unittest.TestCase):
    def setUp(self):
        self.xy={0:(0,0),1:(1,0),2:(1,1),3:(0,1),10:(10,0),11:(11,0),12:(10,1),13:(10.5,.5),14:(10,-1)}
        self.mesh={0:(0,1,2,7),1:(0,2,3,8),2:(10,11,12,9),3:(10,11,13,9),4:(10,11,14,0)}
    def test_isolate_distant_ambiguous_edge(self):
        q=h.quarantine_plan(self.mesh,self.xy,[0])
        self.assertIn((10,11),q[4]);self.assertEqual(len(q[3]),3)
        clean=h.filter_quarantine(self.mesh,self.xy,q)
        self.assertEqual(set(clean),{0,1})
        barriers=h.patch_boundaries(clean,h.mesh_edges(clean,self.xy),{7,8,9})
        wrong=dict(self.mesh);wrong[0]=(0,1,2,8)
        clean=h.filter_quarantine(wrong,self.xy,q)
        self.assertEqual(h.restore_labels(clean,h.mesh_edges(clean,self.xy),barriers,{7,8,9},0),{0:7,1:8})
    def test_refuse_selected_incident_point(self):
        with self.assertRaises(RuntimeError):h.quarantine_plan(self.mesh,self.xy,[12])
    def test_refuse_changed_frozen_patch(self):
        q=h.quarantine_plan(self.mesh,self.xy,[0])
        changed=dict(self.mesh);changed[3]=(10,11,13,8)
        with self.assertRaises(RuntimeError):h.filter_quarantine(changed,self.xy,q)
    def test_refuse_changed_frozen_geometry(self):
        q=h.quarantine_plan(self.mesh,self.xy,[0])
        xy=dict(self.xy);xy[13]=(10.51,.5)
        with self.assertRaises(RuntimeError):h.filter_quarantine(self.mesh,xy,q)
    def test_refuse_new_triangle_at_frozen_edge(self):
        q=h.quarantine_plan(self.mesh,self.xy,[0])
        changed=dict(self.mesh);changed[5]=(10,11,0,9)
        with self.assertRaises(RuntimeError):h.filter_quarantine(changed,self.xy,q)
    def test_triangle_indices_may_change(self):
        q=h.quarantine_plan(self.mesh,self.xy,[0])
        renamed={i+100:t for i,t in self.mesh.items()}
        self.assertEqual(set(h.filter_quarantine(renamed,self.xy,q)),{100,101})

class FakeTriangle:
    def __init__(self,a,b,c,patch):
        self.A=a; self.B=b; self.C=c; self.Patch=patch; self.Flags="None"; self.IsRemoved=False
class FakeTx:
    def __init__(self): self.commands=[]
    def GetAllCommands(self): return self.commands
class FakeManager:
    def __init__(self): self.CurrentTransaction=FakeTx()
class FakeArray:
    def __init__(self,tm,record=True,ignore=False):
        self.tm=tm;self.record=record;self.ignore=ignore
        self._data=[FakeTriangle(1,2,3,7)]
    def __getitem__(self,i):
        import copy
        return copy.copy(self._data[i])
    def __setitem__(self,i,t):
        import copy
        if self.ignore:return
        old=self[i]
        self._data[i]=copy.copy(t)
        if self.record:self.tm.CurrentTransaction.commands.append(lambda: self._data.__setitem__(i,old))
class PatchWriteTests(unittest.TestCase):
    def make(self,record=True,ignore=False):
        from types import SimpleNamespace
        tm=FakeManager();s=SimpleNamespace(Triangles=FakeArray(tm,record,ignore)); return s,tm
    def test_native_write_records_undo(self):
        s,tm=self.make()
        h.write_patch_label(s,tm,0,8,(1,2,3,7),lambda x:None)
        self.assertEqual(s.Triangles[0].Patch,8)
        self.assertEqual(len(tm.CurrentTransaction.commands),1)
        tm.CurrentTransaction.commands[-1]()
        self.assertEqual(s.Triangles[0].Patch,7)
    def test_untracked_write_restored(self):
        s,tm=self.make(record=False)
        with self.assertRaises(RuntimeError):h.write_patch_label(s,tm,0,8,(1,2,3,7),lambda x:None)
        self.assertEqual(s.Triangles[0].Patch,7)
    def test_ignored_setter_fails(self):
        s,tm=self.make(ignore=True)
        with self.assertRaises(RuntimeError):h.write_patch_label(s,tm,0,8,(1,2,3,7),lambda x:None)
        self.assertEqual(s.Triangles[0].Patch,7)
    def test_stale_triangle_fails(self):
        s,tm=self.make()
        with self.assertRaises(RuntimeError):h.write_patch_label(s,tm,0,8,(1,2,4,7),lambda x:None)
        self.assertEqual(s.Triangles[0].Patch,7)

class PatchValueTests(unittest.TestCase):
    def test_typed_path_for_boxed_value(self):
        class Boxed(FakeTriangle):
            def GetType(self):return "fake type"
        old=Boxed(1,2,3,7)
        called=[]
        def typed(t,k):
            called.append(k)
            return Boxed(t.A,t.B,t.C,k)
        previous=h.typed_patch_value
        try:
            h.typed_patch_value=typed
            new=h.make_patch_value(old,8)
            self.assertEqual(called,[8])
            self.assertEqual(old.Patch,7)
            self.assertEqual(new.Patch,8)
        finally:h.typed_patch_value=previous
    def test_bad_typed_value_refused(self):
        class Boxed(FakeTriangle):
            def GetType(self):return "fake type"
        old=Boxed(1,2,3,7)
        previous=h.typed_patch_value
        try:
            h.typed_patch_value=lambda t,k:Boxed(t.A,t.B,t.C,t.Patch)
            with self.assertRaises(RuntimeError):h.make_patch_value(old,8)
        finally:h.typed_patch_value=previous

class NativePatchEditorTests(unittest.TestCase):
    make = PatchWriteTests.make
    def test_native_editor_on_untracked_array(self):
        s,tm=self.make(record=False)
        class Editor:
            def SetValue(self,i,t):
                old=s.Triangles[i]
                s.Triangles[i]=t
                tm.CurrentTransaction.commands.append(lambda: s.Triangles.__setitem__(i,old))
        log=[]
        h.write_patch_label(s,tm,0,8,(1,2,3,7),log.append,Editor())
        self.assertEqual(s.Triangles[0].Patch,8)
        self.assertIn("TriangleEditor.SetValue",log[-1])
        tm.CurrentTransaction.commands[-1]()
        self.assertEqual(s.Triangles[0].Patch,7)
    def test_native_editor_without_undo_is_restored(self):
        s,tm=self.make(record=False)
        class Editor:
            def SetValue(self,i,t):s.Triangles[i]=t
        with self.assertRaises(RuntimeError):
            h.write_patch_label(s,tm,0,8,(1,2,3,7),lambda x:None,Editor())
        self.assertEqual(s.Triangles[0].Patch,7)
    def test_native_editor_ignores_patch(self):
        s,tm=self.make(record=False)
        class Editor:
            def SetValue(self,i,t):pass
        with self.assertRaises(RuntimeError):
            h.write_patch_label(s,tm,0,8,(1,2,3,7),lambda x:None,Editor())
        self.assertEqual(s.Triangles[0].Patch,7)

class ProjectedTopologyTests(unittest.TestCase):
    def setUp(self):
        import math,sys,types
        self.old=sys.modules.get("System")
        sys.modules["System"]=types.SimpleNamespace(Math=types.SimpleNamespace(Atan2=math.atan2,PI=math.pi))
        self.xy={0:(0.,0.),1:(2.,0.),2:(0.,2.)}
        self.mesh={0:(0,1,2,7)}
        barriers=h.patch_boundaries(self.mesh,h.mesh_edges(self.mesh,self.xy),{7})
        self.plan=({7},{},barriers,0,self.mesh,(set(),))
        self.logs=[]
    def tearDown(self):
        import sys
        if self.old is None:sys.modules.pop("System",None)
        else:sys.modules["System"]=self.old
    def test_clean_projection_no_mutation(self):
        self.assertEqual(h.projected_topology(self.mesh,self.xy,{2:(0,3,10)},self.plan,self.logs.append),[])
        self.assertEqual(self.xy[2],(0.,2.))
        self.assertTrue(any("PROJECTED VERIFIED" in x for x in self.logs))
    def test_flip_refused_before_write(self):
        with self.assertRaisesRegex(RuntimeError,"missing boundary"):
            h.projected_topology(self.mesh,self.xy,{2:(0,-1,10)},self.plan,self.logs.append)
        self.assertTrue(any("PROJECTED FLIP" in x for x in self.logs))
    def test_degenerate_refused(self):
        with self.assertRaisesRegex(RuntimeError,"degenerate"):
            h.projected_topology(self.mesh,self.xy,{2:(1,0,10)},self.plan,self.logs.append)

class MicroCorrectionTests(unittest.TestCase):
    def setUp(self):
        ProjectedTopologyTests.setUp(self)
        self.xy={0:(0.,0.),1:(5.,0.),2:(2.,-0.000001)}
        self.mesh={0:(0,1,2,7)}
        bars=h.patch_boundaries(self.mesh,h.mesh_edges(self.mesh,self.xy),{7})
        self.plan=({7},{},bars,0,self.mesh,(set(),))
    def test_micro_verified_and_original_unchanged(self):
        expected={2:(2.,0.000111,0.)}
        corrections,removed=h.plan_micro_corrections(self.mesh,self.xy,expected,self.plan,{2:"interp"},self.logs.append)
        self.assertEqual(removed,[])
        self.assertAlmostEqual(corrections[2][1],-0.00005)
        self.assertEqual(corrections[2][2],0.)
        self.assertEqual(expected,{2:(2.,0.000111,0.)})
        self.assertEqual(self.xy[2],(2.,-0.000001))
        self.assertAlmostEqual(h.micro_fields({"target":corrections[2],"mean_target":expected[2]})[-1],0.161)
    def test_direct_and_unselected_not_corrected(self):
        expected={2:(2.,0.000111,10.)}
        for kinds in ({2:"ordinary"},{0:"interp"}):
            with self.assertRaises(RuntimeError):
                h.plan_micro_corrections(self.mesh,self.xy,expected,self.plan,kinds,self.logs.append)
    def test_over_limit_refused(self):
        with self.assertRaises(RuntimeError):
            h.plan_micro_corrections(self.mesh,self.xy,{2:(2.,0.0006,10.)},self.plan,{2:"interp"},self.logs.append)
    def test_valid_plan_no_changes(self):
        self.assertEqual(h.plan_micro_corrections(self.mesh,self.xy,{2:(2.,-0.001,10.)},self.plan,{2:"interp"},self.logs.append),({},[]))
    tearDown=ProjectedTopologyTests.tearDown

class BoundaryProjectionDiagnosticTests(unittest.TestCase):
    def test_proper_crossing_exact_location(self):
        xy={0:(0.,0.),1:(4.,0.),2:(1.,-1.),3:(1.,3.)}
        bars={(0,1):(1,2),(2,3):(2,3)}
        out=h.projected_boundary_crossings(bars,xy)
        self.assertEqual(len(out),1)
        self.assertEqual(out[0],((0,1),(2,3),(1.,0.)))
    def test_touch_and_shared_vertex_not_proper_crossing(self):
        xy={0:(0.,0.),1:(4.,0.),2:(1.,0.),3:(1.,3.)}
        bars={(0,1):(1,2),(2,3):(2,3),(0,3):(3,4)}
        self.assertEqual(h.projected_boundary_crossings(bars,xy),[])
    def test_only_interpolation_candidate_within_limit(self):
        old={0:(0.,0.),1:(5.,0.),2:(2.,-0.000001)}
        new={0:(0.,0.),1:(5.,0.),2:(2.,0.000111)}
        out=h.projection_interpolated_candidates({7:(0,1,2,86)},old,new,[7],{0:"ordinary",1:"ordinary",2:"interp"})
        self.assertEqual(len(out),1)
        self.assertEqual(out[0][1],2)
        self.assertAlmostEqual(out[0][4],0.000161)
        self.assertAlmostEqual(out[0][5][1],-0.00005)
        self.assertTrue(out[0][6])
        self.assertEqual(new[2],(2.,0.000111))
    def test_no_candidate_for_ordinary_or_unselected(self):
        old={0:(0.,0.),1:(5.,0.),2:(2.,-0.000001)}
        new={0:(0.,0.),1:(5.,0.),2:(2.,0.000111)}
        self.assertEqual(h.projection_interpolated_candidates({7:(0,1,2,86)},old,new,[7],{0:"ordinary",2:"ordinary"}),[])
    def test_excessive_correction_flagged(self):
        old={0:(0.,0.),1:(5.,0.),2:(2.,-0.001)}
        new={0:(0.,0.),1:(5.,0.),2:(2.,0.002)}
        out=h.projection_interpolated_candidates({7:(0,1,2,86)},old,new,[7],{2:"interp"})
        self.assertFalse(out[0][6])

class DetachedReplayTests(unittest.TestCase):
    def test_preview_parser(self):
        self.assertEqual(h.parse_preview_record('"0";"abc;def";"a""b";""'),["0","abc;def",'a"b',""])
    def test_preview_parser_invalid(self):
        for s in ('0;"xyz"','"0";','"a','"a"x'):
            with self.assertRaises(RuntimeError):h.parse_preview_record(s)
    def test_triangle_restore_diff_exact_attributes(self):
        a=(0,1,2,7,"None",False);b=(0,2,3,7,"None",False);c=(0,2,3,8,"None",False)
        self.assertEqual(h.triangle_restore_diff({5:a,8:c},{10:a,11:b}),([8],[11],[5]))
    def test_triangle_restore_diff_multiset(self):
        a=(0,1,2,0,"None",False);b=(0,1,2,0,"Selected",False)
        self.assertEqual(h.triangle_restore_diff({2:a,4:a,6:b},{7:a}),([6,4],[],[2]))
    def test_triangle_restore_diff_empty(self):
        self.assertEqual(h.triangle_restore_diff({},{}),([],[],[]))

if __name__=='__main__':unittest.main(verbosity=2)

class LocalProjectionTests(unittest.TestCase):
    def assert_local_matches(self, mesh, xy, affected):
        full, angles, deg = h.mesh_conflicts(mesh,xy)
        local, langles, ldeg = h.mesh_conflicts(mesh,xy,affected=affected)
        expected = {p:v for p,v in full.items() if affected.intersection(p)}
        self.assertEqual(local,expected)
        self.assertEqual(ldeg,deg)
        for i,j in expected:
            self.assertEqual(langles[i],angles[i])
            self.assertEqual(langles[j],angles[j])
    def test_small_selection_overlap(self):
        mesh={0:(0,1,2,1),1:(3,4,5,1),2:(6,7,8,2)}
        xy={0:(0,0),1:(3,0),2:(0,3),3:(1,0),4:(4,0),5:(1,3),6:(9,9),7:(10,9),8:(9,10)}
        self.assert_local_matches(mesh,xy,{0})
        self.assert_local_matches(mesh,xy,{1})
        self.assert_local_matches(mesh,xy,{2})
        self.assert_local_matches(mesh,xy,set())
    def test_shared_edge_same_side(self):
        mesh={0:(0,1,2,1),1:(0,1,3,1)}
        xy={0:(0,0),1:(3,0),2:(0,3),3:(1,1)}
        self.assert_local_matches(mesh,xy,{1})
    def test_large_affected_sweep(self):
        mesh={};xy={}
        for i in range(40):
            mesh[i]=(3*i,3*i+1,3*i+2,1)
            xy[3*i]=(i*.4,0);xy[3*i+1]=(i*.4+1,0);xy[3*i+2]=(i*.4,1)
        self.assert_local_matches(mesh,xy,set(range(26)))
    def test_random_projected_pairs(self):
        import random
        rng=random.Random(23)
        for _ in range(25):
            mesh={};xy={}
            for i in range(18):
                mesh[i]=(i*3,i*3+1,i*3+2,1)
                for k in mesh[i][:3]:xy[k]=(rng.random()*10,rng.random()*10)
            self.assert_local_matches(mesh,xy,set(rng.sample(range(18),3)))

class NoUnusedAnglesTests(unittest.TestCase):
    def test_conflict_pairs_and_degeneracy_unchanged(self):
        mesh={0:(0,1,2,1),1:(3,4,5,1),2:(6,7,8,2)}
        xy={0:(0,0),1:(3,0),2:(0,3),3:(1,0),4:(4,0),5:(1,3),6:(9,9),7:(10,9),8:(11,9)}
        full,angles,deg=h.mesh_conflicts(mesh,xy)
        fast,unused,fastdeg=h.mesh_conflicts(mesh,xy,need_angles=False)
        self.assertEqual(full,fast)
        self.assertEqual(deg,fastdeg)
        self.assertNotIn(0,unused)
        self.assertNotIn(1,unused)

class FreezeZoneTests(ProjectedTopologyTests):
    def test_freeze_bad_zone_preserve_independent_movement(self):
        xy=dict(self.xy);xy.update({3:(10.,0.),4:(12.,0.),5:(10.,2.)})
        mesh=dict(self.mesh);mesh[1]=(3,4,5,7)
        bars=h.patch_boundaries(mesh,h.mesh_edges(mesh,xy),{7})
        plan=({7},{},bars,0,mesh,(set(),))
        expected={2:(0.,-1.,10.),5:(10.,3.,10.)}
        frozen,removed=h.freeze_problem_zones(mesh,xy,expected,plan,{2:'ordinary',5:'ordinary'},self.logs.append)
        self.assertEqual(frozen,{2});self.assertEqual(removed,[])
        self.assertEqual(expected[2],(0.,-1.,10.))
        self.assertEqual(xy[2],(0.,2.))
        self.assertEqual(h.projected_topology(mesh,xy,{5:expected[5]},plan,self.logs.append),[])
    def test_prefix_idempotent(self):
        self.assertEqual(h.no_ht_description(''),'no_ht')
        self.assertEqual(h.no_ht_description('existing'),'no_ht existing')
        self.assertEqual(h.no_ht_description('no_ht existing'),'no_ht existing')
