"""P2h. Separate the value of consulting the teacher from the difficulty of the consulted events."""
from history3 import *
from middle import Mid,MID
from pv import panel2,entrant

def records0(data,models):
    seen=unseen_index(D/'N0/derived')
    for host in ('Fusion','v9e'):
        rows=[x for x in data if x['split']==host and x['usable']]
        oa=np.asarray([[float(x[k]) for k in OBS] for x in rows])
        z=np.asarray([[float(x[k]) for k in SCORES] for x in rows])
        tab,margin=models.panel(oa,z)
        choices={k:v[0] for k,v in tab.items() if k in (MID,'Route65','Student','Fusion','One','State')}
        choices.update(v9e=z.argmax(axis=1),Rule=prior(oa,None,'State').argmax(axis=1),
            Push=np.full(len(rows),POSTURES.index('Push')))
        for i,x in enumerate(rows):
            tag={k:POSTURES[int(v[i])] for k,v in choices.items()}
            require_equal((tag[host],tag['Rule']),(x['tag'],x['snap_rule']),'original choice')
            common=dict(host=host,episode=x['episode'],case_id=x['case_id'],scene=x['scene'],id=x['id'],lag=x['lag'],
                       opponent=x['opponent'],executed=x['executed'],seed=x['seed'],seen=int(x['prompt_key'] in seen),
                       margin=margin[i],consult65=int(tab['Route65'][1][i]>0),consult58=int(tab[MID][1][i]>0))
            best=max(x['u_'+v] for v in POSTURES);base=tag['Fusion'];student=tag['Student']
            for k,t in tag.items():
                yield dict(**common,label=k,chosen=t,teacher=base,student=student,changed=int(t!=base),
                     short=x['short_'+t],final=x['final_'+t],win=x['win_'+t],loss=best-x['u_'+t],
                     best=int(best-x['u_'+t]<=1e-10),win_minus_teacher=x['win_'+t]-x['win_'+base],
                     utility_minus_teacher=x['u_'+t]-x['u_'+base])

def tradeoff(rs):
    return dict(n=len(rs),games=len(set(x['episode'] for x in rs)),changed=sum(x['changed'] for x in rs),
       different_and_used_on_host=sum(x['changed'] and x['executed'] for x in rs),
       teacher_alone_wins=sum(x['win_minus_teacher']<0 for x in rs),student_alone_wins=sum(x['win_minus_teacher']>0 for x in rs),
       better_teacher=sum(x['utility_minus_teacher']<0 for x in rs),better_student=sum(x['utility_minus_teacher']>0 for x in rs),
       mean_teacher_gain=-mean(x['utility_minus_teacher'] for x in rs))

def run(out,source,keep):
    dest=D/'P2h'
    control=Mid();whole,_=panel2('P2',entrant());tasks=[t for t in whole if t['kind'] in ('Fusion','v9e')]
    data=intervention(out,source or D/'P2',tasks,control,bool(source),None if source else dest)
    rows=list(records0(data,control.m))
    d=out/'derived';table(d/'decisions.csv',rows)
    aggregate(d,'history',rows,describe,{'':'host label','_lag':'host label lag','_status':'host label executed','_seen':'host label seen'})
    by=[x for x in rows if x['label']=='Student']
    aggregate(d,'tradeoff',by,tradeoff,{'_65':'host consult65','_58':'host consult58','_both':'host consult65 consult58',
            '_65_lag':'host consult65 lag','_58_lag':'host consult58 lag'})
    stats=[]
    for (host,),v in sorted(grouped(rows,['host']).items()):
        for label in sorted(set(x['label'] for x in v)-{'Fusion'}):
            a=paired(v,label,'Fusion');a.pop('p');a.pop('nonzero')
            stats.append(dict(host=host,**a))
    table(d/'paired.csv',stats)
    if keep:
        need(source is not None,'acquisition');deposit3(out,dest)
    if not source:equivalent(d,dest/'derived')

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--source',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args();run(fresh(a.out),a.source,a.keep)
