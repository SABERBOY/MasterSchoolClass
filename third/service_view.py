"""Export linked measurements of the five-question service and actual game deliveries."""
from argparse import ArgumentParser
import re,base64,gzip
from arrival_view import GAME,QUESTION,FLAGS,PATH,gather,values
from fan_report import COMPARISONS,NAMES,WALL,waits
from lab3 import D,ROOT,need,records,load,grouped,require_equal
from traces3 import STATIC,dump,compact,encoded

def checks(games,rows):
    # The browser recomputes these totals after every filter. Keep exact reference rows for cross-checks.
    fields="n delivered first ended rejected executed over500 tokens calls five_overlap".split()
    markers="p50 p95 p99 maximum".split()
    ref={}
    for r in records(WALL/'derived','routes'):
        arm=r['kind'];category=r['category']
        ev=[q for q in rows if q['kind']==arm and (category=='all' or q['source']==category)]
        match=[{k:(int(x[k]) if k in ('receive','snap','executed','tokens','invocations','overlap')
                    else float(x[k]) if k.endswith('_ms') else x[k])
                for k in 'receive snap resolution executed elapsed_rpc_ms model_ms tokens invocations overlap'.split()}
               for x in ev]
        got=waits(match)
        for k in fields+markers:
            if got[k] is None:need(not r[k],k)
            else:require_equal(got[k],float(r[k]),'reference '+k)
        ref[arm+'-'+category]={k:got[k] for k in fields+markers}
    need(len(ref)==12,'four series, three routes')
    for k in NAMES:
        selected=[g[0] for (label,_),g in games.items() if label==k]
        need(len(selected)==96,'all games')
        require_equal(sum(int(g['issued']) for g in selected),ref[k+'-all']['n'],'game total')
    return ref

def dataset():
    d=WALL/'derived'
    games,rows=gather(WALL)
    ref=checks(games,rows)
    effects=[dict(pair=x['label']+'-'+x['ref'],metric=x['field'],
                   **{k:float(x[k]) if x[k] else None for k in ('difference','low','high','below','above','equal','missing')})
             for x in records(d,'effects')]
    pairs=['-'.join(z) for z in COMPARISONS]
    fixed={}
    for x in records(D/'R2/derived','groups'):
        k=x['server']+x['mode'][0].upper()
        fixed[k]={f:float(x[f]) for f in 'n mean_ms ms50 ms95 ms99 tokens generations changed_scores changed_fusion'.split()}
    require_equal(set(NAMES),set(fixed),'endpoint contrasts')
    shared=grouped(list(records(d,'common')),['kind','episode'])
    catalog={(v['kind'],v['episode']):v for v in records(d,'paths')}
    episodes=sorted((ep for label,ep in games if label==NAMES[0]),key=lambda ep:tuple(
        int(games[NAMES[0],ep][0][k]) if k!='opponent' else games[NAMES[0],ep][0][k] for k in ['scene','seed','opponent']))
    questions=QUESTION+['overlap']
    data=[]
    for ep in episodes:
        g=games[NAMES[0],ep][0]
        info=[ep,int(g['scene']),int(g['seed']),g['opponent']]
        arms={}
        for k in NAMES:
            a,ev,steps=games[k,ep]
            require_equal([a['episode'],int(a['scene']),int(a['seed']),a['opponent']],info,'matched scene')
            arms[k]=[values(a,GAME),[values(x,questions) for x in ev]]
        contrasts={}
        for pair in pairs:
            new,base=pair.split('-')
            match=catalog.pop((pair,ep))
            obs=shared.pop((pair,ep))
            require_equal(len(obs),int(match['common']),'same prefix')
            a,b=games[base,ep],games[new,ep]
            for index,(game,ev,steps) in enumerate((a,b)):
                require_equal(game['result'],match[['old','new'][index]],'outcome')
                for j,h in enumerate(obs):
                    require_equal([h['id'],h['snap'],h[['tag','repeated'][index]],h[['received','repeated_received'][index]]],
                                  [ev[j][f] for f in ('id','snap','tag','receive')],'common-history timing')
                    if h['delivery_changed']=='1' or h['selection_changed']=='1':
                        need(j==len(obs)-1,'do not match beyond divergence')
            first=next((t for t in a[2] if t in b[2] and a[2][t][2]!=b[2][t][2]),-1)
            require_equal(first,int(match['action']),'first different member actions')
            contrasts[pair]=[values(match,PATH),[values(v,FLAGS) for v in obs],a[2].get(first),b[2].get(first)]
        data.append([*info,arms,contrasts])
    need(len(data)==96 and not shared and not catalog,'all 384 matched paths')
    need(len(rows)==load(d/'summary.json')['requests'],'all events')
    # Retain the original five numerical values and re-ranked scores at each first divergence.
    focused={}
    for key,part in grouped(list(records(D/'fan_cases','values')),['contrast','episode']).items():
        p,ep=key
        sets=grouped(part,['method'])
        new,old=p.split('-')
        left,right=sets[old,],sets[new,]
        need(len(left)==len(right)==5,'five questions both sides')
        details=[]
        for a,b in zip(left,right):
            require_equal((a['candidate'],a['id']),(b['candidate'],b['id']),'scored candidates')
            details.append([a['candidate'],*[item for r in [a,b] for item in (r['answer'],float(r['value']),float(r['rank']),r['chosen']=='True')]])
        focused[p+'/'+ep]=dict(which=int(left[0]['id']),details=details)
    cut=[v for v in records(D/'fan_cases','unused') if v['resolution']=='ended']
    need(len(cut)==sum(int(row['ended']) for row in records(d,'routes') if row['category']=='all'),'terminal requests')
    need(all(int(v['remaining'])==5 for v in cut),'trial-specific last boundary')
    need(len(focused)==sum(bool(v['selection_changed']=='1' or v['delivery_changed']=='1') for v in records(d,'common')),'all differences')
    print('R3 viewer',len(data),'starts',len(games),'games',len(rows),'requests',len(effects),'contrasts',len(focused),'cases')
    return dict(methods=NAMES,pairs=pairs,game=GAME,question=questions,path=PATH,flag=FLAGS,
                data=data,effects=effects,fixed=fixed,ref=ref,focused=focused)

def html(payload,back):
    shell=(STATIC/'service.shell.html').read_text(encoding='utf8')
    css='\n'.join((STATIC/name).read_text(encoding='utf8') for name in ['index.css','arrival.css','service.css'])
    js=(STATIC/'service.js').read_text(encoding='utf8')
    return shell.replace('/*STYLE*/',css).replace('/*LOGIC*/',js).replace('/*DATA*/',payload).replace('href="index.html"',f'href="{back}"')

def render(check):
    payload=dataset()
    for p,back in ((STATIC/'service.html','index.html'),(ROOT/'output/NPC-Phase3-Service.html','NPC-Phase3.html')):
        if check:
            page=p.read_text(encoding='utf8')
            text=re.search(r'const packed="([a-zA-Z0-9+/=]+)";',page).group(1)
            need(gzip.decompress(base64.b64decode(text))==compact(payload).encode() and html(text,back)==page,'reader consistency')
        else:dump(p,html(encoded(payload),back))

if __name__=='__main__':
    a=ArgumentParser();a.add_argument('--check',action='store_true')
    render(a.parse_args().check)
