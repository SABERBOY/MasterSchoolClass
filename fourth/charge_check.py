"""Independent C6x check from ordinary C6 and intervention rows with the standard library."""
from raw_check4 import P,ROOT,Path,ArgumentParser,jsonfile,readcsv,table,check,same,close,norm
from itertools import product
from statistics import fmean
from collections import defaultdict
from fractions import Fraction

SRC=P/'C6x'
TGT=P/'independent/C6x'
SEEDS=('17','43','97')
MODES=('normal','refill','fixed','both')
ACTS=('Push','Hold')
def get_key(r):
    return tuple(r[k] for k in ('scenario','opponent','origin','z'))

def verify(folder,group,seed,name,cells,stocks,seen):
    original={get_key(r):r for r in readcsv(P/'C6'/group/('s'+seed)/'original','middle-'+name) if r['z'] in ACTS}
    expected=24 if group!='Atlas' else 32
    same(len(original),expected*16,'legacy length')
    pairs=defaultdict(dict)
    for r in readcsv(folder,'middle-'+name):
        key=get_key(r);q=original[key];j=int(r['mode'])
        same((q['train_seed'],r['train_seed'],r['prefix'],r['eligible']),(seed,seed,q['prefix'],'1'),'prefix')
        if j==0:same({k:r[k] for k in q},q,'old branch')
        i,o,t,z=key;root=(name,i,o,t)
        occ,initial,final=[tuple(map(int,r[k].split())) for k in ('remaining','at_start','at_end')]
        same(seen.setdefault(root,(r['prefix'],occ)),(r['prefix'],occ),'prefix and available resources')
        check(len(initial)==len(final)==len(occ)==6,'six sites')
        if j%2==0:same(initial,occ,'normal starting amount')
        if j>=2:same(initial,final,'no drain')
        pair=pairs[i,o,t];check((j,z) not in pair,'no duplicate');pair[j,z]=r
    same(set(pairs),{k[:3] for k in original},'unfiltered states')
    for (i,o,t),pair in pairs.items():
        same(set(pair),set(product(range(4),ACTS)),'complete 2 by 2 intervention')
        stock=seen[name,i,o,t][1]
        refill=tuple(map(int,pair[1,'Hold']['at_start'].split()))
        check(all(b>=a for a,b in zip(stock,refill)),'available after refill')
        for z in ACTS:
            for j in (1,3):same(tuple(map(int,pair[j,z]['at_start'].split())),refill,'equal recharge')
        typ=('none' if not sum(stock) else 'intact' if stock==refill else
             'fewer' if stock.count(0)>refill.count(0) else 'partial')
        gaps=[Fraction(pair[j,'Hold']['cover'])-Fraction(pair[j,'Push']['cover']) for j in range(4)]
        ends=[sum(int(pair[j,z]['ended']) for z in ACTS) for j in range(4)]
        cells[name,seed,t].append((gaps,ends));stocks[typ].append((gaps,ends))
    return len(pairs)

def compare(bucket,src,label):
    result=[]
    for key,x in sorted(bucket.items()):
        r=src.pop(key);cnt=len(x);same(int(r['pairs']),cnt,'denominator')
        row=dict(zip(label.split(),key));row['pairs']=cnt
        diffs=[]
        for j,m in enumerate(MODES):
            mean=sum(t[j] for t,q in x)/cnt;diffs.append(mean)
            row[m]=float(mean);close(mean,r[m],m)
            row[m+'_ends']=sum(q[j] for t,q in x);same(row[m+'_ends'],int(r[m+'_ends']),'terminal')
            if m+'_ok' in r:
                row[m+'_ok']=int(mean>=Fraction(1,5));same(row[m+'_ok'],int(r[m+'_ok']),'0.2 threshold')
        row['interaction']=float(diffs[3]-diffs[1]-diffs[2]+diffs[0]);close(row['interaction'],r['interaction'],'interaction')
        result.append(row)
    same(len(src),0,'every row')
    return result

def main(out,keep):
    check(out.is_relative_to(ROOT/'runs') or out.is_relative_to(ROOT/'tmp'),'internal')
    out.mkdir(parents=True);seen={};cells=defaultdict(list);stocks=defaultdict(list);jobs=[]
    for g,seed in product(['Atlas']+['C5'+str(n) for n in range(7)],SEEDS):
        f=SRC/g/('s'+seed)/'original'
        names=sorted(x.name[7:].split('.')[0] for x in f.glob('middle-*.csv*'))
        same(len(names),9 if g=='Atlas' else 4 if g=='C50' else 16,'size')
        n=sum(verify(f,g,seed,k,cells,stocks,seen) for k in names)
        jobs.append(dict(group=g,seed=seed,profiles=len(names),pairs=n,branches=n*8))
    same((len(seen),len(cells),sum(x['branches'] for x in jobs)),(21504,654,516096),'unique supports')
    d=SRC/'derived'
    rows=compare(cells,{(x['profile'],x['seed'],x['origin']):x for x in readcsv(d,'cells')},'profile seed origin')
    st=compare({(k,):v for k,v in stocks.items()},{(x['group'],):x for x in readcsv(d,'stock')},'group')
    meta=jsonfile(d/'summary.json');scores=[]
    for m in MODES:
        avg=fmean(x[m] for x in rows)
        passed=sum(x[m+'_ok'] for x in rows)
        gain=sum(x[m+'_ok'] and not x['normal_ok'] for x in rows)
        loss=sum(x['normal_ok'] and not x[m+'_ok'] for x in rows)
        close(avg,meta[m+'_mean'],'macro');same(passed,meta[m+'_passed'],'pass')
        if m!='normal':same((gain,loss),(meta[m+'_restored'],meta[m+'_new_failure']),'transitions')
        scores.append(dict(mode=m,average=avg,passed=passed,restored=gain,lost=loss,early=sum(x[m+'_ends'] for x in rows)))
    for k,v in [('cells',rows),('stock',st),('jobs',jobs),('scores',scores)]:table(out/(k+'.csv'),v)
    if keep:
        TGT.mkdir()
        for x in out.glob('*.csv'):(TGT/x.name).write_bytes(x.read_bytes())
    for x in out.glob('*.csv'):same(norm(x),norm(TGT/x.name),x.name)
    print('COMPLETE C6x 21504 prefixes, 516096 branches, 654 rational threshold checks, 4 resource groups')

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args();main(a.out.resolve(),a.keep)
