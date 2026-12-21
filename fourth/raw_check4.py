"""Independent audit from raw Unity steps/particles and gRPC records. Standard library only.
No inference library or other analysis/replay module is imported here."""
from argparse import ArgumentParser
from collections import defaultdict,Counter
from contextlib import contextmanager
from pathlib import Path
from itertools import groupby
from math import comb,fsum,isclose
import gzip,struct,hashlib,io,csv,json,sys

ROOT=Path(__file__).resolve().parents[1]
P=ROOT/'proof4'
PACK=struct.Struct('<f')

def check(cond,reason):
    if not cond:raise ValueError(reason)
def same(x,y,key):
    check(x==y,f'{key}: {x} / {y}')
def close(x,y,key):
    check(isclose(float(x),float(y),abs_tol=2e-9,rel_tol=1e-9),f'{key}: {x} / {y}')
def stream(path):
    if path.is_file():return path.open('rt',encoding='utf-8-sig')
    return gzip.open(str(path)+'.gz','rt',encoding='utf-8-sig')
def readcsv(path,name):
    with stream(path/(name+'.csv')) as f:yield from csv.DictReader(f)
def jsonfile(path):
    with stream(path) as f:return json.load(f)
def jsonlines(path):
    with stream(path/'rpc.jsonl') as f:
        for l in f:yield json.loads(l)
def rows(path,name):
    for ep,group in groupby(readcsv(path,name),key=lambda x:x['episode']):yield ep,list(group)
def norm(path):
    h=hashlib.sha256()
    with stream(path) as f:
        for chunk in iter(lambda:f.read(1<<18),''):h.update(chunk.encode())
    return h.hexdigest()
def table(path,data):
    with path.open('x',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(data[0]),lineterminator='\n');w.writeheader();w.writerows(data)
def single(x):return PACK.unpack(PACK.pack(float(x)))[0]
def total(arr):
    z=0.
    for v in arr:z=single(z+v)
    return z
def particles(r):return list(map(single,r['pawns'].split()))

def validity(c,u):
    z=c['tag']
    if z=='Retreat':return False,False
    if z=='Hold':
        k=int(c['pad']);q=list(map(int,u['pads'].split()))
        return k<0 or q[k]<=0,max(q)==0
    a=particles(u);idx=int(c['focus'])
    live=[j for j in range(5,10) if a[3*j+2]>0]
    original=idx not in live
    if z=='Flank' and live:
        center=single(total(a[3*j+1] for j in live)/len(live))
        original|=single(center+8)>12
    return original,not live

