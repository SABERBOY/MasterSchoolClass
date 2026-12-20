"""Q. One matched record per starting condition; retain the first divergence of every comparison."""
from joint import comparisons,CHAIN,GATES,KIN
from lab3 import *
from traces3 import STATIC,dump,compact,encoded
import base64,re
NAMES=[a+'-'+b for a in GATES for b in KIN]
PAIRS=comparisons()
PF=D/'panel'
KEYS='profile scene seed opponent lag'.split()
GAME=('result ticks issued delivered executed drift cooldown hard proposal_steps eligible tokens invocations '
      'E1 E2 continued_bad rpc_ms actual_switches rejected_tokens fallback episode block digest').split()
PATHS=('first_tag first_admission first_posture first_action first_split shared_requests different_tags identical '
       'proposal ref_proposal tag ref_tag actions ref_actions source ref_source pre').split()
TEXT='episode block digest'.split()+PATHS[8:]
RATIOS=['win','soft','coverage','tokens_min','rpc_min']
def row(r,names):return [r[k] if k in TEXT else float(r[k]) if k=='rpc_ms' else int(r[k]) for k in names]
def code(r):return tuple(r[k] for k in KEYS)
def public(k):return [k[0],int(k[1]),int(k[2]),k[3],int(k[4])]
def prefix(s):
    # Fixed, first-in-order check. Do not add a second sample to the ledger.
    tables={}
    for name in ('games','events','paths'):
        rows=[x for x in records(s,name) if x['block']=='b01-s17-1021600']
        if name=='paths':
            same=[r for r in rows if r['label'].split('-')[1]==r['ref'].split('-')[1]]
            counts={k:sum(int(r[k]) if k in ['shared_requests','different_tags'] else int(r[k])>=0 for r in same)
                       for k in ['shared_requests','different_tags','first_admission','first_posture','first_action','first_split']}
            require_equal((len(same),counts['different_tags']),(384,0),'gate identity')
        if name=='games':
            usage={k:sum(int(r[k]) for r in rows) for k in ['invocations','issued','tokens','E2','continued_bad']}
        tables[name]=dict(n=len(rows),sha256=hashlib.sha256(compact(sorted(compact(r) for r in rows)).encode()).hexdigest())
    require_equal([x['n'] for x in tables.values()],[768,4803,1632],'initial run sizes')
    return dict(tables=tables,gate=counts,usage=usage)
def pack(s,small):
    games=defaultdict(dict);matches=defaultdict(dict)
    for r in records(s,'games'):
        arm=r['label'];v=games[code(r)]
        need(arm in NAMES and arm not in v,'unique method')
        v[arm]=row(r,GAME)
    for r in records(s,'paths'):
        k=code(r);pair=(r['label'],r['ref']);m=matches[k]
        need(pair in PAIRS and pair not in m and k in games,'unique comparison')
        a,b=[dict(zip(GAME,games[k][x])) for x in pair];trail=row(r,PATHS)
        require_equal((a['episode'],b['episode'],a['result'],b['result'],int(a['digest']==b['digest'])),
            (r['episode'],r['reference'],int(r['result']),int(r['ref_result']),trail[7]),'pairing')
        need((trail[3]<0 or trail[2]>=0) and (trail[4]<0 or trail[3]>=0),'event order')
        m[pair]=trail
    require_equal((len(games),len(matches)),(96,96) if small else (2304,2304),'all combinations')
    payload=[]
    for k in sorted(games,key=public):
        require_equal([len(games[k]),len(matches[k])],[8,17],'balanced')
        payload.append(public(k)+[[games[k][x] for x in NAMES],[matches[k][p] for p in PAIRS]])
    totals={}
    for r in records(s,'groups'):
        profile,tag=r['profile'],r['label']
        g=[dict(zip(GAME,v[tag])) for k,v in games.items() if k[0]==profile]
        def t(f):return sum(x[f] for x in g)
        for f in GAME[1:-3]:
            need(abs(t(f)-float(r[f]))<1.e-5,'recount '+f)
        totals[profile,tag]=[sum(x['result']==1 for x in g)/len(g),(t('drift')+t('cooldown'))/t('delivered'),
                               t('proposal_steps')/t('eligible'),600*t('tokens')/t('ticks'),600*t('rpc_ms')/t('ticks')]
    lookup={}
    for r in records(s,'pairs'):
        a,b=r['label'],r['ref'];profile=r['profile'];name=profile+'_'+str(PAIRS.index((a,b)))
        x=totals[profile,a];y=totals[profile,b]
        for i,f in enumerate(RATIOS):need(abs(x[i]-y[i]-float(r[f+'_delta']))<1.e-5,'ratio '+f)
        lookup[name]=[[float(r[f+'_'+k]) for k in ('delta','lo','hi')] for f in RATIOS]
    need(len(totals)==16 and len(lookup)==34,'all cells and tests')
    require_equal(prefix(s),load(PF/'initial.json'),'concordance with preliminary review')
    print('checked',len(payload)*8,'games and',len(payload)*17,'comparisons',flush=True)
    return dict(rows=payload,game=GAME,path=PATHS,labels=NAMES,pairs=[[NAMES.index(x),NAMES.index(y)] for x,y in PAIRS],
                chain=[NAMES.index(x) for x in CHAIN],bounds=lookup,small=small)
def format_page(data,back):
    txt=(STATIC/'joint.shell.html').read_text(encoding='utf8')
    style='\n'.join((STATIC/f).read_text(encoding='utf8') for f in ['index.css','joint.css'])
    txt=txt.replace('/*STYLE*/',style).replace('/*LOGIC*/',(STATIC/'joint.js').read_text(encoding='utf8'))
    return txt.replace('href="index.html"',f'href="{back}"').replace('/*DATA*/',data)
def render(src,test,preview):
    tiny=preview is not None
    content=pack(src,tiny)
    if tiny:
        dump(preview/'joint.html',format_page(encoded(content),'index.html'));return
    for dest,back in ((STATIC/'joint.html','index.html'),(ROOT/'output/NPC-Phase3-Joint.html','NPC-Phase3.html')):
        if test:
            txt=dest.read_text(encoding='utf8')
            blob=re.search(r'const packed="([a-zA-Z0-9+/=]+)";',txt).group(1)
            require_equal(txt==format_page(blob,back),True,'viewer source')
            require_equal(gzip.decompress(base64.b64decode(blob))==compact(content).encode(),True,'matched games')
        else:dump(dest,format_page(encoded(content),back))
if __name__=='__main__':
    p=ArgumentParser();p.add_argument('--check',action='store_true');p.add_argument('--panel',type=Path)
    p.add_argument('--preview',type=Path);p.add_argument('--store',action='store_true')
    a=p.parse_args()
    if a.store:
        need(a.panel and not PF.exists(),'new panel required')
        PF.mkdir();write(PF/'initial.json',prefix(a.panel))
    if a.panel:need(a.preview or a.store,'explicit preview')
    if not a.store or a.preview:
        need(bool(a.panel)==bool(a.preview),'preview args')
        render(a.panel or D/'Q/derived',a.check,fresh(a.preview) if a.preview else None)
