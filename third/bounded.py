"""FG. Isolated loopback failure injection, CPU fallback and Unity wall-clock replay."""
from liveclock import *
from budget import prep,prepare,SETUP,compile_go,edit,gap,predict,wireinput,check_probe,rank_check,no_generation,signature,prior
from relay import server,contextmanager,raw_check
from last_member import reference as development
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from threading import Thread,Lock
from copy import deepcopy
import json
GUARD=ROOT/'build/guard/Guard.exe'
LOCK=D/'guard'
SCENE=1021800
TYPES=['Student','Unavailable','Deadline']
STAGE='FG'

def build(out,install):
    # First regenerate the canonical fixtures for the original sidecar.
    prepare(out,False)
    src=out/'src'
    edit(src/'budget.go',[
       ('"context"', '"context"\n\t"time"'),
       ('''wire, err = s.probe(ctx, q, "v9e", r)
		if err != nil {
			return wire, err
		}''','''signed := ctx
		if route == "Route65" {
			var cancel context.CancelFunc
			signed, cancel = context.WithTimeout(ctx, 350*time.Millisecond)
			defer cancel()
		}
		wire, err = s.probe(signed, q, "v9e", r)
		if err != nil {
			if ctx.Err() != nil || route != "Route65" || len(r.Probes) == 0 {
				return wire, err
			}
			r.Source = "UnavailableStudent"
			if signed.Err() == context.DeadlineExceeded {
				r.Source = "DeadlineStudent"
			}
			// probe appends the failed item before checking err but adds only
			// completed tokens. The unanswered attempt is retained in wire.
			r.Probes = r.Probes[:len(r.Probes)-1]
			r.Ranks = expense.Student.predict(o, nil)
			r.Tag = tags[pick3(r.Ranks)]
			return wire, nil
		}''')])
    if install:
        compile_go(src,GUARD,out/'tests.json',dict(BUDGET_CASES=str(out/'route.json'),BUDGET_PLAN=str(out/'config.json')))
    info=dict(budget=normhash(SETUP/'receipt.json'),sources={p.name:normhash(p) for p in sorted(src.glob('*.go'))},
          config=normhash(out/'config.json'),binary=sha(GUARD) if install else load(LOCK/'receipt.json')['binary'],
          tests=normhash(out/'tests.json'),routes=normhash(out/'route.json'),limit_ms=350)
    if install:
        LOCK.mkdir(parents=True)
        write(LOCK/'receipt.json',info)
    require_equal(info,load(LOCK/'receipt.json'),'guard derivation')

def response_bytes(p):
    c=dict(message=dict(content=p['raw']),finish_reason='stop',logprobs=dict(content=[dict(top_logprobs=p['scores'])]))
    return json.dumps(dict(choices=[c],usage={k:p[k] for k in ('prompt_tokens','completion_tokens')})).encode()

def arguments(k,port):
    need(load(LOCK/'receipt.json')['binary']==sha(GUARD),'registered executable')
    return [GUARD,'-prompt','v9e','-llm',port,'-budget',SETUP/'config.json','-router','Student' if k=='Student' else 'Route65']

@contextmanager
def inject(path,k,fixture=None):
    log=[];lock=Lock()
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*a):pass
        def do_POST(self):
            w=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            with lock:
                j=len(log)
                wait={'Deadline':1.,'Stagger':.1}.get(k,0.)
                ok=fixture is not None and (j<4 or k!='Fifth') and j<5
                status=200 if ok else 503
                log.append(dict(prompt=signature(w),delay=wait,status=status,utc=now(),path=self.path))
            body=response_bytes(fixture[j]) if ok else b'unavailable'
            if wait:time.sleep(wait)
            try:
                self.send_response(status);self.send_header('Content-Length',str(len(body)));self.end_headers()
                self.wfile.write(body)
            except (BrokenPipeError,ConnectionResetError,ConnectionAbortedError):pass
    with ThreadingHTTPServer(('127.0.0.1',0),Handler) as http:
        th=Thread(target=http.serve_forever,args=(.05,),daemon=True);th.start()
        try:
            with server(path,arguments(k,http.server_port),18472) as call:yield call
        finally:
            http.shutdown();th.join(3)
            write(path/'injected.json',log)

def triggered(m,q):
    return gap(predict(m.student,wireinput(q),None))[0]<=m.cuts['Route65']

def local_answer(m,x):
    r=x['reply'];q=x['query']
    need(x['error']=='' and r['inference_ms']>0,'fallback must return')
    require_equal(r['original'],POSTURES[int(prior(wireinput(q),None,'State').argmax())],'public rule')
    rank_check(m.student,q,None,r)

def bill(x):
    q=x['query'];r=x['reply'];ps=r.get('probes',[])
    for j,b in enumerate(x['wire']):check_probe(q,b,j)
    for j,p in enumerate(ps):
        lp={x['token']:x['logprob'] for x in p['scores']}
        need(p['tag']==POSTURES[j] and p['ms']>0 and p['raw'] in lp and len(lp)==2 and
            abs(lp['Y']-lp['N']-p['value'])<1e-8 and lp[p['raw']]>=max(lp.values())-1e-7,'completed response')
        need(p['prompt_tokens']>0 and p['completion_tokens']>0,'positive usage')
    for k in ('prompt_tokens','completion_tokens'):require_equal(r[k],sum(p[k] for p in ps),'known usage only')
    return len(ps)

