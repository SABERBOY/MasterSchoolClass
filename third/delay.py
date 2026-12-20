"""H1/H2. Controlled response floor on every real generation with upstream receipts."""
import http.client
import threading
from contextlib import ExitStack
from bounded import *
from budget import PBIN
from g_wall import gpu_samples
from serve import healthy
from relay import REV
from time import perf_counter_ns as ns

NEWBIN=ROOT/'build/delay/Delay.exe'
DEP=D/'delay'
FLOOR=220_000_000
FAST_MS=350
SLOW_MS=1400
FIXED=['Route65','Fast','Patient']
MODES=[*FIXED,'Pause','Student']
CUTOFF={'Fast':FAST_MS,'Pause':FAST_MS,'Patient':SLOW_MS}
BRIDGES=dict(Route65=PBIN,Fast=GUARD,Patient=NEWBIN,Pause=NEWBIN,Student=PBIN)
PROOFS=dict(Route65=SETUP,Fast=LOCK,Patient=DEP,Pause=DEP,Student=SETUP)

def assemble(out,install):
    build(out,False)
    src=out/'src'
    for name in ['delay.go','delay_test.go']:shutil.copyfile(T/'go'/name,src/name)
    edit(src/'main.go',[('type bridge struct {','type bridge struct {\n\tcool delays')])
    edit(src/'budget.go',[
        ('\n\t"time"',''),
        ('350*time.Millisecond','patience()'),
        ('r.Original = tags[rule3(o)]','''r.Original = tags[rule3(o)]
	if s.cool.skip(q.Episode, route == "Route65" && r.Source == "Full") {
		r.Source = "PausedStudent"
		r.Ranks = expense.Student.predict(o, nil)
		r.Tag = tags[pick3(r.Ranks)]
		return nil, nil
	}'''),
        ('r.Source = "DeadlineStudent"','''r.Source = "DeadlineStudent"
				s.cool.expired(q.Episode)''')])
    if install:
        compile_go(src,NEWBIN,out/'tests.json',dict(BUDGET_CASES=str(out/'route.json'),BUDGET_PLAN=str(out/'config.json')))
    rec=dict(parent=normhash(LOCK/'receipt.json'),sources={p.name:normhash(p) for p in sorted(src.glob('*.go'))},
          binary=sha(NEWBIN) if install else load(DEP/'receipt.json')['binary'],floor_ns=FLOOR,timeout_ms=CUTOFF,
          count=2,tests=normhash(out/'tests.json'),routes=normhash(out/'route.json'))
    if install:
        DEP.mkdir(parents=True);write(DEP/'receipt.json',rec)
    require_equal(load(DEP/'receipt.json'),rec,'delay build')

class Forwarder(ThreadingHTTPServer):
    """One thread per candidate, also after cancellation. Join before closing the ledger."""
    daemon_threads=False
    block_on_close=True
    def __init__(self,out,upstream):
        self.upstream=upstream
        self.active=threading.Condition()
        self.started=self.finished=0
        self.failures=[]
        super().__init__(('127.0.0.1',0),Holding)
        self.out=(out/'upstream.jsonl').open('x',encoding='utf8',newline='\n')
    def begin(self):
        with self.active:
            self.started+=1
            return self.started
    def complete(self,r):
        with self.active:
            if 'error' in r:self.failures.append(r['error'])
            self.out.write(json.dumps(r,ensure_ascii=False,separators=(',',':'),allow_nan=False)+'\n')
            self.out.flush()
            self.finished+=1
            self.active.notify_all()
    def drain(self,n):
        with self.active:
            need(self.active.wait_for(lambda:self.finished>=n,timeout=68),'unfinished upstream')
            need(self.finished==self.started==n and not self.failures,'unexpected forwarding error')
    def handle_error(self,request,client_address):
        with self.active:self.failures.append('handler failure')

