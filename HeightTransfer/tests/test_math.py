# -*- coding: utf-8 -*-
"""Run with CPython 3: python tests/test_math.py. No Robur required."""
import unittest
import math

from plugin_fixture import HeightTransferModule

h = HeightTransferModule()

def point(x=0,y=0,z=100,**kwargs):
    p = dict(index=1,xyz=(x,y,z),locked=False,situation=False,removed=False,proxy=False,dynamic=False,extended=False)
    p.update(kwargs)
    return p

class PlanningTests(unittest.TestCase):
    def test_direct_matches_feed_interpolation(self):
        selected = {
            4: point(index=4, x=8),
            3: point(index=3, x=5),
            2: point(index=2, x=1, dynamic=True, extended=True),
            1: point(index=1),
        }
        donors = [(10, 0.25, 0, 101), (11, 5.25, 0, 99), (12, 5.1, 0, 100)]
        rows, pending, ambiguous = h.planner.plan_direct_matches(
            selected, {4}, donors, cell=0.5, mode=0, distance=0.5,
            tolerance=0, dx=0, dy=0, allow_locked=False, allow_situation=False,
            interpolate=True, special_limit=-500, xyz_enabled=True)
        self.assertEqual([row["point"]["index"] for row in rows], [1, 4])
        self.assertEqual(rows[0]["target"], (0.25, 0, 101))
        self.assertEqual(rows[1]["kind"], "skip")
        self.assertEqual(pending, [selected[2]])
        self.assertEqual([p for p, hits in ambiguous], [selected[3]])
        self.assertEqual([hit[1] for hit in ambiguous[0][1]], [12, 11])

        interpolated, special_count = h.planner.interpolate_pending_points(
            rows, pending, radius=25, special_limit=-500,
            z_tolerance=0.1, xyz_enabled=True)
        self.assertEqual(special_count, 0)
        self.assertEqual(interpolated[0]["target"], (1.25, 0, 101))
        self.assertEqual(interpolated[0]["neighbors"], 1)


