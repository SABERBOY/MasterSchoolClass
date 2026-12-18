"""Fixed block collection with a separate player process for every original and replay."""
from lab3 import *
from ledger import EXPERIMENT,PRIORITY
from online import stamps,settings,bridge,BRIDGE,gpu,query,replay_batch,check_bridge,FILES
from contextlib import nullcontext
from f_collect import SEED_ORDER
from k_collect import circle,location,size_k
from serve import healthy

def blocks(first,count):
    need(count%4==0,'groups of four')
    j=0
    for b in range(count//4):
        for s in SEED_ORDER[b%len(SEED_ORDER)]:
            start=first+4*b
            yield j,dict(block=f'b{j+1:02d}-s{s}-{start}',start=start,n=4,seed=s)
            j+=1

def mplan(stage):
    if stage=='M1b':
        first,count,gates=1010100,12,list(EXPERIMENT)
    else:
        need(stage=='M2','stage')
        z=load(D/'M1b/derived/decision.json')
        first,count,gates=2080000,32,['Watch',z['trial'],'Core']
    tasks=[]
    for j,base in blocks(first,count):
        for m,profile in enumerate(MAPS if j%4 in (0,3) else MAPS[::-1]):
            tasks.append(dict(**base,stage=stage,job=profile,kind='v9e',selectors=['Model'],profiles=[profile],
                lags=circle(list(LAGS),j+m),arms=circle(gates,j+int(profile==THIN))))
    require_equal(sum(map(size_k,tasks)),6048 if stage=='M1b' else 6912,'allocation')
    return tasks

def fingerprint():
    ref=load(D/'M1a/derived/summary.json')
    require_equal(ref['assembly'],sha(NEW.parent/'Third_Data/Managed/Assembly-CSharp.dll'),'Unity binary')
    return ref['assembly']

def run_cell(out,t,adapter=None):
    live=t['kind']!='script'
    out.mkdir(parents=True,exist_ok=False)
    z=stamps(out,t['kind'],t['start'],t['n'],t['seed'],t['profiles'],t['arms'],t['lags'],t['selectors'])
    z.update(**t,launcher=sha(T/'serve.py'),assembly=fingerprint())
    if live:
        models=healthy()['data'][0]
        need(Path(models['root']).resolve()==ROOT/'weights/qwen-awq' and models['max_model_len']==1024,'wrong weights')
    custom=live and t['kind'] not in ('v3','v9e')
    if custom:ctx=adapter(out,z)
    elif live:ctx=bridge(out,prompt=t['kind'],binary=BRIDGE,port=18472)
    else:ctx=nullcontext()
    write(out/'plan.json',z)
    with ctx as call:
        if live:
            for i in range(2):
                r=call(query(i),timeout=65)
                need(r['backend']=='vllm' and r['tag'] in POSTURES,'warm response')
        play(out/'original','run',t['start'],t['n'],t['seed'],binary=NEW,
             **settings(z),wire='shared',timing='yes',**({'port':18472} if live else {}))
    replay_batch(out,out/'replay',binary=NEW)
    for d in ('original','replay'):
        require_equal(player_meta(out/d,'run',t['seed'],t['start'],t['n'])['assembly'],z['assembly'],'assembly')
    require_equal(len(list(records(out/'original','games'))),size_k(t),'completed games')
    write(out/'done.json',dict(utc_end=now(),gpu=gpu(),n=size_k(t)))

def collect(src,design,adapter=None,runner=run_cell):
    src=src.resolve()
    if runner is run_cell:fingerprint()
    check_bridge(sha(BRIDGE))
    if not src.exists():
        fresh(src);write(src/'schedule.json',design)
    require_equal(load(src/'schedule.json'),design,'on disk schedule')
    need(len({location(t) for t in design})==len(design),'duplicate')
    total=0
    for i,t in enumerate(design):
        path=src/location(t)
        if (path/'done.json').is_file():
            print('previous',location(t),flush=True)
            require_equal(load(path/'done.json')['n'],size_k(t),'resume')
            plan=load(path/'plan.json')
            require_equal({k:plan[k] for k in t},t,'resume conditions')
            require_equal(compare(path/'original',path/'replay',FILES),load(path/'replay/identical.json'),'resume digest')
        else:
            print('START',i+1,len(design),location(t),size_k(t),now(),flush=True)
            runner(path,t,adapter)
        total+=size_k(t)
        print('CLOSED',i+1,len(design),location(t),total,now(),flush=True)
    print('COMPLETE',total,now(),flush=True)
if __name__=='__main__':
    p=ArgumentParser();p.add_argument('stage',choices=['M1b','M2']);p.add_argument('out',type=Path)
    a=p.parse_args();collect(a.out,mplan(a.stage))
