"""Portable review, ZIP64 source/data, and Windows replay archives. Excludes weights, live services, and transient paths."""
from integrity4 import *
from bundle3 import binary_files as previous_binaries,PLAYER_PARTS,git,raw_hash
from zipfile import ZipFile,ZIP_STORED,ZIP_DEFLATED
import subprocess,json,re,shutil

PREFIX='NPC-Phase4/'
GUIDES=['NPC-Phase4'+suffix+'.html' for suffix in ('','-Mechanism','-Tactics','-Maps','-Replay')]
REQUIRED=['fourth/README.md','fourth/reconstruct4.py','fourth/playback4.py','fourth/integrity4.py','fourth/physical.py',
    'proof4/manifest.sha256','phase4/index.html','phase4/book.html','proof3/manifest.sha256','evidence/manifest.sha256',
    'proof4/B9/best.csv','proof4/census/summary.json','proof4/census/accounting.csv','fourth/REPRODUCE.md',
    'proof4/openings/panels.csv','proof4/openings/seeds.csv','fourth/openings4.py',
    'proof4/C6/derived/support.csv','proof4/C6play/jobs.csv','proof4/C6joint/gaps.csv',
    'proof4/C6x/derived/summary.json','proof4/C6xplay/jobs.csv','proof4/charge_player/build.json','proof4/independent/C6x/scores.csv',
    'proof4/route_player/build.json','proof4/route_index/plan.json','proof4/route_heads/receipt.json',
    'proof4/focus/diagnostics.csv','proof4/focus/totals.csv','fourth/FocusProbe.cs','fourth/focus_check.py',
    'proof4/triggers/diagnostics.csv','proof4/triggers/totals.csv','fourth/TriggerProbe.cs','fourth/trigger_check.py',
    'proof4/text_forecast/expected.csv.gz','proof4/text_length/lengths.csv','fourth/text_limit4.py',
    'proof4/C10/derived/summary.json','proof4/C116/derived/summary.json','proof4/playbacks/C116/jobs.csv',
    'proof4/C10joint/tests.csv','proof4/C11joint/tests.csv','proof4/route_assessment/decision.json',
    'proof4/independent/C10joint/decision.csv','proof4/independent/C11joint/decision.csv',
    'results/manifest.sha256','proof4/A1/derived/tests.csv','proof4/A5/tests.csv','proof4/A6/derived/tests.csv',
    'proof4/A7joint/tests.csv','proof4/A8/components.csv','proof4/B1/derived/targeted.csv',
    'proof4/B3joint/tests.csv','proof4/B8joint/tests.csv','proof4/B8reuse/jobs.csv.gz','proof4/C2/derived/selection.json','proof4/C3/tests.csv','proof4/C3/decision.json',
    'proof4/C5/bootstrap.csv','proof4/independent/C5/estimates.csv','proof4/independent/C3/verified.csv','proof4/playbacks/C3real/jobs.csv',
    'proof4/atlas_visible/receipt.json','proof4/C7joint/tests.csv','proof4/independent/C7joint/tests.csv',
    'proof4/independent/B4/tests.csv','proof4/C8/derived/tests.csv','proof4/independent/C8/tests.csv',
    'proof4/C9/tests.csv','proof4/independent/C9/tests.csv','proof4/C9/held_context.csv','fourth/common_check.py',
    'proof4/C1x/design.json','proof4/independent/C1x/means.csv','proof4/source_support/joint.csv','fourth/fold_check.py',
    'proof4/consistency/proof.json','proof4/consistency/comparisons.csv','fourth/consistency4.py',
    'proof4/source_pairs/pairs.csv','fourth/source_pairs4.py','fourth/vector_check.py','fourth/VectorProbe.cs',
    'proof4/playbacks/C7/jobs.csv','proof4/playbacks/C8/jobs.csv']
BAD={'.venv','.venv-llm','logs','.git','__pycache__','tmp','runs','.tools','weights','.cache','Library'}
NO_EXT=('.pyc','.log','.docx','.safetensors','.pem','.key','.env','.bak')
def allowed(x):
    f=Path(x)
    if f.is_absolute() or not x or x.startswith('/') or ':' in x or '\\' in x or set(x.split('/'))&({'..','.'}|BAD) or '_BackUpThisFolder_' in x or x.lower().endswith(NO_EXT):
        raise ValueError(x)
    return x
def info(file):return json.loads(file.read_text(encoding='utf8'))
def binaries(early=False):
    result=previous_binaries()
    for key,src in PLAYERS4.items():
        sub,name=key.split('/');p=ROOT/'build'/sub
        expected=info(ROOT/'proof4'/src/'build.json')
        if raw_hash(p/(name+'.exe'))!=expected['exe'] or raw_hash(p/(name+'_Data')/'Managed/Assembly-CSharp.dll')!=expected['assembly']:
            raise ValueError('player '+key)
        for q in (*PLAYER_PARTS,name+'.exe',name+'_Data'):
            here=p/q
            if not here.exists():raise FileNotFoundError(here)
            for path in sorted(here.rglob('*')) if here.is_dir() else [here]:
                if not path.is_file():continue
                if path.is_symlink() or not path.resolve().is_relative_to(p.resolve()):raise ValueError(path)
                result[path.relative_to(ROOT).as_posix()]=path
    for key,src in AUX4.items():
        k='build/'+key+'.exe'
        f=ROOT/k
        if early and not f.exists():continue
        if raw_hash(f)!=info(ROOT/'proof4'/src/'receipt.json')['binary']:raise ValueError(k)
        result[k]=f
    for k in result:allowed(k)
    return result

