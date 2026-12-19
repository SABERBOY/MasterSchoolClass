"""A new controlled/wall player accepts explicitly named gRPC response types."""
from build3 import *
from build_prime import prime_source
from online import replay_batch,FILES
from deposit import small
DECISION=ROOT/'build/decision/Decision.exe'

def decision_project(folder):
    project=prepare(folder)
    other=prime_source(folder.with_name(folder.name+'WallHook'))
    lab=project/'Assets/Lab'
    for f in ('LabEntry.cs','Wall.cs','Startup.cs'):
        shutil.copyfile(other/'Assets/Lab'/f,lab/f)
    edit(lab/'Study.cs',[
        ('readonly Loopback rpc;','readonly Loopback rpc;\n        readonly string requiredBackend;'),
        ('shared=Arg("wire")=="shared";','''shared=Arg("wire")=="shared";
            requiredBackend=Arg("backend","vllm");
            if(requiredBackend!="vllm" && requiredBackend!="calibrated" && requiredBackend!="local" && requiredBackend!="hybrid")
                throw new InvalidDataException("backend not registered");'''),
        ('r.backend!="vllm"','r.backend!=requiredBackend')])
    edit(lab/'Wall.cs',[
        ('new StudyGate("Watch",true)','new StudyGate("Shield",true)'),
        ('_Model_Watch_-1','_Model_Shield_-1'),
        ('p16d90,Model,Watch,-1','p16d90,Model,Shield,-1'),
        ('r.backend!="vllm"','r.backend!=io.requiredBackend')])
    edit(lab/'Startup.cs',[('new StudyGate("Watch",true)','new StudyGate("Shield",true)')])
    for f in ('StudyGate.cs','ThirdGate.cs','World.cs','Actor.cs','Safety.cs','Gate.cs','NetworkPilot.cs'):
        prior=ROOT/'tmp/ThirdM1/Assets/Lab'/f
        if prior.is_file():require_equal(normhash(lab/f),normhash(prior),'unaltered controlled runtime')
    return project

def checks(out,reference=None,binary=DECISION):
    studies=[D/'M1a'/f's{s}' for s in SEEDS]+[D/'M1b'/f'b{j:02d}-s{s}-1010100'/k for j,s in enumerate(SEEDS,1) for k in MAPS]
    rows=[];assembly=set()
    for folder in studies:
        path=out/f't{len(rows)}'
        z=load(folder/'plan.json');n=z['n']*len(z['selectors'])*len(z['profiles'])*len(z['arms'])*len(z['lags'])*4
        if reference:proof=reference/path.name
        else:
            if z['kind']=='script':
                from online import settings
                play(path,'run',z['start'],z['n'],z['seed'],wire='shared',binary=binary,**settings(z))
                write(path/'identical.json',compare(folder/'original',path,FILES))
            else:replay_batch(folder,path,binary=binary)
            proof=path
        assembly.add(player_meta(proof,'run',z['seed'],z['start'],z['n'])['assembly'])
        recorded=load(proof/'identical.json')
        require_equal(recorded,load(folder/'replay/identical.json'),'unchanged')
        require_equal(recorded,{f:normhash(folder/'original'/(f+'.csv')) for f in FILES},'record')
        rows.append(dict(source=folder.relative_to(D).as_posix(),games=n,kind=z['kind'],hashes=recorded))
    need(len(assembly)==1 and sum(x['games'] for x in rows)==13536,'parity')
    result=dict(assembly=assembly.pop(),games=13536,unchanged=rows)
    write(out/'checks.json',result)
    if reference:require_equal(result,load(reference/'checks.json'),'archive')
    print('DECISION OK',result['assembly'],result['games'],flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('project',type=Path);p.add_argument('--check',action='store_true');p.add_argument('--source',type=Path)
    p.add_argument('--output',type=Path,default=DECISION);p.add_argument('--prepare-only',action='store_true');p.add_argument('--keep',action='store_true')
    a=p.parse_args()
    if a.check:
        out=fresh(a.project);checks(out,a.source)
        if a.keep:
            archive(out,D/'routing')
            for s in sorted(out.glob('t*')):
                if s.is_dir():small(s,D/'routing'/s.name,True)
    else:
        proj=decision_project(a.project)
        if not a.prepare_only:build(proj,a.output.resolve())
