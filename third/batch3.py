"""Verify every controller proposal, Unity record, and replay before summarising."""
from lab3 import *
from ledger import verify,totals,EXPERIMENT
from online_audit import Wire,pct,check_one,response
from online import check_bridge,query,FILES
from k_collect import size_k,location
from deposit import small
import re

ITEMS=re.findall(r'^\s+"((?:Surround|Push|Flank|Hold|Retreat): [^"]+)",', (ROOT/'sidecar/probe.go').read_text(encoding='utf8'),re.M)
require_equal([x.split(':')[0] for x in ITEMS],list(POSTURES),'v9e items')
def probe_system(i):
    return ('In a five-player arena game Blue wants to preserve HP and control the center. Judge how well the following one action fits the observed position. '+
            ITEMS[i]+'\nY means a good match. N means a poor match.')
def observation(q):
    b,r,a,e=[q[k] for k in ('blue_hp','red_hp','blue_alive','red_alive')]
    d,p=one(q['distance']),one(q['pad_distance'])
    gap='very close, in reach' if d<5 else 'far apart, out of reach' if d>10 else 'medium, in reach'
    edge='Blue severely behind' if b*100<r*65 else 'Blue has a big lead' if b>r+70 else 'even contest'
    cov='no nearby protection, no pads' if p<0 else 'nearby live pad' if p<3.6 else 'no nearby protection, distant pad'
    obs=f'Blue {a} players with {b} HP. Red {e} with {r} HP. Balance: {edge}. Separation {d:.1f}: {gap}. Pad {p:.1f}: {cov}.'
    if q['history']:
        x=q['hp_swing'];y=one(q['closing'])
        trend='Blue rapidly losing points' if x<=-30 else 'Blue gaining points' if x>=30 else 'steady'
        obs+=f' Last up to 2 s: {trend}, change in Blue HP lead {x:+d}, gap shrank by {y:+.1f}.'
    return obs

def check_probe(q,w,idx):
    expected=observation(q);text=w['messages'][-1]['content']
    need(expected==text or (abs(q['closing'])==0 and expected.replace('by +0.0','by -0.0')==text),'probe text')
    require_equal(w['messages'][0]['content'],probe_system(idx),'system')
    require_equal({k:v for k,v in w.items() if k!='messages'},dict(logprobs=True,max_tokens=8,model='lab-qwen',
       seed=17,structured_outputs={'choice':['Y','N']},temperature=0,top_logprobs=2),'settings')

def cost(x):
    if x is None:return 0,0,0,0.
    r=x['reply']
    n=len(r.get('probes',[])) or int(r['completion_tokens']>0)
    return r['prompt_tokens'],r['completion_tokens'],n,r['inference_ms']

def signature(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode('utf8')).hexdigest()

class TraceWire(Wire):
    def __init__(self,path,plan,extra=None):
        self.kind=k=plan['kind'];self.rows={};self.order=[];self.warm=Counter()
        if k=='script':return
        with raw(path/'rpc.jsonl') as f:
            for j,line in enumerate(f):
                x=json.loads(line);q=x['query'];r=x['reply']
                if k in ('v9e','v3'):
                    check_one(x,k)
                    if k=='v9e':
                        for ix,w in enumerate(x['wire']):check_probe(q,w,ix)
                else:extra(x,plan,j)
                need(x['error']=='' and r['backend']==plan['backend'] and r['tag'] in POSTURES and
                     all(q[t]==r[t] for t in ('episode','request_id','snapshot_tick')),'RPC route')
                a,b,n,ms=cost(x)
                need(a>=0 and b>=0 and n>=0 and ms>=0 and (n>0)==(b>0),'usage')
                if j<2:
                    require_equal(q,query(j),'warmup')
                    self.warm.update(requests=1,invocations=n,input=a,output=b)
                else:
                    key=(q['episode'],q['request_id'])
                    need(key not in self.rows,'duplicate reply')
                    self.rows[key]=x;self.order.append(key)
        need(self.warm['requests']==2,'warm-up count')

def runsizes(tags):
    return [(name,len(list(g))) for name,g in itertools.groupby(tags)]

