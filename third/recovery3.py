"""H3. Re-ask the P1b Fusion request streams with a single slow opportunity, then lift the floor."""
from delay import *
from dataclasses import dataclass
from ranker import pick
from itertools import groupby
PAIR=('Fast','Pause')
HERE=D/'H3'
@dataclass
class Example:
    event:dict
    q:dict
    teacher:dict
    wire:list
    ordinal:int
    @property
    def floor(self):return FLOOR if self.ordinal==1 else 0

def series(p):
    flat=development();blocks=[];seen=set()
    for b,items in groupby(flat,lambda row:row[0]['block']):
        part=[];n=0
        for ep,stream in groupby(items,lambda row:row[1]['episode']):
            need(ep not in seen,'continuous recorded history')
            seen.add(ep);count=0;n+=1
            for j,(e,q,r,w) in enumerate(stream,1):
                require_equal(q['request_id'],j,'original order')
                use=triggered(p.m,q)
                count+=int(use)
                part.append(Example(e,q,r,w,count if use else 0))
        need(n==48 and any(x.ordinal==1 for x in part),'balanced blocks')
        blocks.append((b,part))
    require_equal((len(blocks),len(seen),sum(len(eg) for _,eg in blocks)),(18,864,5140),'all P1b histories')
    return blocks

def warm(part):
    row=next(s for s in part if s.ordinal==1)
    return Example(dict(warm=True),dict(row.q,episode='h3prime',request_id=1),row.teacher,row.wire,-1)

def design(p,blocks,live):
    def describe(b,seq):
        return dict(block=b,n=len(seq),episodes=len({x.q['episode'] for x in seq}),paid=sum(x.ordinal>0 for x in seq),
            forced=sum(x.ordinal==1 for x in seq),inputs=signature([[x.q,signature(x.wire),x.ordinal] for x in seq]))
    return dict(live=live,blocks=[describe(*f) for f in blocks],ceiling=FAST_MS,floor_ns=FLOOR,
                model=REV,config=p.budget['config'],binary={k:load(PROOFS[k]/'receipt.json')['binary'] for k in PAIR},
                collector=normhash(T/'recovery3.py'))
def order(b,j):
    # Alternating at each measured input, reversing the first method in successive blocks.
    return PAIR[::-1] if (b+max(0,j-1))%2 else PAIR

class PerInput(Holding):
    def do_POST(self):
        h=self.server;seqno=h.begin()
        index,floor=h.window
        r=dict(index=index,seq=seqno,utc=now(),path=self.path,floor=floor)
        c=http.client.HTTPConnection('127.0.0.1',h.upstream,timeout=62)
        try:
            need(self.path=='/v1/chat/completions','candidate endpoint')
            body=self.rfile.read(int(self.headers['Content-Length']))
            r['question']=signature(json.loads(body));r['start']=ns()
            c.request('POST',self.path,body,{'Content-Type':'application/json','Connection':'close'})
            u=c.getresponse();payload=u.read()
            r.update(status=u.status,received=ns(),body=json.loads(payload))
            need(u.status==200,'true upstream response')
            while (left:=r['start']+floor-ns())>0:time.sleep(left/1e9)
            r['released']=ns()
            try:
                self.send_response(200)
                self.send_header('Content-Type','application/json')
                self.send_header('Content-Length',str(len(payload)))
                self.end_headers();self.wfile.write(payload);r['write_ok']=True
            except OSError:r['write_ok']=False
        except Exception as err:
            r['error']=str(err)[:300]
            try:self.send_error(502)
            except OSError:pass
        finally:
            c.close();r['end']=ns();h.complete(r)

def run_block(folder,b,seq,upstream=18471,port=18472):
    live=upstream==18471
    if live:check_ready()
    else:need(port not in (18471,18472,18473),'independent fixtures')
    folder.mkdir();tally=Counter();connections={}
    write(folder/'plan.json',dict(utc=now(),block=b,n=len(seq),live=live))
    with ExitStack() as stack,(folder/'client.jsonl').open('x',encoding='utf8',newline='\n') as client:
        for k in PAIR:
            path=folder/k;path.mkdir()
            h,call=stack.enter_context(connection(path,k,port+PAIR.index(k),upstream))
            h.RequestHandlerClass=PerInput
            connections[k]=(h,call)
        for j,x in enumerate([warm(seq),*seq]):
            for pos,k in enumerate(order(b,j)):
                h,call=connections[k]
                need(h.started==h.finished==tally[k],'isolation')
                h.window=(j,x.floor)
                submitted=ns();r=call(x.q,timeout=65);ready=ns()
                tally[k]+=len(r.get('probes',[]))+int(r['source']=='DeadlineStudent')
                h.drain(tally[k])
                row=dict(index=j,position=pos,arm=k,tag=r['tag'],source=r['source'],
                         start=submitted,ready=ready,drained=ns())
                client.write(json.dumps(row)+'\n');client.flush()
    write(folder/'done.json',dict(utc=now(),counts=dict(tally)))

def run(target,plan,blocks):
    if not target.exists():
        fresh(target);write(target/'schedule.json',plan)
    require_equal(load(target/'schedule.json'),plan,'original sequence and binaries')
    for b,(block,seq) in enumerate(blocks):
        path=target/block
        if not (path/'done.json').exists():
            print('START',b+1,len(blocks),block,len(seq),now(),flush=True)
            run_block(path,b,seq)
        result=load(path/'done.json')
        for k in PAIR:
            d=load(path/k/'drained.json')
            require_equal((d['issued'],d['completed'],d['failures']),(result['counts'][k],result['counts'][k],[]),'upstream')
            need(len(lines(path/k/'rpc.jsonl'))==1+len(seq),'all responses')
        print('CLOSED',b+1,len(blocks),block,result,flush=True)
    print('COMPLETE',sum(len(v) for _,v in blocks),'inputs, two conditions',now(),flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('action',choices=['plan','collect']);p.add_argument('out',type=Path)
    a=p.parse_args();policy=Slow();blocks=series(policy);plan=design(policy,blocks,True)
    if a.action=='plan':
        write(fresh(a.out)/'schedule.json',plan)
        print('H3',len(blocks),Counter(x.ordinal for _,seq in blocks for x in seq))
    if a.action=='collect':run(a.out.resolve(),plan,blocks)
