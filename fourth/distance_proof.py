"""Establish how Unity's Vector2.Distance reaches View before JSON rounding."""
from distance_build import *
from playback4 import responses,settings,FILES
from deposit import small
from states import PADS
from wire4 import distances
import re

F=np.float32
def variants(x,y):
    delta=x-y
    a,b=delta.T
    aa,bb=a.astype(float)**2,b.astype(float)**2
    at,bt=(a*a).astype(float),(b*b).astype(float)
    diff=x.astype(float)-y.astype(float)
    return dict(
       f32=np.sqrt(a*a+b*b),
       full=np.sqrt((diff*diff).sum(1)).astype(F),
       single_delta=np.sqrt(aa+bb).astype(F),
       rounded_products=np.sqrt(at+bt).astype(F),
       rounded_sum=np.sqrt((aa+bb).astype(F)),
       final_multiply=np.sqrt(at+bb).astype(F),
       initial_multiply=np.sqrt(aa+bt).astype(F),
       fma_y=np.sqrt((at+bb).astype(F)),
       fma_x=np.sqrt((aa+bt).astype(F)),
       extended_x=np.sqrt(diff[:,0]**2+bb).astype(F),
       extended_y=np.sqrt(aa+diff[:,1]**2).astype(F))

def evaluate(place,folder,t,live,asm):
    if live:
        file=folder.with_name(folder.name+'-replies.csv')
        table(file,responses(place))
        play(folder,'run',t['start'],t['n'],t['seed'],binary=DIST,wire='shared',replies=file.resolve(),**settings(t))
        write(folder/'identical.json',compare(place/'original',folder,FILES))
    require_equal(player_meta(folder,'run',t['seed'],t['start'],t['n'])['assembly'],asm,'instrument')
    proof=load(folder/'identical.json')
    require_equal(proof,load(place/'replay/identical.json'),'unaltered')
    require_equal(proof,{k:normhash(place/'original'/(k+'.csv')) for k in FILES},'original values')
    src=place/'original';tr=Trace(src)
    mat=list(records(folder,'geometry'))
    idx=np.asarray([int(x['sid']) for x in mat])
    v=matrices(mat,['bx','by','rx','ry','gap','pad','blue','red']).astype(F)
    expected=np.column_stack([tr.b[idx],tr.r[idx],tr.blue[idx],tr.red[idx]])
    need(np.array_equal(expected,v[:,[0,1,2,3,6,7]]),'centers and HP')
    need(np.array_equal(idx,np.asarray([int(r['pre']) for r in records(src,'steps')])),'state keys')
    test=variants(tr.b[idx],tr.r[idx])
    pad=variants(PADS[tr.pad[idx]],tr.b[idx])
    need(np.array_equal(v[:,4],distances(tr.b[idx],tr.r[idx])),'unrounded gap')
    need(np.array_equal(v[:,5],np.where(tr.pad[idx]<0,-1,distances(PADS[tr.pad[idx]],tr.b[idx]))),'unrounded pad')
    result=[]
    for name in test:
        a=test[name];b=np.where(tr.pad[idx]<0,-1,pad[name])
        result.append(dict(method=name,points=len(idx),gap_errors=int((a!=v[:,4]).sum()),pad_errors=int((b!=v[:,5]).sum())))
    gaps={int(x['sid']):F(x['gap']) for x in mat}
    steps=dict(seq(src,'steps'));errors=[]
    for x in lines(place/'rpc.jsonl')[2:]:
        q=x['query'];j=q['snapshot_tick']//5;s=steps[q['episode']]
        i,k=[int(s[u]['pre']) for u in (max(0,j-4),j)]
        value=float(F(gaps[i]-gaps[k]));observed=one(value)
        old_value=float(F(tr.gap64[i]-tr.gap64[k]))
        need(abs(q['closing']-observed)<1e-4,'query from actual unrounded distances')
        if abs(one(old_value)-q['closing'])>=1e-4:
            errors.append(dict(episode=q['episode'],request=q['request_id'],tick=q['snapshot_tick'],
              prior=i,now=k,wire=q['closing'],old_prior=float(tr.gap[i]),old_now=float(tr.gap[k]),old_value=old_value,
              actual_prior=float(gaps[i]),actual_now=float(gaps[k]),actual_value=value,recovered=observed))
    return result,errors

def select():
    a=P/'A5a';b=P/'A3a'
    return [(a,t) for t in load(a/'schedule.json')[-10:]]+[(b,t) for t in load(b/'schedule.json')]

def first(path,out):
    t=load(path/'schedule.json')[477]
    require_equal(t['kind'],'OnlyRetreat','incident')
    asm=sha(DIST.parent/'Distance_Data/Managed/Assembly-CSharp.dll')
    result,errors=evaluate(path/location(t),out/'instrument',t,True,asm)
    for r in result:print(r)
    print('INCIDENT',errors)
    table(out/'results.csv',result);table(out/'errors.csv',errors)

def full(out,proj,keep):
    live=proj is not None
    if live:
        log=ROOT/'logs'/(proj.name+'-build.log')
        txt=log.read_text(encoding='utf8',errors='replace')
        w,e=map(int,re.search(r'STUDY_BUILD_OK warnings=(\d+) errors=(\d+)',txt).groups())
        need(e==0 and 'error CS' not in txt,'compilation')
        z=dict(exe=sha(DIST),assembly=sha(DIST.parent/'Distance_Data/Managed/Assembly-CSharp.dll'),log=sha(log),
               errors=e,warnings=w,shader_lines=txt.count('Shader warning'),sources=sources(proj))
    else:z=load(DIST_DOC/'derived/build.json')
    require_equal(z['sources'],sources(assemble(out/'rebuild')),'instrument source')
    def run(pair):
        path,t=pair
        folder=(out if live else DIST_DOC)/'batches'/path.name/location(t)
        r,x=evaluate(path/location(t),folder,t,live,z['assembly'])
        if keep:
            dest=DIST_DOC/'batches'/path.name/location(t)
            small(folder,dest,True)
            compress(folder/'geometry.csv',dest/'geometry.csv.gz')
        return [dict(stage=path.name,block=t['block'],kind=t['kind'],**row) for row in r],x
    methods=[];err=[]
    for r,x in threads(run,select(),3):methods+=r;err+=x
    dest=out/'derived';table(dest/'batches.csv',methods);table(dest/'incident.csv',err)
    aggregate(dest,'distances',methods,lambda v:{k:sum(d[k] for d in v) for k in ('points','gap_errors','pad_errors')},{'':'method'})
    write(dest/'build.json',z)
    if keep:archive(dest,DIST_DOC/'derived')
    equivalent(dest,DIST_DOC/'derived')
    print('COMPLETE',len(select()),len(err),'mismatched old inputs',now())

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--source',type=Path);p.add_argument('--project',type=Path)
    p.add_argument('--keep',action='store_true');a=p.parse_args();out=fresh(a.out)
    if a.source:first(a.source,out)
    else:
        need(not a.keep or a.project,'live proof required')
        full(out,a.project,a.keep)