class MathTests(unittest.TestCase):
    def hits(self,rows,mode,d,t,dx=0,dy=0,p=None):
        cell=max(t if mode==2 else d+t,.001)
        return h.planner.find_donor_matches(p or point(),h.planner.index_donors_by_cell(rows,cell),cell,mode,d,t,dx,dy)
    def test_radius(self):
        hits=self.hits([(1,.3,.4,99),(2,.4,.4,101),(3,-.25,0,98)],0,.5,0)
        self.assertEqual([x[1] for x in hits],[3,1])
    def test_annulus(self):
        self.assertEqual([x[1] for x in self.hits([(1,.498,0,99),(2,-.503,0,98),(3,.48,0,100)],1,.5,.005)],[1,2])
    def test_vector(self):
        rows=[(1,.019,-.007,99),(2,.019,.007,101),(3,.019,-.011,98),(4,.019,-.013,100)]
        self.assertEqual([x[1] for x in self.hits(rows,2,.02025,.005,.019,-.007)],[1,3])
    def test_negative_cell(self):
        self.assertEqual(len(self.hits([(1,-1.001,-1,99)],2,.001,.005,-.001,0,point(-1,-1))),1)
    def test_zero_tolerance(self):
        self.assertEqual(len(self.hits([(1,1,0,100),(2,1.0001,0,100)],2,1,0,1,0)),1)
    def test_move_policy(self):
        hit=(0,12,1,2,3,math.sqrt(5))
        self.assertEqual(h.planner.calculate_target_xyz((0,0,100),hit,2,True,1),(1,2,3))
        for mode in range(3):
            for count in (1,2):
                self.assertEqual(h.planner.calculate_target_xyz((0,0,100),hit,mode,True,count),(1,2,3))
                self.assertEqual(h.planner.calculate_target_xyz((0,0,100),hit,mode,False,count),(1,2,100))
    def test_positive_special(self):
        for z in (-1000,1000,-500,500):
            self.assertTrue(h.planner.is_special_z(z))
            self.assertEqual(h.planner.classify_source_point(point(z=z,dynamic=True,extended=True),True,True,True)[0],"ordinary")
            p=point(z=150)
            hit=(0,8,1,2,z,0)
            r=h.planner.create_plan_row(p,"ordinary","one",h.planner.calculate_target_xyz(p["xyz"],hit,0,True,1),hit,1)
            self.assertEqual(h.planner.direct_anchors([r]),[])
        self.assertFalse(h.planner.is_special_z(499.99))
    def test_z_outlier_filter_removes_whole_vector(self):
        rows=[(1,0,0,.020,-.010,-.03),(2,1,0,.021,-.009,-.04),(3,2,0,100,100,1000)]
        shift,n,bad=h.planner.mean_shift_details((0,0,150),h.planner.index_donors_by_cell(rows,25),25,25,.1)
        self.assertEqual((n,bad),(2,1))
        for a,b in zip(shift,(.0205,-.0095,-.035)):self.assertAlmostEqual(a,b)
    def test_z_no_consensus(self):
        rows=[(1,0,0,.02,0,-1),(2,1,0,.02,0,1)]
        self.assertEqual(h.planner.mean_shift_details((0,0,150),h.planner.index_donors_by_cell(rows,25),25,25,.1),(None,0,2))
    def test_final_mean_tolerance(self):
        zs=[0,0,0,.1,.18]
        rows=[(i,i,0,0,0,z) for i,z in enumerate(zs)]
        shift,n,bad=h.planner.mean_shift_details((0,0,150),h.planner.index_donors_by_cell(rows,25),25,25,.1)
        self.assertEqual((n,bad),(4,1))
        self.assertAlmostEqual(shift[2],.025)
    def test_xy_only_preserves_z_but_uses_real_donor_delta_for_filter(self):
        p=point(z=150,index=1);hit=(0,8,.02,0,150.3,0)
        r=h.planner.create_plan_row(p,"ordinary","one",h.planner.calculate_target_xyz(p["xyz"],hit,2,False,1),hit,1)
        anchors=h.planner.direct_anchors([r],-500,False,False)
        self.assertAlmostEqual(anchors[0][5],.3)
        self.assertEqual(h.planner.interpolation_target((1,2,150),(.02,.01,3),False),(1.02,2.01,150))
        self.assertEqual(h.planner.interpolation_target((1,2,0),(.02,.01,3),True),(1.02,2.01,0))
    def test_ambiguous_xy_and_outlier(self):
        rows=[]
        for i,z in enumerate((150.01,150.02,155)):
            p=point(x=i,z=150,index=i+1);hit=(0,i+100,i+.02,0,z,0)
            rows.append(h.planner.create_plan_row(p,"ordinary","one",h.planner.calculate_target_xyz(p["xyz"],hit,2,False,1),hit,1))
        candidates=[(0,200,1,0,150,0),(.1,201,1.1,0,150,.1)]
        a,u=h.planner.split_ambiguous([(point(index=20,x=1,z=150),candidates)],rows,25,-500,.1,False)
        self.assertEqual(len(a),1);self.assertEqual(u,[])
        self.assertEqual(a[0]["target"][2],150)
        self.assertEqual(a[0]["rejected_neighbors"],1)
        self.assertAlmostEqual(a[0]["target"][0],1.02)
    def test_interpolation(self):
        rows=[(1,0,0,.019,-.007,-.06),(2,25,0,.021,-.009,-.064),(3,25.001,0,100,100,100)]
        shift,n=h.planner.mean_shift((0,0,100),h.planner.index_donors_by_cell(rows,25),25,25)
        self.assertEqual(n,2)
        for actual,expected in zip(shift,(.02,-.008,-.062)):
            self.assertAlmostEqual(actual,expected)
    def test_no_neighbors(self):
        self.assertEqual(h.planner.mean_shift((0,0,0),{},25,25),(None,0))
    def test_batch_ambiguous_one_pass(self):
        def unique(i,x,delta):
            p=point(x=x,index=i)
            t=tuple(a+b for a,b in zip(p["xyz"],delta))
            return h.planner.create_plan_row(p,"ordinary","one",t,(0,i,*t,0),1)
        rows=[unique(1,0,(1,2,3)),unique(2,25,(3,4,5)),unique(3,25.001,(99,99,99))]
        candidates=[(0,100,0,0,100,0),(.1,101,.1,0,102,.1)]
        pending=[(point(index=100,x=0),candidates),(point(index=101,x=-26),candidates)]
        a,u=h.planner.split_ambiguous(pending,rows)
        self.assertEqual(len(a),1); self.assertEqual(len(u),1)
        self.assertEqual(a[0]["target"],(2,3,104))
        self.assertEqual(a[0]["neighbors"],2)
        self.assertEqual(a[0]["count"],2)
        self.assertIsNone(a[0]["hit"])
        self.assertEqual(u[0][0]["index"],101)
        # An averaged point cannot be used as an anchor in another pass.
        self.assertEqual(h.planner.unique_anchors(a),[])
    def test_ambiguous_excluded_and_zero_anchors(self):
        z=point(index=1); a=point(index=2,x=1)
        r0=h.planner.create_plan_row(z,"ordinary","zero",z["xyz"],(0,10,0,0,100,0),1)
        r1=h.planner.create_plan_row(a,"ordinary","excluded",(1,0,200),(0,11,1,0,200,0),1)
        r1["include"]=False
        self.assertEqual(h.planner.unique_anchors([r0,r1]),[(1,0,0,0,0,0)])
    def test_auto_ambiguous_retains_all_rows_and_skips_unresolved(self):
        p=point(index=1,z=150);hit=(0,8,.02,0,150.01,0)
        anchor=h.planner.create_plan_row(p,"ordinary","one",h.planner.calculate_target_xyz(p["xyz"],hit,2,True,1),hit,1)
        hits=[(0,20,1,0,150,0),(.1,21,1.1,0,150,.1)]
        special_hits=[hits[0],(.1,22,1.1,0,1000,.1)]
        pending=[(point(index=2,x=1,z=150),hits),
                 (point(index=3,x=100,z=150),hits),
                 (point(index=4,x=2,z=150),special_hits)]
        a,u=h.planner.auto_ambiguous_rows(pending,[anchor],25,-500,.1,True)
        self.assertEqual([r["point"]["index"] for r in a],[2])
        self.assertEqual([r["point"]["index"] for r in u],[3,4])
        self.assertTrue(all(not r["include"] and r["target"] is None for r in u))
        self.assertTrue(all(r["count"]==2 for r in u))
        self.assertEqual(h.planner.summarize_plan([anchor]+a+u),(2,2,2,0))
    def test_counts_zero_displacement_distinguished_from_unsolved(self):
        p=point()
        same=h.planner.create_plan_row(p,"ordinary","same",p["xyz"])
        missing=h.planner.create_plan_row(point(index=2),"ordinary","missing")
        self.assertEqual(h.planner.summarize_plan([same,missing]),(1,1,0,1))
    def test_candidate_bounds_coincident(self):
        bounds=h.planner.candidate_bounds(point(x=1000,y=2000),[(0,1,1000,2000,110,0)])
        self.assertLess(bounds[0],1000); self.assertGreater(bounds[2],1000)
        self.assertLess(bounds[1],2000); self.assertGreater(bounds[3],2000)
    def test_special_donor_still_searchable_and_excluded(self):
        p=point(index=3812,z=161.282)
        hits=self.hits([(301,.018,-.009,-838.763)],2,.02025,.005,.018,-.009,p)
        self.assertEqual(len(hits),1)
        target=h.planner.calculate_target_xyz(p["xyz"],hits[0],2,True,1)
        r=h.planner.mark_special_row(h.planner.create_plan_row(p,"ordinary","one",target,hits[0],1),-500)
        self.assertTrue(r["include"])
        self.assertEqual(target,(.018,-.009,-838.763))
        self.assertIn("вне усреднения",r["status"])
        self.assertEqual(h.planner.unique_anchors([r]),[])
        self.assertEqual(h.planner.direct_anchors([r]),[])

    def test_special_source_and_manual_donor_excluded(self):
        p=point(index=1,z=-838,dynamic=True,extended=True)
        self.assertEqual(h.planner.classify_source_point(p,True,True,True)[0],"ordinary")
        self.assertEqual(h.planner.classify_source_point(p,True,True,False)[0],"ordinary")
        self.assertEqual(h.planner.classify_source_point(point(z=-838,locked=True),False,True,True)[0],"skip")
        r=h.planner.create_plan_row(p,"ordinary","one",(1,2,-837),(0,9,1,2,-837,0),1)
        m=h.planner.create_plan_row(point(index=2),"ordinary","manual",(0,0,-800),(0,10,0,0,-800,0),2)
        self.assertEqual(h.planner.direct_anchors([r,m]),[])
        self.assertTrue(h.planner.is_special_z(-500))
        self.assertFalse(h.planner.is_special_z(-499.99))
        self.assertTrue(h.planner.is_special_z(-450,-400))

    def test_means_cleaned_in_both_stages(self):
        p=point(index=1,z=150); q=point(index=2,x=3,z=160)
        r=h.planner.create_plan_row(p,"ordinary","one",(.02,-.01,149.97),(0,10,.02,-.01,149.97,0),1)
        bad=h.planner.create_plan_row(q,"ordinary","one",(3.02,0,-840),(0,11,3.02,0,-840,0),1)
        pending=[(point(index=3,x=1),[(0,20,1,0,100,0),(.1,21,1.1,0,101,.1)])]
        averaged,unresolved=h.planner.split_ambiguous(pending,[r,bad])
        self.assertEqual(len(averaged),1);self.assertEqual(unresolved,[])
        self.assertEqual(averaged[0]["neighbors"],1)
        self.assertAlmostEqual(averaged[0]["delta"][2],-.03)
        clean=h.planner.direct_anchors([r,bad])
        shift,n=h.planner.mean_shift((1,0,100),h.planner.index_donors_by_cell(clean,25),25,25)
        self.assertEqual(n,1);self.assertAlmostEqual(shift[2],-.03)
        self.assertEqual(h.planner.interpolation_target((1,0,0),shift),(1.02,-.01,0.0))
        self.assertAlmostEqual(h.planner.interpolation_target((1,0,100),shift)[2],99.97)

    def test_ambiguous_special_requires_explicit_donor(self):
        p=point(index=1)
        r=h.planner.create_plan_row(p,"ordinary","one",(.02,0,101),(0,8,.02,0,101,0),1)
        hits=[(0,20,1,0,100,0),(.1,21,1.1,0,-900,.1)]
        pending=[(point(index=2,x=1),hits),(point(index=3,z=-900),[(0,9,0,0,110,0),(.1,10,0,0,111,0)])]
        averaged,unresolved=h.planner.split_ambiguous(pending,[r])
        self.assertEqual(averaged,[])
        self.assertEqual(unresolved,pending)
        self.assertIsNone(h.planner.interpolation_target((1,2,0),None))
        self.assertEqual(h.planner.interpolation_target((1,2,0),(0,0,5)),(1,2,0))

    def test_locked(self):
        self.assertEqual(h.planner.classify_source_point(point(locked=True),False,False,True)[0],"skip")
        self.assertEqual(h.planner.classify_source_point(point(locked=True),True,False,True)[0],"ordinary")
    def test_interpolation_classification(self):
        self.assertEqual(h.planner.classify_source_point(point(dynamic=True,extended=True),False,False,True)[0],"interp")
        self.assertEqual(h.planner.classify_source_point(point(dynamic=True),False,False,True)[0],"ordinary")
        self.assertEqual(h.planner.classify_source_point(point(dynamic=True,extended=True,situation=True),False,False,True)[0],"skip")
    def test_extended_donor_search(self):
        for flags in (dict(extended=True),dict(extended=True,situation=True),dict(dynamic=True)):
            p=point(**flags)
            kind,_=h.planner.classify_source_point(p,True,True,True)
            self.assertEqual(kind,"ordinary")
            hits=self.hits([(10,.019,-.007,99)],2,.02025,.005,.019,-.007,p)
            self.assertEqual(len(hits),1)
            target=h.planner.calculate_target_xyz(p["xyz"],hits[0],2,True,1)
            self.assertTrue(h.planner.create_plan_row(p,kind,"one donor",target,hits[0],len(hits))["include"])
            missing=self.hits([(10,1,1,99)],2,.02025,.005,.019,-.007,p)
            self.assertEqual(missing,[])
            self.assertFalse(h.planner.create_plan_row(p,kind,"not found")["include"])
    def test_locked_with_other_flags(self):
        p=point(locked=True,dynamic=True,extended=True)
        self.assertEqual(h.planner.classify_source_point(p,True,False,True)[0],"ordinary")
        self.assertEqual(h.planner.classify_source_point(p,False,False,True)[0],"skip")
    def test_remaining_filters(self):
        for p in (point(removed=True),point(proxy=True),point(situation=True,extended=True)):
            self.assertEqual(h.planner.classify_source_point(p,True,False,True)[0],"skip")
        self.assertEqual(h.planner.classify_source_point(point(dynamic=True,extended=True),True,True,False)[0],"skip")
    def test_zero_delta(self):
        self.assertFalse(h.planner.create_plan_row(point(),"ordinary","ok",(0,0,100))["include"])
    def test_spatial_index_vs_brute_force(self):
        import random
        rng=random.Random(310)
        rows=[(i,rng.uniform(-10,10),rng.uniform(-10,10),100) for i in range(500)]
        for mode in range(3):
            for _ in range(25):
                p=point(rng.uniform(-5,5),rng.uniform(-5,5))
                d,t,dx,dy=2,.25,1.2,-1.6
                x,y=p["xyz"][:2]; tx,ty=(x+dx,y+dy) if mode==2 else (x,y)
                expected=set()
                for j,px,py,_ in rows:
                    r=math.hypot(px-tx,py-ty)
                    if (mode==0 and r<=d) or (mode==1 and abs(r-d)<=t) or (mode==2 and r<=t):
                        expected.add(j)
                self.assertEqual(set(v[1] for v in self.hits(rows,mode,d,t,dx,dy,p)),expected)

if __name__=="__main__":
    unittest.main(verbosity=2)

class ReaverageZoneTests(unittest.TestCase):
    def test_removed_anchor_not_used(self):
        a=h.planner.create_plan_row(point(index=1), 'ordinary','donor',(1,0,100),hit=(0,12,1,0,100,1),count=1)
        b=h.planner.create_plan_row(point(index=2,x=3), 'ordinary','donor',(5,0,100),hit=(0,13,5,0,100,2),count=1)
        r=h.planner.create_plan_row(point(index=3,x=2), 'interp','mean',(3.5,0,100))
        b['include']=False
        result=h.planner.reaverage_after_freeze([a,b,r],25,-500,.1,True)
        self.assertEqual(r['target'],(3.0,0.0,100.0))
        self.assertEqual(r['neighbors'],1)
        self.assertNotIn(2,result)
        a['include']=False
        result=h.planner.reaverage_after_freeze([a,b,r],25,-500,.1,True)
        self.assertIsNone(r['target']);self.assertFalse(r['include'])
