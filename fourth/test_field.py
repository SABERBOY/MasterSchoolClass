"""C5 engineering tests, no new player outcomes."""
from field_stats import *
import unittest

class Crossed(unittest.TestCase):
    def test_two_distinct_player_receipts(self):
        from base4 import load
        from field_run import field_assembly,field_read,FIELD_BUILD
        from atlas_batch import assembly4,read4,RECEIPT4
        for audit,receipt,fn in [(field_read,FIELD_BUILD,field_assembly),(read4,RECEIPT4,assembly4)]:
            self.assertIs(audit.__globals__['assembly4'],fn)
            self.assertEqual(fn(),load(receipt/'build.json')['assembly'])
        self.assertNotEqual(field_assembly(),assembly4())

    def test_grid_arithmetic(self):
        from field_report import EXPECTED,per_condition,FACTOR,METHODS,FIELD_CONTRASTS as pairs
        from field_check import KEYS,COMBOS,GEO,ALL,AXES,gains,TESTS,metrics
        self.assertEqual(tuple(pairs),TESTS)
        self.assertEqual(METHODS,KEYS)
        gen=np.random.default_rng(31)
        y=gen.integers(0,2,EXPECTED)
        points=gen.normal(size=EXPECTED)
        digests=gen.integers(0,5,EXPECTED)
        for i,row in enumerate(per_condition(y,points,digests)):
            if i%127:continue
            name=row['profile'];g,c,d=FACTOR[name]
            self.assertEqual(name,COMBOS[2*c+d]+'Field'+GEO[g])
            a,b=row['label'],row['ref']
            extracted={}
            for method in [a,b]:
                ix=KEYS.index(method),g,slice(None),c,d
                extracted[method]=dict(zip(ALL,zip(*(w[ix].reshape(-1) for w in [y,points,digests]))))
            ref=gains(extracted,a,b,AXES[row['axis'],str(row['level'])])
            for k,z in ref.items():self.assertAlmostEqual(z,row[k],places=9)
        self.assertEqual(i+1,13200)
        values=points[3].mean(axis=-1)
        results=cell_slices(values)
        for g in range(25):
            for t in [0,9,23]:
                for k,x in metrics(values[g,t].flatten()).items():self.assertAlmostEqual(results[k][g,t],x)
    def test_known(self):
        v=np.zeros((N+1,N,2,2),float)
        v[:,:,0,0]=1;v[:,:,0,1]=3;v[:,:,1,0]=4;v[:,:,1,1]=10
        values=cell_slices(v)
        self.assertEqual(tuple(values),SLICES)
        for name,expected in zip(SLICES,[4.5,1,3,4,10,4,5,4,2,6,3,7]):
            np.testing.assert_array_equal(values[name],expected)
    def test_coverage(self):
        good=np.zeros((N+1,N,2,2))
        for x in [good[:-1],good[:,:,:1],good[:,:-1]]:
            with self.assertRaises(ValueError):cell_slices(x)
        good[0,0,1,1]=np.nan
        with self.assertRaises(ValueError):cell_slices(good)
        with self.assertRaises(ValueError):intervals([{}],[])
        with self.assertRaises(ValueError):intervals([{}],[np.zeros((N,1))])
        with self.assertRaises(ValueError):weights(np.full((DRAWS,N),N))
    def test_anchor(self):
        v=np.broadcast_to(np.arange(N)[None,:,None,None],(N+1,N,2,2)).copy()
        v[1:]+=5
        held,anchor,delta=[x for name,k,x in decompose(v) if name=='all']
        actual=intervals([{}, {}, {}],[held,anchor,delta])
        for x in actual:
            self.assertEqual(x['delta'],x['layout_lo'])
            self.assertEqual(x['delta'],x['layout_hi'])
            self.assertEqual(x['cross_lo'],x['scene_lo'])
            self.assertEqual(x['cross_hi'],x['scene_hi'])
        self.assertEqual([x['delta'] for x in actual],[16.5,11.5,5.])
        self.assertEqual(actual[-1]['cross_lo'],5)
        self.assertEqual(actual[-1]['cross_hi'],5)
    def test_resampling(self):
        a,b=sample_indices()
        self.assertFalse(np.array_equal(a,b))
        u=np.random.default_rng(17).integers(-7,4,(N,N))
        result=intervals([{}],[u])[0]
        # Independent implementation uses direct Cartesian indexing and sort, not weight counts.
        for column,values in [('cross',u[a[:,:,None],b[:,None,:]]),('scene',u[:,b].transpose(1,0,2)),('layout',u[a])]:
            means=sorted(values.mean(axis=(1,2)).tolist())
            for end,q in [('lo',.025),('hi',.975)]:
                off=q*(DRAWS-1);i=int(off)
                self.assertAlmostEqual(result[column+'_'+end],means[i]+(off-i)*(means[i+1]-means[i]),places=9)
    def test_separation(self):
        t=np.arange(N+1)[:,None,None,None]+np.arange(N)[None,:,None,None]
        m=np.broadcast_to(t,(N+1,N,2,2))
        delta=next(x for name,k,x in decompose(m) if (name,k)==('all','shift'))
        x=intervals([{}],[delta])[0]
        self.assertEqual(x['scene_lo'],12.5)
        self.assertEqual(x['scene_hi'],12.5)
        self.assertLess(x['cross_lo'],x['delta'])
        self.assertEqual(x['cross_lo'],x['layout_lo'])
        self.assertEqual(x['cross_hi'],x['layout_hi'])

if __name__=='__main__':unittest.main()
