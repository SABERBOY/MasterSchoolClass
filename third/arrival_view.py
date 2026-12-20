"""PW2 and PW2r. Each observation ends at its first differing delivery. Later events are displayed independently."""
from lab3 import *
from k_collect import location
from delivery3 import summarize_events
from traces3 import STATIC,compact,encoded,dump
import re,base64
RUNS=['PW2','PW2r']
METHODS=['Fusion','Route65','Route58','State']
GAME='ticks result issued executed tokens invocations p99_ai eligible proposal_steps'.split()
PATH='same common delivery_change tick action split gain loss'.split()
QUESTION='id snap tag source receive activation admission resolution elapsed_rpc_ms model_ms tokens invocations'.split()
FLAGS='input_changed scores_changed selection_changed route_changed ranks_changed usage_changed delivery_changed'.split()
def values(x,names):
    return [x[k] if k in ('tag','source','admission','resolution') else float(x[k]) if k.endswith('_ms') or k=='p99_ai' else int(x[k]) for k in names]

def gather(src):
    d=src/'derived'
    calls={};actions=defaultdict(dict)
    for t in load(src/'schedule.json'):
        p=src/location(t)/'original';label=t['kind']
        for c in records(p,'calls'):
            key=label,c['episode'],c['id']
            need(key not in calls,'unique ticket')
            calls[key]=c
        for s in records(p,'steps'):
            row=actions[label,s['episode']]
            tick=int(s['tick'])
            need(tick not in row and tick==len(row)*5,'consecutive decisions')
            row[tick]=[s['tag'],s['source'],s['actions'],int(s['owner'])]
    events=defaultdict(list);qs=[]
    games={}
    for r in records(d,'events'):
        if r['mode']!='original':continue
        key=r['kind'],r['episode']
        c=calls.pop((*key,r['id']))
        for k in ('snap','receive','resolution','admission'):require_equal(c[k],r[k],'timing join')
        r.update(tag=c['tag'],activation=c['activation'])
        require_equal(int(c['activation'])>=0,r['executed']=='1','first activation')
        events[key].append(r);qs.append(r)
    for g in records(d,'games'):
        if g['mode']!='original':continue
        key=g['kind'],g['episode'];need(key not in games,'unique game')
        ev=events.pop(key)
        acts=actions.pop(key)
        need(len(acts)==int(g['decisions']),'decision count')
        for k in ('tokens','invocations','executed'):require_equal(sum(int(x[k]) for x in ev),int(g[k]),'usage')
        require_equal(list(range(1,int(g['issued'])+1)),list(map(lambda x:int(x['id']),ev)),'sequence')
        games[key]=(g,ev,acts)
    need(len(games)==384 and not (calls or actions or events),'every PW2 event')
    return games,qs

def dataset(preview=None):
    orig=D/'PW2';rep=D/'PW2r' if not preview else orig
    summary=rep/'derived' if not preview else preview
    old,first=gather(orig);new,second=gather(rep)
    for r in records(summary,'rounds'):
        evs=first if r['phase']=='PW2' else second
        stats=summarize_events([x for x in evs if x['kind']==r['kind']])
        for k,v in stats.items():
            if v is not None:need(abs(float(r[k])-v)<1e-8,'matching timing '+k)
    common=grouped(list(records(summary,'common')),['kind','episode'])
    data=[]
    for g in records(summary,'paired_paths'):
        key=g['kind'],g['episode']
        both=[old.pop(key),new.pop(key)];shared=common.pop(key)
        require_equal(int(g['common']),len(shared),'common prefix')
        for j,(game,ev,steps) in enumerate(both):
            require_equal((game['scene'],game['seed'],game['opponent'],game['result']),
                          (g['scene'],g['seed'],g['opponent'],g[['old','new'][j]]),'paired identity')
            for i,h in enumerate(shared):
                row=ev[i]
                require_equal((h['id'],h['snap'],h[['tag','repeated'][j]],h[['received','repeated_received'][j]]),
                              (row['id'],row['snap'],row['tag'],row['receive']),'common request')
        a,b=[x[-1] for x in both]
        action=next((t for t in a if t in b and a[t][2]!=b[t][2]),-1)
        require_equal(action,int(g['action']),'first different actions')
        def detail(u):
            game,ev,steps=u
            return [values(game,GAME),[values(x,QUESTION) for x in ev],steps.get(action)]
        data.append([*key,int(g['scene']),int(g['seed']),g['opponent'],values(g,PATH),[values(x,FLAGS) for x in shared],
                     *map(detail,both)])
    need(len(data)==384 and not (old or new or common),'complete pairs')
    data.sort(key=lambda x:(METHODS.index(x[0]),x[2],x[3],x[4]))
    print('matched',len(data),'games per round',len(first),len(second),'requests',sum(len(t[6]) for t in data),'common')
    return dict(arms=METHODS,game=GAME,path=PATH,questions=QUESTION,flags=FLAGS,data=data,preview=bool(preview))

def html(payload,back):
    content=(STATIC/'arrival.shell.html').read_text(encoding='utf8')
    css='\n'.join((STATIC/f).read_text(encoding='utf8') for f in ('index.css','arrival.css'))
    js=(STATIC/'arrival.js').read_text(encoding='utf8')
    return content.replace('/*STYLE*/',css).replace('/*LOGIC*/',js).replace('/*DATA*/',payload).replace('href="index.html"',f'href="{back}"')
def output(test,preview,out):
    payload=dataset(preview)
    if preview:
        dump(fresh(out)/'arrival.html',html(encoded(payload),'index.html'));return
    for p,back in [(STATIC/'arrival.html','index.html'),(ROOT/'output/NPC-Phase3-Arrival.html','NPC-Phase3.html')]:
        if test:
            page=p.read_text(encoding='utf8')
            text=re.search(r'const packed="([a-zA-Z0-9+/=]+)";',page).group(1)
            need(gzip.decompress(base64.b64decode(text))==compact(payload).encode() and html(text,back)==page,'reader consistency')
        else:dump(p,html(encoded(payload),back))
if __name__=='__main__':
    p=ArgumentParser();p.add_argument('--check',action='store_true');p.add_argument('--preview',type=Path)
    p.add_argument('--out',type=Path)
    a=p.parse_args()
    need(bool(a.out)==bool(a.preview) and not (a.check and a.preview),'preview target')
    output(a.check,a.preview,a.out)
