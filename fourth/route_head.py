"""Two fully frozen heads selected from the current public snapshot. C10 and C11 only."""
from geo_policy import *
from route_layout import LOCAL_ARMS,INDEX

ENTRY=ROOT/'build/chooser/Chooser.exe'
CHOOSER=P/'route_heads'

def arms():
    base=policies(LOCAL_ARMS[:-1],'selected')
    for k,v in base.items():
        require_equal(load(DEPLOY/(k+'.json')),v,'unmodified C3 head')
        require_equal(load(DEPLOY/'receipt.json')['programs'][k],normhash(DEPLOY/(k+'.json')),'C3 model identity')
    # Both heads already exist in the C2/C3 configuration. No new fit.
    base['Route']=dict(base['Resource'],kind='Route')
    require_equal(base['Route']['Plus'],base[S1]['Plus'],'same S+')
    require_equal(base['Route']['Resource'],base['Resource']['Resource'],'same resource')
    return base

def routed(m,x,a,z):
    if m['kind']!='Route':return decisions(m,x,a,z)
    need(m['guard']=='' and m['backend']=='local','fixed split')
    res=(x[:,5]>=0)&(a[:,0]>=20)
    scores=predict(m['Plus'],x,None)
    if res.any():
        scores[res]=raw_fit(full_features(x[res],a[res],'Resource'),m['Resource'])
    return np.where(res,'Resource','Plus').tolist(),scores

def generate(src):
    go_sources(src)
    # Only the isolated copy receives the extra arm. All paths use the original scoring function.
    edit(src/'atlas.go',[
        ('if atlas.Kind == "Spatial" ||', 'if atlas.Kind == "Route" || atlas.Kind == "Spatial" ||'),
        ('margin := 0.', '''if m.Kind == "Route" {
        if o[5] >= 0 && z[0] >= 20 { return "Resource" }
        return "Plus"
    }
    margin := 0.''')])
    subprocess.run([str(GO),'fmt','atlas.go'],cwd=src,env=goenv(),check=True)

def freeze_route(out,keep,offline):
    need(not (keep and offline),'cross-language validation')
    m=arms()
    for k,v in m.items():write(out/(k+'.json'),v)
    cases=examples(out,m,routed)
    frequencies=Counter(r['path'][-1] for r in cases)
    require_equal(set(frequencies),{'Resource','Plus'},'both paths')
    meta=dict(phase='route',frozen=normhash(DEPLOY/'receipt.json'),plan=normhash(INDEX/'plan.json'),
          programs={k:normhash(out/(k+'.json')) for k in m},paths=frequencies,
          n=len(cases)*len(m),fixture=normhash(out/'fixture.json'))
    if offline:
        receipt=load(CHOOSER/'receipt.json')
        meta.update(binary=receipt['binary'],files=receipt['files'])
    else:
        src=out/'src';generate(src)
        test=out/'scratch'/'checks.json';test.parent.mkdir()
        write(test,dict(programs=[str((out/(k+'.json')).resolve()) for k in m],cases=cases))
        compile_go(src,ENTRY,RECEIPT/'tests.json',dict(ATLAS_TESTS=str(test.resolve())))
        meta.update(binary=sha(ENTRY),files={p.name:normhash(p) for p in sorted(src.glob('*.go'))})
        before=load(DEPLOY/'receipt.json')['files']
        require_equal(set(meta['files']),set(before),'matching source files')
        require_equal([k for k in before if before[k]!=meta['files'][k]],['atlas.go'],'only added route selector')
    write(out/'receipt.json',meta)
    if keep:archive(out,CHOOSER)
    else:equivalent(out,CHOOSER)
    print('FROZEN split',meta['n'],dict(frequencies),meta['binary'],now())

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--keep',action='store_true');p.add_argument('--offline',action='store_true')
    x=p.parse_args();freeze_route(fresh(x.out),x.keep,x.offline)
