"""Export real matched M games, compressed per batch for file://, without external services."""
from lab3 import *
from k_collect import location
from pathways import pathways
import base64

STATIC=ROOT/'phase3'
def compact(x):
    return json.dumps(x,separators=(',',':'),ensure_ascii=False,allow_nan=False)

def dump(dst,s):
    dst.parent.mkdir(exist_ok=True,parents=True)
    dst.write_text(s,encoding='utf8',newline='\n')

def encoded(x):
    return base64.b64encode(gzip.compress(compact(x).encode(),compresslevel=7,mtime=0)).decode('ascii')

def frames(p,allowed):
    u=p/'original';tr=Trace(u)
    lookup={};data={}
    with raw(p/'rpc.jsonl') as f:
        for j,l in enumerate(f):
            if j<2:continue
            event=json.loads(l);q=event['query'];r=event['reply']
            lookup[q['episode'],q['request_id']]=(r['prompt_tokens']+r['completion_tokens'],
                  round(r['inference_ms'],2),[round(t['value'],3) for t in r['probes']])
    c1,c2=seq(u,'calls'),seq(u,'steps')
    states={}
    for game in records(u,'games'):
        ep=game['episode'];k,tickets=next(c1);k2,steps=next(c2)
        need(k==k2==ep,'game')
        if ep not in allowed:continue
        def state(z):
            i=int(z);v=str(i)
            if v not in states:
                pawns=[item for k in range(10) for item in (round(float(tr.xy[i,k,0]),2),
                        round(float(tr.xy[i,k,1]),2),round(float(tr.hp[i,k]),1))]
                states[v]=[pawns,tr.pads[i].tolist(),round(float(tr.ctrl[i]),2),tr.trace[i],
                           round(float(tr.blue[i]),1),round(float(tr.red[i]),1)]
            return i
        timeline=[[state(r['pre']),r['tag'],r['source'],int(r['owner']),int(r['micro']),r['emergency'],r['actions'],r['mode']] for r in steps]
        last=state(steps[-1]['post'])
        cc=[]
        for z in tickets:
            rowint(z,'id snap receive opportunity activation withdrawn closed')
            a=timeline[z['snap']//5][0]
            v=timeline[z['receive']//5][0] if z['receive']>=0 else None
            cost,ms,scores=lookup[ep,z['id']]
            cc.append(dict(id=z['id'],issue=z['snap'],at=z['receive'],use=z['activation'],check=z['opportunity'],
                   close=z['closed'],withdraw=z['withdrawn'],admit=z['admission'],end=z['resolution'],tag=z['tag'],
                   rule=tr.rule(v,True) if v else '',drift=round(float(tr.drift(a,v)),5) if v else None,
                   tokens=cost,ms=ms,scores=scores))
        data[ep]=dict(result=int(game['result']),steps=timeline,calls=cc,final=last)
    need(set(data)==allowed,'paired games')
    return dict(games=data,states=states)

def reader(out,src,paths,selected,stage='M2',first=False):
    out.mkdir(parents=True,exist_ok=True)
    items=[];keys=set()
    for j,t in enumerate(load(src/'schedule.json')):
        group=[x for x in paths if x['scene'] in range(t['start'],t['start']+t['n']) and x['seed']==t['seed'] and
               x['profile']==t['job'] and x['label'] in (selected,'Core')]
        ids={r[k] for r in group for k in ('episode','reference')}
        payload=frames(src/location(t),ids)
        entry=encoded(payload)
        dump(out/f'block{j:02d}.js',f'window.MBLOCKS[{j}]='+compact(entry)+';\n')
        for x in group:
            a,b=x['episode'],x['reference']
            for k in [a,b]:keys.add(k)
            items.append(dict(block=j,**{k:x[k] for k in ('episode','reference','profile','seed','opponent','scene','lag','label',
                    'result','ref_result','gain','loss','first_admission','first_hold','first_posture','first_action','first_split')}))
        if first:break
    need(len(keys)*2==3*len(items),'all three arms')
    if stage=='M2':need(len(keys)==6912 and len(items)==4608,'no omitted comparisons')
    items.sort(key=lambda r:(r['profile'],r['lag'],r['seed'],r['scene'],r['opponent'],r['label']))
    print('viewer',len(items),'pairs',len(keys),'games',flush=True)
    return dict(stage=stage,candidate=selected,allPairs=items,episodes=len(keys),blocks=j+1)

def export_view(out,preview=False):
    src=ROOT/'runs/t3-m1b' if preview else D/'M2'
    design=load(src/'schedule.json')
    if preview:
        from batch3 import read_batch
        p=design[0]
        g,ev,*_=read_batch(src/location(p),p,True)
        paths=pathways(out/'checks',src,[p],g,ev)
        selected='Shield'
    else:
        paths=list(records(src/'derived','paths'))
        for r in paths:rowint(r,'seed scene lag result ref_result gain loss first_admission first_hold first_posture first_action first_split')
        selected=load(src/'derived/decision.json')['trial']
    meta=reader(out/'blocks',src,paths,selected,'M1b first batch' if preview else 'M2',preview)
    dump(out/'cases.js','window.MBLOCKS=[];\nwindow.MCERT='+compact(meta)+';\n')
    return meta

def parts(folder,meta):
    return [folder/'cases.js',*(folder/f'blocks/block{j:02d}.js' for j in range(meta['blocks']))]

def render(folder,preview=False):
    if preview:folder=fresh(folder)
    meta=export_view(folder,preview)
    publish=folder.resolve()==STATIC
    if not publish:
        for p in ('gate.css','gate.js'):shutil.copyfile(STATIC/p,folder/p)
    scripts='\n'.join('<script src="'+p.relative_to(folder).as_posix()+'"></script>' for p in parts(folder,meta))
    template=(STATIC/'gate.shell.html').read_text(encoding='utf8')
    dump(folder/('gate.html' if publish else 'index.html'),template.replace('<!--BATCHES-->',scripts))
    single=template.replace('<!--BATCHES-->','<script>\n'+'\n'.join(p.read_text(encoding='utf8') for p in parts(folder,meta))+'</script>')
    single=single.replace('<link rel="stylesheet" href="gate.css">','<style>'+ (folder/'gate.css').read_text(encoding='utf8')+'</style>')
    single=single.replace('<script src="gate.js"></script>','<script>'+(folder/'gate.js').read_text(encoding='utf8')+'</script>')
    dump(ROOT/'output/NPC-Phase3-Gate.html' if publish else folder/'single.html',single)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--preview',action='store_true')
    a=p.parse_args();render(a.out,a.preview)
