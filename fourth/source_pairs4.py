"""Descriptive movement hidden by C2 net-win ties. Never a policy input."""
from geo_policy import *
import math

def check_pairs(out,keep):
    src=P/'C2/derived'
    index=defaultdict(dict)
    for r in records(src,'games'):
        cell=(r['profile'],int(r['seed']),int(r['scene']),r['opponent'],int(r['lag']))
        label=r['label']
        need(label in QUALIFY and label not in index[cell],'qualified and unique')
        index[cell][label]=(int(r['result']),r['digest'],float(r['advantage']))
    require_equal(Counter(k[0] for k in index),Counter({m:1152 for m in TRAIN_MAPS}),'balanced maps')
    need(all(set(v)==set(QUALIFY) for v in index.values()),'complete pairing')
    wins={(r['profile'],r['label']):int(r['wins']) for r in records(src,'groups')}
    paired=[]
    for key,maps in [('all',TRAIN_MAPS),*((m,[m]) for m in TRAIN_MAPS)]:
        full=[v for k,v in index.items() if k[0] in maps]
        for l in QUALIFY:
            for b in QUALIFY:
                if l==b:continue
                gain=loss=different=switched=0
                delta=[]
                for cell in full:
                    y,h,t=cell[l];a,k,u=cell[b]
                    if h==k:
                        need(y==a and t==u,'same trajectory digest, different outcome')
                    gain+=y==1 and a!=1;loss+=y!=1 and a==1
                    different+=h!=k;switched+=y!=a
                    delta.append(t-u)
                require_equal(gain-loss,sum(wins[m,l]-wins[m,b] for m in maps),'paired totals')
                need(gain+loss<=switched<=different,'tie accounting')
                paired.append(dict(profile=key,label=l,ref=b,games=len(full),different=different,
                    wins_gained=gain,wins_lost=loss,draw_loss_flips=switched-gain-loss,net=gain-loss,
                    advantage=math.fsum(delta)/len(full)))
    table(out/'pairs.csv',paired)
    release(out,P/'source_pairs',keep)
    print('COMPLETE C2',len(index),'cells',len(paired),'directional summaries',now())

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args();check_pairs(fresh(a.out),a.keep)
