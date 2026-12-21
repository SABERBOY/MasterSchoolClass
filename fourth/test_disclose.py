"""Boundary, prompt, pairing, and independent signed-rank checks with artificial fixtures."""
import unittest
from copy import deepcopy
from c_visible import *
from disclose import supplement
from visible_check import replay_tests

def sample():
    return dict(episode='trial',guard_percent=45,nearest_charge=2,live_count=4,blue_shelter=2,red_shelter=1,
                toward=-14,radial=60,pad_distance=3.5,snapshot_tick=0)

class DisclosureChecks(unittest.TestCase):
    def test_sentences(self):
        q=sample()
        one=' Cover reduces damage by 45%. Active pads: 4. Nearest pad charges: 2. Sheltered players: Blue 2, Red 1.'
        two=' Nearest pad projection toward Red from Blue: -1.4. Distance from that pad to arena center: 6.0.'
        self.assertEqual(supplement(q),one+two)
        self.assertEqual(supplement(q,True,False),one)
        self.assertEqual(supplement(q,False,True),two)
        self.assertEqual(supplement(q,False,False),'')
        self.assertIn('+0.0.',supplement(dict(q,toward=0)))
        self.assertIn('+1.4.',supplement(dict(q,toward=14)))
        self.assertEqual(supplement(dict(episode='hardware')),'')
    def test_no_location(self):
        e=dict(sample(),nearest_charge=0,live_count=0,pad_distance=-1,red_shelter=0,blue_shelter=0,toward=0,radial=-1)
        self.assertEqual(supplement(e,False,True),' No active pad location.')
        for k in ('nearest_charge','live_count','red_shelter','blue_shelter','radial'):
            self.assertRaises(ValueError,supplement,dict(e,**{k:1}))
        self.assertRaises(ValueError,supplement,dict(e,guard_percent=None))
    def test_copy(self):
        q=sample()
        x=dict(query=q,reply=dict(source='Fusion'),wire=[dict(messages=[dict(role='system',content=str(j)),
               dict(role='user',content='Start.'+supplement(q))]) for j in range(5)])
        original=deepcopy(x);y=simplified(x)
        self.assertEqual(x,original)
        self.assertTrue(all(v['messages'][1]['content']=='Start.' for v in y['wire']))
        x['wire'][3]['messages'][1]['content']+=' '
        self.assertRaises(ValueError,simplified,x)
        self.assertRaises(ValueError,simplified,dict(original,query=dict(q,radial=63)))
    def test_prefix(self):
        q=sample()
        req=dict(query=q,reply=dict(source='Fusion',probes=[dict(value=k) for k in range(5)],original='Push',tag='Hold'),
                 wire=[dict(messages=[dict(role='system',content=str(j)),dict(role='user',content='Start.'+supplement(q))]) for j in range(5)])
        base=deepcopy(simplified(req));base['reply']['tag']='Push'
        base['reply']['probes'][1]['value']=0
        game=dict(episode='ep',digest='same',win=1,scene=2,lag=5,label='MapF',result=1,profile='m',opponent=1,seed=97,tokens=87,invocations=5)
        s=dict(pre='0',post='1',micro='1',emergency='0',tick='0',actions='a',tag='Push')
        e=prefix_trace(game,dict(game,label=F0),([s],[req]),([s],[base]))
        self.assertEqual((e['first_question'],e['first_tag'],e['first_action'],e['split']),(0,0,-1,-1))
        self.assertRaises(ValueError,prefix_trace,game,game,([dict(s,actions='b')],[req]),([s],[base]))
        base['reply']['probes'][1]['value']=1
        self.assertRaises(ValueError,prefix_trace,game,game,([s],[req]),([s],[base]))
    def test_balanced_weights(self):
        inputs={k:{s:dict(zip(HELD,[1,0,0,0])) for s in range(1043000,1043032)} for k in ADD_PAIRS}
        tests,_=tests_from_net(inputs)
        self.assertAlmostEqual(tests[0]['delta'],1/6)
        self.assertEqual(tests[3]['delta'],0)
        self.assertEqual(tests[3]['direction'],0)
        inputs[ADD_PAIRS[0]][1043011].pop(HELD[0])
        self.assertRaises(ValueError,tests_from_net,inputs)
    def test_raw_verifier(self):
        counts={k:Counter() for k in MASK}
        rng=np.random.default_rng(4142)
        for k in MASK:
            for m in EVAL_MAPS:
                for s in range(1043000,1043032):
                    counts[k][m,s]=int(rng.integers(10,27))+3*(k=='GuardMapF')
        v={(a,b):{s:{m:(counts[a][m,s]-counts[b][m,s])/36 for m in HELD}
             for s in range(1043000,1043032)} for a,b in ADD_PAIRS}
        rows=[dict(label=k,profile=m,E2=0,continued_bad=0) for k in MASK for m in EVAL_MAPS]
        pairs=[dict(label=a,ref=b,profile=m,win=sum(counts[a][m,s]-counts[b][m,s] for s in v[a,b])/1152)
               for a,b in ADD_PAIRS for m in EVAL_MAPS]
        tests,series=tests_from_net(v)
        info=decide(tests,pairs,rows)
        data={(z['label'],z['ref'],z['scene']):z['delta'] for z in series}
        x,y=replay_tests(counts,Counter(),info,tests,data)
        self.assertEqual((len(x),len(y)),(7,42))
        tests[3]['p']+=.02
        self.assertRaises(ValueError,replay_tests,counts,Counter(),info,tests,data)
    def test_stability_guard(self):
        x=[dict(label=k,ref=b,direction=1) for k,b in ADD_PAIRS[:2]]
        pairs=[dict(label=k,ref=b,profile=m,win=0) for k,b in ADD_PAIRS[:2] for m in EVAL_MAPS]
        rows=[dict(label=k,E2=0,continued_bad=0) for k in MATCH]
        pairs[0]['win']=-23/1152
        self.assertTrue(decide(x,pairs,rows)['MapF']['passed'])
        pairs[0]['win']=-24/1152
        rows[1]['continued_bad']=1
        self.assertTrue(all(not r['passed'] for r in decide(x,pairs,rows).values()))
if __name__=='__main__':unittest.main(verbosity=2)
