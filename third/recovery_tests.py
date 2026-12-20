"""Replay-only H3 assembly test on independent loopback ports, using unmodified P1b questions."""
from recovery_review import *
from delay_tests import simulate,replies
DEST=D/'H3_check'
def examples(p):
    # Exercise censored histories alongside a second try after two pauses.
    choices={}
    for ep,items in groupby(development(),lambda z:z[1]['episode']):
        seq=[];count=0
        for e,q,r,w in items:
            use=triggered(p.m,q);count+=int(use)
            seq.append(Example(e,q,r,w,count if use else 0))
        if count==1:choices.setdefault(1,seq)
        if count>=4 and any(x.ordinal==0 for x in seq):
            choices.setdefault(4,seq)
            if choices[4]!=seq:choices.setdefault(5,seq)
        if len(choices)==3:break
    need(len(choices)==3,'fixture range')
    return choices[4]+choices[1]+choices[5]

def expect_fail(fn):
    try:fn()
    except (ValueError,AssertionError):return
    raise ValueError('accepted corrupted fixture')

def test(src,out,p,seq,lookup):
    g=bundle(src,0,seq,p,False)
    for k in PAIR:
        for u in lines(src/k/'upstream.jsonl'):
            require_equal(json.loads(lookup[u['question']]),u['body'],'recorded replies only')
        for r in g:
            if r['kind']!=k:continue
            target='Local' if r['ordinal']==0 else 'DeadlineStudent' if r['ordinal']==1 else (
                    'PausedStudent' if k=='Pause' and r['ordinal'] in (2,3) else 'Full')
            require_equal(r['source'],target,'expected path')
            need(r['probe_change']==r['rank_change']==0,'identical teacher')
    measurement=[r for r in g if not r['warm']]
    paired_rows=list(individual(measurement))
    require_equal(sum(x['missed'] for x in paired_rows),4,'missed full selections')
    # Counter corruption, altered input, unaccounted work, early release.
    i=next(i+1 for i,x in enumerate(seq) if x.ordinal==2);a=seq[i-1]
    x=deepcopy(lines(src/'Pause/rpc.jsonl')[i])
    expect_fail(lambda:choice(p,'Pause',x,a,Counter()))
    y=deepcopy(x);y['query']['snapshot_tick']+=5
    expect_fail(lambda:choice(p,'Pause',y,a,Counter({a.q['episode']:2})))
    z=deepcopy(x);z['wire']=a.wire[:1]
    expect_fail(lambda:choice(p,'Pause',z,a,Counter({a.q['episode']:2})))
    v=next(x for x in seq if x.ordinal==1)
    u=next(x for x in lines(src/'Fast/upstream.jsonl') if x['floor'])
    y=deepcopy(u);y['released']=y['start']
    expect_fail(lambda:answer(y,v))
    write(out/'summary.json',dict(live=False,new_model_calls=0,paired=paired(paired_rows),
          streams=episodes(summarize(paired_rows,['episode'],streams)),caught=4))
    table(out/'paths.csv',paired_rows)
    print('PASS H3 tests',len(seq),'fixed inputs, 4 skipped recoveries, 4 violations, 0 model calls')
if __name__=='__main__':
    pa=ArgumentParser();pa.add_argument('out');pa.add_argument('--run',action='store_true')
    pa.add_argument('--keep',action='store_true');a=pa.parse_args();out=fresh(a.out)
    need(a.run or not a.keep,'collect before first archive')
    x=Slow();seq=examples(x);cases=[(v.q,v.teacher,v.wire) for v in seq];lookup=replies(cases)
    folder=out/'sample' if a.run else DEST/'sample';d=fresh(out/'derived')
    if a.run:
        with simulate(cases) as port:run_block(folder,0,seq,upstream=port,port=19479)
    test(folder,d,x,seq,lookup)
    if a.keep:
        need(not DEST.exists(),'archive once')
        savearchive(folder,DEST/'sample');savearchive(d,DEST/'derived')
    if a.keep or not a.run:equivalent(d,DEST/'derived')
