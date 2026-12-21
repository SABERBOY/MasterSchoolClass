"""Teacher-histories crossed with deployment time on exactly the A6 starts."""
from replicate import *
from local_history import MODELS,allocations,snapped,RULE
from donors import constant,PUSH
from relay import rank_check,Policy
A7=P/'A7'
SETTING=P/'repeat_local'
LT=('LocalMix','LocalFirst','LocalLater','LocalMixRule')
REF=(S0,FIRST,LATER,S1)
CELLS=[LT[3],RULE,LT[1],PUSH,LT[0],LT[2]]
def assignments():
    tasks=allocations('A7',START,N,24,CELLS)
    q=design()
    for a,b in zip(tasks,q):require_equal({k:a[k] for k in a if k not in ('stage','kind','job')},
                              {k:b[k] for k in b if k not in ('stage','kind','job')},'same design')
    require_equal((len(tasks),sum(map(size_k,tasks))),(432,124416),'closed cells')
    require_equal(Counter((t['kind'],j%6) for j,t in enumerate(tasks)),
                  Counter({(k,i):12 for k in CELLS for i in range(6)}),'balance')
    return tasks

def make(out,keep):
    m=load(MODELS/(LT[0]+'.json'));r=load(MODELS/(LT[3]+'.json'))
    require_equal(r,dict(m,prior=.02),'local base')
    models={LT[0]:m,LT[1]:dict(m,when='first'),LT[2]:dict(m,when='later'),LT[3]:r,RULE:snapped(),PUSH:constant('Push')}
    for k,v in models.items():write(out/(k+'.json'),v)
    old=load(CONFIG/'receipt.json')
    info=dict(old,config={k:normhash(out/(k+'.json')) for k in models},local=normhash(MODELS/'origin.json'))
    write(out/'receipt.json',info)
    release(out,SETTING,keep)
    print('CONFIG',len(models),info['binary'],len(assignments()))

class TimeLocal(Policy):
    modes={k:'local' for k in CELLS}
    def __init__(self,port=18479):
        r=load(SETTING/'receipt.json')
        super().__init__(SETTING,BINARY,r,port)
        require_equal(r['binary'],load(CONFIG/'receipt.json')['binary'],'same selector program')
        self.seen=set()
        for k in CELLS:
            require_equal(r['config'][k],normhash(self.path(k)),k+' settings')
            self.models[k]=load(self.path(k))
    def properties(self,k):return dict(backend='local',estimator=self.receipt['config'][k],model_revision=None)
    def frozen(self,k):return self.models[k]
    def __call__(self,x,z,j):
        if not j:self.seen.clear()
        no_generation(x)
        k=z['kind'];r=x['reply'];q=x['query']
        need(r['source']=='State' and r['backend']=='local' and not x['error'],'no inference')
        if k in (LT[1],LT[2]):
            u,v,past,flip,t=temporal_values(x,self.seen,self.models[LT[0]])
            w=v if (k==LT[1] and not past and flip) or (k==LT[2] and past) else u
            need(len(r['ranks'])==5 and np.max(abs(w[0]-r['ranks']))<1e-9,'temporal ranking')
            require_equal((r['tag'],r['original']),(TAGS[pick(w)[0]],t),'time of opportunity')
        else:
            require_equal(r['original'],TAGS[int(prior(wireinput(q),None,'State').argmax())],'visible rule')
            rank_check(self.models[k],q,None,r)
            if k==RULE:require_equal(r['tag'],r['original'],'visible heuristic')
            if k==PUSH:require_equal(r['tag'],'Push','constant proposal')

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('task',choices=['config','collect']);p.add_argument('out',type=Path)
    p.add_argument('--keep',action='store_true');a=p.parse_args()
    if a.task=='config':make(fresh(a.out),a.keep)
    else:collect(a.out,assignments(),TimeLocal(),dispatch)
