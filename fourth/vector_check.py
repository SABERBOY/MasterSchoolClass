"""Check arithmetic on a Unity probe or all stored C2 queries. No policy mutations."""
from geo_policy import *
from wire4 import distances

def compare(file):
    p=np.fromfile(file,'<f4').reshape(-1,10)
    need(p.shape==(1000001,10),'probe size')
    s,b,r=p[:,:2],p[:,2:4],p[:,4:6]
    d,dot,scaled,out=p.T[6:]
    prod=(s-b)*(r-b)
    mixed=((s-b).astype('d')*(r-b)).sum(1).astype('f')
    rounded=scaled_projection(s,b,r)
    need(np.array_equal(d,distances(b,r)) and np.array_equal(dot,mixed),'dot and range')
    need(np.array_equal(rounded,scaled) and np.array_equal(out,np.rint(rounded)),'scaled and rounded')
    print('Recorded first',list(map(float,p[0])))
    for key,a,z in [('Recorded',0,1),('Artificial',1,len(out))]:
        seg=slice(a,z)
        print(key,len(out[seg]),'old errors',sum(prod.sum(1)[seg]!=dot[seg]),
            sum(np.rint(prod.sum(1)/d*10)[seg]!=out[seg]),'new errors 0 0')
    print('COMPLETE Probe',sha(file))

def audit(root):
    old=0;count=0;switched=0
    programs=policies(QUALIFY,'qualified')
    for t in load(root/'schedule.json'):
        p=root/location(t)
        q={(x['query']['episode'],x['query']['snapshot_tick']):x for x in lines(p/'rpc.jsonl')
            if x['query']['episode']!='hardware'}
        count+=len(q)
        f=p/'original';e=AtlasTrace(f)
        v=e.points[np.arange(len(e.pad)),e.pad]
        y=np.rint(((v-e.b)*(e.r-e.b)).sum(1)/np.maximum(distances(e.b,e.r),np.float32(1e-5))*10)
        changes=set(np.nonzero((e.pad>=0)&(y!=e.public[:,EXTRA.index('toward')]))[0].tolist())
        if not changes:continue
        for row in records(f,'steps'):
            i=int(row['pre'])
            if i not in changes:continue
            key=(row['episode'],int(row['tick']))
            if key not in q:continue
            old+=1
            tick=q[key];query=tick['query'];reply=tick['reply']
            require_equal(e.geometry(i)['toward'],query['toward'],'stored integer')
            x=np.repeat(wireinput(query),2,axis=0)
            a=matrices([query,dict(query,toward=int(y[i]))],EXTRA)
            path,score=decisions(programs[t['kind']],x,a,None)
            labels=[TAGS[j] for j in pick(score)]
            require_equal((path[0],labels[0]),(reply['source'],reply['tag']),'actual choice')
            need(max(abs(score[0]-reply['ranks']))<1e-9,'actual score')
            switched+=(labels[0]!=labels[1])
            print('Boundary',p.name,key,i,'actual then former',a[:,5].astype(int).tolist(),labels,
                'max score change',max(abs(score[0]-score[1])))
    print('COMPLETE C2 issued',count,'former mismatches',old,'changed tags',switched)

if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('--probe',type=Path)
    p.add_argument('--source',type=Path,default=P/'C2')
    a=p.parse_args()
    if a.probe:compare(a.probe)
    else:audit(a.source)
