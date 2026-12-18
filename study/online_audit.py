"""Join per-request model logs to Unity state and control records. Independent replay is mandatory."""
from online import *
from b_audit import check_cipher
from states import Trace
from analyze_online import response

def pct(x,p):return float(np.quantile(x,p)) if x else None

def check_one(x,kind):
    q=x["query"];r=x["reply"]
    need(x["error"]=="","rpc error")
    if kind=="v3":check_cipher(kind,q,r,x["wire"])
    else:check_scores(kind,q,r,x["wire"])
    # The only model-visible inputs are in messages. No scenario-specific keys may be present.
    for b in x["wire"] if isinstance(x["wire"],list) else [x["wire"]]:
        s=" ".join(t["content"] for t in b["messages"])
        need(not any(v in s for v in OPP+["request_id","episode","snapshot_tick","selector","red_mode","opponent","train_seed"]),"hidden field")
        if kind=="v3":
            expected=f'{q["blue_hp"]},{q["red_hp"]},{q["blue_alive"]},{q["red_alive"]},{q["distance"]:.0f},{q["pad_distance"]:.0f}'
            if q["history"]:expected+=f'; trend {q["hp_swing"]:+d},{q["closing"]:+.0f}'
            actual=b["messages"][-1]["content"]
            if expected!=actual:
                # JSON numeric -0 and +0 may both decode as integer 0.
                need(expected.replace("+0","-0")==actual.replace("+0","-0"),"v3 observation")
    return q,r

class Wire:
    def __init__(self,folder,kind):
        self.kind=kind
        self.rows={}
        if kind=="script":return
        for j,x in enumerate(lines(folder/"rpc.jsonl")):
            q,r=check_one(x,kind)
            if j<2:
                require_equal(q,query(j),"warmup")
                continue
            key=(q["episode"],q["request_id"])
            need(key not in self.rows,"repeated request");self.rows[key]=x
    def check(self,ep,c,active,e,i,prior,arm):
        x=self.rows[(ep,c["id"])]
        q=x["query"];r=x["reply"]
        require_equal((q["snapshot_tick"],q["active"],q["history"],q["blue_hp"],q["red_hp"],q["blue_alive"],q["red_alive"],r["tag"]),
          (c["snap"],active,arm!="A2",math.ceil(float(e.blue[i])),math.ceil(float(e.red[i])),e.nb[i],e.nr[i],c["tag"]),ep)
        need(abs(q["distance"]-one(float(e.gap[i])))<.0001 and abs(q["pad_distance"]-one(float(e.pad_d[i])))<.0001,"wire precision")
        if arm=="A2":need(q["closing"]==0 and q["hp_swing"]==0,"masked history")
        else:
            swing=np.float32(e.hpnet[i]-e.hpnet[prior])
            closing=one(float(np.float32(e.gap64[prior]-e.gap64[i])))
            require_equal(q["hp_swing"],round(float(swing)),"trend")
            need(abs(q["closing"]-closing)<.0001,"trend geometry")

