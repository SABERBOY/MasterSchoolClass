"""B4. Text interventions queried on loopback, attached only to registered first-opportunity outcomes."""
from b_branches import B1,DEST as B2
from b_build import *
from batch3 import ITEMS,observation,probe_system,check_probe
from relay import healthy,REV
from http.client import HTTPConnection
import time,copy

B4=P/'B4'
VARIANTS=('Original','Anonymous','NameOnly','Rotate','Numbers')
WINS=('Raw','Fusion')
SERVER='127.0.0.1'
ENDPOINT='/v1/chat/completions'

def panel():
    rows=[r for r in records(B2/'derived','potential') if int(r['usable'])]
    # Stratification and sorting are independent of branch utility and label.
    store=grouped(rows,['bonus','context','scene'])
    sample=np.random.default_rng(94317);order=np.random.default_rng(94319);shift=np.random.default_rng(94321)
    cases=[];support=[]
    for i in (0,1):
        for name in CONTEXTS:
            for s in range(STARTB,STARTB+N_SCENES):
                v=sorted(store.pop((str(i),name,str(s)),[]),key=lambda r:r['case_id'])
                if not v:
                    support.append(dict(bonus=i,context=name,scene=s,n=0,selected=''));continue
                case=v[int(sample.integers(0,len(v)))]
                seq=list(order.permutation(VARIANTS))
                cases.append(dict(row=case,shift=int(shift.integers(1,5)),order=list(map(str,seq))))
                support.append(dict(bonus=i,context=name,scene=s,n=len(v),selected=case['case_id']))
    need(not store and len(support)==1152 and len(cases)==len(set(c['row']['case_id'] for c in cases)),'unique sample')
    keys={(c['row']['arm'],c['row']['episode'],int(c['row']['id'])):c for c in cases}
    for t in plan():
        k=t['kind']
        if not arms()[k]['trigger']:continue
        for x in lines(B1/location(t)/'rpc.jsonl')[2:]:
            q=x['query'];c=keys.pop((k,q['episode'],q['request_id']),None)
            if c is None:continue
            r=c['row']
            require_equal(int(r['snap']),q['snapshot_tick'],'same sample')
            require_equal(tuple(map(float,[r[s] for s in OBS])),tuple(qfields(q).values()),'identical observations')
            require_equal(r['prompt_key'],signature(x['wire']),'same prompt')
            z=raw_check(x,x['reply']['original'])
            require_equal(z,[float(r[s]) for s in SCORES],'stored raw scores')
            c.update(items=x['wire'],query=q)
    need(not keys,'source lookup')
    return cases,support

def prompt(c,v,j):
    w=copy.deepcopy(c['items'][j]);q=c['query'];check_probe(q,w,j)
    system=probe_system(j);old=ITEMS[j];name,desc=old.split(': ',1)
    if v=='Anonymous':system=system.replace(old,'Action: '+desc)
    elif v=='NameOnly':system=system.replace(old,name+'.')
    elif v=='Rotate':system=system.replace(old,name+': '+ITEMS[(j+c['shift'])%5].split(': ',1)[1])
    elif v=='Numbers':
        need(q['history'],'unmasked history')
        u=f"Blue {q['blue_alive']} players with {q['blue_hp']} HP. Red {q['red_alive']} with {q['red_hp']} HP. "
        u+=f"Separation {q['distance']:.1f}. Pad {q['pad_distance']:.1f}. "
        # Keep the exact signed zero that survived the original Go rendering.
        tail=w['messages'][1]['content'].split('change in Blue HP lead ',1)[1]
        u+='Last up to 2 s: change in Blue HP lead '+tail
        w['messages'][1]['content']=u
    else:require_equal(v,'Original','version')
    w['messages'][0]['content']=system
    need((w==c['items'][j])==(v=='Original'),'only deliberate wording delta')
    return w

def decode(resp):
    require_equal(len(resp['choices']),1,'one response')
    item=resp['choices'][0];use=resp['usage'];msg=item['message']['content']
    need(item['finish_reason']=='stop' and msg in ('Y','N'),'structured complete')
    p=item['logprobs']['content'][0]['top_logprobs']
    a={row['token']:row['logprob'] for row in p}
    need(set(a)=={'Y','N'} and all(map(math.isfinite,a.values())),'Y,N probability pair')
    n=use['prompt_tokens'];m=use['completion_tokens']
    need(n>0 and m>0 and n+m==use['total_tokens'],'usage accounted')
    return dict(score=a['Y']-a['N'],answer=msg,inputs=n,outputs=m)

def requests(cases):
    for i,c in enumerate(cases):
        for version in c['order']:
            for j in range(len(TAGS)):
                yield dict(case_id=c['row']['case_id'],case=i,variant=version,item=j,body=prompt(c,version,j))

