"""Preflight the C9 common-history comparisons without looking at C3 or C8 outcomes."""
import unittest
from common_maps import *
from c_run import tasks,location
from potential import qfields
import common_check as independent

def from_pilot():
    entries={(e['episode'],int(e['id']),e['label']):e['snap_rule'] for e in records(P/'C0/derived','events')}
    inputs=[]
    for t in tasks('C0'):
        for r in lines(P/'C0'/location(t)/'rpc.jsonl')[2:]:
            q=r['query'];key=q['episode'],q['request_id'],t['kind']
            inputs.append(dict(**qfields(q),**{k:q[k] for k in EXTRA},snap_rule=entries.pop(key)))
    need(not entries and len(inputs)==8575,'all C0 observations')
    return inputs

def cross(inputs,head,params):
    x=matrices(inputs,OBS);a=matrices(inputs,EXTRA)
    keys=pick(decisions(head[S0],x,a,None)[1])
    current=[dict(**r,context=context(vec),tag=TAGS[i]) for r,vec,i in zip(inputs,x,keys,strict=True)]
    fields,active=ranks(current,head,load(P/'replacement/heads.json'))
    for i,r in enumerate(current):
        other,enabled=independent.local(r,params)
        require_equal(other,{k:v[i] for k,v in fields.items()},'independent local readouts')
        require_equal(enabled,bool(active[i]),'independent guard')
    return sum(active)

def pilot_after_freeze():
    models=policies([S0,'Resource','Spatial','GuardS',F0,'GuardF'],'selected')
    params=independent.heads()
    triggers=cross(from_pilot(),models,params)
    print('C9 CALIBRATION CHECK',params['chosen'],8575,triggers,'no new inference or outcomes')

class TestReadouts(unittest.TestCase):
    def test_crosscheck(self):
        current=from_pilot()[::27]
        heads=load(P/'replacement/heads.json')
        params={k:heads[k]['linear'] for k in ('State','Proxy','Fusion')}
        rng=np.random.default_rng(97121)
        params['Resource']=rng.normal(0,.02,size=(136,5)).tolist()
        params['Spatial']=rng.normal(0,.02,size=(171,5)).tolist()
        for method in OPTIONS:
            models={k:dict(kind=m,guard=method if k in ('GuardS','GuardF') else '',S0=heads['State'],
                Fusion=heads['Fusion'],Resource=dict(linear=params['Resource']),Spatial=dict(linear=params['Spatial']))
                for k,m in [(S0,'Base'),('Resource','Resource'),('Spatial','Spatial'),('GuardS','Base'),(F0,'Fusion'),('GuardF','Fusion')]}
            params['chosen']=method
            n=cross(current,models,params)
            self.assertGreater(n,0)
            self.assertLess(n,len(current))

    def test_weighting(self):
        d={}
        for k,b in SIMPLE:
            for s in [4,5,6]:
                for m,f in zip(HELD,[0,0,.1,.2]):
                    # A change only in geometry contribution of the language readout.
                    val=f if k=='MapF' else 0
                    d[k,b,s,m]=[dict(delta=val)]*(1+s%2 if m==HELD[1] else 1)
        table0,bl=compare_cases(d,[4,5,6])
        self.assertEqual(len(bl),24)
        self.assertEqual(len(table0),8)
        self.assertAlmostEqual(table0[-1]['delta'],.1)
        self.assertEqual(table0[2]['delta'],0)
        self.assertEqual(table0[-1]['nonzero'],3)
        self.assertEqual(table0[-1]['cases'],13)
        self.assertEqual(table0[-1]['direction'],0)
        self.assertEqual({r['holm'] for r in table0},{1})

    def test_same_action(self):
        # A new posture may agree at the first step but change the final result.
        r=dict(scene=4,guard=0,diff=1,moved=0,win=1,refwin=0,gain=1,loss=0,
               regret=0,reference_regret=1,utility=1,refutility=0,delta=1)
        s=outcome([r]);self.assertEqual((s['rate'],s['moved']),(1.,0))
        self.assertRaises(ValueError,lambda:outcome([dict(r,diff=0)]))

if __name__=='__main__':unittest.main(verbosity=2)
