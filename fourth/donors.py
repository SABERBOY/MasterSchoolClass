"""A5. Prospective at the policy level. Reuse A1 scenarios, hold controller and timing fixed."""
from base4 import *
from a_run import A1
from local_history import RULE,snapped
from a_score import DEST,PAIR
from bridge4 import source,edit,GO,goenv,compile_go,RECEIPT
from relay import matrix,collect,dispatch,Policy,rank_check,raw_check,no_generation,REV
from online import query

RAW='v9e'
BORROW={RAW:'SequenceRaw',PAIR:'SequencePair',S0:'SequenceS0',S1:'SequencePlus'}
FIXED={'Only'+k:k for k in TAGS}
PUSH='OnlyPush'
OFF='A5a';ON='A5b'
ARMS={OFF:[*FIXED,RULE,*BORROW.values()],ON:[PAIR,RAW]}
PRESET=P/'donors'
BIN=ROOT/'build/borrow/Borrow.exe'
DONOR_SEED=410531

def design(stage):
    tasks=matrix(stage,A1,64,ARMS[stage])
    require_equal(sum(map(size_k,tasks)),23040 if stage==OFF else 4608,'design size')
    return tasks

def fitted():
    m=load(DEST/'derived/pair.json')
    require_equal(load(DEST/'derived/settings.json')['estimator'],normhash(DEST/'derived/pair.json'),'pair model')
    require_equal((m['kind'],m['method'],m['prior'],len(m['linear'])),('Score','ridge01',0.,66),'score-only')
    return m

def library():
    xs=[x for t in load(D/'N0/schedule.json') if t['split']=='fit' for x in lines(D/'N0'/location(t)/'rpc.jsonl')[2:]]
    obs=matrices([qfields(x['query']) for x in xs],OBS)
    sc=np.asarray([raw_check(x,x['reply']['tag']) for x in xs])
    base=predict(locked()[S0],obs,None)
    preds={RAW:sc.argmax(axis=1),PAIR:pick(predict(fitted(),None,sc)),S0:pick(base),
           S1:pick(base+.02*prior(obs,None,'State'))}
    donors=defaultdict(list)
    for i,x in enumerate(xs):
        q=x['query'];ep=q['episode'];v=donors[ep]
        require_equal(q['request_id'],len(v)+1,'submission index')
        require_equal(TAGS[preds[RAW][i]],x['reply']['tag'],'raw maximum')
        v.append({k:int(p[i]) for k,p in preds.items()})
    require_equal(len(donors),2880,'donor bank')
    rng=np.random.default_rng(DONOR_SEED)
    controls={k:{} for k in BORROW.values()}
    pairs=[]
    for seed in SEEDS:
        for lag in LAGS:
            bank=sorted(ep for ep in donors if ep.startswith(f's{seed}_') and ep.endswith(f'_Shield_{lag}'))
            need(len(bank)==320,'donor stratum')
            targets=[f's{seed}_{scene}_{op}_{MAIN}_Model_Shield_{lag}' for scene in range(A1,A1+64) for op in range(4)]
            for ep,donor in zip(targets,rng.permutation(bank)):
                seq=donors[str(donor)]
                pairs.append(dict(episode=ep,donor=str(donor),seed=seed,lag=lag,n=len(seq)))
                for key,label in BORROW.items():controls[label][ep]=[r[key] for r in seq]
    require_equal((len(set(r['episode'] for r in pairs)),len(set(r['donor'] for r in pairs))),(2304,2304),'assignment')
    return pairs,controls

def constant(label):
    rows=[[0.]*5 for _ in range(66)]
    rows[0][TAGS.index(label)]=1.
    m=dict(snapped(),prior=0.,linear=rows)
    require_equal(int(pick(predict(m,wireinput(query(0)),None))[0]),TAGS.index(label),'fixed label')
    return m

