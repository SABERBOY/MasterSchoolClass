"""Confirm old worlds, replayed model stacks and real interventions before using new geometry."""
from atlas_build import *
from transfer import check_change
from deposit import small
import re

def parity(out,live,player=ATLAS):
    prior=P/'A4'
    def run(s):
        name='forks/s'+str(s);r=prior/name
        dest=(out if live else RECEIPT4)/name
        if live:
            spec=out/f'input-{s}.csv'
            with raw(r/'specs.csv') as src,spec.open('x',encoding='utf8',newline='') as f:
                shutil.copyfileobj(src,f)
            require_equal(normhash(spec),normhash(r/'specs.csv'),'unchanged fork inputs')
            play(dest,'forks',1023000,64,s,binary=player,wire='shared',lease=25,branches=spec.resolve())
            write(dest/'identical.json',compare(r/'first',dest,['branches','endings']))
        meta=player_meta(dest,'forks',s,1023000,64)
        proof=load(dest/'identical.json')
        require_equal(proof,load(r/'verified.json'),'old duplicate')
        for k in ('branches','endings'):require_equal(normhash(r/'first'/(k+'.csv')),proof[k],'legacy '+k)
        n=sum(1 for _ in records(r,'specs'))
        return dict(seed=s,cases=n,forks=n*6,assembly=meta['assembly'],tables=proof)
    cases=threads(run)
    require_equal(sum(x['forks'] for x in cases),73980,'full A4')
    return cases

def report(out,proj=None,player=ATLAS,keep=False):
    live=proj is not None
    if live:
        txt=ROOT/'logs'/(proj.name+'-build.log')
        data=txt.read_text(encoding='utf8',errors='replace')
        w,e=map(int,re.search(r'STUDY_BUILD_OK warnings=(\d+) errors=(\d+)',data).groups())
        need(e==0 and 'error CS' not in data,'no compile error')
        receipt=dict(warnings=w,errors=e,shader_lines=data.count('Shader warning'),log=sha(txt),
          exe=sha(player),assembly=sha(player.parent/(player.stem+'_Data/Managed/Assembly-CSharp.dll')),sources=sources(proj))
        replica=project(out/'source-check')
        require_equal(receipt['sources'],sources(replica),'exact isolated reconstruction')
    else:
        receipt=load(RECEIPT4/'build.json')
        require_equal(receipt['errors'],0,'compiled successfully')
        require_equal(receipt['sources'],sources(project(out/'source-check')),'regenerate all C# sources')
    table(out/'maps.csv',catalog())
    write(out/'build.json',receipt)
    info=bind(check_change,TRANSFER=player)(out,None if live else RECEIPT4)
    require_equal(info['assembly'],receipt['assembly'],'assembly in every run')
    outcomes=parity(out,live,player)
    require_equal({e['assembly'] for e in outcomes},{info['assembly']},'fork assembly')
    write(out/'forks.json',outcomes)
    if keep:
        need(live and not RECEIPT4.exists(),'live only')
        for f in ('build.json','checks.json','maps.csv','forks.json','past/checks.json'):
            p=RECEIPT4/f;p.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(out/f,p)
        for name in [*('past/t'+str(i) for i in range(9)),*('new'+str(i) for i in range(7)),*('forks/s'+str(s) for s in SEEDS)]:
            small(out/name,RECEIPT4/name,True)
    else:
        for f in ('build.json','checks.json','maps.csv','forks.json','past/checks.json'):
            require_equal(normhash(out/f),normhash(RECEIPT4/f),'reference '+f)
    print('COMPLETE unchanged',info['games'],'games',sum(z['forks'] for z in outcomes),'forks',
          receipt['warnings'],'warnings',receipt['shader_lines'],'shader warnings',now(),flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--project',type=Path)
    p.add_argument('--player',type=Path,default=ATLAS);p.add_argument('--keep',action='store_true')
    a=p.parse_args();report(fresh(a.out),a.project,a.player.resolve(),a.keep)