class Holding(BaseHTTPRequestHandler):
    protocol_version='HTTP/1.0'
    def log_message(self,*a):pass
    def do_POST(self):
        h=self.server;seqno=h.begin()
        r=dict(seq=seqno,utc=now(),path=self.path)
        c=http.client.HTTPConnection('127.0.0.1',h.upstream,timeout=62)
        try:
            need(self.path=='/v1/chat/completions','only the study endpoint')
            raw=self.rfile.read(int(self.headers['Content-Length']))
            r['question']=signature(json.loads(raw))
            r['start']=ns()
            c.request('POST',self.path,raw,{'Content-Type':'application/json','Connection':'close'})
            u=c.getresponse()
            data=u.read();r['status']=u.status;r['received']=ns()
            r['body']=json.loads(data)
            need(u.status==200,'upstream failed')
            due=r['start']+FLOOR
            while (left:=due-ns())>0:time.sleep(left/1e9)
            r['released']=ns()
            try:
                self.send_response(200)
                self.send_header('Content-Type','application/json')
                self.send_header('Content-Length',str(len(data)))
                self.end_headers();self.wfile.write(data)
                r['write_ok']=True
            except OSError:r['write_ok']=False
        except Exception as e:
            r['error']=str(e)[:300]
            try:self.send_error(503)
            except OSError:pass
        finally:
            c.close();r['end']=ns();h.complete(r)

@contextmanager
def proxy(out,upstream=18471):
    h=Forwarder(out,upstream)
    t=Thread(target=h.serve_forever,args=(.025,),daemon=True);t.start()
    try:yield h
    finally:
        h.shutdown();t.join(5);h.server_close();h.out.close()
        write(out/'drained.json',dict(issued=h.started,completed=h.finished,failures=h.failures,utc=now()))
        need(not t.is_alive() and h.started==h.finished and not h.failures,'all upstream responses')

def cmd(k,port):
    exe=BRIDGES[k]
    require_equal(sha(exe),load(PROOFS[k]/'receipt.json')['binary'],'sidecar hash')
    return [exe,'-prompt','v9e','-llm',port,'-budget',SETUP/'config.json','-router',
            'Student' if k=='Student' else 'Route65']+(['-pause'] if k=='Pause' else [])

@contextmanager
def connection(out,k,grpc_port,upstream=18471):
    with proxy(out,upstream) as h:
        with server(out,cmd(k,h.server_port),grpc_port) as call:
            yield h,call

def check_ready():
    u=healthy()['data'][0]
    need(Path(u['root']).resolve()==ROOT/'weights/qwen-awq' and u['max_model_len']==1024,'same loaded weights')

def properties(policy,k):
    return dict(backend='local' if k=='Student' else 'hybrid',model_revision=None if k=='Student' else REV,
        estimator=policy.budget['config'],bridge=load(PROOFS[k]/'receipt.json')['binary'],launcher=normhash(T/'delay.py'),
        floor_ns=FLOOR,timeout_ms=CUTOFF.get(k),paid_pause=2 if k=='Pause' else 0)

class Slow(Budget):
    def check_plan(self,z):
        p=properties(self,z['kind'])
        require_equal({k:z[k] for k in p},p,'latency plan')
    def prepare(self,z):
        if z['kind']!='Student':check_ready()
        z.update(properties(self,z['kind']),assembly=player_id(z))
        self.check_plan(z)
    @contextmanager
    def open(self,path,k):
        with connection(path,k,18472) as (h,call):yield call
    def __call__(self,x,z,j):
        if j==0:self.pause=Counter()
        k=z['kind'];q=x['query'];r=x['reply'];ep=q['episode']
        need(not x['error'] and r['backend']==('local' if k=='Student' else 'hybrid'),'response')
        for f in ['episode','request_id','snapshot_tick']:require_equal(r[f],q[f],f)
        use=k!='Student' and triggered(self.m,q)
        bypass=use and k=='Pause' and self.pause[ep]>0
        if use and not bypass and r['source']=='Full':
            need(k not in ('Fast','Pause'),'five responses cannot fit in 350 ms')
            super().__call__(x,dict(kind='Route65'),j)
            return
        need(r['inference_ms']>=0,'timing')
        require_equal(r['original'],POSTURES[int(prior(wireinput(q),None,'State').argmax())],'visible policy')
        rank_check(self.m.student,q,None,r)
        if not use or bypass:
            require_equal(r['source'],'PausedStudent' if bypass else 'Local','independent countdown')
            no_generation(x)
            if bypass:self.pause[ep]-=1
        else:
            need(k in CUTOFF and r['source']=='DeadlineStudent','unexpected error')
            need(r['inference_ms']>=CUTOFF[k]-10,'early cutoff')
            n=bill(x)
            need(0<=n<len(x['wire'])==n+1<=5,'partial')
            if k!='Patient':need(n<2,'fast path')
            if k=='Pause':self.pause[ep]=2

