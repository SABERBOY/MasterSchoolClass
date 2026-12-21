"""B8. Match real and lookup-only policies up to the first distinguishing intervention."""
from book4 import *
from substitution_report import partial,joined,view,first_change,paths_info,clusters,diff,decision_table,B1

RESULT=P/'B8joint'
PAIRS=[(k,'Book'+k) for k in branches()]
LOCAL=[('Book'+k,STATE[int(bool(c['bonus']))]) for k,c in branches().items()]

def prefixes(rows,db):
    tickets=partial(B1,set(branches()));tickets.update(partial(B8,set(methods8())))
    idx={(r['label'],r['episode']):r for r in rows if r['label'] not in STATE}
    need(len(tickets)==len(idx)==3456*28,'trajectory coverage')
    for (name,ep),r in idx.items():
        r.update(arm='Shield',block=ep.split('_')[1])
    source=plan()
    for t in schedule8():
        k=t['kind'];a=k.removeprefix('Book')
        refs=[z for z in source if z['kind']==a and z['seed']==t['seed'] and t['start']<=z['start']<t['start']+t['n']]
        require_equal(len(refs),4,'matching smaller batches')
        paths={};rpc={}
        for root,v in [(B8,t)]+[(B1,z) for z in refs]:
            u=root/location(v);name=v['kind']
            for ep,w in view(u/'original').items():paths[name,ep]=w
            for z in lines(u/'rpc.jsonl')[2:]:
                q=z['query'];key=(name,q['episode'],q['request_id'])
                need(key not in rpc,'distinct request identifiers')
                rpc[key]=q
        require_equal(len(paths),384,'paired trajectories')
        for name,ep in paths:
            if name!=k:continue
            x,y=idx[a,ep],idx[k,ep]
            require_equal(x['layout'],y['layout'],'initial situation')
            left=tickets[a,ep];right=tickets[k,ep]
            e=first_change(x,y,paths,tickets)
            old=new=off=0;first=0
            for i in range(1,e['shared_requests']+1):
                q=rpc[a,ep,i]
                require_equal(q,rpc[k,ep,i],'shared public observation')
                p,r=left[i-1],right[i-1]
                require_equal((p['id'],r['id']),(i,i),'ordered replies')
                want=('Stored' if observation(q) in db else 'Unseen') if p['invocations'] else 'Outside'
                require_equal(r['source'],want,'prior prompt availability')
                if want=='Unseen':
                    new+=1;first=first or i
                else:
                    old+=int(want=='Stored');off+=int(want=='Outside')
                    require_equal(p['tag'],r['tag'],'agreement without novel scores')
                if p['tag']!=r['tag']:break
            if e['first_tag']<0:
                require_equal((len(left),len(right),e['identical']),(old+new+off,old+new+off,1),'unchanged trajectory')
            else:
                require_equal((p['snap'],r['source']),(e['first_tag'],'Unseen'),'first divergence after new prompt')
            yield dict(**e,novel_in_prefix=int(bool(first)),first_novel=first,
                       first_novel_changes=int(bool(first) and e['first_tag']==left[first-1]['snap']),
                       prefix_stored=old,prefix_novel=new,prefix_outside=off,
                       paid=sum(u['invocations']==5 for u in left),stored=sum(u['source']=='Stored' for u in right),
                       unseen=sum(u['source']=='Unseen' for u in right),result_changed=int(x['result']!=y['result']))

def main(out,keep):
    rows=[z for z in joined(B1) if z['label'] in {*branches(),*STATE}]+list(joined(B8))
    require_equal((len(rows),CLUSTER_SEED),(N_SCENES*36*30,93757),'14 real + 2 local + 14 book')
    check_layout(rows,N_SCENES)
    data=list(prefixes(rows,load(INDEX/'index.json')['Rows']))
    require_equal(len(data),14*3456,'all matches')
    table(out/'paths.csv',data)
    def summary(v):
        return dict(**paths_info(v),**{k:sum(x[k] for x in v) for k in
            ('novel_in_prefix','first_novel_changes','prefix_stored','prefix_novel','prefix_outside','paid','stored','unseen','result_changed')})
    aggregate(out,'divergence',data,summary,{'':'label ref','_lag':'label ref lag'})
    table(out/'outcomes.csv',contrasts(rows,PAIRS+LOCAL))
    tests=[]
    for k,b in PAIRS:
        v=diff(clusters(matched(rows,k,b),'win'))
        tests.append(dict(label=k,ref=b,metric='win',unit='scene',test='Wilcoxon',**estimate(v)))
    decision_table(out,'tests',tests)
    write(out/'inputs.json',dict(b1=normhash(B1/'derived/events.csv'),b8=normhash(B8/'derived/events.csv'),
          book=normhash(INDEX/'index.json'),arms=len(tests),matches=len(data)))
    release(out,RESULT,keep)
    print('CLOSED B8',len(tests),len(data),now(),flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args();main(fresh(a.out),a.keep)
