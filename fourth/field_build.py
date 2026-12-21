"""C5. Extend only the trial registry in a disposable project. Validate legacy behavior unchanged."""
from field_design import *
from atlas_build import project,sources,build,mapblock
import atlas_check

def prepare():
    extra=register5()
    require_equal(load(FIELD_IN/'plan.json')['layout'],normhash(FIELD_IN/'coords.csv'),'precommitted sites')
    rows=list(records(FIELD_IN,'coords'))
    require_equal(len(rows),600,'site rows')
    keys=set()
    for r in rows:
        k=r['profile'];j=int(r['site'])
        require_equal([float(r['x']),float(r['y'])],sites(k)[j].tolist(),'compiled location')
        require_equal((int(r['capacity']),int(r['damage'])),(resources(k)[0][j],resources(k)[1]),'compiled conditions')
        keys.add((k,j))
    require_equal(keys,set(product(extra,range(6))),'all profile points')

def check_sources(proj):
    old=load(RECEIPT4/'build.json')['sources']
    new=sources(proj)
    require_equal(set(old),set(new),'same source files')
    require_equal([k for k in old if new[k]!=old[k]],['Study.cs'],'only registry location')
    seq=mapblock()
    require_equal(seq.count('case "'),106,'old specials and new fields')
    need(seq in (proj/'Assets/Lab/Study.cs').read_text(encoding='utf8'),'literal registry')
    # Remove just the additional cases, and prove the rest matches the validated Atlas.
    cut=seq.index('case "' + fieldkeys(0)[0] + '"')
    earlier=seq[:cut]+seq[seq.index('default:return false;'):]
    expect=bind(mapblock,NEW={k:x for k,x in NEW.items() if k in MAPS4})()
    require_equal(earlier,expect,'unaltered earlier cases')
    text=(proj/'Assets/Lab/Study.cs').read_text(encoding='utf8')
    clean=proj.parent/(proj.name+'-control.cs')
    clean.write_text(text.replace(seq,earlier),encoding='utf8')
    require_equal(normhash(clean),old['Study.cs'],'no other change to Study.cs')

def verify(out,proj,keep):
    if proj:check_sources(proj)
    old=atlas_check.RECEIPT4
    try:
        # parity() reads its destination in a nested worker. Use only the C5 receipt in this process.
        atlas_check.RECEIPT4=FIELD_BUILD
        atlas_check.report(out,proj,FIELD_EXE,keep)
    finally:atlas_check.RECEIPT4=old
    check_sources(out/'source-check')
    require_equal(normhash(out/'maps.csv'),normhash(RECEIPT4/'maps.csv'),'C0-C3 map list')
    need(load(FIELD_BUILD/'build.json')['assembly']!=load(RECEIPT4/'build.json')['assembly'],'independent player')
    print('VERIFIED field player',now(),flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('action',choices=['source','build','verify']);p.add_argument('path',type=Path)
    p.add_argument('--project',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args();prepare()
    if a.action=='verify':verify(fresh(a.path),a.project,a.keep)
    else:
        game=project(a.path.resolve())
        check_sources(game)
        print('SOURCE PASS',len(NEW),len(sources(game)),now(),flush=True)
        if a.action=='build':build(game,FIELD_EXE)
