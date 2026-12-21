"""Unit controls, separate from all measured samples."""
import unittest
from base4 import *
from a_run import schedule,A1
from temporal import plans,temporal_values
from local_history import plan
import refit
from ranker import prior
from bridge4 import evaluated,extra,HONLY,HEX

class Mechanics(unittest.TestCase):
    def test_rotation_and_no_reuse(self):
        all_scenes=set()
        for tasks,n in [(plan(),80),(schedule(),64),(plans(),192),(refit.panel(),128)]:
            s={scene for j in tasks for scene in range(j['start'],j['start']+j['n'])}
            self.assertTrue(all_scenes.isdisjoint(s))
            self.assertEqual(len(s),n);all_scenes|=s
            self.assertEqual(len({location(j) for j in tasks}),len(tasks))
            self.assertTrue(all(j['arms']==['Shield'] and set(j['lags'])==set(LAGS) for j in tasks))
        self.assertEqual(len(refit.edges()),12)

    def test_visible_bonus_and_coverage(self):
        obs=np.array([[200,400,4,5,4,0,0,0],[300,300,3,3,11,1,0,0],
                [300,300,3,3,5,3.5,0,0],[300,300,3,3,4.9,3.6,0,0],[300,300,3,3,10,4,0,0]])
        p=np.arange(25).reshape(5,5)/3.
        c=factorial(obs,p)
        rule=prior(obs,None,'State')
        self.assertEqual(rule.argmax(1).tolist(),[4,1,3,0,2])
        for a,b in [(S1,S0),(F1,F0)]:
            np.testing.assert_allclose(c[a]-c[b],.02*rule,atol=1e-12,rtol=0.)
        v=extra()
        np.testing.assert_allclose(evaluated(v[HONLY],obs,None)+evaluated(v[HEX],obs,None),
                                   c[S0]+c[S1],atol=1e-12,rtol=0.)

    def test_factorial_with_known_extreme_corner(self):
        # Only the all-one cell wins. Effect at order n is exactly 2**(n-3).
        x=[dict(scene=i,label=k,win=int(key==(1,1,1))) for i in range(2)
             for key,k in refit.CODES.items() for _ in range(36)]
        y=list(refit.effects(x))
        self.assertEqual(len(y),7)
        for r,v in y:self.assertEqual(r['delta'],2**(r['label'].count('*')-2))
        for t in x:t['win']=1-t['win']
        for r,v in refit.effects(x):self.assertEqual(r['delta'],-2**(r['label'].count('*')-2))

    def test_clustered_inference(self):
        self.assertEqual(exact_rank([0]*64),(0,1))
        self.assertEqual(exact_rank([1]*6),(6,2/64))
        self.assertEqual(exact_binary(0,8),2/256)
        r=estimate([1,1,1,1])
        self.assertEqual((r['delta'],r['lo'],r['hi']),(1,1,1))
        self.assertEqual([r['holm'] for r in holm([dict(p=.5),dict(p=.01),dict(p=.014)])],[.5,.03,.03])

if __name__=='__main__':unittest.main(verbosity=2)
