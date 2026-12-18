"""Portable experiment bundles. Full first trajectories plus receipts for exact reruns."""
from lab3 import *

def small(src,dst,proof=False):
    dst.mkdir(parents=True,exist_ok=False)
    for f in ['runtime.json','complete.txt']+(['identical.json'] if proof else []):
        (dst/f).write_text((src/f).read_text(encoding='utf-8-sig'),encoding='utf8',newline='\n')

def mzero(src):
    dst=D/'M0'
    need(not dst.exists(),'existing')
    for seed in SEEDS:
        p=src/f's{seed}';q=dst/p.name
        archive(p,q)
        archive(p/'first',q/'first')
        small(p/'repeat',q/'repeat')
        small(p/'baseline',q/'baseline',True)
        require_equal(compare(p/'first',p/'repeat',['branches']),load(q/'verified.json')['proof'],'duplicate')
    archive(src/'derived',dst/'derived')
if __name__=='__main__':
    p=ArgumentParser();p.add_argument('which',choices=['M0']);p.add_argument('src',type=Path)
    a=p.parse_args();mzero(a.src)
