"""C8 original wording check against existing paid B1 requests. No live calls."""
from split_text import *

def check(out,keep):
    source=P/'B1'
    summary=load(source/'derived/summary.json')
    rows=[]
    for t in load(source/'schedule.json'):
        path=source/location(t)
        n=zero=neg=0
        for q,event in zip(read_queries(path),lines(path/'rpc.jsonl')[2:],strict=True):
            if event['wire'] is None:continue
            rebuilt=[body(q,'Original',i) for i in range(5)]
            require_equal(rebuilt,event['wire'],'exact reproduction of original text')
            n+=1
            if q['closing']==0:
                zero+=1;neg+=math.copysign(1.,q['closing'])<0
        rows.append(dict(block=t['block'],label=t['kind'],requests=n,questions=n*5,zeros=zero,negative=neg))
    z={k:sum(r[k] for r in rows) for k in ('requests','questions','zeros','negative')}
    require_equal((len(rows),z['questions']),(1440,summary['invocations']),'all previously paid generations')
    table(out/'reproduction.csv',rows)
    write(out/'check.json',dict(**z,source=normhash(source/'derived/summary.json')))
    release(out,P/'text_check',keep)
    print('COMPLETE original user messages',z,now(),flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args();check(fresh(a.out),a.keep)
