"""Maintainer smoke test: verify checksums, unpack each release independently and check from its own copy."""
from argparse import ArgumentParser
from pathlib import Path,PurePosixPath
from zipfile import ZipFile
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from subprocess import run
import sys,os,stat,shutil,datetime,json

ROOT=Path(__file__).resolve().parents[1]
KINDS=('Review','source-and-data','Windows')
ARCHIVE='NPC-Phase4'
HTML=[ARCHIVE+k+'.html' for k in ('','-Mechanism','-Tactics','-Maps','-Replay')]
PDF='pdf/NPC第四阶段实验报告.pdf'
def need(c,k):
    if not c:raise ValueError(k)
def sha(file):
    h=sha256()
    with file.open('rb') as f:
        for block in iter(lambda:f.read(1048576),b''):h.update(block)
    return h.hexdigest()

def inside(name):
    p=PurePosixPath(name)
    need(p.as_posix()==name and not p.is_absolute() and '..' not in p.parts and name and
         not set(name).intersection('\\:\x00') and all(not k.endswith(('.', ' ')) for k in p.parts),name)
    return p

def ledger(source):
    entries={}
    for line in (source/(ARCHIVE+'-SHA256.txt')).read_text(encoding='utf8').splitlines():
        h,k=line.split('  ',1)
        need(len(h)==64 and k not in entries and inside(k),k)
        entries[k]=h
    need(set(entries)==set([ARCHIVE+'-'+k+'.zip' for k in KINDS]+HTML+[PDF]),'required digests')
    return entries
def unpack(file,base):
    home=base/ARCHIVE
    need(not base.exists(),'new extraction directory only')
    base.mkdir(parents=True)
    seen=set();parents=set();total=0
    with ZipFile(file) as z:
        for i,info in enumerate(z.infolist(),1):
            name=info.filename;member=inside(name)
            need(member.parts[0]==ARCHIVE and not info.is_dir() and name.casefold() not in seen and
                 not stat.S_ISLNK(info.external_attr>>16),name)
            seen.add(name.casefold());target=base/member
            if target.parent not in parents:
                target.parent.mkdir(parents=True,exist_ok=True)
                need(target.parent.resolve().is_relative_to(base),name);parents.add(target.parent)
            with z.open(info) as stream,target.open('xb') as f:
                shutil.copyfileobj(stream,f,1048576)
                need(f.tell()==info.file_size,name)
            total+=info.file_size
            if i%15000==0:print('UNPACK',file.name,i,len(z.filelist),flush=True)
    return home,len(seen),total

def execute(source,target,kind,manifest,mode,workers):
    name=ARCHIVE+'-'+kind+'.zip';file=source/name
    need(sha(file)==manifest[name],name)
    print('CHECKSUM OK',name,flush=True)
    home,count,size=unpack(file,target/kind)
    code=(home/'archive-version.txt').read_text(encoding='utf8').strip()
    need(len(code)==40 and all(c in '0123456789abcdef' for c in code),'revision')
    need((home/'打开说明.txt').is_file(),'reading guide')
    for k in HTML+[PDF]:need(sha(home/'output'/k)==manifest[k],k)
    need((home/'build').exists()==(kind=='Windows'),'runtimes')
    need((home/'proof4').exists()==(kind!='Review'),'data')
    report=dict(kind=kind,members=count,bytes=size,archive=manifest[name],revision=code,checks=[])
    print('EXTRACTED',kind,count,size,flush=True)
    def check(script,*options):
        command=[sys.executable,'-X','utf8','-u','fourth/'+script+'.py',*options]
        need((home/command[4]).is_file(),script)
        r=run(command,cwd=home,env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',PYTHONPATH='',PYTHONNOUSERSITE='1'))
        need(r.returncode==0,script)
        report['checks'].append(command[4:])
    if kind=='source-and-data':
        if mode=='none':check('integrity4')
        else:check('reconstruct4','tmp/offline','--workers',str(workers),*(['--quick'] if mode=='quick' else []))
    if kind=='Windows':
        check('integrity4')
        check('playback4','tmp/verify-player','--workers',str(min(workers,3)))
        check('native4','replay','tmp/verify-native','--live','--first')
        check('charge4','replay','tmp/verify-charge','--live','--first')
    f=target/(kind+'.json')
    with f.open('x',encoding='utf8') as stream:json.dump(report,stream,ensure_ascii=False,indent=2)
    print('PASS',report,flush=True)
    return code

def main(config):
    target=config.target.resolve();source=config.source.resolve()
    need(target.is_relative_to(ROOT/'tmp') or target.is_relative_to(ROOT/'runs'),'temporary directory under tmp or runs')
    need(1<=config.workers<=6 and len(config.kinds)==len(set(config.kinds)),'workers and names')
    target.mkdir(parents=True,exist_ok=False)
    manifest=ledger(source)
    for k in HTML+[PDF]:need(sha(source/k)==manifest[k],k)
    def work(k):return execute(source,target,k,manifest,config.rebuild,config.workers)
    with ThreadPoolExecutor(max_workers=3 if config.parallel else 1) as pool:versions=list(pool.map(work,config.kinds))
    need(len(set(versions))==1,'archive identity')
    print('COMPLETE',versions[0],config.kinds,datetime.datetime.now(datetime.timezone.utc),flush=True)

if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('target',type=Path);p.add_argument('--source',type=Path,default=ROOT/'output')
    p.add_argument('--kinds',nargs='+',choices=KINDS,default=KINDS);p.add_argument('--workers',type=int,default=3)
    p.add_argument('--rebuild',choices=['none','quick','full'],default='full')
    p.add_argument('--parallel',action='store_true')
    main(p.parse_args())
