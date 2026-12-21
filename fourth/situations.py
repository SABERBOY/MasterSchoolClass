"""B0. Treatments depend only on the eight publicly transmitted numbers."""
from base4 import *
from fit import dataset,features,fit_model,terms,raw_fit
from batch3 import observation,signature,check_probe
from functools import lru_cache
from struct import pack

CONTEXTS=('Distress','Lead','Approach','Cover','Close','Mid')
LEX=('Lex','LexRule')
NOISE=('Placebo','PlaceboRule')
STATE=(S0,S1)
FULL=(F0,F1)
BTARGET=P/'B0'

def context(o):
    b,r,a,z,d,p,s,c=o
    if 100*b<65*r or s<=-30:return 'Distress'
    if b>r+70:return 'Lead'
    if d>10:return 'Approach'
    if 0<=p<3.6:return 'Cover'
    if d<5:return 'Close'
    return 'Mid'

def raw_code(obs):
    b,r,a,z,d,p,s,c=obs.T
    return np.column_stack([100*b<65*r,b>r+70,d<5,d>10,p<0,(p>=0)&(p<3.6),
               s<=-30,s>=30,c>0,(100*b<65*r)&(d<5)]).astype(float)

def placebo_id(values,n):
    # Fixed 8 x signed little-endian tenths. No key, time, identity, outcome or labels.
    blob=pack('<8i',*(int(round(float(z)*10)) for z in values))
    return int.from_bytes(hashlib.sha256(blob).digest()[:8],'big')%n

def sample_indices(x,n):return np.array([placebo_id(o,n) for o in x],dtype=int)

def lex_features(obs):return np.column_stack([features(obs,None,'State'),raw_code(obs)])

def fit_controls(out):
    fit=dataset('fit')
    x,z=fit.obs,fit.probe
    chosen=sample_indices(x,len(z))
    draws=z[chosen];m=locked()
    need(len(x)==15418,'input population')
    diag=[];extra={}
    for k,f in [(S0,features(x,None,'State')),(F0,features(x,z,'Fusion')),
                (LEX[0],lex_features(x)),(NOISE[0],features(x,draws,'Fusion'))]:
        method='State' if k==S0 else 'Fusion'
        c=fit_model(method,'ridge01',f,fit.y,fit.w)
        if k in (S0,F0):require_equal(m[k],c,'exact reconstruction')
        else:extra[k]=c
        t=terms(f)
        # A = sqrt(W) T. Ridge penalizes all columns except the intercept.
        g=(t*fit.w[:,None]).T@t
        h=g.copy();h[1:,1:]+=np.eye(len(h)-1)*.01
        eff=float(np.trace(np.linalg.solve(h,g)))
        rank=int(np.linalg.matrix_rank(t,tol=1e-8))
        predictions=pick(raw_fit(f,c))
        diag.append(dict(label=k,columns=len(h),rank=rank,df=round(eff,8),rows=len(x),
              changed_vs_raw=int((predictions!=fit.orig).sum()),**{a:int((predictions==i).sum()) for i,a in enumerate(TAGS)}))
    table(out/'capacity.csv',diag)
    write(out/'lex.json',extra[LEX[0]]);write(out/'placebo.json',extra[NOISE[0]])
    write(out/'pool.json',z.tolist())
    write(out/'support.json',dict(n=len(x),selected=len(set(chosen.tolist())),self_hits=int((chosen==fit.i).sum()),
          exact_vectors=int(np.all(draws==z,axis=1).sum()),distinct_inputs=len(set(map(tuple,x))),
          empirical=len(set(map(tuple,z))),matched=len(set(map(tuple,draws))),source=normhash(D/'N0/derived/potential.csv'),
          pool=normhash(out/'pool.json'),lex=normhash(out/'lex.json'),placebo=normhash(out/'placebo.json')))

def audit(old,out):
    # Count signed zero separately from equality of numerical features.
    fit={r['prompt_key'] for r in records(D/'N0/derived','potential') if r['split']=='fit' and int(r['usable'])}
    dist=defaultdict(set);scores=defaultdict(set);enc=defaultdict(set);reverse=defaultdict(set)
    status=defaultdict(Counter);prompts=defaultdict(set);states=defaultdict(set)
    cases=[];repeats=[];unique={}
    # N0 and N2 contain v9e, N2 and Z also full Fusion.
    for stage in old:
        src=D/stage
        for t in load(src/'schedule.json'):
            k=t['kind']
            if k not in ('v9e',F0,S1):continue
            name=(stage,k)
            for x in lines(src/location(t)/'rpc.jsonl')[2:]:
                q=x['query'];r=x['reply'];o=tuple(qfields(q).values());scene=context(o)
                if stage=='Z' and k==S1:
                    cases.append(dict(episode=q['episode'],rule=r['original'],tag=r['tag'],context=scene,tick=q['snapshot_tick']))
                if k==S1:continue
                h=signature(x['wire']);v=tuple(p['value'] for p in r['probes'])
                need(len(x['wire'])==len(v)==5 and q['history'],'five probes')
                for j,w in enumerate(x['wire']):check_probe(q,w,j)
                text=x['wire'][0]['messages'][-1]['content']
                neg='by -0.0' in text;positive='by +0.0' in text
                h1=signature(text.replace('by -0.0','by +0.0'))
                need(text==observation(q) or (o[-1]==0 and observation(q).replace('by +0.0','by -0.0')==text),'text mapping')
                status[name].update(requests=1,negative_zero=int(neg),positive_zero=int(positive),fit_seen=int(h in fit),
                     changed=int(r['tag']!=r.get('original',r['tag'])))
                prompts[name].add(h);states[name].add(o)
                dist[o].add(h);enc[o].add(h1);scores[h].add(v);reverse[h].add(o)
                if h not in unique:unique[h]=(o,v)
    for x,keys in dist.items():
        if len(keys)>1:
            vv=[unique[k][1] for k in sorted(keys)]
            repeats.append(dict(**dict(zip(OBS,x)),prompts=len(keys),vector_delta=float(np.abs(np.subtract(*vv)).max()),
                                different_raw=int(np.argmax(vv[0])!=np.argmax(vv[1]))))
    need(all(len(s)==1 for s in enc.values()),'unaccounted message variation')
    need(all(len(s)==1 for s in reverse.values()),'one vector per request')
    outputs=[dict(stage=a,method=b,**v,inputs=len(states[a,b]),unique_prompts=len(prompts[a,b]),
             unique_fit_seen=len(prompts[a,b]&fit)) for (a,b),v in sorted(status.items())]
    table(out/'wire.csv',outputs)
    if repeats:table(out/'signed_zero.csv',repeats)
    write(out/'identity.json',dict(requests=sum(x['requests'] for x in outputs),fit_prompts=len(fit),observations=len(dist),
       prompts=len(scores),duplicate_numerical=len(repeats),different_raw=sum(r['different_raw'] for r in repeats),
       variant_scores=sum(len(v)>1 for v in scores.values()),unexpected_text=0))
    def support(g):return dict(events=len(g),episodes=len({x['episode'] for x in g}),initial=sum(x['tick']==0 for x in g),
              **{k:sum(x['tag']==k for x in g) for k in TAGS})
    table(out/'contexts.csv',summarize(cases,['context'],support))

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args();out=fresh(a.out)
    fit_controls(out)
    audit(['N0','N2','Z'],out)
    release(out,BTARGET,a.keep)
    print('COMPLETE',now(),load(out/'identity.json'),flush=True)