def capture(out,cases):
    m=healthy()['data'][0]
    need(Path(m['root']).resolve()==ROOT/'weights/qwen-awq' and m['max_model_len']==1024,'local service')
    client=HTTPConnection(SERVER,18471,timeout=65)
    start=now();tokens=0;calls=0
    try:
        with (out/'responses.jsonl').open('x',encoding='utf8',newline='\n') as f:
            for req in requests(cases):
                payload=json.dumps(req['body'],ensure_ascii=False,separators=(',',':')).encode()
                tick=time.perf_counter()
                client.request('POST',ENDPOINT,body=payload,headers={'Content-Type':'application/json'})
                result=client.getresponse();raw=result.read()
                elapsed=(time.perf_counter()-tick)*1000
                reply=json.loads(raw)
                f.write(json.dumps(dict(request=req,status=result.status,reply=reply,ms=elapsed),ensure_ascii=False,separators=(',',':'))+'\n')
                f.flush()
                need(result.status==200,'non-200 '+str(result.status))
                v=decode(reply)
                tokens+=v['inputs']+v['outputs'];calls+=1
                if calls==25 or calls%500==0:print('RECEIVED',calls,len(cases)*25,tokens,now(),flush=True)
    finally:client.close()
    write(out/'session.json',dict(start=start,end=now(),cases=len(cases),calls=calls,tokens=tokens,model_revision=REV,
               endpoint=SERVER+':18471'+ENDPOINT,source=normhash(B2/'derived/potential.csv'),launch=normhash(T/'serve.py')))

def complete_capture(out,cases):
    """B4 only. Rebuild the missing receipt without resending or editing a single request."""
    from datetime import datetime,timezone
    import shutil
    source=ROOT/'runs/t4-b4'
    response=source/'responses.jsonl';log=ROOT/'logs/t4-b4.log'
    ready=ROOT/'runs/t4-service1/ready.json'
    require_equal(normhash(response),'a90ac8c103277784e898cc81b8839ecdbe94be95219387a1eb26ec411378483d','original complete capture')
    require_equal(normhash(log),'76cf1cbcbc289e46cf3c0bd6cc250ae0dc223039c2fd70e3a6c625425c107e72','original failure log')
    require_equal(normhash(ready),'ea0ffa4e801e9b3866cb87eba4263bf4ca0e17f1635b7591fde49d6694f8d291','server receipt')
    equivalent(out/'derived',source/'derived')
    require_equal(load(ready)['models']['data'][0]['id'],load(P/'check1/plan.json')['server'],'same server')
    receipt=response.stat()
    def utc(ts):return datetime.fromtimestamp(ts,timezone.utc).isoformat()
    for old,name in [(response,'responses.jsonl'),(log,'capture_error.txt'),(ready,'ready.json')]:
        shutil.copyfile(old,out/name)
        require_equal(normhash(out/name),normhash(old),'unedited input')
    total=count=0
    with raw(response) as buf:
        for line in buf:
            r=json.loads(line)['reply'];total+=r['usage']['total_tokens'];count+=1
            require_equal(r['model'],'lab-qwen','local model name')
            if count==1:begin=r['created']
            end=r['created']
    require_equal((begin,end,count),(int(receipt.st_ctime),int(receipt.st_mtime),len(cases)*25),'response UTC and complete count')
    write(out/'session.json',dict(start=utc(receipt.st_ctime),end=utc(receipt.st_mtime),cases=len(cases),calls=count,
          tokens=total,model_revision=REV,endpoint=SERVER+':18471'+ENDPOINT,source=normhash(B2/'derived/potential.csv'),
          launch=normhash(T/'serve.py'),reconstructed_at=now(),capture=normhash(response),log=normhash(log),
          timestamp_basis='Original Windows creation and last-write times, verified against first/last reply at one-second resolution. Missing REV import after last response.'))

def recover(src,cases):
    from itertools import zip_longest
    q=load(src/'session.json')
    require_equal((q['cases'],q['calls'],q['model_revision'],q['source'],q['launch']),
            (len(cases),len(cases)*25,REV,normhash(B2/'derived/potential.csv'),normhash(T/'serve.py')),'provenance')
    n=0
    if 'reconstructed_at' in q:
        require_equal(normhash(src/'responses.jsonl'),q['capture'],'original full capture')
        require_equal(normhash(src/'capture_error.txt'),q['log'],'original log')
    with raw(src/'responses.jsonl') as buf:
        for line,want in zip_longest(buf,requests(cases)):
            need(line is not None and want is not None,'capture length')
            item=json.loads(line);require_equal(item['request'],want,'exact prompt')
            need(item['status']==200 and item['ms']>=0,'endpoint')
            got=decode(item['reply']);n+=got['inputs']+got['outputs']
            yield dict(case_id=want['case_id'],variant=want['variant'],tag=TAGS[want['item']],
                       item=want['item'],ms=item['ms'],**got)
    require_equal(n,q['tokens'],'total tokens')

