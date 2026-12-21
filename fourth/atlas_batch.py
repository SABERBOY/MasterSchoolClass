"""Geometry extension of third/batch3.py. The runtime proof must be the new Atlas check.
Each additional public field must match stored Unity positions, HP and pad charges.
"""
from batch3 import *
from atlas import *
from relay import dispatch,replay
from reduce3 import collect_data
from wire4 import CheckedWire

def assembly4():
    x=load(RECEIPT4/'checks.json');b=load(RECEIPT4/'build.json')
    need(x['games']==13920 and x['assembly']==b['assembly'] and b['errors']==0,'legacy game contract')
    rows=load(RECEIPT4/'forks.json')
    need(sum(q['forks'] for q in rows)==73980 and all(q['assembly']==x['assembly'] for q in rows),'fork contract')
    return x['assembly']

def checked_player(z):
    need(z['stage'].startswith('C') and z['start']>=1040000 and z['start']+z['n']<=1044000,'dedicated development block')
    require_equal(sha(ATLAS.parent/'Atlas_Data/Managed/Assembly-CSharp.dll'),assembly4(),'built assembly')
    return ATLAS

dispatch4=bind(dispatch,player=checked_player,replay=bind(replay,player=checked_player))

class AtlasWire(CheckedWire):
    def check(self,ep,c,active,e,i,prior,arm):
        super().check(ep,c,active,e,i,prior,arm)
        q=self.rows[ep,c['id']]['query']
        require_equal({k:q[k] for k in EXTRA},e.geometry(i),'actual public protection '+ep)
        require_equal(e.lookup[e.mapcodes[i]],ep.split('_')[3],'world geometry')

def read4(path,t,deep=False,extra=None):
    z=load(path/'plan.json');end=load(path/'done.json')
    require_equal({k:z[k] for k in t},t,'schedule')
    need(z['wire']=='shared' and z['clock']=='controlled' and z['theta']==THRESH,'controlled plan')
    kind=t['kind'];live=kind!='script'
    unit=path/'original';rep=path/'replay';s=z['seed']
    need(t['stage'].startswith('C') and live and extra is not None,'atlas selector and policy')
    extra.check_plan(z)
    for p in (unit,rep):
        m=player_meta(p,'run',s,t['start'],t['n'])
        require_equal(m['assembly'],z['assembly'],'assembly')
        require_equal(m['actor'],z['actor'],'actor')
    require_equal(z['assembly'],assembly4(),'approved physical assembly')
    require_equal(load(rep/'identical.json'),compare(unit,rep,FILES) if deep else
        {k:normhash(unit/(k+'.csv')) for k in FILES},'replay')
    wire=AtlasWire(path,z,extra)
    shadows=[]
    games,_,_,_=verify4(unit,s,z['start'],z['n'],**{k:z[k] for k in ('profiles','selectors','arms','lags')},
                       shared=True,model=wire.check,shadow=shadows if t['stage'].startswith('M') else None)
    need(len(games)==end['n']==size_k(t),'batch size')
    trace=AtlasTrace(unit);c1,c2,c3=(seq(unit,x) for x in ['calls','steps','cpu'])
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
            events.append(dict(**key,**trace.geometry(o),**{k:v for k,v in c.items() if k!='episode'},invocations=n,tokens=token,ms=ms,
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

collect4=bind(collect_data,read_batch=read4)
