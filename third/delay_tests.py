"""H0. Recorded-answer HTTP simulator. Never connect to a model, never add to study totals."""
from delay_review import *

def replies(cases):
    lookup={}
    for _,r,w in cases:
        for req,p in zip(w,r['probes']):
            val=response_bytes(p)
            require_equal(lookup.setdefault(signature(req),val),val,'consistent saved answer')
    return lookup

@contextmanager
def simulate(cases):
    lookup=replies(cases)
    class Recorded(BaseHTTPRequestHandler):
        def log_message(self,*a):pass
        def do_POST(self):
            key=signature(json.loads(self.rfile.read(int(self.headers['Content-Length']))))
            if self.path!='/v1/chat/completions' or key not in lookup:
                self.send_error(404)
                return
            data=lookup[key]
            self.send_response(200);self.send_header('Content-Length',str(len(data)))
            self.end_headers();self.wfile.write(data)
    with ThreadingHTTPServer(('127.0.0.1',0),Recorded) as stub:
        need(stub.server_port!=18471,'separate port')
        th=Thread(target=stub.serve_forever,args=(.025,),daemon=True);th.start()
        try:yield stub.server_port
        finally:stub.shutdown();th.join(5)

def exercise(q):
    loc=query(0)
    return [(dict(x,episode='unit'+str(e),request_id=i),expected) for e,i,x,expected in [
        (1,1,q,'DeadlineStudent'),(1,2,loc,'Local'),(1,3,q,'PausedStudent'),
        (2,1,q,'DeadlineStudent'),(1,4,q,'PausedStudent'),(1,5,q,'DeadlineStudent'),(2,2,q,'PausedStudent')]]

def simulated(out,cases):
    with simulate(cases) as port:
        n=0
        with connection(fresh(out/'pause'),'Pause',18586,port) as (h,call):
            for q,expected in exercise(cases[0][0]):
                r=call(q,timeout=5)
                require_equal(r['source'],expected,'interleaved episodes')
                n+=len(r.get('probes',[]))+int(r['source']=='DeadlineStudent')
                h.drain(n)
        print('checked countdown',n,'replayed HTTP answers',flush=True)
        benchmark(fresh(out/'input'),port,18580)

def challenge(root,xs,fn):
    bad=deepcopy(xs)
    fn(bad)
    try:rejoin(root,bad)
    except (ValueError,AssertionError):return
    raise ValueError('expected validation failure')

def validate(src,d,cases):
    p=Slow();a=src/'pause';xs=lines(a/'rpc.jsonl')
    require_equal([(x['query'],x['reply']['source']) for x in xs],exercise(cases[0][0]),'two independent counters')
    for i,x in enumerate(xs):p(x,dict(kind='Pause'),i)
    bills=rejoin(a,xs)
    totals=tally(bills)
    require_equal([totals[k] for k in ['backend_calls','known_calls','cancelled_calls','skips']],[6,3,3,3],'count twice')
    challenge(a,xs,lambda b:b[0]['reply']['probes'][0].update(prompt_tokens=1))
    challenge(a,xs,lambda b:b[0]['wire'].pop())
    challenge(a,xs,lambda b:b[0]['wire'].reverse())
    lookup=replies(cases)
    for root in [a]+[src/'input'/k for k in FIXED]:
        for h in lines(root/'upstream.jsonl'):
            require_equal(h['body'],json.loads(lookup[h['question']]),'replayed source')
    fixed(src/'input',d,real=False)
    x=load(d/'receipt.json')
    require_equal((x['backend_calls'],x['cancelled_calls'],x['known_calls']),(768,64,704),'mock full ledger')
    write(d/'checks.json',dict(replay_only=True,model_calls=0,distinct=len(lookup),tamper_rejected=3,pause=totals))
    print('PASS H0 replay only',totals,flush=True)

if __name__=='__main__':
    parser=ArgumentParser();parser.add_argument('out');parser.add_argument('--collect',action='store_true')
    parser.add_argument('--source',type=Path);parser.add_argument('--keep',action='store_true')
    a=parser.parse_args();out=fresh(a.out);dst=DEP/'fixtures';cases=anchors(Slow().m)
    need(not (a.source and a.collect),'mutually exclusive')
    if a.collect:simulated(fresh(out/'recorded'),cases)
    src=a.source or (out/'recorded' if a.collect else dst)
    d=fresh(out/'derived');validate(src,d,cases)
    if a.keep:
        need(a.collect or a.source,'requires new fixtures');savearchive(src,dst);savearchive(d,dst/'derived')
    if a.keep or not (a.collect or a.source):equivalent(d,dst/'derived')
