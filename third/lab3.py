"""Shared, read-only access to the frozen second stage. Third-stage writes stay separate."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'study'))
from common import *
from states import Trace,semantic,binding,one
from audit import seq
from datetime import datetime,timezone
from statistics import mean
from paired import bootstrap
from argparse import ArgumentParser
D=ROOT/'proof3'
T=ROOT/'third'
OLD=ROOT/'build/factors/Factors.exe'
NEW=ROOT/'build/third/Third.exe'
MAIN='p16d90'
THIN='thin'
MAPS=[MAIN,THIN]
THRESH=.266
def now():return datetime.now(timezone.utc).isoformat()
def fresh(out):
    out=Path(out).resolve()
    need(out.is_relative_to(ROOT/'runs') or out.is_relative_to(ROOT/'tmp'),'write under runs or tmp')
    out.mkdir(parents=True,exist_ok=False)
    return out

def keyhash(*a):
    return hashlib.sha256('|'.join(map(str,a)).encode()).hexdigest()[:22]

def classify(x,e=1e-4):return 1 if x>e else -1 if x< -e else 0

def snapshot(path,ignore=()):
    return {p.relative_to(path).as_posix().removesuffix('.gz'):normhash(Path(str(p).removesuffix('.gz')))
         for p in sorted(path.rglob('*')) if p.is_file() and p.name not in ignore and p.suffix in ('.csv','.txt','.json','.jsonl','.gz')}

def equivalent(new,old):
    a=snapshot(new);b=snapshot(old)
    for k in sorted(set(a)|set(b)):require_equal(a.get(k),b.get(k),k)
    print('matched',len(a),'tables',new,flush=True)

def summarize(rs,cols,fn):
    return [dict(zip(cols,key),**fn(group)) for key,group in sorted(grouped(rs,cols).items())]

def aggregate(path,base,rs,fn,groups):
    for suffix,keys in groups.items():
        table(path/(base+suffix+'.csv'),summarize(rs,keys.split(),fn))

def savearchive(src,dst,exclude=()):
    """Create a new, LF normalised, optionally gzipped archive. Never overwrite."""
    need(not dst.exists(),'destination exists '+str(dst))
    for root,folders,files in os.walk(src):
        folders[:]=[d for d in sorted(folders) if d not in exclude]
        folder=Path(root);target=dst/folder.relative_to(src)
        archive(folder,target)
        for f in files:
            if f in exclude:continue
            if f.endswith('.gz'):shutil.copyfile(folder/f,target/f)
    print('archived',dst,flush=True)

def endpoint(d):
    cnt=Counter(classify(r['delta']) for r in d)
    g=grouped(d,['episode'])
    return dict(n=len(d),games=len(g),distinct=len({(x['seed'],x['scene'],x['tick'],x['hash'],x['tag']) for x in d}),
         same_tag=sum(x['tag']==x['immediate'] for x in d),different_action=sum(x['different'] for x in d),
         better=cnt[1],tie=cnt[0],worse=cnt[-1],delta=mean(x['delta'] for x in d),
         equal_game=mean(mean(x['delta'] for x in r) for r in g.values()))
