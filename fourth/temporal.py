"""A2. A time-aware arm has exactly one additional bit of memory."""
from base4 import *
from bridge4 import Crossing,HONLY,HEX,source,extra,compile_go,goenv,GO,edit,RECEIPT,no_generation
from relay import matrix,collect,dispatch
from trial import SEED_ORDER
from k_collect import circle

FIRST='FirstBonus'
LATER='LaterBonus'
CONDITIONS=[S1,HONLY,FIRST,HEX,S0,LATER]
DIMENSIONS={'time':(FIRST,LATER),'posture':(HONLY,HEX)}
SIMPLE=[(S1,S0)]+[p for x,y in DIMENSIONS.values() for p in [(x,S0),(S1,y),(y,S0),(S1,x)]]
A2=1030200
BINARY=ROOT/'build/when/When.exe'
CONFIG=P/'when'

def plans(base=A2,n=192,width=12,stage='A2'):
    need(n%width==0,'block width')
    design=[]
    for b in range(n//width):
        start=base+b*width
        for seed in SEED_ORDER[b%len(SEED_ORDER)]:
            j=len(design)//6
            order=circle(CONDITIONS,j)
            if j//6%2:order.reverse()
            for k in order:
                design.append(dict(block=f'b{j+1:02d}-s{seed}-{start}',start=start,n=width,seed=seed,
                      stage=stage,job=k,kind=k,profiles=[MAIN],selectors=['Model'],lags=circle(list(LAGS),j),arms=['Shield']))
    require_equal(sum(map(size_k,design)),n*36*6,'sample size')
    if stage=='A2':require_equal(Counter((t['kind'],j%6) for j,t in enumerate(design)),
              Counter({(k,i):8 for k in CONDITIONS for i in range(6)}),'rotation')
    return design

def configs():
    m=extra()
    return {k:dict(m[S0],when='first' if k==FIRST else 'later') if k in (FIRST,LATER) else m[k] for k in CONDITIONS}

def build(out,exe,keep):
    src=out/'src'
    source(src)
    files=['when.go','when_test.go']
    for f in files:shutil.copyfile(W/'go'/f,src/f)
    edit(src/'ranker.go',[('type head3 struct {','type head3 struct {\n    When string'),
        ('r.Ranks = head.predict(o, scores)','''r.Ranks = head.predict(o, scores)
    if head.When != "" {
        r.Ranks = opportunity.choose(q.Episode, q.Request, r.Ranks, rule3(o), head.When)
    }''')])
    subprocess.run([str(GO),'fmt','ranker.go',*files],cwd=src,env=goenv(),check=True)
    tests=RECEIPT/'tests.json'
    compile_go(src,exe,tests)
    for k,m in configs().items():write(out/(k+'.json'),m)
    receipt=dict(config={k:normhash(out/(k+'.json')) for k in CONDITIONS},fixtures=normhash(tests),
          binary=sha(exe),go_files={p.name:normhash(p) for p in sorted(src.glob('*.go'))})
    write(out/'receipt.json',receipt)
    if keep:archive(out,CONFIG)
    else:equivalent(out,CONFIG)

def temporal_values(x,seen,m0):
    r=x['reply'];q=x['query'];o=wireinput(q);ep=q['episode']
    u=predict(m0,o,None);a=prior(o,None,'State');v=u+.02*a
    if q['request_id']==1:seen.discard(ep)
    past=ep in seen
    flip=pick(u)[0]!=pick(v)[0]
    if flip:seen.add(ep)
    return u,v,past,bool(flip),TAGS[a[0].argmax()]

class Timed(Crossing):
    modes={k:'local' for k in CONDITIONS}
    def __init__(self):
        self.directory=CONFIG;self.binary=BINARY;self.port=18474
        self.receipt=load(CONFIG/'receipt.json')
        self.models=configs();self.seen=set()
        for k,m in self.models.items():
            require_equal(normhash(self.path(k)),self.receipt['config'][k],'temporal configuration')
            require_equal(m,load(self.path(k)),'coefficients')
    def __call__(self,x,z,j):
        k=z['kind']
        if k not in (FIRST,LATER):return super().__call__(x,z,j)
        if j==0:self.seen.clear()
        no_generation(x);r=x['reply']
        u,v,past,flip,t=temporal_values(x,self.seen,self.models[S0])
        w=v if (k==FIRST and not past and flip) or (k==LATER and past) else u
        need(len(r['ranks'])==5 and np.max(abs(w[0]-r['ranks']))<1e-9,'temporal scores')
        require_equal((r['tag'],r['source'],r['original']),(TAGS[pick(w)[0]],'State',t),'time of opportunity')

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('task',choices=['build','collect','dry'])
    p.add_argument('out',type=Path);p.add_argument('--exe',type=Path,default=BINARY);p.add_argument('--keep',action='store_true')
    a=p.parse_args()
    if a.task=='build':build(fresh(a.out),a.exe.resolve(),a.keep)
    elif a.task=='collect':collect(a.out,plans(),Timed(),dispatch)
    else:print(len(plans()),sum(map(size_k,plans())),Timed().receipt['binary'])
