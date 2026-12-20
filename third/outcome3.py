"""Descriptive common-prefix interventions for H3 and R2. No service, no post-divergence matching."""
from lab3 import *
from economy import Budget,design1
from history3 import intervention,deposit3,ACT
from ledger import risk,stale,cooling
from k_collect import location
DEST=D/'HRh'
SOURCE=D/'P1b'

def tasks():
    design=design1()
    require_equal(design,load(SOURCE/'schedule.json'),'history')
    return [t for t in design if t['kind']=='Fusion']

def acquire(out,src):
    require_equal(load(src/'schedule.json'),design1(),'P1b acquisition order')
    intervention(out,src,tasks(),Budget(),True)
    print('COMPLETE Unity branches',out,flush=True)

def input_key(x):return x['episode'],int(x['id'])

def positions(points,root):
    idx={input_key(x):x for x in points}
    need(len(idx)==len(points),'one record per eligible decision')
    actions={}
    for seed in SEEDS:
        for b in records(root/f'forks/s{seed}/first','branches'):
            cell=actions.setdefault(b['case_id'],{})
            need(b['tag'] not in cell,'unique branch actions')
            cell[b['tag']]=b['actions']
    result={}
    for t in tasks():
        path=SOURCE/location(t)/'original'
        tr=Trace(path)
        steps=dict(seq(path,'steps'))
        for ep,calls in seq(path,'calls'):
            ss=steps.pop(ep);prior=[];tag=None;changed=-100
            for s in ss:
                prior.append((tag,changed))
                if int(s['micro']) and int(s['owner']) and s['tag']!=tag:
                    tag=s['tag'];changed=int(s['tick'])
            for c in calls:
                key=input_key(c);at=int(c['receive']);snap=int(c['snap'])
                need(key not in result,'duplicate source input')
                if at<0:
                    result[key]=('ended',None);continue
                step=ss[at//5];i=int(step['pre']);origin=int(ss[snap//5]['pre'])
                if int(step['micro'])==0:
                    result[key]=('preemption',None);continue
                if any(semantic(tr,i,q) for q in POSTURES):
                    result[key]=('precondition',None);continue
                x=idx.pop(key);a=actions.pop(x['case_id'])
                require_equal((x['tick'],x['tag'],x['hash'],x['admission']),(at,c['tag'],tr.trace[i],c['admission']),'source')
                require_equal(list(a),ACT,'six branches')
                need(0<at-snap<=35,'time limit')
                previous,tick=prior[at//5];high=bool(tr.drift(origin,i)>=THRESH)
                def check(q):
                    if stale('Shield',high,risk(tr,origin,i,q)):return 'drift'
                    if cooling('Shield',at,q,None,None,None,None,previous,tick):return 'cooldown'
                    return 'accepted'
                screen={q:check(q) for q in POSTURES}
                require_equal(screen[c['tag']],c['admission'],'Shield reclassification')
                actual=c['tag'] if c['admission']=='accepted' else 'Rule'
                require_equal(a[actual],step['actions'],'actual first action')
                result[key]=('matched' if x['usable'] else 'invalid',(x,a,screen))
        need(not steps,'exhaustion')
    need(len(result)==5140 and not idx and not actions,'all positions')
    return result

def inputs():
    gate={input_key(r):r for r in records(SOURCE/'derived','projections') if r['label']=='Route65'}
    h={input_key(r):r for r in records(D/'H3/derived','pairs')}
    need(len(gate)==len(h)==5140 and gate.keys()==h.keys(),'same population')
    for k,r in h.items():
        require_equal(gate[k]['tag'],r['original'],'teacher')
        for scope,yes in [('all',True),('window',int(r['early'])),('missed',int(r['missed']))]:
            if yes:yield 'H3',scope,'Pause-Fast',k,r['pause_tag'],r['fast_tag']
    items=list(records(D/'R2/derived','requests'))
    for reverse in ('0','1'):
        def keyed(server,mode):
            return {input_key(r):r for r in items if r['server']==server and r['mode']==mode and r['reverse']==reverse}
        a=keyed('A','serial');b=keyed('B','concurrent')
        need(a.keys()==b.keys() and len(a)==864 and len({k[0] for k in a})==864,'one actual prompt per history')
        for k,u in a.items():
            v=b[k];require_equal(u['case'],v['case'],'same question')
            g=gate[k];require_equal(g['tag'],u['fusion'],'original teacher')
            scope='backward' if int(reverse) else 'forward'
            for name,field in [('v9e','v9e'),('Fusion','fusion')]:
                yield 'R2',scope,name,k,v[field],u[field]
            paid=int(g['projected_invocations'])
            need(paid in (0,5),'controlled budget')
            if paid:require_equal(g['alternative'],u['fusion'],'full set')
            yield 'R2',scope,'Route65',k,v['fusion'] if paid else g['alternative'],g['alternative']

def examine(states):
    for phase,scope,method,k,new,old in inputs():
        status,v=states[k]
        for guard in ('direct','Shield'):
            r=dict(phase=phase,scope=scope,method=method,gate=guard,episode=k[0],id=k[1],status=status,
                new=new,old=old,changed=int(new!=old),case_id='',tick='',new_status='',old_status='',
                branch='',base='',switch='',new_action='',old_action='',action_changed='',new_win='',old_win='',
                gain='',loss='',new_score='',old_score='',score_delta='')
            if status=='matched':
                x,a,screen=v
                def action(z):return z if guard=='direct' or screen[z]=='accepted' else 'Rule'
                c,b=action(new),action(old)
                win=x['win_'+c];ref=x['win_'+b]
                r.update(case_id=x['case_id'],tick=x['tick'],new_status=screen[new],old_status=screen[old],
                    branch=c,base=b,switch=int(c!=b),new_action=a[c],old_action=a[b],action_changed=int(a[c]!=a[b]),
                    new_win=win,old_win=ref,gain=int(win>ref),loss=int(win<ref),new_score=x['final_'+c],
                    old_score=x['final_'+b],score_delta=x['final_'+c]-x['final_'+b])
            yield r

def tally(rs):
    ok=[r for r in rs if r['status']=='matched']
    n=Counter(r['status'] for r in rs)
    return dict(inputs=len(rs),all_changes=sum(x['changed'] for x in rs),
        ended=n['ended'],preemption=n['preemption'],precondition=n['precondition'],invalid=n['invalid'],eligible=len(ok),
        **{k:sum(x[k] for x in ok) for k in ('changed','switch','action_changed','gain','loss')},
        mean_score=mean(x['score_delta'] for x in ok) if ok else None,
        different_score=sum(abs(x['score_delta'])>1e-4 for x in ok))

def analyse(folder,root,points):
    states=positions(points,root)
    data=list(examine(states))
    totals=summarize(data,['phase','scope','method','gate'],tally)
    need(len(totals)==18,'all cohorts')
    for r in totals:
        need(r['eligible']+r['ended']+r['preemption']+r['precondition']+r['invalid']==r['inputs'],'complete status')
        need(r['gain']+r['loss']<=r['switch']<=r['changed']<=r['all_changes'],'only differing proposals can differ')
        need(r['action_changed']<=r['switch'],'first action')
    d=folder/'derived'
    table(d/'joined.csv',data)
    table(d/'differences.csv',[r for r in data if r['changed'] and (r['scope']=='all' or r['phase']=='R2')])
    table(d/'impact.csv',totals)
    print('COMPLETE HRh',len(states),'inputs',len(points),'eligible before continuation checks',len(data),'rows',flush=True)

def audit(out,src,keep):
    if src:
        need(src.resolve().is_relative_to(ROOT/'runs'),'original branch run')
        need(not (out/'derived').exists(),'fresh review')
    ref=src or DEST
    points=intervention(out,SOURCE,tasks(),Budget(),False,ref)
    analyse(out,ref,points)
    if src:
        for k in ['coverage','potential']:
            require_equal(normhash(out/'derived'/(k+'.csv')),normhash(src/'derived'/(k+'.csv')),'original '+k)
        if keep:
            for f in ['impact','differences','joined']:
                with (src/'derived'/(f+'.csv')).open('xb') as z:z.write((out/'derived'/(f+'.csv')).read_bytes())
            deposit3(src,DEST)
    if keep or not src:equivalent(out/'derived',DEST/'derived')

if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('mode',choices=['collect','report']);p.add_argument('out')
    p.add_argument('--source',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args()
    if a.mode=='collect':
        need(a.source is not None and not a.keep,'source directory of live P1b needed')
        acquire(fresh(a.out),a.source)
    else:
        need(not a.keep or a.source and not DEST.exists(),'archive original once')
        audit(fresh(a.out),a.source,a.keep)
