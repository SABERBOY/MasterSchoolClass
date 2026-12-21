"""B8. Full-precision scores for the exact five prompts seen in A1. No online queries or reward labels."""
from b_build import *
from batch3 import observation,probe_system
from wire4 import read_batch,collect_data
from relay import REV
from bridge4 import evaluated,extra
from a_report import validation
from choice import publish,export,adaptation,variation,reread

FROZEN_INDEX=P/'book'
INDEX=P/'book_logged'
B8=P/'B8'
BOOKBIN=ROOT/'build/book_logged/Book.exe'

def branches():
    return {k:c for k,c in arms().items() if c['choice'] in ('Fusion','Select')}

def methods8():
    return {'Book'+k:dict(choice='Book',trigger=v['trigger'],bonus=v['bonus'],backend='local') for k,v in branches().items()}

def schedule8():
    d=allocations('B8',STARTB,N_SCENES,16,list(methods8()))
    require_equal((len(d),sum(map(size_k,d))),(252,48384),'B8 schedule')
    return d

def lookup_rule(q,config,store):
    o=wireinput(q)
    rule=prior(o,None,'State')
    access=config['trigger'] in ('',context(o[0]))
    z=store['Rows'].get(observation(q)) if access else None
    if z is None:
        k='Unseen' if access else 'Outside'
        rank=predict(store['State'],o,None)
    else:
        k='Stored'
        rank=predict(store['Fusion'],o,np.array([z],float))
    rank+=config['bonus']*rule
    return k,rank[0],int(pick(rank)[0]),TAGS[rule.argmax()]

def archive_questions(out):
    # The system sentences are fixed. Query vectors are keyed by the verbatim user text.
    current=extra();support=Counter();samples={};observed={}
    count=tokens=0
    for t in load(P/'A1/schedule.json'):
        if t['kind'] not in (F0,F1):continue
        for x in lines(P/'A1'/location(t)/'rpc.jsonl')[2:]:
            r=x['reply'];q=x['query'];z=raw_check(x,r['original'])
            text=observation(q)
            require_equal([u['messages'][1]['content'] for u in x['wire']],[text]*5,'exact archived observation')
            require_equal(observed.setdefault(text,z),z,'one scoring per exact input')
            o=wireinput(q);bucket=context(o[0])
            samples.setdefault((bucket,text),q)
            support[bucket]+=1;count+=1;tokens+=r['prompt_tokens']+r['completion_tokens']
    require_equal((len(observed),len(samples),count,tokens),(14835,14835,27579,22717334),'all frozen A1 questions')
    need(len(support)==6,'all tactical conditions')
    store=dict(State=current[S0],Fusion=current[F0],Systems=[probe_system(i) for i in range(5)],Rows=observed)
    write(out/'index.json',store)
    table(out/'training.csv',[dict(context=k,requests=support[k],distinct=sum(z[0]==k for z in samples)) for k in CONTEXTS])
    return store,samples

def fixture8(out,store,samples,cfg):
    cases=[];counts=Counter()
    for k in CONTEXTS:
        pool=[q for (group,_),q in samples.items() if group==k]
        # Select known questions by fixed spacing. Alter the swing to a remote value only for software tests.
        for j in np.linspace(0,len(pool)-1,num=48,dtype=int):
            base=pool[j]
            for hit,q in [(1,base),(0,dict(base,hp_swing=-1234))]:
                require_equal(observation(q) in store['Rows'],bool(hit),'synthetic question presence')
                values=[lookup_rule(q,c,store) for c in cfg.values()]
                counts.update(v[0] for v in values)
                cases.append(dict(input=q,text=observation(q),values=[v[1].tolist() for v in values],
                                  picks=[v[2] for v in values],source=[v[0] for v in values]))
    require_equal(set(counts),{'Outside','Stored','Unseen'},'all lookup routes')
    test=dict(cases=cases,arms=list(cfg.values()))
    write(out/'cases.json',test)
    return test,dict(counts)

