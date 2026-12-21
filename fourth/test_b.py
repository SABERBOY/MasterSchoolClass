"""Small structural tests. No simulated outcome enters a results table."""
import unittest
from b_report import *
from b_branches import range_ratio

class Situations(unittest.TestCase):
    def test_model_revision_on_capture(self):
        import wording,split_text
        from relay import REV
        self.assertEqual((wording.REV,split_text.REV),(REV,REV))

    def test_envelope(self):
        from envelope import resample,design,DRAWS,B9_SEED
        from book4 import methods8
        from substitution import cells
        defs=list(design())
        self.assertEqual(len(set(defs)),60)
        self.assertEqual({k for u,v,z in defs for k in (u,v)},set(arms())|set(cells())|set(methods8()))
        # Synchronized opposite contrasts, all other columns constant, known exact bootstrap using one margin.
        basis=np.tile(np.arange(60)%37,(96,1))
        basis[:,0]=np.where(np.arange(96)<48,14,-36);basis[:,3]=-basis[:,0]
        totals,width,edge,sup=resample(basis)
        z=np.random.default_rng(B9_SEED).integers(0,96,(DRAWS,96))
        direct=50*(z<48).sum(axis=1)-36*96
        np.testing.assert_array_equal(sup,abs(direct-totals[0]))
        self.assertEqual(width,sorted(sup)[47499])
        self.assertEqual(edge[0,0],-edge[1,3])
        self.assertEqual(edge[1,1],96)
        with self.assertRaises(Exception):resample(basis[:-1])
        with self.assertRaises(Exception):resample(basis.astype(float))
    def test_stored_and_novel(self):
        from book4 import lookup_rule,INDEX,methods8,branches
        from book_replay import swap
        m=load(INDEX/'index.json')
        q=next(t for t in load(P/'A1/schedule.json') if t['kind']==F0)
        x=lines(P/'A1'/location(q)/'rpc.jsonl')[2]
        for rows,route in [(m['Rows'],'Stored'),({},'Unseen')]:
            a,b=swap(x,F0,dict(m,Rows=rows))
            self.assertEqual(a['tag'],x['reply']['tag'])
            self.assertEqual(b['route'],route)
        trace=dict(x,reply=dict(x['reply'],ranks=[-900.]*5))
        with self.assertRaises(Exception):swap(trace,F0,m)
        self.assertEqual(len(methods8()),len(branches()))
    def test_design(self):
        design=plan()
        self.assertEqual(set(arms()),{x['kind'] for x in design})
        self.assertEqual(len({location(x) for x in design}),1440)
        self.assertEqual(len(PAIRS),18)
        self.assertEqual(len({t['start'] for t in design}),24)
        self.assertTrue(all(x['arms']==['Shield'] and x['profiles']==[MAIN] for x in design))

    def test_public_thresholds(self):
        z=lambda b,r,d,p,x:context((b,r,4,3,d,p,x,.1))
        self.assertEqual(z(260,400,4,0,0),'Cover')
        self.assertEqual(z(259,400,10,-1,0),'Distress')
        self.assertEqual(z(371,300,11,0,-30),'Distress')
        self.assertEqual(z(371,300,10,0,-29),'Lead')
        self.assertEqual(z(370,300,11,0,-29),'Approach')
        self.assertEqual(z(370,300,10,3.6,0),'Mid')
        self.assertEqual(z(370,300,4.9,-1,0),'Close')
        self.assertEqual(z(370,300,5,-1,0),'Mid')
        for c in CONTEXTS:
            for i in (0,1):
                a=arms()
                self.assertEqual(sum(access(a[targeted(t,i)],c)=='Fusion' for t in CONTEXTS),1)
                self.assertEqual(a[targeted(c,i)]['bonus'],a[STATE[i]]['bonus'])

    def test_numerical_inputs(self):
        a=np.asarray([[250,350,3,4,5,3.6,-30,0.],[250,350,3,4,5,3.6,-30,-0.]])
        self.assertEqual(len(set(sample_indices(a,15418))),1)
        self.assertEqual(lex_features(a).shape,(2,20))
        self.assertTrue(np.array_equal(*raw_code(a)))

    def test_empty_and_exposed_blocks(self):
        x=[dict(scene=STARTB,entered=1,win_delta=1),dict(scene=STARTB,entered=0,win_delta=0),
           dict(scene=STARTB+1,entered=1,win_delta=-1)]
        self.assertEqual(exposure_rate(x)['exposed_delta'],0)
        self.assertEqual(range_ratio(x,lambda r:r['win_delta'])[0],0)
        self.assertEqual(range_ratio([],lambda r:r),(None,None,None))
        self.assertIsNone(exposure_rate(x[1:2])['exposed_delta'])
        x[1]['win_delta']=1
        with self.assertRaises(Exception):exposure_rate(x[1:2])
if __name__=='__main__':unittest.main(verbosity=2)
