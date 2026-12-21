"""C10 / C11 collection and validation. No online learning or language-model calls."""
from route_head import *
from route_layout import *
from c_run import DESIGN,inspect_end,panels,review,collect
from atlas_batch import assembly4,dispatch,replay,read4

range_id=bind(assembly4,RECEIPT4=TRANSIT)
def receipt(stage):
    need(stage in ROUTES_ALL,'stage')
    return assembly4 if stage=='C10' else range_id

def chosen_binary(z):
    k=z['stage']
    if k=='C10':return checked_player(z)
    need(k in ROUTES_ALL and (z['start'],z['n'])==(1043300,24),'registered validation range')
    require_equal(sha(RANGE_EXE.parent/'Range_Data/Managed/Assembly-CSharp.dll'),range_id(),'Range executable')
    return RANGE_EXE

dispatch_route=bind(dispatch,player=chosen_binary,replay=bind(replay,player=chosen_binary))

class SplitPolicy(Geo):
    def __init__(self,stage,port=18560):
        Policy.__init__(self,CHOOSER,ENTRY,load(CHOOSER/'receipt.json'),port)
        self.stage=stage;self.models=arms();self.modes={k:'local' for k in self.models}
        require_equal(self.receipt['plan'],normhash(INDEX/'plan.json'),'registered prior to deployment')
        require_equal(self.receipt['frozen'],normhash(DEPLOY/'receipt.json'),'same C2 lock')
        for k,v in self.models.items():
            require_equal(load(self.path(k)),v,'frozen choice')
            require_equal(normhash(self.path(k)),self.receipt['programs'][k],'archive comparison')
    def check_plan(self,z):
        Policy.check_plan(self,z)
        require_equal(z['stage'],self.stage,'paired stage')
        require_equal(z['assembly'],receipt(self.stage)(),'correct compiled assembly')
        require_equal(z['arms'],['Shield'],'original gate')
        need(z['kind'] in LOCAL_ARMS and z['backend']=='local' and z['model_revision'] is None,'zero queries')
        a,n,w,_,profiles=settings(self.stage)
        need(z['n']==w and z['start'] in range(a,a+n,w),'fixed evaluation range')
        groups=[profiles] if self.stage=='C10' else [keys11(g) for g in parts11(self.stage)]
        need(any(set(z['profiles'])==set(t) for t in groups),'complete contrast')
    def prepare(self,z):
        chosen_binary(z)
        z.update(self.properties(z['kind']),launcher=normhash(T/'serve.py'),assembly=receipt(self.stage)(),bridge=sha(self.binary))
        self.check_plan(z)
    __call__=bind(Geo.__call__,decisions=routed)

def review_route(stage,out,source,keep,trial):
    config={k:x for k,x in DESIGN.items() if k in ('C0','C1','C2')}
    config[stage]=settings(stage)
    final=bind(inspect_end,DESIGN=config,panels=bind(panels,DESIGN=config))
    build_id=receipt(stage)
    check=bind(review,tasks=assignments,DESIGN=config,Geo=SplitPolicy,inspect_end=final,assembly4=build_id,
               read4=bind(read4,assembly4=build_id))
    check(stage,out,source,keep,trial)

def execute(stage,out):
    collect(out,assignments(stage),SplitPolicy(stage,18560+ROUTES_ALL.index(stage)),dispatch_route)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('job',choices=['collect','audit']);p.add_argument('stage',choices=ROUTES_ALL)
    p.add_argument('out',type=Path);p.add_argument('--source',type=Path);p.add_argument('--keep',action='store_true')
    p.add_argument('--first',action='store_true');a=p.parse_args()
    if a.job=='collect':execute(a.stage,a.out)
    else:review_route(a.stage,fresh(a.out),a.source,a.keep,a.first)
