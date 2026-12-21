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

    def test_two_conditions_one_place(self):
        import route_report as m
        x=np.zeros((7,96,36))
        x[:3]=99
        x[3]=1
        self.assertTrue(np.allclose(m.balanced(x),1/6))
        x[4]=1
        self.assertTrue(np.allclose(m.balanced(x),1/3))
        x[5]=1
        x[6]=-1
        self.assertTrue(np.allclose(m.balanced(x),1/3))

    def test_ranges_and_interaction(self):
        import route_report as m
        from route_verify import at_range,TESTS,profiles
        self.assertEqual(tuple(m.PAIRS),TESTS)
        for k in ROUTES_ALL:self.assertEqual(tuple(settings(k)[-1]),profiles(k))
        q=np.random.default_rng(777).normal(size=(25,24,2,2))
        terms=list(m.decompose(q))
        self.assertEqual(len(terms),36)
        for key,part,mat in terms:
            for i,j in ((0,0),(2,19),(23,23)):
                base=at_range(q[0,j].flatten())[key]
                new=at_range(q[i+1,j].flatten())[key]
                self.assertAlmostEqual(mat[i,j],{'held':new,'anchor':base,'shift':new-base}[part])

    def test_crossed_weights(self):
        import route_report as m
        v=np.random.default_rng(313).integers(-36,37,(24,24))/36.
        # Direct indexing without the matrix-weight calculation used in publication.
        rng=np.random.default_rng(96907)
        x,y=[rng.integers(0,24,(20000,24)) for _ in range(2)]
        a,b=m.draws()
        self.assertTrue(np.array_equal(x,a) and np.array_equal(y,b))
        rows=m.cross_interval([{}],[v])
        direct=np.concatenate([v[x[i:i+500,:,None],y[i:i+500,None,:]].mean((1,2)) for i in range(0,20000,500)])
        for name,w in [('cross',direct),('scene',v.mean(0)[y].mean(1)),('layout',v.mean(1)[x].mean(1))]:
            for s,z in zip(['lo','hi'],np.quantile(w,[.025,.975])):
                self.assertAlmostEqual(rows[0][name+'_'+s],z,places=9)

if __name__=='__main__':unittest.main(verbosity=2)
