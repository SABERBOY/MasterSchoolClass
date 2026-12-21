"""Small known-case tests for the opening ceiling and locking code. Synthetic only."""
import unittest
from ambiguity import (ambiguity,fit,compare_frozen,optim,balanced,OBS,TAGS,SCORES,SEEDS,OPP,product,counterexamples)

def panel(scene=11):
    v=[]
    for i,(lag,seed,opp) in enumerate(product((5,15,30),SEEDS,OPP)):
        z=dict(episode=f'{scene}-{i}',case_id=f'{scene}-{i}',scene=scene,lag=lag,seed=seed,opponent=opp,
               prompt_key='example',tag=TAGS[3],usable=1,**{k:0 for k in (*OBS,*SCORES)})
        for j,t in enumerate(TAGS):
            z['win_'+t]=int(j==(5,15,30).index(lag))
            z['u_'+t]=float(z['win_'+t])
        v.append(z)
    return v

class Information(unittest.TestCase):
    def test_lag_is_only_informative(self):
        v,tab=balanced(panel(),1)
        self.assertEqual(len(v),36);self.assertEqual(tab[0]['included'],1)
        bounds,_,steps,shares=ambiguity(v)
        self.assertEqual(len(steps),36)
        for r in shares:
            self.assertAlmostEqual(r['mean'],2/3 if r['factor']=='lag' else 0)
        self.assertEqual(bounds[0]['common'],0)
        self.assertEqual(bounds[0]['conflicts'],36)
        self.assertEqual(len(counterexamples(v)),1)
    def test_missing_condition_and_duplicate(self):
        with self.assertRaises(ValueError):balanced(panel()[:-1],1)
        with self.assertRaises(ValueError):balanced(panel()+panel(),2)
        v=panel();v[0]['prompt_key']='changed';self.assertEqual(len(balanced(v+panel(12),2)[0]),36)
        v=panel();v[3]['usable']=0;self.assertEqual(len(balanced(v+panel(13),2)[0]),36)
    def test_tied_common_choice(self):
        v=panel();t=optim(v,'win')
        self.assertEqual(t['choice'],TAGS[0]);self.assertEqual(t['has_common'],0)
        for r in v:r['win_'+TAGS[-1]]=1
        t=optim(v,'win')
        self.assertEqual(t['common'],TAGS[-1]);self.assertEqual(t['lost'],0)
    def test_freeze_before_cross_application(self):
        f=fit(panel());self.assertEqual(len(f),80)
        test=panel(12)
        _,results,miss=compare_frozen(test,f)
        self.assertEqual(miss,{});self.assertEqual(len(results),8)
        for a in results:self.assertAlmostEqual(a['u_diff'],2/3 if 'lag' in a['known'] else 0)
        for r in test:
            for z in TAGS:r['u_'+z]=1-r['u_'+z]
        _,results,miss=compare_frozen(test,f)
        for a in results:self.assertAlmostEqual(a['u_diff'],-2/3 if 'lag' in a['known'] else 0)
        _,again,miss=compare_frozen(test,f[:-1])
        self.assertEqual(len(again),7);self.assertEqual(sum(miss.values()),1)

if __name__=='__main__':unittest.main(verbosity=2)
