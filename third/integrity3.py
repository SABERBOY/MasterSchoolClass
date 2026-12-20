"""Verify the three deposited layers, using Python's standard library only."""
from pathlib import Path
import argparse,sys,hashlib
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'study'),str(ROOT/'experiment')]
from integrity import digest,check as second
from fingerprints import audit,model
LEDGER=ROOT/'proof3/manifest.sha256'
PDF=ROOT/'output/pdf/NPC第三阶段实验报告.pdf'
PLAYERS=['third/Third','horizon/Horizon','decision/Decision','transfer/Transfer']
SERVICES=['rank/Ranks','shelter/Shelter','budget/Budget','guard/Guard','delay/Delay','fan/Fan']
def items():
    yield PDF
    yield ROOT/'evidence/manifest.sha256'
    for base in ('proof3','third','phase3'):
        folder=ROOT/base
        for p in sorted(folder.rglob('*'),key=lambda f:f.as_posix()):
            if not p.is_file() or p==LEDGER or '__pycache__' in p.parts or p.suffix.lower() in ('.pyc','.tmp','.bak','.log'):continue
            if p.is_symlink() or not p.resolve().is_relative_to(folder.resolve()):raise ValueError(p)
            yield p
def listing():
    return {f.relative_to(ROOT).as_posix():digest(f) for f in items()}
def issue():
    values=listing()
    s=''.join(c+'  '+p+'\n' for p,c in sorted(values.items()))
    LEDGER.write_text(s,encoding='utf8',newline='\n')
    print('sealed',len(values),'files')
def check():
    second();audit()
    values=listing();wanted={}
    for r in LEDGER.read_text(encoding='utf8').splitlines():
        value,name=r.split('  ',1)
        if name in wanted or len(value)!=64:raise ValueError('manifest format')
        wanted[name]=value
    mismatch=sorted(p for p in set(values)|set(wanted) if values.get(p)!=wanted.get(p))
    if mismatch:raise ValueError(f'{len(mismatch)} discrepancies: {mismatch[:15]}')
    runtimes=ROOT/'build/player-files.sha256'
    if runtimes.is_file():
        members={s.split('  ',1)[1] for s in runtimes.read_text(encoding='utf8').splitlines()}
        # Phase two has already read and verified the hashes of all listed runtime files.
        for name in PLAYERS+SERVICES:
            if 'build/'+name+'.exe' not in members:raise ValueError('missing player '+name)
    print('Phase 3 integrity PASS',len(values),'files. CRLF normalized for text.')
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--model',action='store_true',help='also check local, unbundled Qwen files')
    p.add_argument('--seal',action='store_true',help='maintainer only, replace the Phase 3 checksum file after review')
    a=p.parse_args()
    if a.seal:issue()
    check()
    if a.model:model()
