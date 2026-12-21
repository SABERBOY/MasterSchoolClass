"""C8 pairing and denominator checks. Test-only fixtures never enter proof4."""
import unittest
from split_text import *

class SplitTests(unittest.TestCase):
    def test_selection(self):
        inp=[];ev=[]
        for m in reversed(EVAL_MAPS):
            for s in range(START,START+N):
                for k in CONTEXTS:
                    for j in range(2):
                        item=dict(profile=m,scene=s,context=k,episode=f'{s}/{m}/{j}',id=1,case_id=f'{s}/{m}/{j}/{k}')
                        ok=s!=START or j>0
                        if ok:inp.append(item)
                        ev.append(dict(**item,eligible='matched' if ok else 'ended'))
        x,y=stratify(inp,ev)
        self.assertEqual((len(x),len(y)),(1344,1344))
        self.assertEqual(stratify(list(reversed(inp)),list(reversed(ev))),(x,y))
        self.assertEqual(x[0]['profile'],EVAL_MAPS[0])
        self.assertTrue(x[0]['episode'].endswith('/1'))
        self.assertTrue(all(set(r['order'].split())==set(TEXTS) for r in x))
        self.assertRaises(ValueError,stratify,inp[1:],ev)
    def test_missing(self):
        rows,support=stratify([],[])
        self.assertEqual((rows,len(support)),([],1344))
        self.assertTrue(all(r['not_entered']==36 and not r['selected'] for r in support))
    def test_text(self):
        q=dict(episode='x',history=True,blue_hp=201,red_hp=300,blue_alive=4,red_alive=5,hp_swing=0,closing=-0.0,
               distance=4.3,pad_distance=1.9,guard_percent=10,nearest_charge=3,live_count=2,blue_shelter=3,
               red_shelter=0,toward=0,radial=35)
        seq=list(requests([dict(case_id='c',order=' '.join(TEXTS))],{'c':q}))
        self.assertEqual(len(seq),20)
        for j in range(5):
            a,b,c,d=[seq[i*5+j]['body']['messages'][1]['content'] for i in range(4)]
            self.assertTrue(a.endswith('by -0.0.'))
            self.assertTrue(b.startswith(a) and c.startswith(a))
            self.assertEqual(d,b+c[len(a):])
            self.assertNotIn('charges',c)
            self.assertNotIn('projection',b)
        self.assertRaises(ValueError,body,q,'Extra',0)
    def fixture(self):
        rr=[]
        for s in range(START,START+N):
            for m in EVAL_MAPS:
                for k in ('Close','Mid'):
                    if k=='Mid' and m==HELD[1]:continue
                    for i,t in enumerate(TEXTS):
                        good=(m!=HELD[2] or s!=START)
                        gain=0 if t=='Original' else .06 if m==HELD[1] else .03 if m==HELD[0] else 0.
                        value=.5+gain if good else None
                        rr.append(dict(variant=t,case_id=f'{s}/{m}/{k}',profile=m,scene=s,context=k,usable=int(good),
                                      Raw_u=value,Fusion_u=value))
        return rr
    def test_macro(self):
        tests,units,d=inference(self.fixture())
        self.assertEqual((len(tests),len(units),len(d)),(12,12*31,32))
        self.assertEqual(d[0]['retained'],0)
        self.assertEqual(tests[0]['scenes'],31)
        self.assertEqual(tests[0]['cases'],31*7)
        self.assertAlmostEqual(tests[0]['delta'],.015)
        self.assertAlmostEqual(tests[5]['delta'],-.015)
        self.assertEqual(tests[0]['direction'],1)
        self.assertEqual(tests[5]['direction'],-1)
        self.assertEqual(tests[3]['direction'],0)
    def test_holes(self):
        data=self.fixture()
        self.assertRaises(ValueError,inference,data[1:])
        self.assertRaises(ValueError,inference,data+[data[0]])
        self.assertRaises(ValueError,inference,[x for x in data if x['profile']!=HELD[-1]])
        data[0]['usable']=0
        self.assertRaises(ValueError,inference,data)
    def test_invalid_scored(self):
        r=dict(episode='a',case_id='a',profile='b',scene=START,seed=43,lag=5,context='Mid',id=1,usable=0,invalid=1)
        r.update(dict(zip(OBS,[400,400,4,4,7.,-1.,0.,0.])))
        calls=[dict(case_id='a',variant=v,tag=t,score=float(5-i),inputs=100,outputs=2)
               for v in TEXTS for i,t in enumerate(TAGS)]
        out=list(score([r],calls))
        self.assertEqual(len(out),4)
        self.assertTrue(all(x['Raw_u'] is None and x['Fusion_win'] is None for x in out))
        self.assertEqual(describe(out)['usable'],0)
        self.assertRaises(ValueError,lambda:list(score([r],calls[:-1])))
if __name__=='__main__':unittest.main(verbosity=2)
