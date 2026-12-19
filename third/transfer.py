"""Only add the previously registered consecutive four-scene transfer blocks to the player."""
from decision_build import *
from online import settings,query
import re
TRANSFER=ROOT/'build/transfer/Transfer.exe'
PROOF=D/'transfer_build'
BEFORE='(first>=2081000 && first<=2081060) || (first>=2090000 && first<=2090060)'
AFTER='(first>=2081000 && first<=2081060) || (first>=2081200 && first<=2081212) || (first>=2090000 && first<=2090060)'
def sources(proj):
    return {p.relative_to(proj).as_posix():normhash(p) for p in sorted((proj/'Assets/Lab').rglob('*.cs'))}
def rebuild(proj,run=True):
    p=decision_project(proj)
    base=sources(p)
    other=ROOT/'tmp/ThirdDecision'
    if other.is_dir():require_equal(base,sources(other),'starting assembly sources')
    edit(p/'Assets/Lab/Study.cs',[(BEFORE,AFTER)])
    final=sources(p)
    require_equal([k for k in base if base[k]!=final[k]],['Assets/Lab/Study.cs'],'one file')
    write(p/'permitted.json',dict(old=base,new=final,before=BEFORE,after=AFTER))
    if run:build(p,TRANSFER)
if __name__=='__main__' and len(sys.argv)==2:rebuild(Path(sys.argv[1]))

def failed(src):
    from online_audit import check_one
    from batch3 import cost
    events=lines(src/'rpc.jsonl')
    require_equal(len(events),2,'only primers')
    for j,x in enumerate(events):
        require_equal(x['query'],query(j),'primer');check_one(x,'v9e')
    for f in ('games','calls','steps','states','cpu'):need(not list(records(src/'original',f)),'no games')
    require_equal(load(src/'plan.json')['start'],2081200,'first NX batch')
    costs=[cost(x) for x in events]
    return dict(primers=2,tokens=sum(x+y for x,y,n,t in costs),invocations=sum(n for x,y,n,t in costs),
           games=0,error='closed loop: outside phase three blocks')

def check_change(out,src=None):
    from relay import replay,location
    from ablate import WithControls
    from validation import panel,nomination
    policy=WithControls();old=out/'past'
    old.mkdir()
    checks(old,src/'past' if src else None,binary=TRANSFER)
    data=load(old/'checks.json')
    rows=[]
    for j,t in enumerate(panel('N2',nomination())[:7]):
        path=D/'N2'/location(t);run=(src or out)/f'new{j}'
        if not src:replay(path,run,policy,TRANSFER)
        require_equal(player_meta(run,'run',t['seed'],t['start'],t['n'])['assembly'],data['assembly'],'transfer')
        eq=load(run/'identical.json')
        require_equal(eq,load(path/'replay/identical.json'),'no gameplay change')
        require_equal(eq,{f:normhash(path/'original'/(f+'.csv')) for f in FILES},'archive replay')
        rows.append(dict(reference=path.relative_to(D).as_posix(),games=load(path/'done.json')['n'],files=eq))
    info=dict(assembly=data['assembly'],games=data['games']+sum(r['games'] for r in rows),additional=rows)
    require_equal(info['games'],13920,'parity matrix')
    write(out/'checks.json',info)
    if src:require_equal(info,load(src/'checks.json'),'transfer build')
    return info

def verify(out,project=None,stop=None):
    if project:
        z=load(project/'permitted.json');require_equal(z['new'],sources(project),'compiled source')
        content=(ROOT/'logs'/(project.name+'-build.log')).read_text(encoding='utf8',errors='replace')
        w,e=map(int,re.search(r'STUDY_BUILD_OK warnings=(\d+) errors=(\d+)',content).groups())
        need(e==0,'compilation')
        z.update(log=sha(ROOT/'logs'/(project.name+'-build.log')),warnings=w,errors=e,
                 shader_lines=content.count('Shader warning'),binary=sha(TRANSFER))
        write(out/'change.json',z)
        blocked=stop/'b01-s17-2081200/v9e'
        write(out/'stopped.json',failed(blocked))
        err=ROOT/'logs/t3-nx.log'
        need('ArgumentException: closed loop: outside phase three blocks' in err.read_text(encoding='utf8'),'failed launch')
        (out/'stop.txt').write_text('\n'.join(r.rstrip() for r in err.read_text(encoding='utf8').splitlines()
                        if 'ArgumentException:' in r or 'at Lab.Study.Series' in r)+'\n',encoding='utf8')
        check_change(out)
        archive(out,PROOF);archive(out/'past',PROOF/'past')
        for j in range(9):small(out/f'past/t{j}',PROOF/f'past/t{j}',True)
        for j in range(7):small(out/f'new{j}',PROOF/f'new{j}',True)
        archive(blocked,PROOF/'stopped');archive(blocked/'original',PROOF/'stopped/original')
    else:
        z=load(PROOF/'change.json')
        require_equal([k for k in z['old'] if z['old'][k]!=z['new'][k]],['Assets/Lab/Study.cs'],'single source')
        require_equal((z['before'],z['after'],z['errors']),(BEFORE,AFTER,0),'change')
        require_equal(failed(PROOF/'stopped'),load(PROOF/'stopped.json'),'primers')
        check_change(out,PROOF)
    print('verified 13920 unchanged, 0 blocked games',flush=True)

if __name__=='__main__' and len(sys.argv)>2:
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--review',action='store_true')
    p.add_argument('--project',type=Path);p.add_argument('--stopped',type=Path)
    a=p.parse_args();verify(fresh(a.out),a.project,a.stopped)
