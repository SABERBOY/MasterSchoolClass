"""Adversarial bookkeeping checks on synthetic values only. No manufactured outcomes in any archive."""
import unittest
from c_joint import *
from c_fit import weighting
from raw_check4 import signed_probability
from ranker import terms
from unittest.mock import patch

class Maps(unittest.TestCase):
    def test_projected_half_tie(self):
        from atlas import scaled_projection
        site,blue,red=np.asarray([[[-5,-7]],[[-5.698974609375,-3.716287851333618]],
                    [[-2.54563307762146,4.999035358428955]]],np.float32)
        result=scaled_projection(site,blue,red)
        self.assertEqual(result.dtype,np.float32)
        self.assertEqual(result[0],-28.5)
        self.assertEqual(np.rint(result)[0],-28)

    def test_source_lanes(self):
        from c_run import source_lanes
        for stage in ('C0','C1','C2'):
            plan,lanes=source_lanes(stage)
            self.assertEqual(plan,tasks(stage))
            self.assertEqual(len(lanes),3)
            for s,lane in zip(SEEDS,lanes):
                self.assertEqual(lane,[t for t in plan if t['seed']==s])
                self.assertEqual(sum(map(size_k,lane)),TOTALS[stage]//3)
                self.assertTrue(all(set(r['profiles'])==set(TRAIN_MAPS) for r in lane))
        for stage in ('C3real','C3local','C7'):
            self.assertRaises(ValueError,source_lanes,stage)

    def test_holdout(self):
        self.assertEqual(len(list(catalog())),54)
        self.assertEqual(len(set(sites(m).tobytes() for m in HELD)),3)
        self.assertEqual(len(BLOCKS),3)
        for name in DESIGN:
            z=tasks(name)
            for t in z:
                if name in ('C0','C1','C2'):self.assertFalse(set(t['profiles'])&set(HELD))
                elif name=='C7':
                    self.assertEqual(set(t['profiles']),set(EVAL_MAPS))
                    self.assertEqual(t['start']//1000,1043)
                else:self.assertIn(name,STAGES)
                if t['kind']=='HardF':self.assertEqual(set(t['profiles']),set(HELD))
            self.assertEqual(sum(map(size_k,z)),TOTALS[name])
        self.assertEqual(sum(len(panels(k)) for k in STAGES),88)
        self.assertNotIn('C7',STAGES)
        self.assertEqual(len(panels('C7')),14)
        self.assertEqual(len(tasks('C7')),48)

    def test_weights(self):
        rows=[dict(profile=m,collector=c,episode=str(i)) for m in TRAIN_MAPS for c in TRAINERS for i in range(3) for _ in range(i+1)]
        w,data=weighting(rows)
        self.assertTrue(np.allclose(w[:6],[1/30,1/60,1/60,1/90,1/90,1/90]))
        self.assertTrue(np.allclose([r['weight'] for r in data],.1))
        self.assertRaises(ValueError,weighting,rows[6:])

    def test_columns_and_no_site(self):
        x=np.array([[400,401,4,5,9,2,1,0],[400,401,4,5,9,-1,1,0]],float)
        a=np.array([[45,16,6,1,1,-14,60],[45,0,0,0,0,0,-1]],float)
        for k,n in zip(DIRECT,[66,136,171]):
            self.assertEqual(terms(full_features(x,a,k)).shape,(2,n))
            params=dict(kind=k,guard='',S0=locked()[S0])
            params[k]=dict(linear=np.zeros((n,5)).tolist())
            p,z=decisions(params,x,a,None)
            self.assertEqual(p,[k,'Base'])
            self.assertTrue(np.allclose(z[1],predict(params['S0'],x[1:],None)[0]))

    def test_trigger_borders(self):
        x=np.array([[300,300,3,3,d,p,0,0] for d,p in [(9,3.5),(9,3.5),(9,3.5),(9,3.5),(9,3.6),(10,4.9),(10,5),(10,-1),(10.1,3)]])
        a=np.zeros((len(x),7));a[:,0]=[19,20,21,19,30,30,30,30,30]
        m=np.array([-.0200001,-.02,-.5,.02,.02,.02,.02,.02,.02])
        with patch('geo_policy.margin',return_value=m):
            for kind,bits in [('Hard','111100000'),('Strong','011000000'),('Margin','010100000'),
                                ('Extend','011100000'),('Forecast','010111000')]:
                self.assertEqual(''.join(map(str,protective(kind,x,a,{}).astype(int))),bits)

    def test_choice_priority_and_floor(self):
        rows=[]
        for k in [S0,*[n+'S' for n in OPTIONS]]:
            for m in TRAIN_MAPS:
                for j in range(1152):
                    rows.append(dict(label=k,profile=m,result=int(j<500),E2=0,continued_bad=0))
        self.assertEqual(qualify(rows,[])['chosen'],'Strong')
        self.assertEqual(qualify(rows,[dict(label='StrongS',source='Protect')])['chosen'],'Margin')
        for k in OPTIONS:
            v=[r for r in rows if r['profile']==TRAIN_MAPS[0] and r['label']==k+'S']
            for r in v[:24]:r['result']=0
        self.assertFalse(qualify(rows,[])['passed'])
        v[23]['result']=1
        a=qualify(rows,[])
        self.assertTrue(a['passed'])
        self.assertEqual(a['chosen'],'Forecast')

    def test_equal_layout_weight_and_rank(self):
        z=[0.,1.,-.5,1.]
        self.assertAlmostEqual(balance(dict(zip(HELD,z)),BLOCKS),1/3)
        self.assertAlmostEqual(balance(dict(zip(HELD,z)),SUPPORTS['position']),-.25)
        self.assertNotEqual(balance(dict(zip(HELD,z)),BLOCKS),mean(z))
        for data in ([0]*32,[1,2,-2,-3,0],[1]*32,[-1]*7+[2]*4+[0]*21,[1,1,1,1]):
            n,p=exact_rank(data)
            self.assertEqual(signed_probability(data),(p,n))
        self.assertAlmostEqual(estimate([1]*32)['p'],2/2**32)

    def test_all_ten_comparisons(self):
        rows=[dict(label=k,ref=b,scene=s,profile=m,win=v,advantage=3*v)
              for k,b in PRIMARY for s in range(1043000,1043032)
              for m,v in zip(HELD,[0,1,-1,1]) for _ in range(36)]
        result,detail,clusters=rollup(rows)
        self.assertEqual((len(result),len(clusters)),(10,320))
        for r in result:
            self.assertAlmostEqual(r['delta'],1/6)
            self.assertAlmostEqual(r['holm'],20/2**32)
            self.assertEqual(r['direction'],1)
        self.assertTrue(all(r['delta']==-.5 for r in detail if r['scope']=='position'))
        self.assertRaises(ValueError,rollup,rows[1:])

    def test_source_selection_safety(self):
        from raw_check4 import map_tests
        rows=[dict(label=k,profile=m,scene=s,seed=a,opponent=o,lag=t,E2=0,continued_bad=0,
                   wins=int(k=='StrongS'),result=int(k=='StrongS'))
              for k,m in panels('C2') for s in range(1042000,1042032)
              for a,o,t in itertools.product(SEEDS,OPP,LAGS)]
        next(x for x in rows if x['label']=='StrongS')['continued_bad']=1
        ref=qualify(rows,[])
        self.assertEqual((ref['passed'],ref['chosen']),(True,'Margin'))
        with patch('raw_check4.jsonfile',side_effect=lambda p:ref if p.name=='selection.json' else []):
            self.assertEqual(map_tests('C2',rows,Path('source_test')),[])
            ref['criteria'][0]['invalid']=0
            self.assertRaises(ValueError,map_tests,'C2',rows,Path('source_test'))

    def test_raw_joint_formulas(self):
        # All draws and deliberately extreme gains. Both independent checks must agree.
        from raw_check4 import map_tests
        rows=[dict(label=k,profile=m,scene=s,seed=a,opponent=o,lag=t,E2=0,continued_bad=0,
                   wins=int(k in ('GuardF','GuardS') and m in HELD))
              for name in STAGES for k,m in panels(name) for s in range(1043000,1043032)
              for a,o,t in itertools.product(SEEDS,OPP,LAGS)]
        table_rows=[]
        for k,b in PRIMARY:
            better=k in ('GuardF','GuardS') and b!='GuardS'
            table_rows.append(dict(label=k,ref=b,nonzero=32 if better else 0,p=2/2**32 if better else 1.,
                      delta=int(better),lo=int(better),holm=20/2**32 if better else 1.))
        sample=dict(weakest=0,passed=True)
        mirror=dict(local=sample,model=sample,passed=True)
        with patch('raw_check4.jsonfile',return_value=mirror),patch('raw_check4.readcsv',return_value=table_rows):
            self.assertEqual(len(map_tests('C3',rows,Path('.'))),10)
            table_rows[0]['delta']=.5
            self.assertRaises(ValueError,map_tests,'C3',rows,Path('.'))

if __name__=='__main__':unittest.main(verbosity=2)
