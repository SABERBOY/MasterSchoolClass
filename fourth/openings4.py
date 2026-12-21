"""Rebuild match spawns from World.Draw with standard-library arithmetic, without using game outcomes."""
from argparse import ArgumentParser
from collections import Counter,defaultdict
from pathlib import Path
import struct,hashlib
from raw_check4 import ROOT,P,single,readcsv,table,check,same,jsonfile,norm

# Field shards have the same 24 opening seeds. The original geometry only occurs in C50.
SPLITS={
  'A1':(1030000,64,('A1','A5a','A5b')),
  'A2':(1030200,192,('A2',)),
  'A3a':(1020000,80,('A3a',)),
  'A3b':(1030500,128,('A3b',)),
  'A6':(1032000,576,('A6','A7')),
  'A10':(1033000,32,('A10',)),
  'B':(1031000,96,('B1','B3','B8')),
  'C0':(1040000,4,('C0',)), 'C1':(1041000,32,('C1',)),
  'C2':(1042000,32,('C2',)), 'C3':(1043000,32,('C3local','C3real','C7')),
  'C5':(1043100,24,tuple(f'C5{i}' for i in range(7))),
  'C10':(1043200,96,('C10',)), 'C11':(1043300,24,tuple(f'C11{i}' for i in range(7)))}
DEST=P/'openings'
MASK=(1<<32)-1

def offset(seed,slot,channel):
    # tick -1 sets the tick factor to zero. Reproduce the unchecked 32-bit wrap.
    word=(seed*0x9e3779b1 & MASK) ^ (32*slot+channel)
    word=(word^(word>>16))*0x7feb352d & MASK
    word=(word^(word>>15))*0x846ca68b & MASK
    return (((word^(word>>16))>>8)/16777216-.5)*single(1.4)

def spawn(seed,early=False):
    values=[]
    for i in range(10):
        x,y=offset(seed,i,0),offset(seed,i,1)
        if early:x,y=single(x),single(y)
        values.extend([(-1 if i<5 else 1)*(10+x),(i%5-2)*3+y,100])
    return hashlib.sha256(struct.pack('<30f',*values)).hexdigest()

def prior():
    history=defaultdict(set)
    for p in sorted((ROOT/'proof3').glob('*/schedule.json')):
        plans=jsonfile(p)
        if not isinstance(plans,list):continue
        for j in plans:
            if isinstance(j,dict) and type(j.get('start'))==int:
                for s in range(j['start'],j['start']+j.get('n',1)):
                    history[s].add(p.parent.name+('/'+j['split'] if j.get('split') else ''))
    return history

def audit(out,partial):
    seen={};checked={};rows=[];shared=[];history=prior()
    old={spawn(s):s for s in history}
    same(len(old),len(history),'unique phase three match coordinates')
    for scope,(first,count,cells) in SPLITS.items():
        scenes=set(range(first,first+count))
        check(scenes.isdisjoint(seen),'reused opening across panels')
        check(all(1000000<=s<=1099999 for s in scenes),'development range')
        hashes={s:spawn(s) for s in scenes}
        same(len(set(hashes.values())),count,'one-to-one player start positions')
        check(set(checked).isdisjoint(hashes.values()),'same positions in distinct panels')
        if scope=='A3a':
            same({s for s in history if 'N0/fit' in history[s]},scenes,'paired training recovery')
            same({old[h] for h in hashes.values()},scenes,'fit coordinates')
        else:
            check(scenes.isdisjoint(history) and set(hashes.values()).isdisjoint(old),'old opening')
        seen.update(hashes);checked.update({d:s for s,d in hashes.items()})
        early={s:spawn(s,True) for s in scenes}
        bad=sum(early[s]!=hashes[s] for s in scenes)
        totals=Counter();included=[]
        for stage in cells:
            src=P/'independent'/stage
            if partial and not (src/'totals.csv').exists():continue
            counts=Counter()
            for r in readcsv(src,'ledger'):
                u=int(r['scene'])
                if r['stage']!=stage or u not in scenes or r['layout']!=hashes[u]:
                    raise ValueError(f'{stage} mismatch at {u} in {r["episode"]}')
                counts[u]+=1
            n=sum(counts.values())
            same(set(counts),scenes,'opening grid')
            same(len(set(counts.values())),1,'same game count per opening')
            same(n,int(next(readcsv(src,'totals'))['games']),'audited games')
            totals.update(counts);included.append(stage)
            rows.append(dict(panel=scope,stage=stage,first=first,last=first+count-1,openings=count,games=n,
                     aligned=n,early_rounding_changes=bad,early_rounding_games=bad*counts[first],
                     reused_from_prior=sum(s in history for s in scenes)))
        if not included:continue
        for s in sorted(scenes):
            shared.append(dict(panel=scope,scene=s,stages=' '.join(included),games=totals[s],digest=hashes[s],
                early_rounding_changed=int(hashes[s]!=early[s]),prior=' '.join(sorted(history.get(s,set())))))
    check(len(rows)>0,'no observed inputs')
    if not partial:
        same(len(rows),sum(len(g) for i,n,g in SPLITS.values()),'all experiments')
        same(len(shared),len(seen),'all openings')
        census={r['stage']:int(r['games']) for r in readcsv(P/'census','accounting') if int(r['games'])}
        same({r['stage']:r['games'] for r in rows},census,'controlled total')
        saved=list(readcsv(P/'preflight','openings-early'))
        subset={r['stage'] for r in saved}
        same([{k:str(v) for k,v in r.items()} for r in rows if r['stage'] in subset],saved,'preview rows')
    table(out/'panels.csv',rows)
    table(out/'seeds.csv',shared)
    print('OPENINGS',len(rows),'sets',len(shared),'starts',sum(r['games'] for r in rows),'controlled games',
        sum(r['early_rounding_changed'] for r in shared),'early-rounding differences',
        sum(bool(r['prior']) for r in shared),'prior',len(history),'historical scheduled scene numbers')
if __name__=='__main__':
    a=ArgumentParser();a.add_argument('out',type=Path)
    m=a.add_mutually_exclusive_group();m.add_argument('--preview',action='store_true');m.add_argument('--keep',action='store_true')
    k=a.parse_args();out=k.out.resolve()
    check(any(out.is_relative_to(ROOT/d) for d in ('tmp','runs')),'new temporary output')
    out.mkdir(exist_ok=False,parents=True)
    audit(out,k.preview)
    if k.keep:DEST.mkdir(exist_ok=False)
    if not k.preview:
        for p in sorted(out.glob('*.csv')):
            if k.keep:(DEST/p.name).write_bytes(p.read_bytes())
            same(norm(p),norm(DEST/p.name),'reproduced '+p.name)
        same({p.name for p in out.glob('*.csv')},{p.name for p in DEST.glob('*.csv')},'tables')
    print('COMPLETE','preview' if k.preview else 'all')
