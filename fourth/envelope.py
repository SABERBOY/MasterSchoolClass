"""B9. The best fixed competitor, with a joint uncertainty band for 60 paired differences."""
from b_build import *
from book4 import branches
from itertools import product
from teacher_audit import joined

OUTPUT=P/'B9'
B9_SEED=97009
DRAWS=50000
WINS=36
DENOM=N_SCENES*WINS
SCENES=list(range(STARTB,STARTB+N_SCENES))
CONDITIONS=list(product((17,43,97),('Aggressive','Evasive','Balanced','Counter'),(5,15,30)))

def design():
    for name,c in branches().items():
        i=int(bool(c['bonus']))
        yield name,STATE[i],'state'
        for prefix in ['Mean','Proxy','Book']:yield name,prefix+name,'scores'
        if c['choice']=='Fusion':
            for alternative in (LEX[i],NOISE[i]):yield name,alternative,'width'

def from_ledgers():
    cells={};starts={};track={};bills={}
    census=[(s,*v) for s in SCENES for v in CONDITIONS]
    positions={k:i for i,k in enumerate(census)}
    require_equal((len(positions),DENOM,len(list(design()))),(3456,3456,60),'plan')
    inventory=[]
    for stage,m in [('B1',20),('B3',28),('B8',14)]:
        idx={};total=Counter();profiles=set()
        path=P/'independent'/stage
        for v in records(path,'ledger'):
            k=v['label'];profiles.add(v['profile'])
            require_equal(v['stage'],stage,'raw ledger stage')
            cond=(int(v['scene']),int(v['seed']),v['opponent'],int(v['lag']))
            require_equal(starts.setdefault(cond[0],v['layout']),v['layout'],'cross-study spawns')
            j=positions[cond]
            need((k,j) not in idx,'unique episode')
            idx[k,j]=v['episode'],v['digest'],int(v['wins'])
            if k not in cells:
                cells[k]=np.zeros(DENOM,dtype='int8');track[k]=np.zeros(DENOM,dtype='uint64')
                bills[k]=Counter()
            cells[k][j]=int(v['wins']);track[k][j]=int(v['digest'],16)
            for f in ('issued','invocations','tokens','not_used_tokens','E2','continued_bad'):
                bills[k][f]+=int(v[f])
            total[k]+=1
        require_equal((len(total),set(total.values()),profiles),(m,{DENOM},{MAIN}),'complete')
        # Reconcile all game identities with the main analysis before resampling.
        for r in joined(P/stage):
            key=(r['label'],positions[r['scene'],r['seed'],r['opponent'],r['lag']])
            require_equal(idx.pop(key),(r['episode'],r['digest'],r['win']),'independent outcome')
        need(not idx,'all ledgers used')
        for t in records(P/stage/'derived','groups'):
            k=t['label']
            for f,v in bills[k].items():require_equal(int(t[f]),v,'cost '+f)
            require_equal(int(t['wins']),int(cells[k].sum()),'closed-loop wins')
            require_equal((bills[k]['invocations']>0,bills[k]['tokens']>0),(k in branches(),)*2,'model arms only')
        inventory.append(dict(stage=stage,arms=m,games=m*DENOM,
            ledger=normhash(path/'ledger.csv'),terminals=normhash(P/stage/'derived/terminal.csv')))
    require_equal((len(cells),len(set(starts.values()))),(62,96),'all contrasts')
    require_equal(set(cells),{k for x,y,_ in design() for k in (x,y)},'full use')
    return cells,track,bills,inventory

def resample(matrix):
    need(matrix.shape==(96,60) and np.issubdtype(matrix.dtype,np.integer) and np.max(abs(matrix))<=36,'complete cluster net wins')
    t=np.random.Generator(np.random.PCG64(B9_SEED)).integers(0,N_SCENES,(DRAWS,N_SCENES))
    a=np.bincount((t+N_SCENES*np.arange(DRAWS)[:,None]).ravel(),minlength=DRAWS*N_SCENES).reshape(DRAWS,-1)
    need((a.sum(axis=1)==96).all(),'same number of scenes')
    totals=matrix.sum(axis=0);v=a.astype(np.int32)@matrix.astype(np.int32)
    need(np.array_equal(v[:200],matrix[t[:200]].sum(axis=1)),'directly indexed bootstrap')
    sup=np.max(abs(v-totals),axis=1)
    rank=DRAWS*95//100
    width=int(np.partition(sup,rank-1)[rank-1])
    need(int((sup<width).sum())<rank<=int((sup<=width).sum()),'order statistic')
    return totals,width,np.quantile(v,[.025,.975],axis=0),sup

def data(out,keep):
    y,tr,cost,inventory=from_ledgers()
    table(out/'inventory.csv',inventory)
    defs=list(design())
    matrix=np.column_stack([(y[k]-y[b]).reshape(N_SCENES,WINS).sum(axis=1) for k,b,_ in defs])
    totals,width,(lo,hi),sup=resample(matrix)
    tests=[];combined=[]
    table(out/'frequency.csv',[dict(max_error=k,draws=v) for k,v in sorted(Counter(map(int,sup)).items())])
    table(out/'votes.csv',[dict(label=k,ref=b,scene=s,net=int(matrix[t,j]))
               for j,(k,b,_) in enumerate(defs) for t,s in enumerate(SCENES)])
    for j,(k,b,kind) in enumerate(defs):
        gains=int((y[k]>y[b]).sum());losses=int((y[k]<y[b]).sum())
        u=gains-losses;require_equal(int(totals[j]),u,'paired outcome')
        equal=int((tr[k]==tr[b]).sum());need(equal+gains+losses<=DENOM,'identical terminal')
        tests.append(dict(label=k,ref=b,kind=kind,games=DENOM,wins=int(y[k].sum()),other=int(y[b].sum()),
                gain=gains,loss=losses,net=u,identical=equal,delta=u/DENOM,lo=(u-width)/DENOM,hi=(u+width)/DENOM,
                marginal_lo=lo[j]/DENOM,marginal_hi=hi[j]/DENOM))
    for k,spec in branches().items():
        for grade in ['state','scores','all']:
            indices=[j for j,(a,b,w) in enumerate(defs) if a==k and (grade=='all' or w==grade)]
            net=int(totals[indices].min())
            refs=[defs[j][1] for j in indices if int(totals[j])==net]
            require_equal(net,int(y[k].sum())-max(int(y[defs[j][1]].sum()) for j in indices),'fixed best')
            reduced=np.min(totals[indices]-matrix[:,indices],axis=1)
            combined.append(dict(label=k,bonus=int(bool(spec['bonus'])),context=spec['trigger'] or 'All',
                candidates=len(indices),class_id=grade,ref='|'.join(refs),games=DENOM,wins=int(y[k].sum()),
                net=net,delta=net/DENOM,lo=(net-width)/DENOM,hi=(net+width)/DENOM,
                drop_one_lo=int(reduced.min())/(DENOM-WINS),drop_one_hi=int(reduced.max())/(DENOM-WINS),
                requests=cost[k]['invocations']//5,**cost[k]))
    table(out/'comparisons.csv',tests);table(out/'best.csv',combined)
    meta=dict(contrasts=len(tests),arms=len(y),games=DENOM*len(y),scenes=len(SCENES),seed=B9_SEED,draws=DRAWS,
        simultaneous_width_net=width,half_width=width/DENOM,direct_check=200*60)
    write(out/'settings.json',meta);release(out,OUTPUT,keep)
    print('COMPLETE B9',meta,now(),flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args();data(fresh(a.out),a.keep)
