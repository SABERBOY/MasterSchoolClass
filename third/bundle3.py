"""Local offline reader, source/data and Windows bundles for the locked stage-three study."""
from zipfile import ZipFile,ZIP_DEFLATED
import argparse,json,shutil
from integrity3 import ROOT,PDF,PLAYERS,SERVICES,check
from package_phase2 import players,git,raw_hash,PLAYER_PARTS

BASE='NPC-Phase3/'
GUIDES=['NPC-Phase3.html','NPC-Phase3-Gate.html','NPC-Phase3-Decision.html','NPC-Phase3-Robustness.html','NPC-Phase3-Joint.html','NPC-Phase3-Arrival.html','NPC-Phase3-Service.html']
def binary_files():
    members=players()
    for key,source in zip(PLAYERS,['M1a/derived/summary','M1c/derived/summary','routing/checks','transfer_build/checks']):
        sub,name=key.split('/')
        folder=ROOT/'build'/sub
        expected=json.loads((ROOT/'proof3'/(source+'.json')).read_text(encoding='utf8'))['assembly']
        if raw_hash(folder/(name+'_Data')/'Managed/Assembly-CSharp.dll')!=expected:raise ValueError(key)
        for item in (*PLAYER_PARTS,name+'.exe',name+'_Data'):
            here=folder/item
            if not here.exists():raise ValueError(here)
            for f in sorted(here.rglob('*')) if here.is_dir() else [here]:
                if not f.is_file():continue
                if f.is_symlink() or not f.resolve().is_relative_to(folder.resolve()):raise ValueError(f)
                members[f.relative_to(ROOT).as_posix()]=f
    for ref in SERVICES:
        name='build/'+ref+'.exe'
        f=ROOT/name
        if raw_hash(f)!=json.loads((ROOT/'proof3'/ref.split('/')[0]/'receipt.json').read_text(encoding='utf8'))['binary']:
            raise ValueError(ref)
        members[name]=f
    return members

def inspect(package,kind,required):
    with ZipFile(package) as z:
        names=z.namelist();pathset=set(names)
        if len(names)!=len(pathset) or z.testzip() is not None:raise ValueError('duplicate or CRC problem')
        for name in names:
            if not name.startswith(BASE) or set(name.split('/'))&{'..','.git','weights','logs','runs','.venv','.venv-llm',
                 '.cache','.tools','__pycache__'} or '_BackUpThisFolder_' in name or name.lower().endswith(('.log','.docx','.pyc')):
                raise ValueError(name)
        for f in [*['output/'+n for n in GUIDES],PDF.relative_to(ROOT).as_posix(),'archive-version.txt',*required]:
            if BASE+f not in pathset:raise KeyError(f)
        for f in PLAYERS+SERVICES:
            if (BASE+'build/'+f+'.exe' in pathset)!=(kind=='windows'):raise ValueError('unexpected binary list')
        print('checked',kind,len(names),package.stat().st_size,flush=True)

def create(out):
    if git('status','--porcelain'):raise RuntimeError('reconcile archive with working copy')
    check()
    rev=git('rev-parse','HEAD')
    members=binary_files();out.mkdir(exist_ok=True,parents=True)
    review,src,win=[out/('NPC-Phase3-'+f+'.zip') for f in ['Review','source-and-data','Windows']]
    stamp=out/'NPC-Phase3-SHA256.txt'
    if any(f.exists() for f in (review,src,win,stamp)):raise FileExistsError(out)
    source_required=['third/README.md','third/reconstruct3.py','third/playback3.py','proof3/manifest.sha256','phase3/index.html',
        'proof3/P2/derived/decision.json','proof3/P2s/derived/unique.json','proof3/Q/derived/chain.csv',
        'proof3/PW2r/derived/repeated.csv','proof3/H1/derived/receipt.json','proof3/H2/derived/receipt.json','proof3/R2/derived/groups.csv',
        'proof3/H3/derived/summary.json','phase3/arrival.html','proof3/Z/derived/evaluation.csv','proof3/layouts/summary.json',
        'proof3/HRh/derived/impact.csv','proof3/fan/receipt.json','proof3/R3/derived/effects.csv','proof3/direct/finishes.csv',
        'proof3/archive_play/derived/stages.csv','proof3/endpoint_checks/wait.csv','phase3/book.html','phase3/service.html',
        'proof3/scope/boundaries.csv','proof3/scope/overlap.csv','third/scope3.py','third/service_view.py',
        'evidence/manifest.sha256','results/manifest.sha256']
    def reader(z):
        z.writestr(BASE+'archive-version.txt',rev+'\n')
        for f in GUIDES:z.write(ROOT/'output'/f,BASE+'output/'+f)
    with ZipFile(review,'x',compression=ZIP_DEFLATED,compresslevel=6) as z:
        reader(z)
        z.write(PDF,BASE+PDF.relative_to(ROOT).as_posix())
        z.writestr(BASE+'打开说明.txt','在解压目录中打开 output/NPC-Phase3.html。PDF 在 output/pdf 下。逐局查看器可离线使用。完整代码、原始数据与复核说明请用数据包。\n')
    inspect(review,'reader',[])
    git('archive','--format=zip','--prefix='+BASE,'-o',str(src),rev)
    with ZipFile(src,'a',compression=ZIP_DEFLATED,compresslevel=6) as z:
        reader(z)
        z.writestr(BASE+'打开说明.txt','第三阶段从 third/README.md 开始。图表入口 phase3/index.html，实验记录在 third/notes。\n')
    inspect(src,'source',source_required)
    shutil.copyfile(src,win)
    with ZipFile(win,'a',compression=ZIP_DEFLATED,compresslevel=6) as z:
        for f,p in sorted(members.items()):z.write(p,BASE+f)
        z.writestr(BASE+'build/player-files.sha256',''.join(raw_hash(p)+'  '+f+'\n' for f,p in sorted(members.items())))
    inspect(win,'windows',source_required+['build/player-files.sha256'])
    stamp.write_text(''.join(raw_hash(f)+'  '+('pdf/' if f==PDF else '')+f.name+'\n'
         for f in (review,src,win,PDF,*(ROOT/'output'/f for f in GUIDES))),encoding='utf8',newline='\n')
    print('COMPLETE',rev,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=type(ROOT),default=ROOT/'output')
    create(p.parse_args().out.resolve())