def rows(cases,calls):
    keyed=grouped(calls,['case_id','variant']);m=locked()[F0]
    for c in cases:
        r=c['row'];case=r['case_id'];x=np.array([[float(r[k]) for k in OBS]])
        real=np.array([float(r[k]) for k in SCORES])
        pr=.02*int(r['bonus'])*prior(x,None,'State')
        base=None
        for v in VARIANTS:
            measured=keyed.pop((case,v))
            require_equal([u['tag'] for u in measured],list(TAGS),'five independent calls')
            scores=np.array([x['score'] for x in measured])
            tag=int(scores.argmax());fused=int(pick(predict(m,x,scores[None,:])+pr)[0])
            if base is None:base=(scores,tag,fused)
            h=dict(case_id=case,scene=int(r['scene']),episode=r['episode'],context=r['context'],bonus=int(r['bonus']),
                   variant=v,shift=c['shift'],inputs=sum(x['inputs'] for x in measured),outputs=sum(x['outputs'] for x in measured),
                   source_differences=int((scores!=real).sum()),max_delta=float(np.max(abs(scores-real))),
                   mae=float(np.mean(abs(scores-base[0]))),same_name=int(tag==base[1]),
                   follows_description=int((tag+c['shift'])%5==base[1]) if v=='Rotate' else None,
                   same_original_raw=int(TAGS[tag]==r['Raw_choice']),same_original_fused=int(TAGS[fused]==r['Fusion_choice']))
            for key,j in zip(WINS,(tag,fused)):
                z=TAGS[j]
                h[key]=z;h[key+'_u']=float(r['u_'+z]);h[key+'_win']=int(r['win_'+z])
                h[key+'_regret']=float(r['best'])-h[key+'_u']
                h[key+'_changed']=int((base[1] if key=='Raw' else base[2])!=j)
            yield h
    need(not keyed,'unmatched results')

def describe(v):
    out=dict(n=len(v),scenes=len({r['scene'] for r in v}),tokens=sum(r['inputs']+r['outputs'] for r in v),
             mae=mean(r['mae'] for r in v),name=sum(r['same_name'] for r in v),
             description=sum(r['follows_description'] for r in v) if v[0]['variant']=='Rotate' else None)
    for method in WINS:
        out[method+'_changed']=sum(x[method+'_changed'] for x in v)
        out[method+'_largest']=max(Counter(x[method] for x in v).values())/len(v)
        for tag in TAGS:out[method+'_'+tag]=sum(x[method]==tag for x in v)
        for f in ('win','regret','u'):out[method+'_'+f]=mean(x[method+'_'+f] for x in v)
    return out

def tests(data):
    rows=[];parts=grouped(data,['case_id'])
    for version in VARIANTS[1:]:
        for k in WINS:
            d=defaultdict(list);wins=Counter()
            for _,q in parts.items():
                idx={r['variant']:r for r in q}
                require_equal(len(idx),len(VARIANTS),'case matched')
                v=idx[version];a=idx['Original']
                d[v['scene']].append(v[k+'_u']-a[k+'_u'])
                wins[v[k+'_win']-a[k+'_win']]+=1
            row=dict(variant=version,method=k,ref='Original',gain=wins[1],loss=wins[-1],
                     **estimate([mean(x) for _,x in sorted(d.items())]))
            rows.append(row)
    for r in holm(rows):
        r['direction']='uncertain'
        if r['holm']<.05 and r['hi']*r['lo']>0:r['direction']='positive' if r['delta']>0 else 'negative'
    return rows

def run(out,live,keep,complete=False):
    need(not complete or (not live and keep),'receipt repair must use a new publication folder and no network')
    cases,support=panel();dest=out/'derived'
    table(dest/'support.csv',support)
    table(dest/'selection.csv',[dict(case_id=c['row']['case_id'],arm=c['row']['arm'],episode=c['row']['episode'],
          id=c['row']['id'],order=' '.join(c['order']),shift=c['shift']) for c in cases])
    print('SAMPLE',len(cases),'of 1152',now(),flush=True)
    if live:capture(out,cases)
    if complete:complete_capture(out,cases)
    src=out if live or complete else B4
    calls=list(recover(src,cases))
    data=list(rows(cases,calls));table(dest/'calls.csv',calls);table(dest/'scored.csv',data)
    aggregate(dest,'responses',data,describe,{'':'variant','_context':'variant context','_cell':'variant context bonus'})
    table(dest/'tests.csv',tests(data))
    original=[r for r in data if r['variant']=='Original']
    result=dict(questions=len(calls),prompts=sum(r['inputs'] for r in calls),outputs=sum(r['outputs'] for r in calls),
        source_score_mismatch=sum(r['source_differences'] for r in original),largest_delta=max(r['max_delta'] for r in original),
        raw_mismatch=sum(1-r['same_original_raw'] for r in original),fusion_mismatch=sum(1-r['same_original_fused'] for r in original),
        cases=len(cases),empty=1152-len(cases),new_games=0,additional_forks=0)
    write(dest/'summary.json',result)
    if keep:
        need(live or complete,'record real only')
        savearchive(out,B4)
        require_equal(normhash(out/'responses.jsonl'),normhash(B4/'responses.jsonl'),'full records')
    else:equivalent(dest,B4/'derived')
    print('COMPLETE B4',result,now(),flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path)
    p.add_argument('--complete-capture',action='store_true')
    p.add_argument('--live',action='store_true');p.add_argument('--keep',action='store_true');a=p.parse_args()
    run(fresh(a.out),a.live,a.keep,a.complete_capture)
