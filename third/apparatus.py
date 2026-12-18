"""Record local builds and server arguments, omitting personal paths and random server ids."""
from lab3 import *
from build3 import CLI
import platform,re

def manifest(paths):
    rows=[]
    for name,exe,proof in [('ThirdM1','third/Third','M1a/derived/summary.json'),
                           ('ThirdStress','horizon/Horizon','M1c/derived/summary.json'),
                           ('ThirdDecision','decision/Decision','routing/checks.json')]:
        file=ROOT/'build'/(exe+'.exe')
        dll=file.parent/(file.stem+'_Data/Managed/Assembly-CSharp.dll')
        log=ROOT/'logs'/(name+'-build.log')
        lines=log.read_text(encoding='utf8',errors='replace').splitlines()
        item,=[x for x in lines if 'STUDY_BUILD_OK warnings=' in x]
        w,e=map(int,re.search(r'warnings=(\d+) errors=(\d+)',item).groups())
        require_equal((e,sha(dll)),(0,load(D/proof)['assembly']),'binary')
        rows.append(dict(path='build/'+exe+'.exe',binary=sha(file),assembly=sha(dll),warnings=w,errors=e,
                         shader_lines=sum('Shader warning' in x for x in lines),build_log=sha(log)))
    sessions=[]
    for path in paths:
        cmd=load(path/'command.json');ready=load(path/'ready.json');argv=cmd['cmd']
        m=ready['models']['data'][0]
        require_equal(cmd['launcher'],sha(T/'serve.py'),'launcher')
        require_equal(cmd['baseline'],sha(ROOT/'experiment/vllm.ps1'),'prior')
        need(Path(m['root']).resolve()==ROOT/'weights/qwen-awq' and m['id']=='lab-qwen','weights')
        versions=set()
        with (path/'vllm.log').open(encoding='utf8',errors='replace') as f:
            for line in itertools.islice(f,150):
                versions.update(re.findall(r'\bversion (\d+\.\d+\.\d+)',line))
        need('0.32.0' in versions,'vllm')
        args=[str(Path(x).relative_to(ROOT).as_posix()) if Path(x).is_absolute() else x for x in argv]
        sessions.append(dict(name=path.name,start=cmd['start'],ready=ready['utc'],cmd=args,
                   version='0.32.0',launcher=cmd['launcher'],baseline=cmd['baseline']))
    need(len({tuple(x['cmd']) for x in sessions})==1,'different launches')
    wall=subprocess.check_output(['nvidia-smi','--query-gpu=name,driver_version,memory.total','--format=csv,noheader'],text=True).strip()
    return dict(os=platform.platform(),machine=platform.machine(),python=platform.python_version(),numpy=np.__version__,
           gpu=wall,unity='6000.6.4f1',cli=subprocess.check_output([str(CLI),'--version'],text=True).strip(),
           cli_hash=sha(CLI),players=rows,sessions=sessions,proposal_sha256='f197e1c8da6877775c230a0fb30bff1eda8dde266de719e9d9bcdab995b6e073')
if __name__=='__main__':
    dest=Path(sys.argv[1]);need(not dest.exists(),'new target')
    data=manifest([Path(p) for p in sys.argv[2:]])
    print('apparatus',[(r['path'],r['warnings'],r['shader_lines']) for r in data['players']],len(data['sessions']))
    write(dest,data)
