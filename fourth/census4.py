"""Single-entry accounting for games, branches, recorded work and post-deposit playbacks."""
from playback4 import STAGES,MATCHES,FORKS,SEAL
from raw_check4 import ROUTE_CHECKS
from base4 import *

DEST=P/'census'
EVAL=('A1','A2','A3b','A5a','A5b','A6','A7','A10','B1','B3','B8','C3local','C3real','C7',*(f'C5{i}' for i in range(7)))
EVAL+=ROUTE_CHECKS
RUN='games batches replay_games issued invocations tokens warm_requests warm_invocations warm_tokens'.split()
AUDIT='wins delivered accepted executed E1 E2 continued_bad eligible proposal_steps soft rejected_tokens not_used_tokens'.split()
TRACK='steps ge_05'.split()

def one(stage):
    play=list(records(SEAL/stage,'jobs'))
    count=Counter()
    for job in play:
        require_equal(job['stage'],stage,'stage')
        mode=job['mode']
        count[mode]+=1;count['checked_games']+=int(job['games']);count['checked_branches']+=int(job['branches'])
    if stage in FORKS:
        require_equal(count['forks'],3,'branch groups')
        need(count['checked_branches']>0 and count['checked_branches']%6==0,'branch sets')
        n=sum(1 for s in SEEDS for r in records(P/stage/'forks'/f's{s}','specs'))
        require_equal(6*n,count['checked_branches'],'all fork replays')
    else:n=0
    info={k:0 for k in (*RUN,*AUDIT,*TRACK)}
    more=dict(role='branch',scenes=0,profiles=0,methods=0,begin='',end='',player_seconds=0.,replay_seconds=0.,bad_p99=0,bands=0)
    if stage in MATCHES:
        root=P/stage/'derived'
        a=load(root/'summary.json')
        info.update({k:int(a[k]) for k in RUN})
        raw,=list(records(P/'independent'/stage,'totals'))
        groups=list(records(root,'groups'));jobs=list(records(root,'batches'))
        for k in ['games','issued','tokens','invocations',*AUDIT]:
            v=sum(int(r[k]) for r in groups)
            require_equal(int(raw[k]),v,k+' group sum')
            if k in RUN:require_equal(info[k],v,k+' summary')
            info[k]=v
        for k in RUN:
            if k not in ['batches','replay_games']:require_equal(info[k],sum(int(r[k]) for r in jobs),k+' batches')
        require_equal((len(jobs),info['batches'],info['replay_games'],count['checked_games']),
                     (count['run'],count['run'],info['games'],info['games']),'three passes')
        require_equal(info['invocations']%5,0,'complete probe groups')
        t=[v for v in records(P/'timing'/stage,'burden') if v['lag']=='all']
        for k in TRACK:info[k]=sum(int(r[k]) for r in t)
        require_equal(info['steps'],sum(int(r['decisions']) for r in groups),'steps')
        more.update(role='assessment' if stage in EVAL else {'C0':'wiring','C2':'selection'}.get(stage,'training'),
            scenes=int(raw['scenes']),profiles=len({r['profile'] for r in groups}),methods=len({r['label'] for r in groups}),
            begin=min(x['start'] for x in jobs),end=max(x['end'] for x in jobs),
            player_seconds=round(sum(float(x['wall_time']) for x in jobs),3),replay_seconds=round(sum(float(x['replay_wall']) for x in jobs),3),
            bad_p99=sum(not int(x['within_target']) for x in t),bands=len(t))
    return dict(stage=stage,**more,**info,branches=n*6,opportunities=n,archived_games=count['checked_games'],
           archived_branches=count['checked_branches'],playback=normhash(SEAL/stage/'jobs.csv'))

