"""C5 reuses the same selected policies and all of the C3 checks on additional layouts."""
from field_design import *
from c_run import DESIGN,inspect_end,panels,review,Geo,collect
from atlas_batch import assembly4,dispatch,replay,read4
from relay import Policy

field_assembly=bind(assembly4,RECEIPT4=FIELD_BUILD)
field_read=bind(read4,assembly4=field_assembly)

def field_player(z):
    need(z['stage'] in SHARDS and (z['start'],z['n'])==(FIELD_START,FIELD_N),'field development scenes')
    require_equal(sha(FIELD_EXE.parent/'Field_Data/Managed/Assembly-CSharp.dll'),field_assembly(),'field player')
    return FIELD_EXE

field_dispatch=bind(dispatch,player=field_player,replay=bind(replay,player=field_player))

class FieldPolicy(Geo):
    def check_plan(self,z):
        Policy.check_plan(self,z)
        require_equal(z['stage'],self.stage,'correct shard')
        require_equal(z['assembly'],field_assembly(),'validated field player')
        require_equal(z['arms'],['Shield'],'same gate')
        need(z['kind'] in FIELD_METHODS and z['backend']=='local' and z['model_revision'] is None,'no queries')
        need(frozenset(z['profiles']) in [frozenset(fieldkeys(g)) for g in parts(self.stage)],'complete 2x2 within geometry')
        need((z['n'],z['start'])==(FIELD_N,FIELD_START),'same held scene range')
    def prepare(self,z):
        field_player(z)
        z.update(self.properties(z['kind']),launcher=normhash(T/'serve.py'),assembly=field_assembly(),bridge=sha(self.binary))
        self.check_plan(z)

def run5(stage,out,source,keep,trial):
    # The same 24 scenes are paired across all seven shards. The C3 comparisons
    # run independently; compare C3 opening hashes in the final joint audit.
    config={k:x for k,x in DESIGN.items() if k in ['C0','C1','C2']}
    config[stage]=(FIELD_START,FIELD_N,FIELD_N,FIELD_METHODS,profiles5(stage))
    endcheck=bind(inspect_end,DESIGN=config,panels=bind(panels,DESIGN=config))
    check=bind(review,tasks=list5,DESIGN=config,Geo=FieldPolicy,inspect_end=endcheck,assembly4=field_assembly,read4=field_read)
    check(stage,out,source,keep,trial)

def execute(stage,out):
    port=18486+SHARDS.index(stage)
    collect(out,list5(stage),FieldPolicy(stage,port),field_dispatch)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('job',choices=['collect','audit','dry']);p.add_argument('stage',choices=SHARDS)
    p.add_argument('out',type=Path);p.add_argument('--source',type=Path);p.add_argument('--keep',action='store_true')
    p.add_argument('--first',action='store_true');a=p.parse_args()
    if a.job=='dry':
        for s in SHARDS:
            cases=list5(s)
            print('FROZEN',s,len(cases),sum(map(size_k,cases)),len(profiles5(s)))
    if a.job=='collect':execute(a.stage,a.out)
    if a.job=='audit':run5(a.stage,fresh(a.out),a.source,a.keep,a.first)
