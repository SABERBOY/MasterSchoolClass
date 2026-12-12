"""Small regression cases, including the failures seen during development."""
from pathlib import Path
import json,sys,unittest,itertools,copy
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"experiment"),str(ROOT/"offline")]
from analyze_online import response,frac,objective
from activation import dispatch,invalid,Scene
from inference import exact_win,holm,signed_rank,interval_by_scenario,survival,prospective_power,paired_cell
from verify import parse,prune,run,VALS,expected,repair,SCHEMA
from synthesis import tasks
from order import prompt
from scipy.stats import binomtest
import numpy as np,jsonschema

def steps(vals,switch=5):
    return [dict(tick=str(i*5),active=z,source="llm",micro_count=str(m),blue_hp=str(b),red_hp=str(r),switched=int(i*5==switch)) for i,(z,m,b,r) in enumerate(vals)]
def case(t,reason,z):
    return dict(apply_tick=str(t),verdict=reason,proposed=z)

class DispatchTests(unittest.TestCase):
    def test_preempted_then_executed(self):
        ts=steps([("Hold",0,120,90),("Hold",3,110,80),("Push",2,105,70)])
        self.assertEqual(list(dispatch([case(0,"accepted","Hold"),case(10,"accepted","Push")],ts,15)),[5,10])
    def test_never_executed(self):
        ts=steps([("Hold",0,100,100),("Push",3,100,100)])
        self.assertEqual(list(dispatch([case(0,"accepted","Hold"),case(5,"drift","Push")],ts,10)),[None,None])
    def test_ended_does_not_displace(self):
        ts=steps([("Hold",0,100,100),("Hold",2,100,100)])
        self.assertEqual(list(dispatch([case(0,"accepted","Hold"),case(-1,"ended","Push")],ts,10)),[5,None])
    def test_duplicate_tag_counts_new_delivery(self):
        ts=steps([("Hold",5,100,100)]*2)
        self.assertEqual(list(dispatch([case(0,"accepted","Hold"),case(5,"accepted","Hold")],ts,10)),[0,5])
    def test_missing_ratio(self):self.assertIsNone(frac(0,0))
    def test_path(self):
        self.assertEqual(objective(dict(proposed="Flank",focus_live=1,red_center_y=4.0)),"")
        self.assertEqual(objective(dict(proposed="Flank",focus_live=1,red_center_y=4.01)),"path")
    def test_binding_sensitivity(self):
        p=[(-7,i,100) for i in range(5)]+[(3,i,100) for i in range(5)]
        def scene():
            return Scene({"pawns":" ".join(str(v) for pawn in p for v in pawn),"pads":"1 1 1 1 1 1","tick":0})
        a=scene();p[a.focus]=(2,0,0);b=scene();b.pads[a.pad]=0
        self.assertEqual(invalid(a,b,"Push"),"target")
        self.assertEqual(invalid(a,b,"Push",True),"")
        self.assertEqual(invalid(a,b,"Hold"),"cover")
        self.assertEqual(invalid(a,b,"Hold",True),"")
        self.assertEqual(invalid(a,b,"Retreat"),"")
    def test_response_ignores_preemption(self):
        ts=steps([("Push",5,80,60),("Push",4,80,60),("Hold",0,80,60),("Hold",2,80,60),("Hold",2,80,60)])
        r=response(ts,25)
        self.assertEqual((r["response_time_s"],r["response_event"]),(1.,1))
        self.assertEqual((r["recovery_time_s"],r["recovery_event"]),(2.,1))
    def test_censoring(self):
        ts=steps([("Push",5,90,70)]*3)
        x=response(ts,15)
        self.assertEqual((x["response_event"],x["recovery_event"],x["recovery_time_s"]),(0,0,1.))
        self.assertIsNone(response(steps([("Push",1,100,100)],None),5)["response_event"])

class TreeTests(unittest.TestCase):
    def test_no_duplicates(self):
        with self.assertRaises(ValueError):parse('{"bt":["always:Wait"],"bt":["always:Wait"]}')
    def test_ignore_unknown(self):
        with self.assertRaises(jsonschema.ValidationError):parse('{"bt":["always:Wait"],"code":"bad"}')
    def test_equivalence(self):
        tree=[(0,0),(2,2),(2,3),(7,7),(1,1)]
        self.assertEqual(prune(tree),[(0,0),(2,2),(7,7)])
        self.assertTrue(all(run(tree,v)==run(prune(tree),v) for v in VALS))
    def test_single_local_edit(self):
        t=tasks()[0];gold=[(i,i) for i in t["order"]]
        v=(False,)*7+(True,)
        self.assertEqual(repair(t,gold[:-1],v),gold)
    def test_permutation(self):
        for t in tasks():
            a,b=prompt(t,True),prompt(t,False)
            self.assertEqual(a["messages"][0],b["messages"][0])
            lines=lambda z:z["messages"][1]["content"].splitlines()
            self.assertEqual(sorted(lines(a)),sorted(lines(b)))
            self.assertNotEqual(lines(a),lines(b))
            self.assertEqual(a["structured_outputs"],b["structured_outputs"])
    def test_25_unique_specs(self):
        self.assertEqual(len({tuple(expected(t,v) for v in VALS) for t in tasks()}),25)

class StatsTests(unittest.TestCase):
    def test_discordant(self):
        self.assertAlmostEqual(exact_win([1]*8,[0]*7+[1])["p"],2/128)
        self.assertEqual(exact_win([0,1],[0,1])["p"],1)
    def test_signed_rank_with_ties(self):
        self.assertAlmostEqual(signed_rank([2,1,2,1,0],[0]*5)["p"],2/16)
        self.assertEqual(signed_rank([1,2],[1,2])["p"],1.)
    def test_holm_monotone(self):
        self.assertTrue(np.allclose(holm([.04,.009,.02,.8]),[.08,.036,.06,.8]))
        with self.assertRaises(ValueError):holm([.1,None])
    def test_scenario_resampling(self):
        a=interval_by_scenario([1,1,2,2],[1,-1,.2,-.2])
        self.assertEqual((a["lo"],a["hi"]),(0,0))
        with self.assertRaises(ValueError):interval_by_scenario([1,1],[.1,.2])
    def test_pair_integrity(self):
        r=[dict(scenario=i,train_seed=17,opponent="Counter",result=1) for i in range(5)]
        with self.assertRaises(ValueError):paired_cell(r,r[:-1],"result","win")
        with self.assertRaises(ValueError):paired_cell(r,r+r[:1],"result","win")
        self.assertEqual(paired_cell(r,list(reversed(r)),"result","win")["delta"],0)
    def test_km(self):
        self.assertAlmostEqual(survival([1,2,3],[1,0,1],3)["rmst"],1+2*2/3)
        self.assertIsNone(survival([1],[0],2)["rmst"])
        self.assertEqual(survival([1,1],[0,1],1)["median"],1)
    def test_power_by_enumeration(self):
        from scipy.stats import binom
        for alpha in [.05,.01]:
            exact=0
            for k in range(1,16):
                for x in range(k+1):
                    if binomtest(x,k,.5).pvalue<=alpha:
                        exact+=binom.pmf(k,15,.4)*binom.pmf(x,k,.625)
            self.assertAlmostEqual(exact,prospective_power(15,.4,.1,alpha),places=10)
            self.assertLessEqual(prospective_power(100,.3,0,alpha),alpha)

if __name__=="__main__":unittest.main()