def read_batch(path,t,deep=False,extra=None):
    z=load(path/'plan.json');end=load(path/'done.json')
    require_equal({k:z[k] for k in t},t,'schedule')
    need(z['wire']=='shared' and z['clock']=='controlled' and z['theta']==THRESH,'controlled plan')
    kind=t['kind'];live=kind!='script'
    unit=path/'original';rep=path/'replay';s=z['seed']
    routing=t['stage'] not in ('M1b','M2','N0')
    if routing:
        need(extra is not None,'new backend validator required')
        extra.check_plan(z)
    if live and kind in ('v9e','v3'):
        need(z['backend']=='vllm' and z['model_revision']==load(E/'B9/val/plan.json')['revision'],'model')
        check_bridge(z['bridge'])
    elif not routing:need(not live,'unknown backend')
    for p in (unit,rep):
        m=player_meta(p,'run',s,t['start'],t['n'])
        require_equal(m['assembly'],z['assembly'],'assembly')
        require_equal(m['actor'],z['actor'],'actor')
    proof='routing/checks.json' if routing else 'M1a/derived/summary.json'
    if t['stage']=='NX':proof='transfer_build/checks.json'
    require_equal(z['assembly'],load(D/proof)['assembly'],'fixed binary')
    require_equal(load(rep/'identical.json'),compare(unit,rep,FILES) if deep else
        {k:normhash(unit/(k+'.csv')) for k in FILES},'replay')
    wire=TraceWire(path,z,extra)
    shadows=[]
    games,_,_,_=verify(unit,s,z['start'],z['n'],**{k:z[k] for k in ('profiles','selectors','arms','lags')},
                       shared=True,model=wire.check,shadow=shadows if t['stage'].startswith('M') else None)
    need(len(games)==end['n']==size_k(t),'batch size')
    trace=Trace(unit);c1,c2,c3=(seq(unit,x) for x in ['calls','steps','cpu'])
    order=[];events=[];cpus=[]
    for g in games:
        ep=g['episode'];g['block']=z['block'];g['job']=z['job'];g['kind']=kind
        method=g['selector'] if not live else kind
        g['method']=method
        g['label']=g['arm'] if t['stage'].startswith('M') else method
        if t['stage']=='Q':
            require_equal(z['job'],g['arm']+'-'+method,'factorial cell')
            g['label']=z['job']
        key={k:g[k] for k in ('block','job','episode','arm','seed','scene','opponent','profile','lag','method','label')}
        ce,cc=next(c1);se,ss=next(c2);te,tt=next(c3)
        need(ce==se==te==ep and len(tt)==len(ss),'episode join')
        need(all(a['tick']==b['tick'] and float(b['controlled_wait_ms'])>=0 for a,b in zip(ss,tt)),'cpu alignment')
        cpu=[float(x['ai_ms']) for x in tt];need(all(0<=v<1e4 for v in cpu),'cpu')
        g['p99_ms']=pct(cpu,.99);g['cpu_ge_05']=sum(x>=.5 for x in cpu);g['wait_ms']=sum(float(x['controlled_wait_ms']) for x in tt)
        cpus.append((g['profile'],g['label'],g['lag'],cpu))
        g.update(response([dict(tick=x['tick'],active=x['tag'],micro_count=x['micro'],switched=x['switched'],
                 blue_hp=float(trace.blue[int(x['post'])]),red_hp=float(trace.red[int(x['post'])])) for x in ss],g['ticks']))
        used=[(int(x['tick']),x['tag']) for x in ss if int(x['micro'])>0]
        switches=[u for j,u in enumerate(used) if j==0 or u[1]!=used[j-1][1]]
        require_equal(len(switches),g['actual_switches']+int(bool(used)),'executed switch')
        g['rapid']=sum(b[0]-a[0]<15 for a,b in zip(switches[1:],switches[2:]))
        g['backtrack']=sum(a[1]==c[1] and c[0]-b[0]<15 for a,b,c in zip(switches,switches[1:],switches[2:]))
        durations=[n for name,n in runsizes(x['source'] for x in ss) if name=='fallback']
        require_equal(sum(durations),g['fallback'],'fallback')
        g['fallback_runs']=len(durations);g['longest_fallback_s']=max(durations,default=0)/2
        g['input_tokens']=g['output_tokens']=g['invocations']=g['rejected_tokens']=g['not_used_tokens']=g['ended_tokens']=0
        g['rpc_ms']=g['rejected_ms']=g['unused_ms']=0.
        for c in cc:
            rowint(c,'id snap receive opportunity activation closed withdrawn')
            ix=(ep,c['id']);x=wire.rows.get(ix)
            if live:order.append(ix)
            need((x is not None)==live,'proposal join')
            a,b,n,ms=cost(x);token=a+b
            g['input_tokens']+=a;g['output_tokens']+=b;g['invocations']+=n;g['rpc_ms']+=ms
            if c['resolution']=='rejected':g['rejected_tokens']+=token;g['rejected_ms']+=ms
            if c['activation']<0:g['not_used_tokens']+=token;g['unused_ms']+=ms
            if c['resolution']=='ended':g['ended_tokens']+=token
            j=c['snap']//5;o=int(ss[j]['pre']);z0=c['tag'];recd=c['receive']>=0;used0=c['activation']>=0
            ix1=int(ss[c['receive']//5]['pre']) if recd else None
            ix2=int(ss[c['activation']//5]['pre']) if used0 else None
            r=x['reply'] if live else {}
            probes=r.get('probes',[]);values=sorted(v['value'] for v in probes)
            events.append(dict(**key,**{k:v for k,v in c.items() if k!='episode'},invocations=n,tokens=token,ms=ms,
                 probe_all_no=int(bool(probes) and all(v['raw']=='N' for v in probes)),
                 gap=values[-1]-values[-2] if len(values)>1 else None,first=int(c['id']==1),
                 snap_rule=trace.rule(o,True),delivery_rule=trace.rule(ix1,True) if recd else None,
                 activation_rule=trace.rule(ix2,True) if used0 else None,drift=trace.drift(o,ix1) if recd else None,
                 hash=trace.trace[o],executed=int(used0),no_pad=int(trace.pad[o]<0),
                 arrived_bad=semantic(trace,ix1,z0) if recd else None,used_bad=semantic(trace,ix2,z0) if used0 else None,
                 source=r.get('source',kind),
                 prompt_key=signature(x['wire']) if x is not None and x.get('wire') else '',
                 score_key=signature([v['value'] for v in probes]) if probes else ''))
        g['tokens']=g['input_tokens']+g['output_tokens']
        need(g['delivered']==g['accepted']+g['hard']+g['drift']+g['cooldown'],'receipt counts')
        need(g['E2']==g['continued_bad']==0,'executability')
    require_equal(order,wire.order,'RPC order')
    need(all(next(x,None) is None for x in (c1,c2,c3)),'trailing data')
    w=wire.warm
    row=dict(block=z['block'],job=z['job'],kind=kind,start=z['utc_start'],end=end['utc_end'],
             games=len(games),issued=len(events),tokens=sum(g['tokens'] for g in games),
             invocations=sum(g['invocations'] for g in games),ms=sum(g['rpc_ms'] for g in games),
             warm_requests=w['requests'],warm_invocations=w['invocations'],warm_tokens=w['input']+w['output'],
             player_time=load(unit/'runtime.json')['player_seconds'],wall_time=load(unit/'runtime.json')['wall_seconds'],
             replay_wall=load(rep/'runtime.json')['wall_seconds'])
    return games,events,shadows,cpus,row

def store_batch(p,q):
    archive(p,q)
    archive(p/'original',q/'original')
    small(p/'replay',q/'replay',True)
    for f in ['plan.json','done.json']+(['rpc.jsonl'] if load(p/'plan.json')['kind']!='script' else []):
        require_equal(normhash(p/f),normhash(q/f),'archive')
    for f in [*FILES,'cpu']:
        require_equal(normhash(p/'original'/(f+'.csv')),normhash(q/'original'/(f+'.csv')),'archive trajectory')
