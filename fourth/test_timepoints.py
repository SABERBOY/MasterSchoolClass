"""Censoring and arithmetic without dependence on a particular replay file."""
import unittest
from medians import Counter,curve
from timepoints import recover,quantile

class Timelines(unittest.TestCase):
    def test_no_switch_differs_from_censored(self):
        v=[dict(post='p',switched='0',micro='5',tag='Hold') for _ in range(4)]
        self.assertEqual(recover(v,{}),(0,-1,None,None))
        v[-1]['switched']='1'
        self.assertEqual(recover(v,{'p':0.}),(1,15,(1,0),(1,0)))
    def test_censored_response_observed_recovery_at_terminal(self):
        v=[dict(post='p',switched='1' if i==0 else '0',micro=int(i!=1),tag='Push' if i==1 else 'Hold') for i in range(4)]
        self.assertEqual(recover(v,{'p':0.}),(1,0,(4,0),(4,1)))
        v[2]['tag']='Flank'
        self.assertEqual(recover(v,{'p':0.}),(1,0,(2,1),(4,1)))
    def test_probability_at_half_and_end_support(self):
        r=curve(Counter({(1,1):1,(2,1):1,(3,1):1,(4,1):1,(7,0):4}))
        self.assertEqual((r['median'],r['exact_by3']),(2.,.5))
        self.assertEqual(curve(Counter())['median'],None)
        self.assertEqual(curve(Counter({(1,0):10}))['exact_by3'],None)
        self.assertEqual(curve(Counter({(1,1):10}))['exact_by3'],1.)
    def test_event_before_censor_at_same_time(self):
        r=curve(Counter({(2,0):1,(2,1):1,(4,1):1,(6,0):1}))
        self.assertEqual((r['median'],r['exact_by3']),(2.,.625))
        self.assertAlmostEqual(quantile([.1,.5],.99),.496)

if __name__=='__main__':unittest.main(verbosity=2)
