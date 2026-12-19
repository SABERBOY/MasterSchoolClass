"""One preregistered post-processing check. Always pay for all five questions."""
from validation import *
from go3 import assembly,fixture,compile_go,edit
from relay import raw_check
from rank_check import paired_prompts
from batch3 import cost
from ranker import inference,pick
NAME='Shelter'
BIN3=ROOT/'build/shelter/Shelter.exe'
S3=D/'shelter'
def prepare(src):
    assembly(src)
    edit(src/'ranker.go', [('r.Tag = tags[pick3(r.Ranks)]','''r.Tag = tags[pick3(r.Ranks)]
    if head.Kind != "Fusion" { return nil, fmt.Errorf("expected Fusion") }
    r.Source = "ShelterFusion"
    if rule3(o)==3 { r.Tag=tags[3]; r.Source="ShelterHold" }''')])
    return {z:normhash(src/z) for z in ('ranker.go','ranker_test.go','main.go')}

class Cover(WithControls):
    modes=dict(WithControls.modes,Shelter='calibrated')
    def __init__(self,receipt=None):
        super().__init__()
        self.cover=receipt if receipt else load(S3/'receipt.json')
    def properties(self,k):
        if k!=NAME:return super().properties(k)
        return super().properties('Fusion')
    def arguments(self,k):
        if k!=NAME:return super().arguments(k)
        return [BIN3,'-prompt','v9e','-decision',self.path('Fusion')]
    def check_plan(self,z):
        if z['kind']!=NAME:return super().check_plan(z)
        require_equal(z['bridge'],self.cover['binary'],'hybrid sidecar')
        require_equal(z['launcher'],normhash(T/'serve.py'),'vllm server')
        props=self.properties(NAME);require_equal({k:z[k] for k in props},props,'full Fusion execution')
        self.frozen('Fusion')
    def __call__(self,x,z,j):
        if z['kind']!=NAME:return super().__call__(x,z,j)
        q=x['query'];r=x['reply']
        need(r['backend']=='calibrated' and not x['error'],'backend')
        scores=raw_check(x,r['original'])
        raw_tag,v=inference(self.frozen('Fusion'),q,scores)
        need(len(r['ranks'])==5 and all(abs(a-b)<=1e-9 for a,b in zip(r['ranks'],v)),'fusion recomputation')
        hold=bool(prior(wireinput(q),None,'State')[0,3])
        require_equal((r['tag'],r['source']),('Hold','ShelterHold') if hold else (raw_tag,'ShelterFusion'),'resource prior')

def verify(out,keep):
    changes=prepare(out/'src')
    f,n=fixture(out)
    if keep:
        compile_go(out/'src',BIN3,f)
        data=dict(changes=changes,binary=sha(BIN3),tests=normhash(f),inputs=n)
        write(out/'receipt.json',data)
    else:data=load(S3/'receipt.json')
    b=out if keep else S3
    require_equal((changes,normhash(f),n),(data['changes'],data['tests'],data['inputs']),'compiled')
    agent=Cover(receipt=data);fixtures=list(paired_prompts())
    if keep:
        z=dict(kind=NAME);agent.prepare(z);write(b/'plan.json',z)
        with agent.open(b,NAME) as call:
            for i in range(2):call(query(i),timeout=60)
            for _,q,_ in fixtures:call(q,timeout=60)
    z=load(b/'plan.json');agent.check_plan(z)
    w=TraceWire(b,z,agent)
    counts=Counter()
    for x,(ref,q,unused) in zip(w.rows.values(),fixtures):
        require_equal(x['query'],q,'query')
        r=x['reply']
        a,o,g,ms=cost(x)
        fusion_tag=POSTURES[int(pick(np.array([r['ranks']]))[0])]
        counts.update(requests=1,tokens=a+o,calls=g,local_rule=int(r['source']=='ShelterHold'),changed=int(r['tag']!=fusion_tag))
    for y,(ref,q,dummy) in zip(w.rows.values(),fixtures):
        require_equal(y['wire'],ref['wire'],'unchanged questions')
        require_equal([p['value'] for p in y['reply']['probes']],[p['value'] for p in ref['reply']['probes']],'unchanged scores')
    need(counts['requests']==len(w.rows)==64 and counts['calls']==320 and counts['changed']>0,'pretest')
    info=dict(**counts,warm=dict(w.warm));write(out/'verified.json',info)
    print('verified',info,flush=True)
    if keep:
        S3.mkdir(parents=True,exist_ok=False)
        for k in ('receipt.json','plan.json','verified.json','rpc.jsonl','bridge.txt'):
            shutil.copyfile(out/k,S3/k)
    else:require_equal(load(S3/'verified.json'),info,'stored controls')
def n3plan():
    z=matrix('N3',1020400,16,['v9e','Fusion',NAME,'State','script'],['base',MAIN,THIN])
    need(sum(map(size_k,z))==10368 and len(z)==60,'supplementary design')
    return z

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('mode',choices=['verify','collect']);p.add_argument('out',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args()
    if a.mode=='verify':verify(fresh(a.out),a.keep)
    else:collect(a.out,n3plan(),Cover(),dispatch)
