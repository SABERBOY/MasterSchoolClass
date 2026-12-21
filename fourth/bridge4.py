"""One newly compiled bridge for all four cells. Never edit old Go or Unity trees."""
from base4 import *
from go3 import assembly,compile_go,edit,GO,goenv
from fit import dataset
from relay import Policy,raw_check,no_generation
BIN4=ROOT/'build/cross/Cross.exe'
RECEIPT=P/'bridge'
HONLY='HoldBonus'
HEX='OtherBonus'
def extra():
    x=locked()
    x[F1]=dict(x[F0],bonus='all')
    x[HONLY]=dict(x[S0],bonus='hold')
    x[HEX]=dict(x[S0],bonus='other')
    return x

def evaluated(m,obs,scores):
    v=predict(m,obs,scores)
    if 'bonus' not in m:return v
    a=prior(obs,None,'State')
    ix=a[:,TAGS.index('Hold')].astype(bool)
    if m['bonus']=='hold':a[~ix]=0.
    elif m['bonus']=='other':a[ix]=0.
    else:require_equal(m['bonus'],'all','rule bonus')
    return v+.02*a

def fixtures(out,mods):
    x=dataset('fit')
    rows=np.random.default_rng(170497).choice(len(x.i),512,replace=False)
    a=x.obs[rows];b=x.probe[rows]
    require_equal(set(prior(a,None,'State').argmax(axis=1)),set(range(5)),'rule coverage')
    tests=[];dist=[]
    for label,m in mods.items():
        v=evaluated(m,a,b)
        if label in LABELS:need(np.array_equal(v,factorial(a,b)[label]),'estimators')
        t=pick(v)
        tests.append(dict(model=m,cases=[dict(obs=oo.tolist(),probes=pp.tolist(),expected=zz.tolist(),pick=int(yy))
              for oo,pp,zz,yy in zip(a,b,v,t)]))
        dist.append(dict(label=label,n=len(t),**{k:int((t==j).sum()) for j,k in enumerate(TAGS)}))
    write(out/'tests.json',tests);table(out/'parity.csv',dist)
    return normhash(out/'tests.json')

def source(src):
    assembly(src)
    edit(src/'ranker.go',[
        ('Prior  float64','Prior  float64\n\tBonus  string'),
        ('\treturn out\n}\nfunc pick3','''\tif m.Bonus != "" {
        r := rule3(o)
        if m.Bonus == "all" || (m.Bonus == "hold" && r == 3) || (m.Bonus == "other" && r != 3) {
            out[r] += 0.02
        }
    }
    return out
}
func pick3''')])
    r=subprocess.run([str(GO),'fmt','ranker.go'],cwd=src,env=goenv())
    need(r.returncode==0,'format')

def build(out,exe,keep,offline):
    src=out/'go'
    mods=extra();digest=fixtures(out,mods)
    for k,m in mods.items():write(out/(k+'.json'),m)
    z=dict(config={k:normhash(out/(k+'.json')) for k in mods},fixtures=digest,cases=len(mods)*512)
    if not offline:
        source(src)
        compile_go(src,exe,out/'tests.json')
        z.update(binary=sha(exe),go_files={p.name:normhash(p) for p in sorted(src.glob('*.go'))})
    else:
        r=load(RECEIPT/'receipt.json')
        z.update(binary=r['binary'],go_files=r['go_files'])
    write(out/'receipt.json',z)
    if keep:
        need(not offline,'build required')
        archive(out,RECEIPT)
        for p in sorted(src.glob('*.go')):need(normhash(p)==z['go_files'][p.name],'Go source unchanged')
    else:equivalent(out,RECEIPT)
    print('cross bridge',z['cases'],z['binary'],flush=True)

class Crossing(Policy):
    modes={k:('calibrated' if k in (F0,F1) else 'local') for k in [*LABELS,HONLY,HEX]}
    def __init__(self,port=18472):
        super().__init__(RECEIPT,BIN4,load(RECEIPT/'receipt.json'),port)
        self.models=extra()
        for k,m in self.models.items():
            require_equal(self.receipt['config'][k],normhash(self.path(k)),k+' hash')
            require_equal(m,load(self.path(k)),k+' frozen coefficients')
    def frozen(self,k):return self.models[k]
    def properties(self,k):return dict(super().properties(k),estimator=self.receipt['config'][k])
    def __call__(self,x,z,j):
        k=z['kind'];m=self.models[k];q=x['query'];r=x['reply'];o=wireinput(q)
        need(r['source']==m['kind'] and r['backend']==self.modes[k] and not x['error'],'arm and route')
        if self.modes[k]=='local':
            no_generation(x);scores=None
            require_equal(r['original'],TAGS[int(prior(o,None,'State').argmax())],'visible rule')
        else:scores=np.asarray([raw_check(x,r['original'])])
        v=evaluated(m,o,scores)
        need(len(r['ranks'])==5 and np.max(abs(v[0]-r['ranks']))<=1e-9,'recomputed ranking')
        require_equal(TAGS[pick(v)[0]],r['tag'],'chosen posture')

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--exe',type=Path,default=BIN4)
    p.add_argument('--keep',action='store_true');p.add_argument('--offline',action='store_true');a=p.parse_args()
    build(fresh(a.out),a.exe.resolve(),a.keep,a.offline)