def restored(path,stage):
    meta=jsonfile(path/'plan.json')
    replay=jsonfile(path/'replay/identical.json')
    p=path/'original'
    same(set(replay),{'calls','games','steps','states'},'four replay tables')
    for file,h in replay.items():same(norm(p/(file+'.csv')),h,'replay digest')
    state={r['sid']:r for r in readcsv(p,'states')}
    q=jsonlines(path);next(q);next(q)
    steps,calls=rows(p,'steps'),rows(p,'calls')
    count=0
    for game in readcsv(p,'games'):
        count+=1
        ep=game['episode'];a,ss=next(steps);b,cc=next(calls)
        same((a,b,len(cc),len(ss)*5),(ep,ep,int(game['issued']),int(game['ticks'])),'episode and ticks')
        opened=state[ss[0]['pre']]
        initial=particles(opened)
        check(opened['tick']=='0' and initial[2::3]==[100.]*10 and float(opened['control'])==0,'initial physical layout')
        start=hashlib.sha256(struct.pack('<30f',*initial)).hexdigest()
        last=state[ss[-1]['post']]
        same(last['trace'],game['digest'],'last world')
        hp=particles(last)[2::3];x,y=hp[:5],hp[5:]
        n,m=sum(h>0 for h in x),sum(h>0 for h in y)
        lead=single(total(x)-total(y));control=single(last['control']);adv=single(lead+control)
        sign=n-m if not n*m else adv
        why='clock' if n*m else 'elimination' if n+m else 'mutual'
        same(((sign>0)-(sign<0),why),(int(game['result']),game['finish']),'end reason')
        if n*m:check(last['tick']=='450','terminal clock')
        z=Counter();observed={}
        for i,s in enumerate(ss):
            t=i*5;snap=state[s['pre']]
            same((int(snap['tick']),int(s['tick'])),(t,t),'clock')
            if i:same(ss[i-1]['post'],s['pre'],'chain')
            if int(s['micro'])==0:continue
            z['eligible']+=1
            j=int(s['owner'])
            if j<=0:continue
            c=cc[j-1];z['proposal_steps']+=1
            same((s['tag'],s['source'],c['admission']),(c['tag'],'proposal','accepted'),'source')
            check(int(c['receive'])<=t,'early action')
            old,bad=validity(c,snap)
            if j not in observed:
                observed[j]=t;z['executed']+=1;z['E1']+=old;z['E2']+=bad
                z['deferred']+=t>int(c['receive'])
            else:z['continued_bad']+=bad
        for j,c in enumerate(cc,1):
            wire=next(q);r=wire['reply'];query=wire['query']
            if stage in ROUTE_CHECKS and meta['kind']=='Route':
                # Independent from the main ranking implementation. Verify the dispatch path
                # on every in-game request, including late, rejected and terminal packets.
                active=query['live_count']>0
                same((query['pad_distance']>=0,query['nearest_charge']>0),(active,active),'active cover')
                arm='Resource' if active and query['guard_percent']>=20 else 'Plus'
                same((r['source'],r['backend']),(arm,'local'),'registered local route')
            same((query['request_id'],query['episode'],query['snapshot_tick'],r['tag'],wire['error']),
                 (j,ep,int(c['snap']),c['tag'],''),'request order')
            same(observed.get(j,-1),int(c['activation']),'first dispatched tick')
            if int(c['receive'])>=0:
                same(int(c['snap'])+int(game['lag']),int(c['receive']),'controlled delay')
                z['delivered']+=1
            if c['admission']=='accepted':z['accepted']+=1
            if c['admission'] in ('drift','cooldown'):z['soft']+=1
            bill=r['prompt_tokens']+r['completion_tokens']
            probes=r.get('probes',[])
            check(len(probes) in (0,5) and (wire['wire'] is None)==(not probes) and bool(bill)==bool(probes),'real calls')
            z['tokens']+=bill;z['invocations']+=len(probes);z['issued']+=1
            if c['resolution']=='rejected':z['rejected_tokens']+=bill
            if j not in observed:z['not_used_tokens']+=bill
        yield dict(stage=stage,profile=game['profile'],label=meta['kind'],episode=ep,layout=start,scene=int(game['scene']),
           opponent=game['opponent'],lag=int(game['lag']),seed=int(game['seed']),wins=int(sign>0),advantage=adv,
           ticks=int(last['tick']),digest=last['trace'],**{k:z[k] for k in COUNTS})
    check(next(steps,None) is next(calls,None) is next(q,None) is None,'exhaustive ledger')
    same(count,jsonfile(path/'done.json')['n'],'raw game count')

COUNTS='issued delivered accepted executed deferred E1 E2 continued_bad eligible proposal_steps soft tokens invocations rejected_tokens not_used_tokens'.split()
def recheck(stage,out,base=None):
    base=base or P/stage;targets=base/'derived';jobs=jsonfile(base/'schedule.json')
    audit=[];by=defaultdict(list);counts=Counter()
    for job in jobs:
        p=base/job['block']/job['job']
        for row in restored(p,stage):
            by[row['profile'],row['label']].append(row)
            audit.append(row)
    for r in readcsv(targets,'groups'):
        dataset=by.pop((r['profile'],r['label']))
        same(len(dataset),int(r['games']),'group size')
        for col in [*COUNTS,'ticks','wins']:
            same(sum(x[col] for x in dataset),int(r[col]),col)
        close(fsum(x['advantage'] for x in dataset)/len(dataset),r['mean_advantage'],'advantage')
    check(not by,'extra arms')
    layouts={}
    for x in audit:
        s=x['scene'];same(layouts.setdefault(s,x['layout']),x['layout'],'one layout per scene')
    same(len(set(layouts.values())),len(layouts),'distinct spawn layouts')
    table(out/'ledger.csv',audit)
    return audit