def traffic(path,xs,k):
    log=load(path/'injected.json')
    tx=[w for x in xs for w in (x['wire'] or [])]
    require_equal([signature(w) for w in tx],[x['prompt'] for x in log],'wire order')
    for j,info in enumerate(log):
        require_equal((info['path'],info['status'],info['delay']),('/v1/chat/completions',
            503 if k in ('Deadline','Unavailable') or k=='Fifth' and j==4 else 200,{'Deadline':1.,'Stagger':.1}.get(k,0.)),'injected condition')
    return len(log)

def anchors(m):
    data=[]
    for e,q,r,w in development():
        if triggered(m,q):data.append((q,r,w))
        if len(data)==64:break
    need(len(data)==64,'paid examples')
    return data

def check_samples(out,src=None,run=False):
    obj=Budget();q,r,w=anchors(obj.m)[0];result=[]
    for k in ['Restored','Fifth','Stagger']:
        d=(src or out)/k
        if run:
            d.mkdir()
            with inject(d,k,r['probes']) as call:call(q,timeout=4)
        x,=lines(d/'rpc.jsonl');a=x['reply']
        require_equal(x['query'],q,'fixture input')
        tx=traffic(d,[x],k);n=bill(x)
        require_equal(x['wire'],w[:tx],'identical fixture questions')
        for i,p in enumerate(a.get('probes',[])):
            require_equal({key:v for key,v in p.items() if key!='ms'},{key:v for key,v in r['probes'][i].items() if key!='ms'},'fixture response')
        if k=='Restored':
            require_equal((a['source'],tx,n,a['tag']),('Full',5,5,r['tag']),'full history')
            rank_check(obj.m.full,q,raw_check(x,a['original']),a)
        else:
            local_answer(obj.m,x)
            if k=='Fifth':require_equal((a['source'],tx,n),('UnavailableStudent',5,4),'partial failure')
            else:need(a['source']=='DeadlineStudent' and 1<=n<5 and tx==n+1 and a['inference_ms']>=330,'one shared deadline')
        result.append(dict(test=k,source=a['source'],attempts=tx,confirmed=n,unconfirmed=tx-n,known_tokens=sum(cost(x)[:2]),
                           tag=a['tag'],ms=a['inference_ms'],model_calls=0))
    table(out/'transport.csv',result)
    print('transport',result,flush=True)
    if run:
        archive(out,LOCK/'transport')
        for k in ['Restored','Fifth','Stagger']:archive(out/k,LOCK/'transport'/k)
    else:require_equal(normhash(out/'transport.csv'),normhash(src/'transport.csv'),'fixture table')

class Bound(Budget):
    def props(self,k):
        need(k in TYPES,'fault mode')
        return dict(backend='local' if k=='Student' else 'hybrid',model_revision=None,estimator=self.budget['config'],
              bridge=load(LOCK/'receipt.json')['binary'],launcher=normhash(T/'bounded.py'),injection=k,model_calls=0)
    def check_plan(self,z):
        props=self.props(z['kind'])
        require_equal({f:z[f] for f in props},props,'fallback plan')
    def prepare(self,z):
        z.update(self.props(z['kind']),assembly=player_id(z))
        self.check_plan(z)
    def open(self,out,k):return inject(out,k)
    def __call__(self,x,z,j):
        k=z['kind'];q=x['query'];r=x['reply'];local_answer(self.m,x)
        if k!='Student' and triggered(self.m,q):
            require_equal((r['source'],len(x['wire']),bill(x)),(k+'Student',1,0),'single failed call')
            if k=='Deadline':need(r['inference_ms']>=330,'shared timeout')
        else:
            require_equal(r['source'],'Local','no model')
            no_generation(x)

def design():
    jobs=[]
    for j,s in enumerate(SEED_ORDER[0]):
        for k in circle(TYPES,j):
            jobs.append(dict(stage=STAGE,block=f'b{j+1:02d}-s{s}-{SCENE}',order=len(jobs)+1,job=k,kind=k,setup='prepared',
               clock='wall',start=SCENE,n=1,seed=s,profiles=[MAIN],arms=['Shield'],lags=[-1],selectors=['Model'],
               prep_scene=PRIME,prep_count=1,common_warm=2))
    need(len(jobs)==9 and len({(t['kind'],(t['order']-1)%3) for t in jobs})==9,'order balance')
    return jobs

def collect(out):
    jobs=design();policy=Bound()
    if not out.exists():fresh(out);write(out/'schedule.json',jobs)
    require_equal(load(out/'schedule.json'),jobs,'failure schedule')
    for t in jobs:
        d=out/location(t)
        if not (d/'done.json').exists():
            print('START',t['order'],len(jobs),location(t),now(),flush=True)
            operate(d,t,policy)
        require_equal(load(d/'replay/identical.json'),compare(d/'original',d/'replay',FILES),'clock replay')
        traffic(d,lines(d/'rpc.jsonl'),t['kind'])
        print('CLOSED',t['order'],len(jobs),location(t),now(),flush=True)
    print('COMPLETE',len(jobs)*4,now(),flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('action',choices=['build','fixtures','collect','report','health','review-health'])
    p.add_argument('out',type=Path);p.add_argument('--source',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args()
    if a.action=='build':build(fresh(a.out),True)
    elif a.action=='fixtures':check_samples(fresh(a.out),run=True)
    elif a.action=='collect':collect(a.out.resolve())
    elif a.action=='report':
        out=fresh(a.out);build(fresh(out/'check'),False);check_samples(fresh(out/'fixtures'),LOCK/'transport')
        from fault_report import report
        report(out,a.source,a.keep)
    else:
        from fault_report import health
        health(fresh(a.out),a.action=='health',a.source,a.keep)
