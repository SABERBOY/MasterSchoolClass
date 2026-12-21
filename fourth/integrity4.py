"""Verify all four study layers, the fourth-stage raw evidence and the shipped players, if present."""
from pathlib import Path
from argparse import ArgumentParser
import sys,hashlib
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'third'))
from integrity3 import check as previous,digest,model
PDF=ROOT/'output/pdf/NPC第四阶段实验报告.pdf'
RECEIPT=ROOT/'proof4/manifest.sha256'
PLAYERS4={'atlas/Atlas':'atlas','meter/Meter':'meter','distance/Distance':'dist_check/derived','field/Field':'field_player'}
PLAYERS4.update({'range/Range':'route_player','charge/Charge':'charge_player'})
AUX4={'cross/Cross':'bridge','when/When':'when','borrow/Borrow':'donors','context/Context':'context',
      'proxy/Proxy':'replacement','book_logged/Book':'book_logged','layout/Layout':'atlas_base',
      'reveal/Reveal':'atlas_visible','chooser/Chooser':'route_heads'}

def files():
    yield PDF
    yield ROOT/'proof3/manifest.sha256'
    for name in ('fourth','phase4','proof4'):
        base=ROOT/name
        if not base.is_dir():raise FileNotFoundError(base)
        for x in base.rglob('*'):
            if not x.is_file() or x==RECEIPT or '__pycache__' in x.parts or x.suffix.lower() in ('.pyc','.log','.tmp','.bak'):continue
            if x.is_symlink() or not x.resolve().is_relative_to(base.resolve()):raise ValueError('external path '+str(x))
            yield x

def measured():return {x.relative_to(ROOT).as_posix():digest(x) for x in files()}

def seal():
    values=measured()
    RECEIPT.write_text(''.join(h+'  '+k+'\n' for k,h in sorted(values.items())),encoding='utf8',newline='\n')
    print('SEALED',len(values),flush=True)

def check():
    previous()
    actual=measured()
    expected={}
    for row in RECEIPT.read_text(encoding='utf8').splitlines():
        h,k=row.split('  ',1)
        if len(h)!=64 or k in expected:raise ValueError('invalid key '+k)
        expected[k]=h
    mismatch=sorted(k for k in (expected.keys()|actual.keys()) if expected.get(k)!=actual.get(k))
    if mismatch:raise ValueError(f'{len(mismatch)} mismatches, first 15 {mismatch[:15]}')
    win=ROOT/'build/player-files.sha256'
    if win.is_file():
        entries={s.split('  ',1)[1] for s in win.read_text(encoding='utf8').splitlines()}
        # The previous layer verifies every raw file listed in the Windows bundle.
        for f in (*PLAYERS4,*AUX4):
            if 'build/'+f+'.exe' not in entries:raise ValueError('missing executable '+f)
    print('Phase 4 integrity PASS',len(actual),'files. CRLF normalized for text.',flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('--seal',action='store_true',help='maintainer task, update this layer after a reviewed change')
    p.add_argument('--model',action='store_true',help='check separately held local weights')
    a=p.parse_args()
    if a.seal:seal()
    check()
    if a.model:model()