def compile8(out,exe=BOOKBIN,keep=False,offline=False):
    store,samples=archive_questions(out)
    cfg=methods8()
    for k,c in cfg.items():write(out/(k+'.json'),c)
    test,checks=fixture8(out,store,samples,cfg)
    info=dict(config={k:normhash(out/(k+'.json')) for k in cfg},
              index=normhash(out/'index.json'),model=REV,source=normhash(P/'A1/derived/summary.json'),
              observations=len(store['Rows']),fixture=normhash(out/'cases.json'),checks=checks,jobs=len(schedule8()))
    first=load(FROZEN_INDEX/'receipt.json')
    require_equal(info,{k:first[k] for k in info},'B8 dictionary, test inputs, configurations and schedule unchanged')
    if offline:
        r=load(INDEX/'receipt.json')
        info.update(binary=r['binary'],files=r['files'])
    else:
        src=out/'src';assembly(src)
        files=['context.go','book.go','book_test.go']
        for f in files:shutil.copyfile(W/'go'/f,src/f)
        edit(src/'main.go',[
            ('flag.Parse()', '''lookupConfig:=flag.String("book-arm","","B8 lookup method")
    lookupIndex:=flag.String("book-index","","exact archived questions")
    flag.Parse()
    if *lookupConfig!="" {
        if err:=readBook(*lookupConfig,*lookupIndex);err!=nil{log.Fatal(err)}
    }'''),
            ('} else if head.Kind!="" {','''} else if lookupChoice.Choice!="" {
        b=nil // local path, never send or record the default chat payload
        withBook(*q,r,lookupChoice)
    } else if head.Kind!="" {''')])
        subprocess.run([str(GO),'fmt','main.go',*files],cwd=src,env=goenv(),check=True)
        f=out/'scratch'/'tests.json';f.parent.mkdir()
        write(f,dict(**test,config=str(out/(next(iter(cfg))+'.json')),index=str(out/'index.json')))
        compile_go(src,exe,P/'bridge/tests.json',dict(BOOK_FIXTURE=str(f)))
        info.update(binary=sha(exe),files={x.name:normhash(x) for x in sorted(src.glob('*.go'))})
    write(out/'receipt.json',info)
    if keep:
        need(not offline,'live preparation')
        archive(out,INDEX)
    else:equivalent(out,INDEX)
    print('FROZEN B8',len(store['Rows']),checks,now(),flush=True)

class FromBook(Policy):
    def __init__(self):
        super().__init__(INDEX,BOOKBIN,load(INDEX/'receipt.json'),18481)
        self.config=methods8();self.modes={k:'local' for k in self.config}
        require_equal(normhash(INDEX/'index.json'),self.receipt['index'],'frozen B8 table')
        self.store=load(INDEX/'index.json')
        for k,v in self.config.items():
            require_equal(load(self.path(k)),v,'config')
            require_equal(normhash(self.path(k)),self.receipt['config'][k],'identity')
    def arguments(self,k):
        return [self.binary,'-prompt','v9e','-book-arm',self.path(k),'-book-index',INDEX/'index.json']
    def frozen(self,k):return self.config[k]
    def properties(self,k):return dict(backend='local',model_revision=None,estimator=self.receipt['config'][k],index=self.receipt['index'])
    def __call__(self,x,z,j):
        no_generation(x)
        r=x['reply'];c=self.config[z['kind']]
        route,value,pick0,origin=lookup_rule(x['query'],c,self.store)
        require_equal((r['source'],r['backend'],r['original'],x['error']),(route,'local',origin,''),'lookup forwarding')
        need(len(r['ranks'])==5 and np.max(abs(value-r['ranks']))<1e-9,'B8 score verification')
        require_equal(TAGS[pick0],r['tag'],'same rank winner')

def inspect_book(out,src,keep,first):
    origin=(src or B8).resolve();d=schedule8();p=FromBook();dest=out/'derived'
    require_equal(load(origin/'schedule.json'),d,'frozen B8 plan')
    if first:
        need(not keep,'diagnostic')
        g=[];ev=[]
        for t in d[:14]:
            a,b,*_=read_batch(origin/location(t),t,True,p)
            g+=a;ev+=b
        require_equal(len(g),2688,'first block')
        reread(out,origin,d[:14],ev)
        print('FIRST B8',len(g),len(ev),Counter(e['source'] for e in ev),'zero model calls',now(),flush=True)
        return
    g,ev,_,cpu,batches=collect_data(origin,d,bool(src),p)
    info=export(dest,g,ev,cpu,batches)
    require_equal((info['games'],info['invocations'],info['warm_invocations']),(48384,0,0),'B8 only')
    adaptation(dest,g);variation(dest,g)
    reread(dest,origin,d,ev)
    validation(origin,dest,d,g,ev,list(methods8()),N_SCENES,())
    write(dest/'config.json',dict(assignments=normhash(origin/'schedule.json'),
            index=p.receipt['index'],methods={k:p.properties(k) for k in methods8()},binary=p.receipt['binary']))
    if keep:
        need(src,'live B8')
        publish(origin,out,B8,d)
    else:equivalent(dest,B8/'derived')
    print('COMPLETE B8',len(g),len(ev),now(),flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('action',choices=['freeze','collect','audit']);p.add_argument('out',type=Path)
    p.add_argument('--exe',type=Path,default=BOOKBIN);p.add_argument('--source',type=Path);p.add_argument('--offline',action='store_true')
    p.add_argument('--keep',action='store_true');p.add_argument('--first',action='store_true');a=p.parse_args()
    if a.action=='freeze':compile8(fresh(a.out),a.exe.resolve(),a.keep,a.offline)
    if a.action=='collect':collect(a.out,schedule8(),FromBook(),dispatch)
    if a.action=='audit':inspect_book(fresh(a.out),a.source,a.keep,a.first)