def main(out,keep,preview):
    need(not (keep and preview),'preview separate')
    rows=[]
    for s in STAGES:
        if preview and (not (SEAL/s/'jobs.csv').is_file() or (s in MATCHES and not (P/'timing'/s/'burden.csv').is_file())):continue
        rows.append(one(s))
    table(out/'accounting.csv',rows)
    def totals(rs):
        v={k:sum(r[k] for r in rs) for k in [*RUN,*AUDIT,*TRACK,'branches','opportunities','archived_games','archived_branches','bands','bad_p99']}
        require_equal((v['games'],v['branches']),(v['archived_games'],v['archived_branches']),'checks equal originals')
        v['requests_with_model']=v['invocations']//5
        return v
    sums=totals(rows)
    split=[dict(scope=k,**totals(v)) for (k,),v in sorted(grouped(rows,['role']).items())]
    split.extend(dict(scope=k,**totals([r for r in rows if r['stage'][0]==k])) for k in 'ABC')
    table(out/'subsets.csv',split)
    if not preview:
        a=list(records(P/'preflight','A-accounting'))
        b=[r for r in records(out,'accounting') if r['stage'].startswith('A')]
        require_equal(b,a,'A totals preserved through B and C')
        old=next(r for r in records(P/'preflight','A-subsets') if r['scope']=='A')
        latest=next(r for r in records(out,'subsets') if r['scope']=='A')
        require_equal(latest,old,'A preflight totals')
        from motion4 import BASE,PANELS
        native=load(P/'C6/derived/summary.json')
        for k in ('games','branches','attempts','checks','passed'):sums['native_'+k]=native[k]
        for k in ('games','branches'):
            require_equal(sum(int(r[k]) for r in records(P/'C6play','jobs')),native[k],'native replays')
        charge=load(P/'C6x/derived/summary.json')
        require_equal(charge['controls']*5,native['branches']*2,'C6x reuses two of five labels')
        require_equal(sum(int(r['branches']) for r in records(P/'C6xplay','jobs')),charge['branches'],'replayed interventions')
        require_equal(charge['other']+charge['controls'],charge['branches'],'new and repeated')
        for k in ('controls','other','branches','states'):sums['refill_'+k]=charge[k]
        signatures=[dict(study=k,**load(BASE/k/'summary.json')) for k in PANELS]
        require_equal(sum(r['games'] for r in signatures),sums['games'],'all controlled games')
        table(out/'movement.csv',signatures)
        for k in ('pairs','same','converged','changes'):sums['motion_'+k]=sum(r[k] for r in signatures)
        require_equal(len(rows),len(STAGES),'complete census')
        config=load(P/'B4/session.json')
        require_equal(config['cases']*25,config['calls'],'wording counters')
        probes=load(P/'B4/derived/summary.json')
        require_equal((config['calls'],config['tokens']),(probes['questions'],probes['prompts']+probes['outputs']),'all wording probes')
        maps=load(P/'C8/session.json')
        require_equal(maps['cases']*20,maps['calls'],'map wording counters')
        extra=load(P/'C8/derived/summary.json')
        require_equal((maps['calls'],maps['tokens']),(extra['questions'],extra['prompts']+extra['outputs']),'all map probes')
        sums.update(text_generations=config['calls']+maps['calls'],text_tokens=config['tokens']+maps['tokens'],
                    b4_generations=config['calls'],b4_tokens=config['tokens'],c8_generations=maps['calls'],c8_tokens=maps['tokens'])
        inputs=[load(r/'derived/summary.json') for r in sorted(P.glob('check*')) if r.is_dir()]
        sums.update(service_generations=sum(x['generations'] for x in inputs),service_tokens=sum(x['tokens'] for x in inputs))
        sums['all_recorded_generations']=sum(sums[k] for k in ('invocations','warm_invocations','service_generations','text_generations'))
        sums['all_recorded_tokens']=sum(sums[k] for k in ('tokens','warm_tokens','service_tokens','text_tokens'))
        q=load(P/'consistency/proof.json')
        require_equal((sums['all_recorded_generations'],sums['all_recorded_tokens']),
                      (q['generations'],q['tokens']),'independent census of raw prompts')
        sums.update(distinct_question_bodies=q['unique_inputs'],repeated_bodies=q['repeated'],
                    repeated_body_discrepancies=q['different_records'])
        sums['question_replays']=load(P/'B8reuse/total.json')['games']
        write(out/'summary.json',sums)
        release(out,DEST,keep)
    print('CENSUS',len(rows),sums,now(),flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path)
    p.add_argument('--keep',action='store_true');p.add_argument('--preview',action='store_true')
    a=p.parse_args();main(fresh(a.out),a.keep,a.preview)