def tracked():
    names=subprocess.check_output(['git','-C',str(ROOT),'ls-files','-z']).decode('utf8').split('\0')
    paths={}
    for name in names:
        if not name:continue
        allowed(name)
        p=ROOT/name
        if p.is_symlink() or not p.resolve().is_relative_to(ROOT) or not p.is_file() or name in paths:raise ValueError(p)
        paths[name]=p
    return paths

def inspect(file,kind,required):
    with ZipFile(file) as z:
        all_names=z.namelist();names=set(all_names)
        if len(names)!=len(all_names) or z.testzip() is not None:raise ValueError('duplicates or CRC problem')
        for name in all_names:
            if not name.startswith(PREFIX):raise ValueError('member prefix')
            allowed(name[len(PREFIX):])
        for k in ['archive-version.txt',PDF.relative_to(ROOT).as_posix(),*['output/'+n for n in GUIDES],*required]:
            if PREFIX+k not in names:raise ValueError('missing '+k)
        for f in (*PLAYERS4,*AUX4):
            if (PREFIX+'build/'+f+'.exe' in names)!=(kind=='windows'):raise ValueError('unexpected binary '+f)
        print('CHECKED',kind,len(names),file.stat().st_size,flush=True)
    return len(names)

def package(path,files,revision,how):
    with ZipFile(path,'x',compression=ZIP_DEFLATED,compresslevel=5,allowZip64=True) as z:
        z.writestr(PREFIX+'archive-version.txt',revision+'\n')
        z.writestr(PREFIX+'打开说明.txt',how+'\n')
        for i,(k,p) in enumerate(sorted(files.items()),1):
            z.write(p,PREFIX+k,compress_type=ZIP_STORED if k.lower().endswith(('.gz','.png','.jpg','.pdf','.zip')) else ZIP_DEFLATED)
            if i%10000==0:print('MEMBERS',i,len(files),flush=True)

def create(out):
    if git('status','--porcelain'):raise ValueError('uncommitted sources or untracked data')
    rev=git('rev-parse','HEAD')
    out.mkdir(exist_ok=True,parents=True)
    reader,source,windows=[out/('NPC-Phase4-'+suffix+'.zip') for suffix in ('Review','source-and-data','Windows')]
    sums=out/'NPC-Phase4-SHA256.txt'
    if any(f.exists() for f in (reader,source,windows,sums)):raise FileExistsError(out)
    check()
    paths=tracked();members=binaries()
    docs={'output/'+key:ROOT/'output'/key for key in GUIDES}
    if not set(REQUIRED)<=set(paths) or set(paths)&(set(members)|set(docs)):raise ValueError('review paths and runtime')
    package(reader,{**docs,PDF.relative_to(ROOT).as_posix():PDF},rev,
         '解压后在浏览器中打开 output/NPC-Phase4.html。五个页面均为本地文件。PDF 在 output/pdf。原始表、代码和实验日志另见源数据包。')
    inspect(reader,'review',[])
    package(source,{**paths,**docs},rev,
         '从 fourth/README.md 开始。实验记录在 fourth/notes。离线阅读入口是 output/NPC-Phase4.html。复核方法及 Windows 独立回放说明见 README。建议解压到较短的本地路径。')
    inspect(source,'source',REQUIRED)
    shutil.copyfile(source,windows)
    with ZipFile(windows,'a',compression=ZIP_DEFLATED,compresslevel=5,allowZip64=True) as z:
        for k,f in sorted(members.items()):z.write(f,PREFIX+k)
        z.writestr(PREFIX+'build/player-files.sha256',''.join(raw_hash(f)+'  '+k+'\n' for k,f in sorted(members.items())))
    inspect(windows,'windows',REQUIRED+['build/player-files.sha256'])
    if git('rev-parse','HEAD')!=rev or git('status','--porcelain'):raise ValueError('worktree changed during packaging')
    sums.write_text(''.join(raw_hash(x)+'  '+('pdf/' if x==PDF else '')+x.name+'\n' for x in
                [reader,source,windows,PDF,*docs.values()]),encoding='utf8',newline='\n')
    print('COMPLETE',rev,flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('--out',type=Path,default=ROOT/'output');p.add_argument('--preflight',action='store_true')
    a=p.parse_args()
    if a.preflight:
        print('preflight',len(tracked()),'source files',len(binaries(True)),'runtime files')
    else:create(a.out.resolve())