def configurations(out):
    links,controls=library()
    table(out/'assignments.csv',links)
    models={k:constant(v) for k,v in FIXED.items()}
    models[RULE]=snapped();models[PAIR]=fitted()
    for label,d in controls.items():models[label]=dict(snapped(),prior=0.,book=d)
    need(set(models)==set(ARMS[OFF]+[PAIR]),'method definitions')
    for k,m in models.items():
        write(out/(k+'.json'),m)
        need((out/(k+'.json')).stat().st_size<400000,'selector reads uncompressed book')
    return {k:normhash(out/(k+'.json')) for k in models}

def build(out,exe,keep,offline=False):
    src=out/'src'
    ids=configurations(out)
    if not offline:
        source(src)
        files=['borrow.go','borrow_test.go']
        for f in files:shutil.copyfile(W/'go'/f,src/f)
        edit(src/'ranker.go',[('type head3 struct {','type head3 struct {\n    Book map[string][]int'),
              ('r.Ranks = head.predict(o, scores)','''r.Ranks = head.predict(o, scores)
    if head.Book != nil {
        values,err:=borrow(head.Book,q.Episode,q.Request)
        if err!=nil {return nil,err}
        r.Ranks=values
    }''')])
        subprocess.run([str(GO),'fmt','ranker.go',*files],cwd=src,env=goenv(),check=True)
        compile_go(src,exe,RECEIPT/'tests.json')
        stamp=dict(binary=sha(exe),go_files={p.name:normhash(p) for p in sorted(src.glob('*.go'))})
    else:
        stamp={k:load(PRESET/'receipt.json')[k] for k in ('binary','go_files')}
    stamp.update(config=ids,assignments=normhash(out/'assignments.csv'),seed=DONOR_SEED)
    write(out/'receipt.json',stamp)
    if keep:
        need(not offline,'must build')
        archive(out,PRESET)
    else:equivalent(out,PRESET)
    print('DONE',stamp['binary'],len(ids),now(),flush=True)

class Comparison(Policy):
    modes={**{k:'local' for k in ARMS[OFF]},RAW:'vllm',PAIR:'calibrated'}
    def __init__(self,port=18477):
        super().__init__(PRESET,BIN,load(PRESET/'receipt.json'),port)
        for k,h in self.receipt['config'].items():
            require_equal(normhash(self.path(k)),h,'frozen '+k)
            self.models[k]=load(self.path(k))
        require_equal(self.models[PAIR],fitted(),'locked pair')
    def properties(self,k):
        if k==RAW:return super().properties(k)
        return dict(backend=self.modes[k],estimator=self.receipt['config'][k],model_revision=REV if k==PAIR else None)
    def __call__(self,x,z,j):
        k=z['kind'];m=self.models[k];r=x['reply'];q=x['query']
        need(r['source']==m['kind'] and r['backend']==self.modes[k] and not x['error'],'match dispatch')
        if k==PAIR:
            rank_check(m,q,raw_check(x,r['original']),r)
            return
        no_generation(x)
        require_equal(r['original'],TAGS[int(prior(wireinput(q),None,'State').argmax())],'visible rule')
        if k in BORROW.values():
            seq=m['book'][q['episode']] if j>=2 else [1]
            y=seq[min(len(seq),q['request_id'])-1]
            require_equal((r['tag'],r['ranks']),(TAGS[y],np.eye(5)[y].tolist()),'donated tag and rank')
        else:
            rank_check(m,q,None,r)
            require_equal(r['tag'],r['original'] if k==RULE else FIXED[k],'fixed')

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('task',choices=['build','offline',OFF,ON])
    p.add_argument('out',type=Path);p.add_argument('--exe',type=Path,default=BIN);p.add_argument('--keep',action='store_true')
    a=p.parse_args()
    if a.task in ('build','offline'):build(fresh(a.out),a.exe.resolve(),a.keep,a.task=='offline')
    else:collect(a.out,design(a.task),Comparison(18477 if a.task==OFF else 18478),dispatch)
