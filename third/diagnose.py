"""N0 fit-only and N1a post-lock descriptive diagnostics. Never used to train or choose."""
from fit import *
from batch3 import signature
from effects import exact_binary

def for_one(s,name):
    q=np.sort(s.probe,axis=1)
    top=q[:,-1]-q[:,-2]
    for i,r in enumerate(s.rows):
        base=s.orig[i]
        margin=top[i]
        options=np.where(s.best[i]-s.u[i]<=1e-10)[0]
        o=s.obs[i]
        yield dict(split=name,seed=int(r['seed']),lag=int(r['lag']),opponent=r['opponent'],episode=r['episode'],
                   initial=int(int(r['id'])==1),id=r['id'],active=r['admission'],key=r['prompt_key'],
                   input_vector=signature(o.tolist()),raw=POSTURES[base],topgap=margin,
                   gap_group='<1' if margin<1 else '1-4' if margin<4 else '4-8' if margin<8 else '>=8',
                   positive_count=int(sum(v>0 for v in s.probe[i])),top_score=q[i,-1],
                   in_range=int(o[4]<=10),pad_near=int(0<=o[5]<3.6),behind=int(o[0]<o[1]),
                   optimal='|'.join(POSTURES[k] for k in options),best=int(base in options),tied=int(len(options)>1),
                   n_best=len(options),equivalent=int(len(options)==5),
                   can_change_victory=int(s.win[i].max()!=s.win[i].min()),
                   missed_victory=int(s.win[i,base]==0 and s.win[i].max()==1),
                   win=int(s.win[i,base]),loss=s.best[i]-s.u[i,base],
                   regret_rule=s.best[i]-s.u[i,s.rule[i]],regret_push=s.best[i]-s.u[i,1],
                   **{'best_'+t:int(j in options) for j,t in enumerate(POSTURES)})

def summarize_cases(rs):
    nested=grouped(rs,['episode'])
    return dict(requests=len(rs),games=len(nested),prompts=len(set(x['key'] for x in rs)),
          vectors=len(set(x['input_vector'] for x in rs)),
          **{k:sum(r[k] for r in rs) for k in ['best','tied','equivalent','can_change_victory','missed_victory','win']+
               ['best_'+z for z in POSTURES]},
          mean_gap=mean(r['topgap'] for r in rs),loss=mean(r['loss'] for r in rs),
          mean_rule=mean(r['regret_rule'] for r in rs),mean_push=mean(r['regret_push'] for r in rs),
          equal_game=mean(mean(r['loss'] for r in g) for g in nested.values()))

def heldout(s,seen):
    for kind in KINDS:
        model=model_data(LOCK,kind);p=pick(predict(model,s.obs,s.probe))
        for i,r in enumerate(s.rows):
            a=p[i];b=s.orig[i]
            dy=s.u[i,a]-s.u[i,b]
            yield dict(label=kind,episode=s.gid[i],lag=int(s.lag[i]),seen=int(r['prompt_key'] in seen),first=int(r['id']=='1'),
               original=POSTURES[b],choice=POSTURES[a],id=r['id'],case_id=r['case_id'],
               different=int(a!=b),improved=int(dy>1e-10),worse=int(dy< -1e-10),utility_delta=dy,
               gain=int(s.win[i,a]>s.win[i,b]),loss=int(s.win[i,a]<s.win[i,b]),advantage_delta=s.final[i,a]-s.final[i,b])

def changes(rows):
    by=grouped(rows,['episode'])
    return dict(n=len(rows),games=len(by),**{k:sum(x[k] for x in rows) for k in ('different','improved','worse','gain','loss')},
           utility_delta=mean(x['utility_delta'] for x in rows),advantage_delta=mean(x['advantage_delta'] for x in rows),
           game_delta=mean(mean(x['utility_delta'] for x in v) for v in by.values()))

def diagnose(name,out):
    if name=='check':need((D/'N1a/check/decision.json').is_file(),'only after inspection')
    s=dataset(name)
    data=list(for_one(s,name))
    table(out/'requests.csv',data)
    aggregate(out,'diagnostic',data,summarize_cases,{'':'split','_raw':'split raw','_raw_lag':'split raw lag',
           '_margin':'split gap_group','_margin_raw':'split gap_group raw','_votes':'split positive_count','_lag':'split lag',
           '_initial':'split initial','_decision':'split active','_actors':'split seed','_context':'split in_range pad_near behind'})
    if name=='check':
        seen={r['prompt_key'] for r in records(BASE,'potential') if r['split'] in ('fit','tune') and int(r['usable'])}
        changed=list(heldout(s,seen))
        table(out/'revised.csv',changed)
        aggregate(out,'changes',changed,changes,{'':'label','_seen':'label seen','_first':'label first',
           '_lag':'label lag','_matrix':'label original choice'})
    print('diagnosed',name,summarize_cases(data),flush=True)

if __name__=='__main__':
    ap=ArgumentParser();ap.add_argument('split',choices=['fit','check']);ap.add_argument('out',type=Path)
    ap.add_argument('--keep',action='store_true');a=ap.parse_args();d=fresh(a.out)
    diagnose(a.split,d);destination=D/'quality_diagnostics'/a.split
    if a.keep:archive(d,destination)
    else:equivalent(d,destination)
