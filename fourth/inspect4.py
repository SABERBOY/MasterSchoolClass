"""Render an arbitrary matched pair from the archived development set without running a server."""
from episodes4 import index,select,Selection,pack,MAPS4,MAIN,OPP,SEEDS,need,Path,fresh
from html4 import packed
from playback4 import MATCHES
from field_design import fieldkeys
from route_layout import keys11
from argparse import ArgumentParser

def parse(p):
    stage,sep,label=p.partition('.')
    need(sep and stage in MATCHES and label,'Use stage.label, e.g. A5a.OnlyHold')
    return stage,label

def fetch(scene,seed,opponent,lag,profile,left,right):
    a,b=parse(left),parse(right)
    need(a!=b,'request two distinct group keys')
    spec=Selection('Custom',*a,*b,profile)
    ep=f's{seed}_{scene}_{OPP.index(opponent)}_{profile}_Model_Shield_{lag}'
    stack=index({a[0],b[0]},ep)
    for stage,label in [a,b]:
        need(ep in stack[stage,label,profile],f'no {stage}.{label} for {ep}')
    items=select(spec,stack);need(len(items)==1,'expected exactly one pair')
    return pack(['Custom'],items)

if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('out',type=Path,help='new folder inside tmp or runs')
    for k in ['left','right']:p.add_argument('--'+k,required=True)
    p.add_argument('--scene',required=True,type=int);p.add_argument('--seed',type=int,choices=SEEDS,default=17)
    p.add_argument('--opponent',choices=OPP,default='Aggressive');p.add_argument('--lag',type=int,choices=[5,15,30],default=15)
    p.add_argument('--profile',choices=(*MAPS4,*(x for keys in (fieldkeys,keys11) for g in range(25) for x in keys(g))),default=MAIN)
    a=p.parse_args();data=fetch(a.scene,a.seed,a.opponent,a.lag,a.profile,a.left,a.right)
    out=fresh(a.out)/'replay.html';sample=data['examples'][0]
    out.write_text(packed('replay',data,True,solo=True),encoding='utf8',newline='\n')
    print('MATCHED',sample['episode'],'first tick',sample['first'],'history split',sample['split'],
          [(s['outcome'],s['tokens'],s['states'][-1]['d']) for s in sample['sides']],out)
