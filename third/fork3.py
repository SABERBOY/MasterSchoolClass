"""Matched short-window action diagnostics. Unity enforces every prefix digest."""
from lab3 import *
from deposit import small
from ledger import EXPERIMENT

def specs(x,kind='soft',tags=None):
    return dict(case_id=x['case_id'],kind=kind,scene=x['scene'],opponent=x['opponent'],profile=x['profile'],
            tick=x['tick'],hash=x['hash'],tags=tags or (x['tag']+'|Rule'),prefix=x['prefix'],seed=x['seed'])

def two_runs(path,seed,start,n,binary=NEW):
    for z in ('first','repeat'):
        play(path/z,'forks',start,n,seed,binary=binary,branches=(path/'specs.csv').resolve(),wire='shared')
    write(path/'verified.json',compare(path/'first',path/'repeat',['branches']))

def proof(path,seed,start,n,assembly):
    for z in ('first','repeat'):
        require_equal(player_meta(path/z,'forks',seed,start,n)['assembly'],assembly,'fork build')
    require_equal(normhash(path/'first/branches.csv'),load(path/'verified.json')['branches'],'repeat digest')

def archive_runs(src,dst):
    archive(src,dst)
    archive(src/'first',dst/'first')
    small(src/'repeat',dst/'repeat')
    expected=load(dst/'verified.json')
    need('branches' in expected and set(expected)<={'branches','endings'},'replay files')
    require_equal(compare(src/'first',src/'repeat',list(expected)),expected,'rerun')

def paired_forks(data,path,start,n,archive_source=None):
    index={r['case_id']:r for r in data}
    require_equal(len(index),len(data),'unique soft rejected id')
    for s in SEEDS:
        p=path/f's{s}';table(p/'specs.csv',(specs(x) for x in data if x['seed']==s))
        if archive_source:require_equal(normhash(p/'specs.csv'),normhash(archive_source/p.name/'specs.csv'),'fork list')
    if not archive_source:threads(lambda s:two_runs(path/f's{s}',s,start,n))
    assembly=load(D/'M1a/derived/summary.json')['assembly']
    pairs=[]
    for s in SEEDS:
        p=(archive_source or path)/f's{s}'
        proof(p,s,start,n,assembly)
        for (key,),rows in grouped(records(p/'first','branches'),['case_id']).items():
            r=index.pop(key)
            a,b=rows
            need(r['seed']==s and a['tag']==a['first']==r['tag'] and b['tag']=='Rule' and
                 b['actions']==r['actions'] and b['first']==r['immediate'],'pair action')
            for z in rows:
                need(z['baseline']==a['baseline'] and 0<int(z['elapsed'])<=25 and
                    all(z[k]==str(r[k]) for k in ('scene','opponent','profile','tick','hash','micro')),'pair start')
            pairs.append(dict(**r,alternative=a['actions'],different=int(a['actions']!=b['actions']),
                 delta=float(a['score'])-float(b['score']),baseline=float(b['baseline']),
                 proposal_score=float(a['score']),rule_score=float(b['score']),
                 match=int(a['first']==b['first'])))
    need(not index,'missing forks')
    return pairs

def decisions(pairs,arms):
    for label in arms:
        for r in pairs:
            yield dict(**r,label=label,released=r[label],first_ticket=int(r['id']==1))

def byrelease(out,pairs,arms):
    table(out/'paired_forks.csv',pairs)
    rows=list(decisions(pairs,arms))
    aggregate(out,'forks',rows,endpoint,{'':'profile label released','_lag':'profile label lag released',
                '_action':'profile label released different','_first':'profile label released first_ticket'})