def ordering(i):
    names=circle(FIXED,i)
    if (i//len(FIXED))%2:names.reverse()
    return names

def benchmark(out,upstream=18471,base_port=18472):
    real=upstream==18471
    if real:check_ready()
    p=Slow();cases=anchors(p.m)
    write(out/'plan.json',dict(methods={k:properties(p,k) for k in FIXED},utc=now(),live=real))
    target=Counter()
    with ExitStack() as stack,(out/'client.jsonl').open('x',encoding='utf8',newline='\n') as handle:
        links={}
        for i,k in enumerate(FIXED):
            path=out/k;path.mkdir()
            links[k]=stack.enter_context(connection(path,k,base_port+i,upstream))
        for i,(q,_,_) in enumerate([cases[0]]+cases):
            for pos,k in enumerate(ordering(max(0,i-1))):
                h,call=links[k]
                started=ns();r=call(q,timeout=65);ready=ns()
                count=len(r.get('probes',[]))+int(r['source']=='DeadlineStudent')
                target[k]+=count;h.drain(target[k])
                data=dict(index=i,position=pos,arm=k,tag=r['tag'],source=r['source'],start=started,ready=ready,drained=ns())
                handle.write(json.dumps(data)+'\n');handle.flush()
            if not i%8:print('CLOSED',i,64,now(),dict(target),flush=True)
    write(out/'done.json',dict(utc=now(),counts=dict(target)))
    print('COMPLETE',64,'H1',now(),flush=True)

def hdesign():
    tasks=[]
    for i in range(2):
        for seed in SEED_ORDER[i]:
            j=len(tasks)//len(MODES)
            names=circle(MODES,j) if j<5 else MODES[::-1]
            for k in names:
                s=1021810+i
                tasks.append(dict(stage='H2',block=f'b{j+1:02d}-s{seed}-{s}',order=len(tasks)+1,job=k,kind=k,setup='prepared',
                    clock='wall',start=s,n=1,seed=seed,profiles=[MAIN],arms=['Shield'],lags=[-1],selectors=['Model'],
                    prep_scene=PRIME,prep_count=1,common_warm=2))
    need(len(tasks)==30 and len({(t['kind'],(t['order']-1)%5) for t in tasks[:25]})==25,'rotation')
    return tasks

def wall(target):
    plan=hdesign();p=Slow()
    if not target.exists():fresh(target);write(target/'schedule.json',plan)
    require_equal(load(target/'schedule.json'),plan,'timing schedule')
    for t in plan:
        path=target/location(t)
        if not (path/'done.json').exists():
            print('START',t['order'],len(plan),location(t),now(),flush=True)
            operate(path,t,p)
        require_equal(load(path/'replay/identical.json'),compare(path/'original',path/'replay',FILES),'wall replay')
        require_equal(load(path/'drained.json')['failures'],[],'server shutdown')
        print('CLOSED',t['order'],len(plan),location(t),now(),flush=True)
    print('COMPLETE',len(plan)*4,now(),flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('action',choices=['build','fixed','wall']);p.add_argument('out',type=Path)
    a=p.parse_args()
    if a.action=='build':assemble(fresh(a.out),True)
    if a.action=='fixed':benchmark(fresh(a.out))
    if a.action=='wall':wall(a.out.resolve())
