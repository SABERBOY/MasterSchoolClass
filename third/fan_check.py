"""Check the two real gRPC clients using historical, loopback-only responses before the live runs."""
from fan3 import *
from last_member import reference
from bounded import response_bytes
from collections import Counter
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from threading import Thread,Lock,Barrier
from contextlib import contextmanager
from time import perf_counter_ns,sleep

def cases():
    pay={(r['episode'],int(r['id'])):int(r['projected_invocations'])
         for r in records(D/'P1b/derived','projections') if r['label']=='Route65'}
    old=reference()
    groups=[]
    for n in (5,0):
        g=[(q,a,w,n) for e,q,a,w in old if pay[q['episode'],q['request_id']]==n][:12]
        need(len(g)==12,'fixture size')
        groups.append(g)
    return [p for z in zip(*groups) for p in z]

@contextmanager
def local_fixture(out,async_mode,samples):
    gate=Barrier(5,timeout=5)
    lookup={}
    for q,a,w,n in samples:
        for i,(b,p) in enumerate(zip(w,a['probes'],strict=True)):
            key=signature(b)
            value=(i,response_bytes(p))
            if key in lookup:require_equal(value,lookup[key],'identical answer')
            lookup[key]=value
    timesheet=[];lock=Lock()
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def do_POST(self):
            t=perf_counter_ns()
            request=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            sig=signature(request)
            i,answer=lookup[sig]
            if async_mode:
                gate.wait()
                sleep(.003*(5-i))
            else:
                # An in-memory reply may be below a Windows clock tick. Only the stub waits.
                sleep(.003)
            self.send_response(200);self.send_header('Content-Length',str(len(answer)))
            self.send_header('Content-Type','application/json');self.end_headers()
            with lock:
                timesheet.append(dict(start=t,releasing=perf_counter_ns(),slot=i,signature=sig))
            self.wfile.write(answer)
    with ThreadingHTTPServer(('127.0.0.1',0),Handler) as api:
        worker=Thread(target=api.serve_forever,args=(.02,),daemon=True);worker.start()
        try:yield api.server_port
        finally:
            api.shutdown();worker.join(5)
            table(out/'receipts.csv',sorted(timesheet,key=lambda x:x['start']))

def collect(out):
    samples=cases()
    write(out/'schedule.json',sequence())
    for k in ('AS','AC'):
        sub=out/k;sub.mkdir()
        with local_fixture(sub,k=='AC',samples) as port:
            cmd=command(k,port)
            require_equal(sha(cmd[0]),Service().identity(k)['bridge'],'sidecar')
            with server(sub,cmd,19488) as call:
                for q,_,_,_ in samples:call(q,timeout=10)

def exercise(out,src):
    require_equal(sequence(),load(src/'schedule.json'),'locked assignment')
    policy=Service();samples=cases();base=[];totals=[]
    for k in ('AS','AC'):
        ps=lines(src/k/'rpc.jsonl')
        s=list(records(src/k,'receipts'))
        need(len(ps)==24 and len(s)==60,'expected clients')
        overlap=0
        for j,(x,(q,a,w,n)) in enumerate(zip(ps,samples,strict=True)):
            policy(x,dict(kind=k),j)
            r=x['reply'];require_equal(x['query'],q,'original question')
            need(len(r.get('probes',[]))==n,'correctly skipped')
            if n:
                batch,s=s[:5],s[5:]
                order=sorted(batch,key=lambda v:v['slot'])
                require_equal([e['signature'] for e in order],[signature(b) for b in w],'same five')
                overlap+=int(max(int(e['start']) for e in batch)<min(int(e['releasing']) for e in batch))
                require_equal(x['wire'],w,'wire')
                require_equal(r['tag'],a['tag'],'teacher')
                for p,ref in zip(r['probes'],a['probes']):
                    for key in ('tag','raw','value','scores','prompt_tokens','completion_tokens'):
                        require_equal(p[key],ref[key],'history '+key)
            if k=='AS':base.append(r)
            else:
                for key in ('tag','source','ranks','original','prompt_tokens','completion_tokens','backend'):
                    require_equal(r[key],base[j][key],'two clients')
                if n:need(times(r),'concurrent timing')
        need(not s,'no extra transmissions')
        require_equal(overlap,0 if k=='AS' else 12,'loopback concurrency')
        totals.append(dict(method=k,cases=len(ps),full=12,local=12,returned=60,overlap=overlap,actual_inference=0))
    d=out/'derived'
    table(d/'fixture.csv',totals)
    def mutate(mode,x,op):
        item=deepcopy(x);op(item)
        try:policy(item,dict(kind=mode),0)
        except (AssertionError,RuntimeError,ValueError):return
        raise ValueError('missed change')
    def left(x):x['reply']['probes'][0]['end_ns']=0
    def swapped(x):x['reply']['probes'].reverse()
    def excess(x):x['reply']['prompt_tokens']+=1
    def score(x):x['reply']['probes'][0]['value']+=1
    def changed(x):x['wire'][2]['messages'][-1]['content']+='test'
    def unasked(x):x['wire']=[{'model':'lab-qwen'}]
    for op in (left,swapped,excess,score,changed):mutate('AC',ps[0],op)
    mutate('AC',ps[1],unasked)
    write(d/'summary.json',dict(passed=True,mutations=6,fixtures=totals,design=normhash(src/'schedule.json')))
    print('R3 stub verified',totals,'6 mutations',flush=True)

if __name__=='__main__':
    a=ArgumentParser();a.add_argument('out');a.add_argument('--collect',action='store_true')
    p=a.parse_args();out=fresh(p.out)
    if p.collect:
        need(not FIXTURE.exists(),'once')
        collect(out)
    exercise(out,out if p.collect else FIXTURE)
    if p.collect:savearchive(out,FIXTURE)
    equivalent(out/'derived',FIXTURE/'derived')
