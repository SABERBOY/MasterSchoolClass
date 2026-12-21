"""Only frozen inputs and synthetic boundary cases. Never access C3, C5 or C6 outcome summaries."""
from route_run import *
import unittest

class RouteTests(unittest.TestCase):
    def test_threshold_and_exhaustion(self):
        x=np.array([[400,270,4,3,8.5,p,0,0] for p in (2,2,2,0,7,-1,-1)])
        a=np.array([[g,c,min(c,1),0,0,-14,60] for g,c in ((10,4),(19,6),(20,2),(21,1),(35,1),(45,0),(0,0))],float)
        m=arms()
        paths,v=routed(m['Route'],x,a,None)
        self.assertEqual(paths,['Plus','Plus','Resource','Resource','Resource','Plus','Plus'])
        for i,p in enumerate(paths):
            value=decisions(m[S1 if p=='Plus' else 'Resource'],x,a,None)[1]
            self.assertTrue(np.allclose(value[i],v[i],rtol=0,atol=1e-12))
        # No projection and no control-point radius may alter this policy.
        a[:,5:]=0
        p,y=routed(m['Route'],x,a,None)
        self.assertEqual(paths,p)
        self.assertTrue(np.array_equal(y,v))

    def test_design(self):
        plans=panels11()
        self.assertEqual(sum(len(v) for v in plans.values()),666)
        scenes=set()
        for k in ROUTES_ALL:
            a,n,w,_,profiles=settings(k)
            self.assertEqual(len(profiles),7 if k=='C10' else 4 if k=='C110' else 16)
            self.assertTrue(set(profiles).isdisjoint(TRAIN_MAPS) if k!='C10' else set(profiles)==set(EVAL_MAPS))
            self.assertEqual(assignments(k),plans[k])
            if k=='C10':scenes.update(range(a,a+n))
            else:self.assertTrue(scenes.isdisjoint(range(a,a+n)))
            for r in plans[k]:
                self.assertEqual(r['arms'],['Shield'])
                self.assertEqual(r['n'],w)
        self.assertEqual(len(scenes),96)
        self.assertEqual(len(sample()[0]),25)
        self.assertEqual({resources(k)[1] for k in register11()},{65,85})
        self.assertEqual({resources(k)[0][0] for k in register11()},{2,10})

    def test_split_plan(self):
        prog=SplitPolicy('C10')
        self.assertEqual(set(prog.models),set(LOCAL_ARMS))
        self.assertEqual({prog.properties(k)['backend'] for k in LOCAL_ARMS},{'local'})
        self.assertEqual(prog.models[S1],load(DEPLOY/(S1+'.json')))
        self.assertEqual(prog.models['Route'],dict(prog.models['Resource'],kind='Route'))
        self.assertRaises(ValueError,receipt,'C5')
        self.assertRaises(ValueError,receipt,'C3local')

if __name__=='__main__':unittest.main(verbosity=2)
