"""C7. Same frozen policies and map gate as C3. Only the question changes."""
from geo_policy import *

ADDED=('MapF','GuardMapF')
MATCH=dict(zip(ADDED,(F0,'GuardF')))
REVEAL=ROOT/'build/reveal/Reveal.exe'
VISIBLE=P/'atlas_visible'

def supplement(q,resources=True,position=True):
    if q['episode']=='hardware' or not (resources or position):return ''
    need(all(type(q.get(k))==int for k in EXTRA),'map observation')
    g,c,n,b,r,t,d=[q[k] for k in EXTRA]
    need((n>0)==(c>0)==(q['pad_distance']>=0) and 0<=g<=100,'consistent cover')
    need((n>0 and d>=0) or (c,n,b,r,t,d)==(0,0,0,0,0,-1),'location when active')
    a=f' Cover reduces damage by {g}%. Active pads: {n}. Nearest pad charges: {c}. Sheltered players: Blue {b}, Red {r}.'
    location=(f' Nearest pad projection toward Red from Blue: {t/10:+.1f}. Distance from that pad to arena center: {d/10:.1f}.'
              if n else ' No active pad location.')
    return (a if resources else '')+(location if position else '')

def simplified(x):
    """Recheck all five additions, then pass a copy to the unchanged legacy prompt checks."""
    q=x['query'];suffix=supplement(q)
    if not suffix or x['reply']['source']!='Fusion':return x
    wire=x['wire']
    need(len(wire)==5,'all five payloads')
    def base(w):
        sys,user=w['messages']
        need(sys['role']=='system' and user['role']=='user' and user['content'].endswith(suffix),'unexpected map fields')
        return dict(w,messages=[sys,dict(user,content=user['content'][:-len(suffix)])])
    return dict(x,wire=[base(w) for w in wire])

def payloads(cases):
    rows=[dict(Q=dict(episode='hardware'),Add='')]
    for i,case in enumerate(cases):
        x=case['obs'];a=case['cover']
        q=dict(episode=f'synthetic{i}',blue_hp=int(x[0]),red_hp=int(x[1]),blue_alive=int(x[2]),red_alive=int(x[3]),
               distance=x[4],pad_distance=x[5],history=i%3!=0,hp_swing=int(x[6]),closing=x[7],
               **dict(zip(EXTRA,map(int,a))))
        rows.append(dict(Q=q,Add=supplement(q)))
    need(any('No active pad' in r['Add'] for r in rows),'empty geometry')
    return rows

def visible_sources(src):
    go_sources(src)
    files=['disclose.go','disclose_test.go']
    for f in files:shutil.copyfile(W/'go'/f,src/f)
    point='system, user := probeText(q, v, i)'
    edit(src/'probe.go',[(point,point+'\n\tuser += spatialText(q, v)')])
    subprocess.run([str(GO),'fmt','probe.go',*files],cwd=src,env=goenv(),check=True)

def same_models():
    z=policies(tuple(MATCH.values()),'selected')
    for k,m in z.items():
        require_equal(m,load(DEPLOY/(k+'.json')),'same selected estimator')
        require_equal(normhash(DEPLOY/(k+'.json')),load(DEPLOY/'receipt.json')['programs'][k],'original checksum')
    return {k:z[v] for k,v in MATCH.items()}

def build_sidecar(out,models,cases,examples_text,exe):
    src=out/'src';visible_sources(src)
    test=out/'scratch'/'atlas.json';test.parent.mkdir()
    write(test,dict(programs=[str((out/(k+'.json')).resolve()) for k in models],cases=cases))
    wire=test.parent/'strings.json'
    write(wire,examples_text)
    compile_go(src,exe,RECEIPT/'tests.json',dict(ATLAS_TESTS=str(test.resolve()),WORD_TESTS=str(wire.resolve())))
    return dict(binary=sha(exe),files={p.name:normhash(p) for p in sorted(src.glob('*.go'))})

def preflight(out):
    # No qualification outcome or actual deployment parameters are needed to test the wire.
    m=base_programs(False)
    models={k:dict(kind='Fusion',guard=('Strong' if j else ''),backend=('hybrid' if j else 'calibrated'),**m)
           for j,k in enumerate(ADDED)}
    for k,v in models.items():write(out/(k+'.json'),v)
    cases=examples(out,models)
    meta=build_sidecar(out,models,cases,payloads(cases),ROOT/'build'/out.name/'Reveal.exe')
    write(out/'check.json',meta)
    print('TESTED',len(cases),meta['binary'],now(),flush=True)

def freeze_visible(out,keep,offline):
    models=same_models()
    for k,v in models.items():write(out/(k+'.json'),v)
    cases=examples(out,models);words=payloads(cases)
    write(out/'words.json',words)
    versions={k:normhash(out/(k+'.json')) for k in models}
    for k,v in versions.items():require_equal(v,load(DEPLOY/'receipt.json')['programs'][MATCH[k]],'unaltered estimator')
    meta=dict(phase='disclosed',programs=versions,assembly=assembly4(),n=len(cases)*len(models),
              fixture=normhash(out/'fixture.json'),strings=normhash(out/'words.json'),
              base=normhash(DEPLOY/'receipt.json'),qualifier=normhash(SELECTION))
    if offline:
        receipt=load(VISIBLE/'receipt.json')
        meta.update(binary=receipt['binary'],files=receipt['files'])
    else:
        meta.update(build_sidecar(out,models,cases,words,REVEAL))
    write(out/'receipt.json',meta)
    if keep:
        need(not offline,'tested build')
        archive(out,VISIBLE)
    else:equivalent(out,VISIBLE)
    print('FROZEN',meta['phase'],meta['n'],meta['binary'],now(),flush=True)

class Disclosure(Geo):
    def __init__(self,stage='C7',port=18551):
        require_equal(stage,'C7','only disclosed questions')
        Policy.__init__(self,VISIBLE,REVEAL,load(VISIBLE/'receipt.json'),port)
        self.stage=stage;self.models=same_models();self.modes={k:m['backend'] for k,m in self.models.items()}
        require_equal(self.receipt['base'],normhash(DEPLOY/'receipt.json'),'registered comparator')
        for k,m in self.models.items():
            require_equal(m,load(self.path(k)),'unaltered deployment')
            require_equal(normhash(self.path(k)),self.receipt['programs'][k],'deployment hash')
    def __call__(self,x,z,j):
        super().__call__(simplified(x),z,j)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path)
    p.add_argument('--keep',action='store_true');p.add_argument('--offline',action='store_true')
    p.add_argument('--preflight',action='store_true')
    a=p.parse_args()
    if a.preflight:
        need(not a.keep and not a.offline,'isolated build test')
        preflight(fresh(a.out))
    else:freeze_visible(fresh(a.out),a.keep,a.offline)
