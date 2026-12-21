"""Structural tests for C1x using constructed rows, never included in measured results."""
import unittest
from source_folds import *

class Folds(unittest.TestCase):
    def test_mass_and_targets(self):
        a,b=TRAINERS
        keys=[('a',a,'x'),('a',a,'x'),('a',a,'y'),('a',b,'z')]
        self.assertEqual(mass(keys).tolist(),[.125,.125,.25,.5])
        for m in TRAIN_MAPS:
            z=variants(m)
            self.assertEqual(len(z['seen_four']),4)
            self.assertTrue(all(m not in SPLITS[k] for k in z['seen_four']))
            self.assertTrue(all(m in SPLITS[k] for k in z['unseen_four']))
            self.assertTrue(all(m in SPLITS[k] for k in z['unseen_geometry']))

    def test_excluded_labels(self):
        sample=[dict(scene=str(s),case_id=f'{s}_{j}_{k}',profile=m,collector=k)
             for s in range(FIRST,FIRST+32) for j,m in enumerate(TRAIN_MAPS) for k in TRAINERS]
        assert_input(sample)
        n=len(sample)
        ids=[(r['profile'],r['collector'],r['case_id']) for r in sample]
        x=np.array([[410,320,4,4,9,1.5,3,4]]*n,dtype=float);x[::11,5]=-1
        extras=np.array([[10,15,6,3,0,4,15]]*n)
        u=np.random.default_rng(97011).random((n,5))
        a,v,f,head,ledger=cross(sample,ids,x,extras,u)
        u2=u.copy()
        u2[(f==0),:]=.92
        u2[[i for i,r in enumerate(sample) if r['profile']==TRAIN_MAPS[0]],:]=.64
        _,_,_,head2,_=cross(sample,ids,x,extras,u2)
        self.assertEqual(len(ledger),84)
        for k in DIRECT:
            for group in ['Drop0','NewCoordinates']:
                name=f'F0-{group}-{k}'
                self.assertEqual(head[name],head2[name])
            self.assertNotEqual(head[f'F0-Full-{k}'],head2[f'F0-Full-{k}'])
        result,parts,total=evaluate(sample,ids,x,u,u>.5,a,v,f)
        self.assertEqual((len(result),len(parts),len(total)),(60,240,12))
        for row in total:
            self.assertAlmostEqual(row['fallback'],len(x[::11])/len(x))
            self.assertEqual(row['outside'],0)

if __name__=='__main__':unittest.main(verbosity=2)
