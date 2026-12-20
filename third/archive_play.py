"""Play whole frozen controlled cohorts, including scripts, using only the original recorded messages."""
from playback3 import unity,FILES,Mid,location,size_k
from lab3 import *
from overview import MAIN_RUNS
from time import perf_counter

def scope(items):
    out=[]
    for name in items:
        need(name in MAIN_RUNS,'controlled cohort')
        for t in load(D/name/'schedule.json'):out.append((name,t))
    return out

def run(target,stages):
    need(target.is_relative_to(ROOT/'tmp') or target.is_relative_to(ROOT/'runs'),'replay target')
    if not target.is_dir():fresh(target)
    agent=Mid()
    jobs=scope(stages)
    manifest=target/'jobs.json'
    if manifest.exists():require_equal(load(manifest),stages,'same stages')
    else:write(manifest,stages)
    receipt=target/'checks.jsonl'
    old=lines(receipt) if receipt.exists() else []
    total=0
    for j,(phase,t) in enumerate(jobs,1):
        dst=target/phase/location(t)
        ref=D/phase/location(t)
        files=load(ref/'replay/identical.json')
        if j<=len(old):
            row=old[j-1]
            require_equal((row['stage'],row['key'],row['games'],row['check']),
                          (phase,location(t).as_posix(),size_k(t),files),'previous receipt')
            require_equal(compare(ref/'original',dst,FILES),files,'previous batch')
        else:
            if (target/'PAUSE').is_file():
                print('PAUSED safely',j-1,total,flush=True);return
            begin=now();tm=perf_counter()
            r=unity(target,phase,t,agent)
            row=dict(**r,check=files,assembly=load(dst/'runtime.json')['assembly'],begin=begin,end=now(),seconds=perf_counter()-tm)
            with receipt.open('a',encoding='utf8',newline='\n') as f:f.write(json.dumps(row,ensure_ascii=False)+'\n')
        total+=size_k(t)
        if j%20==0 or j==len(jobs) or jobs[j][0]!=phase:
            print('CLOSED',j,len(jobs),phase,total,now(),flush=True)
    print('COMPLETE',total,'games',len(jobs),'replays. Model calls 0.',flush=True)

def check(src,out):
    jobs=scope(MAIN_RUNS)
    rows=lines(src/'checks.jsonl')
    need(len(rows)==len(jobs),'complete replays')
    data=[]
    for (stage,t),r in zip(jobs,rows):
        z=D/stage/location(t)
        require_equal((stage,location(t).as_posix(),size_k(t),0),(r['stage'],r['key'],r['games'],r['branches']),'batch')
        require_equal(load(z/'plan.json')['assembly'],r['assembly'],'assembly')
        require_equal(load(z/'replay/identical.json'),r['check'],'receipt')
        need(r['seconds']>0 and r['begin']<r['end'],'time')
        data.append(dict(stage=stage,key=r['key'],n=r['games'],begin=r['begin'],end=r['end'],seconds=r['seconds']))
    def tally(g):
        return dict(batches=len(g),games=sum(x['n'] for x in g),seconds=sum(x['seconds'] for x in g),
                    begin=min(x['begin'] for x in g),end=max(x['end'] for x in g))
    table(out/'stages.csv',summarize(data,['stage'],tally))
    print('all receipts',tally(data),flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path)
    p.add_argument('--stages',default=','.join(MAIN_RUNS))
    p.add_argument('--report',action='store_true');p.add_argument('--keep',nargs='+',type=Path)
    a=p.parse_args()
    if a.report:
        out=fresh(a.out);src=D/'archive_play'
        if a.keep:
            need(not src.exists(),'new ledger')
            src.mkdir()
            with (src/'checks.jsonl').open('x',encoding='utf8',newline='\n') as outlog:
                for parent in a.keep:
                    for r in lines(parent/'checks.jsonl'):outlog.write(json.dumps(r,ensure_ascii=False)+'\n')
        check(src,out)
        if a.keep:savearchive(out,src/'derived')
        equivalent(out,src/'derived')
    else:run(a.out.resolve(),a.stages.split(','))