def game_read(folder,deep=True):
    plan=load(folder/"plan.json");src=folder/"original";rep=folder/"replay"
    seed=plan["seed"];kind=plan["kind"]
    need(plan["wire"]=="shared" and plan["clock"]=="controlled" and plan["theta"]==.266,"controlled only")
    if kind!="script":
        need(kind in ("v3","v9e") and plan["backend"]=="vllm" and plan["model_revision"]==load(E/"B9/val/plan.json")["revision"],"backend")
        need(plan["bridge"]==load(E/"B9/val/plan.json")["bridge"],"bridge changed")
    wire=Wire(folder,kind)
    games,f,s,reasons=verify(src,seed,plan["start"],plan["n"],**{k:plan[k] for k in ["profiles","selectors","arms","lags"]},shared=True,model=wire.check)
    for z in [src,rep]:player_meta(z,"run",seed,plan["start"],plan["n"])
    if deep:require_equal(compare(src,rep,FILES),load(rep/"identical.json"),"replay table")
    else:require_equal({k:normhash(src/(k+".csv")) for k in FILES},load(rep/"identical.json"),"archived replay receipt")
    need(len(wire.rows)==(sum(g["issued"] for g in games) if kind!="script" else 0),"ledger length")
    calls=seq(src,"calls");step=seq(src,"steps");cpu=seq(src,"cpu")
    trace=Trace(src);events=[];performance={};paths={};margins=[]
    for g in games:
        ep=g["episode"]
        method=kind if kind!="script" else g["selector"];g["method"]=method
        key=(method,ep)
        ce,cs=next(calls);se,ss=next(step);te,ts=next(cpu)
        need(ep==ce==se==te and len(ss)==len(ts),"join")
        perf=[float(r["ai_ms"]) for r in ts]
        need(all(0<=v<1e4 for v in perf) and all(r["tick"]==t["tick"] and float(t["controlled_wait_ms"])>=0 for r,t in zip(ss,ts)),"telemetry")
        performance[key]=perf
        paths[key]=[(r["tag"] if int(r["micro"]) else None,r["actions"],trace.trace[int(r["post"])]) for r in ss]
        g.update(response([dict(tick=x["tick"],active=x["tag"],micro_count=x["micro"],switched=x["switched"],
               blue_hp=float(trace.blue[int(x["post"])]),red_hp=float(trace.red[int(x["post"])])) for x in ss],g["ticks"]))
        g["ai_p99_ms"]=pct(perf,.99);g["cpu_ge_05"]=sum(v>=.5 for v in perf)
        g["policy_shifts"]=0
        tags=[u[0] for u in paths[key] if u[0]]
        g["policy_shifts"]=sum(a!=b for a,b in zip(tags,tags[1:]))
        g["tokens"]=0;g["rpc_ms"]=0;g["all_no"]=0;g["ties"]=0;g["invocations"]=0
        for c in cs:
            i=int(c["id"])
            x=wire.rows.get((ep,i),{})
            reply=x.get("reply",{});probes=reply.get("probes",[])
            tokens=reply.get("prompt_tokens",0)+reply.get("completion_tokens",0)
            g["tokens"]+=tokens
            g["rpc_ms"]+=reply.get("inference_ms",0)
            g["invocations"]+=len(probes) or int(kind!="script")
            all_no=int(bool(probes) and all(p["raw"]=="N" for p in probes));g["all_no"]+=all_no
            values=sorted(p["value"] for p in probes)
            tie=int(bool(values) and values[-1]==values[-2]);g["ties"]+=tie
            events.append(dict(episode=ep,method=method,arm=g["arm"],profile=g["profile"],opponent=g["opponent"],scene=g["scene"],seed=g["seed"],lag=g["lag"],
              id=i,snap=int(c["snap"]),tag=c["tag"],admission=c["admission"],resolution=c["resolution"],at_issue=c["at_issue"],
              activate=int(c["activation"]),wait_after_receive=int(c["activation"])-int(c["receive"]) if int(c["activation"])>=0 else None,
              no_pad=(x["query"]["pad_distance"]<0 if x else trace.pad[int(ss[int(c["snap"])//5]["pre"])]<0),
              all_no=all_no,tie=tie,tokens=tokens,ms=reply.get("inference_ms"),margin=values[-1]-values[-2] if values else None))
        g["wall_wait_ms"]=sum(float(x["controlled_wait_ms"]) for x in ts)
        g["tokens_per_minute"]=600*g["tokens"]/g["ticks"]
    need(next(cpu,None) is None,"extra timing rows")
    return games,events,performance,paths

def combine(outputs):
    games=[];events=[];perf={};paths={}
    for g,ev,p,h in outputs:
        need(not set(p).intersection(perf),"duplicate episode identity")
        games.extend(g);events.extend(ev);perf.update(p);paths.update(h)
    return games,events,perf,paths

def summaries(data,by):
    g,ev,perf,_=data
    allcalls=grouped(ev,["method","episode"])
    def summarize(rs):
        keys=[(r["method"],r["episode"]) for r in rs]
        timings=[v for k in keys for v in perf[k]]
        calls=[c for k in keys for c in allcalls[k]]
        total=totals(rs)
        accepted=[x for x in calls if x["admission"]=="accepted"]
        ran=[x for x in calls if x["activate"]>=0]
        need(total["issued"]==len(calls) and total["accepted"]==len(accepted) and total["executed"]==len(ran),"audit aggregate")
        for kind,block in [("proposed",calls),("accepted",accepted),("executed",ran)]:
            counts=Counter(x["tag"] for x in block)
            for z in POSTURES:total[kind+"_"+z]=counts[z]
            total[kind+"_dominant"]=proportion(max(counts.values(),default=0),len(block))
            total[kind+"_distinct"]=len(counts)
        hits=[r for r in rs if r["switched"]]
        S=lambda k:sum(x[k] for x in rs)
        ms=[x["ms"] for x in calls if x["ms"] is not None]
        total.update(shifts=S("policy_shifts"),no_pad=sum(int(x["no_pad"]) for x in calls),
               no_pad_Hold=sum(int(x["no_pad"] and x["tag"]=="Hold") for x in calls),all_no=S("all_no"),ties=S("ties"),
               tokens=S("tokens"),tokens_per_game=S("tokens")/len(rs),tokens_per_minute=600*S("tokens")/S("ticks"),invocations=S("invocations"),
               discarded_tokens=sum(x["tokens"] for x in calls if x["activate"]<0),ai_p50=pct(timings,.5),ai_p95=pct(timings,.95),
               ai_p99=pct(timings,.99),ai_max=max(timings),cpu_ge_05=S("cpu_ge_05"),p50_ms=pct(ms,.5),p95_ms=pct(ms,.95),
               p99_ms=pct(ms,.99),slow_500=sum(x>500 for x in ms),switch_matches=len(hits),
               responses=sum(r["response_event"] for r in hits),recoveries=sum(r["recovery_event"] for r in hits),
               advantage_mean=float(np.mean([r["advantage"] for r in rs])))
        return total
    return bins(g,by,summarize)

def matching(data,x,y,groups=("profile",)):
    # x,y are keys of (method,arm).
    games,events,perf,paths=data
    out=[]
    for group,subset in grouped(games,groups).items():
        pairs=[]
        for k,block in grouped(subset,["scene","opponent","lag","seed","profile"]).items():
            m={(r["method"],r["arm"]):r for r in block}
            need(len(m)==len(block) and x in m and y in m,"matching")
            pairs.append((m[x],m[y]))
        result=contrast(pairs,dict(advantage=lambda r:r["advantage"],calls=lambda r:r["issued"],cost=lambda r:r["tokens"],
            fallback=lambda r:r["fallback"]/r["decisions"],active=lambda r:r["proposal_steps"]/r["eligible"] if r["eligible"] else 0.,
            invalid_per_game=lambda r:r["E2"],shifts=lambda r:r["policy_shifts"]))
        for j,label in enumerate(("tag","action","state")):
            def different(a,b):
                first=paths[a["method"],a["episode"]];second=paths[b["method"],b["episode"]]
                return len(first)!=len(second) or any(i[j]!=k[j] for i,k in zip(first,second))
            result[label+"_different"]=sum(different(a,b) for a,b in pairs)
        out.append(dict(**dict(zip(groups,group)),x="_".join(x),y="_".join(y),**result))
    return out
def export(data,dest):
    dest.mkdir(parents=True,exist_ok=False)
    units,events,_,_=data
    table(dest/"units.csv",units);table(dest/"events.csv",events)
    for extra in ([],["seed"],["opponent"],["lag"],["opponent","lag"]):
        fields=["profile","method","arm"]+extra
        table(dest/("_".join(fields)+".csv"),summaries(data,fields))
    rows=summaries(data,["profile","method","arm"])
    for r in rows:
        if r["arm"] in ("Watch","B4","A2"):need(r["E2"]==r["continued_bad"]==0,"lost precondition")
    return rows

def keep_batch(src,dst):
    archive(src,dst);archive(src/"original",dst/"original")
    # The replay contains the same four files verified byte-for-byte. Keep the receipt and raw response sequence.
    rep=dst/"replay";rep.mkdir()
    for name in ("complete.txt","runtime.json","identical.json"):
        shutil.copyfile(src/"replay"/name,rep/name)

def b_loop(src,dst,save,fresh=False):
    all_data=[]
    for s in SEEDS:
        for v in ("v3","v9e","script"):
            root=src/v/f"seed{s}"
            p=load(root/"plan.json")
            require_equal((p["start"],p["n"],p["seed"],p["profiles"],p["kind"],p["arms"],p["lags"],p["selectors"]),
                (1005000,4,s,["base"],v,["Watch"],list(LAGS),["Model"] if v!="script" else ["Rule","Push"]),"B plan")
            all_data.append(game_read(root,save or fresh))
    data=combine(all_data)
    need(len(data[0])==576,"B sample size")
    rows=export(data,dst)
    matched=[r for other in ("v3","Rule","Push") for r in matching(data,("v9e","Watch"),(other,"Watch"))]
    table(dst/"paired.csv",matched)
    table(dst/"by_seed.csv",[r for other in ("v3","Rule","Push") for r in matching(data,("v9e","Watch"),(other,"Watch"),["profile","seed"])])
    item=next(x for x in rows if x["method"]=="v9e")
    gate=load(E/"B9/val-results/decision.json")["passed"] and item["proposed_distinct"]>=4 and item["proposed_dominant"]<=.8 and item["executed"]>0
    write(dst/"summary.json",dict(methods=rows,paired=matched,passed=gate))
    if save:
        for s in SEEDS:
            for v in ("v3","v9e","script"):keep_batch(src/v/f"seed{s}",E/"Loop"/v/f"seed{s}")
        archive(dst,E/"Loop/derived")
    elif not fresh:
        for f in dst.iterdir():require_equal(normhash(f),normhash(src/"derived"/f.name),f.name)
    print("B PASS",gate)
    for r in rows:
        print(*(r[k] for k in ["method","games","wins","issued","executed","proposed_dominant","executed_dominant",
              "E2","continued_bad","tokens_per_game","ai_p99","p50_ms","p95_ms"]))
if __name__=="__main__":
    if len(sys.argv)>2 and sys.argv[2]=="--archive":b_loop(Path(sys.argv[1]),Path(sys.argv[1])/"derived",True)
    elif len(sys.argv)>2 and sys.argv[2]=="--fresh":b_loop(Path(sys.argv[1]),Path(sys.argv[1])/"derived",False,True)
    else:b_loop(E/"Loop",Path(sys.argv[1]),False)