def signed_probability(observations):
    vals=[round(v,8) for v in observations if round(v,8)!=0]
    counts=Counter(map(abs,vals));rank={};under=0
    for m,tied in sorted(counts.items()):
        rank[m]=2*under+tied+1
        under+=tied
    cut=min(sum(rank[abs(v)] for v in vals if v*k>0) for k in [-1,1])
    # Generate the CDF up to the smaller tail, grouped by equal absolute ranks.
    ways={0:1}
    for m,count in sorted(counts.items(),reverse=True):
        step=rank[m];coeff=[comb(count,j) for j in range(count+1)]
        nxt=defaultdict(int)
        for x,old in ways.items():
            for i in range(min(count,(cut-x)//step)+1):
                nxt[x+i*step]+=old*coeff[i]
        ways=nxt
    return min(1.,2*sum(ways.values())/2**len(vals)),len(vals)

def factor(name):
    axes=['source','objective','bonus']
    arms=['StateLikeFusion','State','VoteWin','VoteWinRule','LocalMix','LocalMixRule','LocalWin','LocalWinRule']
    levels=name.split('*')
    def coeff(i):
        t=1
        for j,a in enumerate(axes):
            if a in levels:t*=1 if i&(4>>j) else -1
        return t/(2**(3-len(levels)))
    return {k:coeff(i) for i,k in enumerate(arms)}

def theory(r):
    if (r['label'],r['ref'])==('LocalTiming','OriginalTiming'):
        return dict(LocalMixRule=1,LocalMix=1,LocalFirst=-1,LocalLater=-1,
                    State=-1,StateLikeFusion=-1,FirstBonus=1,LaterBonus=1)
    if r['ref']=='factorial':return factor(r['label'])
    left=r['label'].split('-');right=r['ref'].split('-')
    if len(left)==1:return {left[0]:1,right[0]:-1}
    return {left[0]:1,left[1]:-1,right[0]:-1,right[1]:1}

def map_tests(stage,rs,base):
    old={'p16d90','base','thin'}
    sources=old|{'p8d75Inner','p4d70Bend'}
    held={'p16d90Delta':1,'p16d55Delta':1,'p16d90Deep':2,'p6d70Stagger':2}
    s0='StateLikeFusion';f0='Fusion'
    matrix=defaultdict(dict)
    for r in rs:
        bucket=matrix[r['label'],r['profile']]
        key=r['scene'],r['seed'],r['opponent'],r['lag']
        check(key not in bucket,'unique per map and policy');bucket[key]=r
    first=1043000 if stage=='C7' else 1040000+int(stage[1])*1000
    scenes=4 if stage=='C0' else 32
    expected={(i,s,o,t) for i in range(first,first+scenes) for s in (17,43,97) for t in (5,15,30)
              for o in ('Aggressive','Evasive','Balanced','Counter')}
    for arm,profile in matrix:same(matrix[arm,profile].keys(),expected,'matched crossing')
    per_arm=defaultdict(set)
    for k,m in matrix:per_arm[k].add(m)
    for k,available in per_arm.items():
        same(available,(set(held) if k=='HardF' else old|set(held)) if stage.startswith('C3') or stage=='C7' else sources,'transfer roles')
    same(len(per_arm),{'C0':2,'C1':2,'C2':12,'C3local':10,'C3real':3,'C3':13,'C7':2}[stage],'arm count')
    def wins(arm,m):return sum(z['wins'] for z in matrix[arm,m].values())
    if stage=='C2':
        selected=jsonfile(base/'derived/selection.json')
        programs=['Strong','Margin','Extend','Forecast']
        count=Counter()
        for t in jsonfile(base/'schedule.json'):
            if t['kind'] not in [x+'S' for x in programs]:continue
            for j,x in enumerate(jsonlines(base/t['block']/t['job'])):
                if j>=2 and x['reply']['source']=='Protect':count[t['kind']]+=1
        candidates=[]
        same([v['method'] for v in selected['criteria']],programs,'all candidates reported')
        for order,arm in enumerate(programs):
            by_source={m:wins(arm+'S',m)-wins(s0,m) for m in sorted(sources)}
            d=list(by_source.values())
            invalid=sum(z['E2']+z['continued_bad'] for m in sources for z in matrix[arm+'S',m].values())
            eligible=not invalid and min(d)>=-23
            item=selected['criteria'][order]
            same((item['net'],item['triggers'],item['invalid'],item['sample'],item['eligible']),
                 (by_source,count[arm+'S'],invalid,1152,eligible),'independent eligibility '+arm)
            same((item['sum_wins'],item['worst_wins']),(sum(d),min(d)),'extremes '+arm)
            close(item['mean'],sum(d)/5760,'balanced wins '+arm)
            close(item['worst'],min(d)/1152,'worst source '+arm)
            if eligible:candidates.append((-sum(d),-min(d),count[arm+'S'],order,arm))
        pick=min(candidates)[-1] if candidates else 'Strong'
        same((selected['chosen'],selected['passed']),(pick,bool(candidates)),'source-only selection')
    if stage!='C3':return []
    pairs=[('GuardF',f0),('GuardS',s0),('GuardF','HardF'),('GuardS','HardS'),('GuardF','GuardS'),
           (f0,s0),('Spatial','Multi'),('Spatial','Resource'),('Spatial','State'),('GuardF','State')]
    t=list(readcsv(base,'tests'))
    same([(z['label'],z['ref']) for z in t],pairs,'registered family')
    output=[]
    for row,(k,b) in zip(t,pairs):
        net=Counter()
        for m,q in held.items():
            for i in sorted(expected):
                net[i[0]]+=q*(matrix[k,m][i]['wins']-matrix[b,m][i]['wins'])
        vals=[z/216 for _,z in sorted(net.items())]
        d=fsum(vals)/32
        p,n=signed_probability(vals)
        same(int(row['nonzero']),n,'effective sample')
        close(d,row['delta'],'geometry-weighted effect')
        close(p,row['p'],'independent exact signed rank')
        output.append(dict(family='layouts',label=k,ref=b,nonzero=n,delta=d,p=p))
    conclusion=jsonfile(base/'decision.json')
    for v,r in zip(output,t):
        v['holm']=min(1.,max(z['p']*sum(u['p']>=z['p'] for u in output) for z in output if z['p']<=v['p']))
        close(r['holm'],v['holm'],'independent map Holm')
        k,b=v['label'],v['ref']
        if (k,b) in pairs[:2]:
            decision=conclusion['model' if k=='GuardF' else 'local']
            least=min(wins(k,m)-wins(b,m) for m in old|set(held))
            close(decision['weakest'],least/1152,'worst condition')
            positive=v['holm']<.05 and v['delta']>0 and float(r['lo'])>0
            safe=not any(z['continued_bad'] or z['E2'] for z in rs if z['label']==k)
            ok=jsonfile(P/'C2/derived/selection.json')['passed'] and positive and safe and least>=-23
            same(decision['passed'],ok,'source and held criteria')
    return output

FIELD_CHECKS=tuple(f'C5{i}' for i in range(7))
ROUTE_CHECKS=('C10',*(f'C11{i}' for i in range(7)))

def independent_route(stage,rs):
    arms={'StateLikeFusion','State','StrongS','Resource','Spatial','Route'}
    if stage=='C10':
        profiles={'base','thin','p16d90','p16d90Delta','p16d55Delta','p16d90Deep','p6d70Stagger'}
        weak={'p16d90','p16d90Delta','p16d90Deep'}
        scenes=range(1043200,1043296)
    else:
        j=int(stage[-1])
        ids=[0] if j==0 else range(4*j-3,4*j+1)
        profiles={f'p{size}d{d}Range{chr(65+i)}' for i in ids for size in (2,10) for d in (85,65)}
        weak={k for k in profiles if 'd85' in k}
        scenes=range(1043300,1043324)
    crossed={(s,p,o,d) for s in scenes for p in [17,43,97] for o in ['Aggressive','Evasive','Balanced','Counter'] for d in [5,15,30]}
    data=defaultdict(dict)
    for r in rs:
        check(r['invocations']==r['tokens']==0,'route used paid call')
        cell=r['scene'],r['seed'],r['opponent'],r['lag']
        block=data[r['profile'],r['label']]
        check(cell not in block,'repeated route trial')
        block[cell]=(r['digest'],r['wins'],r['advantage'],r['issued'],r['executed'])
    same(set(data),{(p,m) for p in profiles for m in arms},'transfer panels')
    for v in data.values():same(set(v),crossed,'complete independent grid')
    for p in weak:
        check(data[p,'Route']==data[p,'State'],'weak regularization must exactly replicate S+')
    return []

def independent_field(stage,rs):
    idx=FIELD_CHECKS.index(stage)
    lab={'StateLikeFusion','State','HardS','StrongS','GuardS','Multi','Resource','Spatial'}
    groups=[0] if idx==0 else list(range(4*idx-3,4*idx+1))
    profiles={f'p{size}d{factor}Field{chr(65+i)}' for i in groups for size in (4,16) for factor in (90,55)}
    pool=defaultdict(set)
    for r in rs:
        check(r['invocations']==r['tokens']==0,'local only')
        key=r['profile'],r['label']
        pool[key].add((r['scene'],r['seed'],r['opponent'],r['lag']))
    same(len(rs),864*len(profiles)*8,'C5 total')
    same(set(pool),{(m,k) for k in lab for m in profiles},'C5 panel')
    cond={(a,b,c,d) for a in range(1043100,1043124) for b in [17,43,97]
              for c in ['Aggressive','Evasive','Balanced','Counter'] for d in [5,15,30]}
    for v in pool.values():same(v,cond,'C5 pairing')
    return []

def reverify_tests(stage,rs,base):
    if stage in ROUTE_CHECKS:return independent_route(stage,rs)
    if stage in FIELD_CHECKS:return independent_field(stage,rs)
    if stage in ('C0','C1','C2','C3local','C3real','C3','C7'):
        return map_tests(stage,rs,base)
    pools=defaultdict(dict)
    for x in rs:
        key=x['scene'],x['seed'],x['opponent'],x['lag']
        pool=pools[x['label']]
        check(key not in pool,'repeated matched key');pool[key]=x
    reference=sorted(next(iter(pools.values())))
    for k in pools:same(sorted(pools[k]),reference,k+' pairs')
    products=[]
    sources={'A1':{'tests':13},'A2':{'tests':20},'A3b':{'tests':11},'A5':{'tests':12},
             'A6':{'tests':4},'A7joint':{'tests':10},'B1':{'main':18,'targeted':24,'heterogeneity':30},
             'B3joint':{'tests':28},'B8joint':{'tests':14}}
    for table_name,n in sources.get(stage,{}).items():
        work=[]
        for r in readcsv(base if stage in ('A5','A7joint','B3joint','B8joint') else base/'derived',table_name):
            r.setdefault('metric','win')
            c=theory(r);m='wins' if r['metric']=='win' else 'advantage'
            differences=[fsum(w*pools[label][key][m] for label,w in c.items()) for key in reference]
            estimate=fsum(differences)/len(reference)
            if r['test']=='McNemar':
                gain=sum(x>0 for x in differences);loss=sum(x<0 for x in differences);q=gain+loss
                p=min(1.,2*sum(comb(q,v) for v in range(min(gain,loss)+1))/2**q)
            else:
                bins=defaultdict(list)
                for x,k in zip(differences,reference):bins[k[0]].append(x)
                values=[fsum(v)/len(v) for v in bins.values()]
                p,q=signed_probability(values)
            close(r.get('estimate',r.get('delta')),estimate,'independent effect')
            same(int(r['nonzero']),q,'test size')
            close(p,r['p'],'exact two-tailed test')
            work.append((dict(family=table_name,label=r['label'],ref=r['ref'],test=r['test'],metric=r['metric'],
                  delta=estimate,nonzero=q,p=p),float(r['holm'])))
        same(n,len(work),'hypothesis count')
        for out,wanted in work:
            # At ties the first rank yields the largest multiplier.
            out['holm']=min(1.,max(t['p']*sum(w['p']>=t['p'] for w,_ in work) for t,_ in work if t['p']<=out['p']))
            close(out['holm'],wanted,'Holm')
            products.append(out)
    return products

def summarize(stage,rs,products):
    return dict(stage=stage,games=len(rs),checks=len(products),scenes=len({x['scene'] for x in rs}),
                groups=len({x['label'] for x in rs}),**{k:sum(x[k] for x in rs) for k in ['wins',*COUNTS]})
def run(stage,out):
    check(out.is_relative_to(ROOT/'runs') or out.is_relative_to(ROOT/'tmp'),'write to new runs or tmp')
    out.mkdir(parents=True)
    if stage=='C3':
        rs=[]
        for name in ('C3local','C3real'):
            for r in readcsv(P/'independent'/name,'ledger'):
                same(r['stage'],name,'linked map stage')
                for k in (*COUNTS,'wins','scene','seed','lag'):r[k]=int(r[k])
                r['advantage']=float(r['advantage']);rs.append(r)
        same(len(rs),101376,'final map panel')
        for _,v in groupby(sorted(rs,key=lambda x:x['episode']),key=lambda x:x['episode']):
            x=list(v);arms=12 if x[0]['profile'] in ('p16d90','base','thin') else 13
            same((len(x),len(set(r['layout'] for r in x))),(arms,1),'same starting layout')
    elif stage in ('A5','A7joint','B3joint','B8joint'):
        rs=[]
        labels,arms,n={'A5':(('A1','A5a','A5b'),16,2304),'A7joint':(('A6','A7'),12,20736),
                       'B3joint':(('B1','B3'),48,3456),'B8joint':(('B1','B8'),34,3456)}[stage]
        for name in labels:
            for r in readcsv(P/'independent'/name,'ledger'):
                same(r['stage'],name,'linked audit stage')
                for k in (*COUNTS,'wins','scene','seed','lag'):r[k]=int(r[k])
                r['advantage']=float(r['advantage']);rs.append(r)
        same(len(rs),arms*n,'full cross')
        for _,v in groupby(sorted(rs,key=lambda x:x['episode']),key=lambda x:x['episode']):
            x=list(v)
            same((len(x),len(set(r['layout'] for r in x))),(arms,1),'identical paired layouts')
    else:rs=recheck(stage,out)
    t=reverify_tests(stage,rs,P/stage)
    if t:table(out/'verified.csv',t)
    data=summarize(stage,rs,t)
    table(out/'totals.csv',[data])
    print('INDEPENDENT',data,flush=True)
if __name__=='__main__':
    p=ArgumentParser();p.add_argument('stage',choices=['A1','A2','A3a','A3b','A5a','A5b','A5','A6','A7','A10','A7joint','B1','B3','B3joint','B8','B8joint','C0','C1','C2','C3local','C3real','C3','C7',*FIELD_CHECKS,*ROUTE_CHECKS])
    p.add_argument('out',type=Path);p.add_argument('--keep',action='store_true');a=p.parse_args()
    run(a.stage,a.out.resolve())
    target=P/'independent'/a.stage
    if a.keep:
        target.mkdir(parents=True)
        for path in sorted(a.out.glob('*.csv')):
            if path.stat().st_size>400000:
                with (target/(path.name+'.gz')).open('xb') as f,gzip.GzipFile(filename='',mode='wb',fileobj=f,mtime=0,compresslevel=6) as z:
                    z.write(path.read_bytes())
            else:(target/path.name).write_bytes(path.read_bytes())
    same({p.name for p in a.out.glob('*.csv')},{p.name.removesuffix('.gz') for p in target.glob('*.csv*')},'raw audit outputs')
    for path in sorted(a.out.glob('*.csv')):same(norm(path),norm(target/path.name),'independent file')
    print('COMPLETE',a.stage)
