"""Portable, auditable comparison of actual 6-way interventions on identical prefixes."""
from traces3 import compact,encoded,dump,STATIC
from lab3 import *
from history3 import OBS,SCORES,ACT,pick,predict,unseen_index
from ablate import WithControls,FREE,equal_method
from k_collect import location
from potential import utility
from operator import itemgetter

def worlds(src,rows,host,dev):
    bins=defaultdict(list)
    for r in rows:bins[r['block']].append(r)
    seen=set()
    for t in load(src/'schedule.json'):
        if t['block'] not in bins or t['kind']!=host:continue
        p=src/location(t)/'original'
        tr=Trace(p);steps=dict(seq(p,'steps'))
        for r in bins[t['block']]:
            ep=r['episode'];tick=int(r['tick']);z=steps[ep][tick//5]
            i=int(z['pre']);require_equal(r['hash'],tr.trace[i],'world')
            require_equal(z['actions'],r['actions'],'action')
            need((ep,r['id']) not in seen,'duplicate decision')
            seen.add((ep,r['id']))
            r['world']=[[e for j in range(10) for e in (round(float(tr.xy[i,j,0]),2),round(float(tr.xy[i,j,1]),2),
                             round(float(tr.hp[i,j]),2))],tr.pads[i].tolist()]
            r['emergency']=z['emergency'];r['local']=z['tag']
            r['arrival']=[round(float(tr.blue[i]),1),round(float(tr.red[i]),1),round(float(tr.gap[i]),1),
                          round(float(tr.ctrl[i]),1)]
    require_equal(len(seen),len(rows),'displayable worlds')

def endings(folders,rows):
    want={x['case_id']:x for x in rows}
    for s in SEEDS:
        p=folders/f's{s}/first'
        for a,b in itertools.zip_longest(records(p,'branches'),records(p,'endings')):
            k=a['case_id']
            if k not in want:continue
            r=want[k];t=a['tag'];j=ACT.index(t)
            outcomes=r.setdefault('outcomes',[])
            need(len(outcomes)==j and k==b['case_id'] and t==b['tag'] and a['hash']==r['hash'],'branches')
            win=int(b['result'])==1;score=float(b['final_score'])
            require_equal((int(r['win_'+t]),float(r['short_'+t]),float(r['final_'+t]),float(r['u_'+t])),
                   (int(win),float(a['score']),score,utility(win,score)),'endpoint')
            outcomes.append([a['actions'],int(a['elapsed']),float(a['score']),score,int(b['result']),int(b['ticks']),
                             float(r['u_'+t]),int(b['own_alive']),int(b['enemy_alive'])])
            if j==5:
                actual=ACT.index(r['tag']) if r['admission']=='accepted' else 5
                require_equal(r['actions'],outcomes[actual][0],'factual')
                del want[k]
    need(not want,'missing outcomes')

def data(src,host,dev):
    path=D/('N0' if dev else 'N2h')
    rows=[r for r in records(path/'derived','potential') if r['split']==('check' if dev else host) and r['usable']=='1']
    worlds(src,rows,host,dev);endings(path/'forks',rows)
    seen=unseen_index(D/'N0/derived')
    x=np.asarray([[float(r[f]) for f in OBS] for r in rows]);p=np.asarray([[float(r[f]) for f in SCORES] for r in rows])
    agent=WithControls();keys=['Fusion','State',FREE,equal_method('Fusion')]
    v={k:predict(agent.frozen(k),x,p) for k in keys}
    k0='check' if dev else host
    actions={k:pick(v[k]) for k in keys};actions['v9e']=p.argmax(axis=1)
    if dev:
        truth={r['case_id']:r for r in records(D/'N1a/check','cases')}
        cols=('Fusion','v9e','State')
    else:
        truth=defaultdict(dict)
        for a in records(path/'derived','losses'):
            if a['host']==host:truth[a['case_id']][a['label']]=a['chosen']
        cols=(*keys,'v9e')
    out=[]
    for i,r in enumerate(rows):
        z={k:int(a[i]) for k,a in actions.items()}
        z['Push']=1;z['Rule']=ACT.index(r['snap_rule'])
        require_equal(ACT[z[host]],r['tag'],'reproduced choice')
        for c in cols:require_equal(ACT[z[c]],truth[r['case_id']][c],'predictions')
        out.append(dict(uid=r['case_id'],ep=r['episode'],scene=int(r['scene']),id=int(r['id']),seed=int(r['seed']),
               opp=r['opponent'],lag=int(r['lag']),tick=int(r['tick']),snap=int(r['snap']),
               q=x[i].tolist(),raw=p[i].tolist(),fit=v['Fusion'][i].tolist(),sel=z,seen=int(r['prompt_key'] in seen),
               gate=r['admission'],actual=ACT.index(r['local']),ruleAt=ACT.index(r['delivery_rule']),
               micro=int(r['micro']),emergency=r['emergency'],
               h=r['hash'],arr=r['arrival'],w=r['world'],y=r['outcomes']))
    need(len(out)==len(truth),'case coverage')
    print('rendered',k0,len(out),'timed decisions',len({x['ep'] for x in out}),'games',flush=True)
    return out

def render(out,preview=False):
    if out!=STATIC:out=fresh(out)
    for f in ('decision.css','decision.js'):
        if out!=STATIC:shutil.copyfile(STATIC/f,out/f)
    # The same board renderer is used in both evidence viewers.
    gate=(STATIC/'gate.js').read_text(encoding='utf8')
    board=gate[gate.index('function board('):gate.index('function draw(')]
    specs=[] if preview else [('原五问历史 · N2','v9e',False),('融合历史 · N2','Fusion',False)]
    specs.append(('开发检查 · N1a','v9e',True))
    files=[]
    for j,(label,host,dev) in enumerate(specs):
        rows=data(D/('N0' if dev else 'N2'),host,dev)
        meta=dict(title=label,host=host,n=len(rows),dev=dev,blob=encoded(rows))
        name='decision-'+str(j+1)+'.js'
        dump(out/name,'window.NROWS.push('+compact(meta)+');\n');files.append(name)
    shell=(STATIC/'decision.shell.html').read_text(encoding='utf8')
    html=shell.replace('<!--MAP-->',board).replace('<!--DATA-->','\n'.join(f'<script src="{f}"></script>' for f in files))
    dump(out/'decision.html',html)
    for f in files+['decision.js']:
        html=html.replace(f'<script src="{f}"></script>','<script>'+(out/f).read_text(encoding='utf8')+'</script>')
    html=html.replace('<link rel="stylesheet" href="decision.css">','<style>'+(out/'decision.css').read_text(encoding='utf8')+'</style>')
    dump(ROOT/'output/NPC-Phase3-Decision.html' if out==STATIC else out/'single.html',html)
if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--preview',action='store_true');a=p.parse_args()
    need(not a.preview or a.out.resolve()!=STATIC,'preview is temporary')
    render(a.out.resolve(),a.preview)
