"""Reissue 64 distinct development inputs after a service restart and compare full scores."""
from lab3 import *
from trial import check_bridge,bridge,BRIDGE,healthy
from batch3 import check_one,signature,check_probe
def frozen():
    root=D/'M1b/b01-s17-1010100/p16d90'
    tests={}
    for x in lines(root/'rpc.jsonl')[2:]:
        if x['query']['closing']==0 and 'by -0.0' in x['wire'][0]['messages'][-1]['content']:continue
        tests.setdefault(signature(x['wire']),x)
        if len(tests)==64:return list(tests.values())
    raise ValueError('too few distinct queries')
def collect(out,anchors):
    check_bridge(sha(BRIDGE))
    write(out/'plan.json',dict(utc=now(),bridge=sha(BRIDGE),server=healthy()['data'][0]['id'],n=len(anchors)))
    with bridge(out,prompt='v9e',binary=BRIDGE,port=18472) as call:
        for a in anchors:
            r=call(a['query'],timeout=65)
            need(r['tag'] in POSTURES and r['backend']=='vllm','tag')
def verify(ctx,out,anchors):
    check_bridge(load(ctx/'plan.json')['bridge'])
    new=lines(ctx/'rpc.jsonl')
    need(len(new)==len(anchors)==64,'size')
    log=[]
    for a,b in zip(anchors,new):
        for item in [a,b]:
            q,r=check_one(item,'v9e')
            for i,w in enumerate(item['wire']):check_probe(q,w,i)
        require_equal(a['query'],b['query'],'observable vector');require_equal(a['wire'],b['wire'],'messages')
        x,y=a['reply'],b['reply']
        d=max(abs(j['value']-k['value']) for j,k in zip(x['probes'],y['probes']))
        log.append(dict(episode=q['episode'],id=q['request_id'],prompt=signature(a['wire']),previous=x['tag'],
                 new=y['tag'],max_diff=d,tokens=y['prompt_tokens']+y['completion_tokens'],ms=y['inference_ms']))
    table(out/'verified.csv',log)
    result=dict(inputs=len(log),generations=5*len(log),tokens=sum(z['tokens'] for z in log),
         labels_equal=sum(x['previous']==x['new'] for x in log),score_change_max=max(x['max_diff'] for x in log))
    write(out/'summary.json',result);print(result,flush=True)
    need(result['labels_equal']==64 and result['score_change_max']<1e-6,'score mismatch')
if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--source',type=Path);p.add_argument('--keep',type=Path)
    a=p.parse_args();out=fresh(a.out);anchors=frozen()
    if not a.source:collect(out,anchors)
    verify(a.source or out,out/'derived',anchors)
    if a.keep:savearchive(out,a.keep)
    elif a.source:equivalent(out/'derived',a.source/'derived')
