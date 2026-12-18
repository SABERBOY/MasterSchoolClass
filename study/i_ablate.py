"""Matched numeric-only/history/wording controls from E. No model request during recomputation."""
from common import *
from b_collect import gpu
from datetime import datetime
import time,copy,http.client,contextlib,re,argparse
VARIANTS=("full","current","numeric","numeric_current","wording")
COMPS=[("full",k) for k in VARIANTS[1:]]+[("numeric","numeric_current"),("current","numeric_current")]
BLOCK=36
ORDER="Y means a good match. N means a poor match."
INVERT="N means a poor match. Y means a good match."
NOW=" Last up to 2 s: "

def cohort():
    path=E/"E"
    chosen={}
    missing=[]
    episodes={x["episode"]:x for x in records(path/"derived","units")}
    candidates=grouped(records(path/"derived","decisions"),["episode"])
    for ep,r in episodes.items():
        g=candidates.pop((ep,),[])
        require_equal(len(g),int(r["executed"]),"first opportunities")
        if g:
            chosen[ep]=min(g,key=lambda x:hashlib.sha256(("I|"+x["case_id"]).encode()).digest())
        else:missing.append(ep)
    need(len(episodes)==432 and not candidates,"source games")
    picks=sorted(chosen.values(),key=lambda r:r["case_id"])
    need(len({r["case_id"] for r in picks})==len(picks),"unique cases")
    need(len(picks)>=2,"no warm data")
    source={};outcomes={};keys={r["case_id"] for r in picks}
    for s in SEEDS:
        for x in lines(path/f"seed{s}/reask/rpc.jsonl"):
            q=x["query"];ep=q["episode"].removeprefix("e_")
            if ep not in chosen or q["request_id"]!=int(chosen[ep]["id"]):continue
            d=chosen[ep];cid=d["case_id"]
            need(cid not in source and str(s)==d["seed"] and int(d["tick"])==q["snapshot_tick"] and x["reply"]["tag"]==d["fresh"],"case join")
            source[cid]=x
        for b in records(path/f"seed{s}/original","branches"):
            if b["case_id"] in keys:
                case=outcomes.setdefault(b["case_id"],{})
                need(b["tag"] not in case,"duplicate branch")
                case[b["tag"]]=dict(score=float(b["score"]),actions=b["actions"],hash=b["hash"],tick=b["tick"])
    require_equal(set(source),keys,"all question states")
    for d in picks:
        f=outcomes[d["case_id"]]
        need(set(f)==set(POSTURES+["Rule"]) and all(r["hash"]==d["hash"] and r["tick"]==d["tick"] for r in f.values()),"common history")
    return picks,source,outcomes,missing

def variants(original,arm):
    """Preserve literal signs in the measured Go text, even for zero."""
    need(arm in VARIANTS,"condition")
    out=copy.deepcopy(original)
    need(len(out)==5 and len({z["messages"][1]["content"] for z in out})==1,"wire")
    for payload in out:
        a,b=payload["messages"]
        need(a["content"].endswith(ORDER) and b["content"].count(NOW)==1,"original text")
        present,past=b["content"].split(NOW)
        tokens=re.findall(r"[+-]?\d+(?:\.\d+)?",present)
        changes=re.findall(r"[+-]?\d+(?:\.\d+)?",past)
        need(len(tokens)==6 and len(changes)==2,"measured operands")
        if arm=="wording":a["content"]=a["content"].removesuffix(ORDER)+INVERT
        if arm.startswith("numeric"):
            head=present.split(" Balance: ")[0]
            present=f"{head} Separation {tokens[4]}. Pad {tokens[5]}."
            past=f"change in Blue HP lead {changes[0]}, gap shrank by {changes[1]}."
        current=arm in ("current","numeric_current")
        b["content"]=present if current else present+NOW+past
        require_equal(re.findall(r"[+-]?\d+(?:\.\d+)?",b["content"]),tokens+([] if current else ["2"]+changes),"operand preservation")
    if arm=="full":require_equal(out,original,"exact prompt")
    return out

def batches(picks):
    for i in range(0,len(picks),BLOCK):
        cases=picks[i:i+BLOCK]
        name=f"block{i//BLOCK+1:02d}"
        ordered=[(r["case_id"],"full",True) for r in (cases+picks)[:2]]
        for j,r in enumerate(cases,i):
            k=j%len(VARIANTS)
            ordered.extend((r["case_id"],v,False) for v in VARIANTS[k:]+VARIANTS[:k])
        yield name,ordered

def score(x):
    raw=x["response"];c=raw["choices"]
    need(len(c)==1 and c[0]["finish_reason"]=="stop" and raw["model"]=="lab-qwen","model or finish")
    token=c[0]["message"]["content"]
    p=c[0]["logprobs"]["content"][0]
    options=p["top_logprobs"]
    op={v["token"]:v["logprob"] for v in options}
    need(len(options)==len(op)==2 and set(op)=={"Y","N"} and token==p["token"] and token in op,"complete Y and N")
    need(all(math.isfinite(z) and z<=.0001 for z in op.values()) and op[token]>=max(op.values())-1e-6,"logprob")
    u=raw["usage"]
    need(u["total_tokens"]==u["prompt_tokens"]+u["completion_tokens"] and min(u["prompt_tokens"],u["completion_tokens"])>0,"tokens")
    need(x["elapsed_ms"]>0,"clock")
    return op["Y"]-op["N"],token,u["total_tokens"]

def submit(client,body):
    raw=json.dumps(body,separators=(",",":"),sort_keys=True).encode()
    begin=time.perf_counter_ns()
    client.request("POST","/v1/chat/completions",body=raw,headers={"Content-Type":"application/json"})
    res=client.getresponse();payload=res.read()
    elapsed=(time.perf_counter_ns()-begin)/1e6
    if res.status!=200:raise RuntimeError(f"local status {res.status}: {payload[:200]}")
    return dict(wire=body,response=json.loads(payload),elapsed_ms=elapsed)

def collect(out):
    need(load(E/"H/derived/summary.json")["all_games"]==2880,"H must be complete")
    picks,source,_,missing=cohort()
    plan=dict(source=normhash(E/"E/derived/decisions.csv"),revision=load(E/"B9/val/plan.json")["revision"],excluded=missing,
              ids=[r["case_id"] for r in picks],orders=list(VARIANTS),stride=BLOCK)
    if not out.exists():
        out.mkdir(parents=True)
        write(out/"plan.json",plan)
    require_equal(load(out/"plan.json"),plan,"locked inputs")
    with contextlib.closing(http.client.HTTPConnection("127.0.0.1",18471,timeout=65)) as client:
        for name,ordered in batches(picks):
            folder=out/name
            if (folder/"closed.json").exists():
                need(load(folder/"closed.json")["checksum"]==normhash(folder/"items.jsonl"),"incomplete part")
                continue
            folder.mkdir()
            client.request("GET","/version");ver=json.loads(client.getresponse().read())
            require_equal(ver,load(E/"B9/val/plan.json")["version"],"vLLM build")
            write(folder/"started.json",dict(utc=datetime.utcnow().isoformat()+"Z",device=gpu(),version=ver))
            print("I BEGIN",name,len(ordered),flush=True)
            with (folder/"items.jsonl").open("x",encoding="utf8",newline="\n") as f:
                for cid,v,warm in ordered:
                    for k,body in zip(POSTURES,variants(source[cid]["wire"],v)):
                        x=dict(case_id=cid,mode=v,tag=k,warm=warm,**submit(client,body))
                        f.write(json.dumps(x,ensure_ascii=False,separators=(",",":"),allow_nan=False)+"\n");f.flush()
                        score(x)
            write(folder/"closed.json",dict(utc=datetime.utcnow().isoformat()+"Z",device=gpu(),checksum=normhash(folder/"items.jsonl")))
            print("I SAVED",name,flush=True)


def totals(rs):
    n=len(rs)
    freq=Counter(e["tag"] for e in rs)
    return dict(n=n,**{k:freq[k] for k in POSTURES},distinct=len(freq),dominant=max(freq.values())/n,
         all_no=sum(e["all_no"] for e in rs),ties=sum(e["tie"] for e in rs),rule_same=sum(e["tag"]==e["immediate"] for e in rs),
         rule_action_same=sum(e["action"]==e["rule_action"] for e in rs),tokens=sum(r["tokens"] for r in rs),
         mean_tokens=float(np.mean([r["tokens"] for r in rs])),max_score_change=max(r["max_score_change"] for r in rs),
         same_as_E=sum(r["tag"]==r["E"] for r in rs),ms50=float(np.quantile([r["ms"] for r in rs],.5)),
         ms95=float(np.quantile([r["ms"] for r in rs],.95)),mean_score=float(np.mean([r["score"] for r in rs])),
         local_best=sum(r["local_best"] for r in rs))

def comparisons(data,by):
    for sub,records0 in grouped(data,by).items():
        grouped_cases=grouped(records0,["case_id"])
        keys=dict(zip(by,sub))
        points=[{r["mode"]:r for r in rs} for rs in grouped_cases.values()]
        need(all(set(rs)==set(VARIANTS) for rs in points),"paired conditions")
        for x,y in COMPS:
            pair=[(g[x],g[y]) for g in points];delta=[a["score"]-b["score"] for a,b in pair]
            yield dict(**keys,x=x,y=y,n=len(pair),different=sum(a["tag"]!=b["tag"] for a,b in pair),
                 actions=sum(a["action"]!=b["action"] for a,b in pair),advantage_delta=float(np.mean(delta)),median=float(np.median(delta)),
                 wins=sum(d>.0001 for d in delta),ties=sum(abs(d)<=.0001 for d in delta),losses=sum(d<-.0001 for d in delta),
                 token_delta=float(np.mean([a["tokens"]-b["tokens"] for a,b in pair])))

def check_block(folder,order,src,choices,outcomes):
    begin=load(folder/"started.json");end=load(folder/"closed.json")
    require_equal(begin["version"],load(E/"B9/val/plan.json")["version"],"vllm")
    need(begin["utc"]<end["utc"] and end["checksum"]==normhash(folder/"items.jsonl"),"I recording")
    transcript=lines(folder/"items.jsonl")
    need(len(transcript)==len(order)*5,"probe length")
    result=[];warm_tokens=0;warm_calls=0
    for j,(cid,v,warm) in enumerate(order):
        shots=transcript[j*5:j*5+5]
        expected=variants(src[cid]["wire"],v)
        need(all((r["case_id"],r["mode"],r["warm"],r["tag"],r["wire"])==(cid,v,warm,k,b) for r,k,b in zip(shots,POSTURES,expected)),"wire or identity")
        triples=[score(r) for r in shots]
        tokens=sum(n for _,_,n in triples)
        if warm:
            warm_tokens+=tokens;warm_calls+=1
            continue
        d=choices[cid];f=outcomes[cid]
        old=[z["value"] for z in src[cid]["reply"]["probes"]]
        score_vec=[r[0] for r in triples]
        high=max(score_vec);selected=POSTURES[score_vec.index(high)]
        result.append(dict(**{k:d[k] for k in ("case_id","profile","seed","opponent","scene","lag","tick","hash","immediate","episode","id")},
             mode=v,E=d["fresh"],tag=selected,tie=int(score_vec.count(high)>1),all_no=int(all(s[1]=="N" for s in triples)),
             action=f[selected]["actions"],rule_action=f["Rule"]["actions"],score=f[selected]["score"],
             local_best=int(abs(f[selected]["score"]-max(f[k]["score"] for k in POSTURES))<=.0001),
             max_score_change=max(abs(a-b) for a,b in zip(old,score_vec)),tokens=tokens,ms=sum(x["elapsed_ms"] for x in shots),
             **{"value_"+k:val for k,val in zip(POSTURES,score_vec)}))
    need(warm_calls==2 and len(result)==len(order)-2,"coverage")
    return result,dict(stage="I",source="I/"+folder.name,version="v9e_ablation",requests=len(result),
            inferences=len(result)*5,tokens=sum(r["tokens"] for r in result),warm_requests=warm_calls,
            warm_inferences=warm_calls*5,warm_tokens=warm_tokens),begin["utc"],end["utc"]

def visible_cases(source):
    # Compare the entire ordered five-question payload. The nonvisible
    # combat identifiers live only in the outer archive record.
    reference=None
    for v in VARIANTS:
        groups=defaultdict(list)
        for cid,item in source.items():
            wire=variants(item["wire"],v)
            key=json.dumps(wire,sort_keys=True,separators=(",",":"),allow_nan=False)
            groups[key].append(cid)
        members={cid:min(group) for group in groups.values() for cid in group}
        if reference is None:reference=members
        else:require_equal(members,reference,"equal input groups across variants")
    require_equal(Counter(Counter(reference.values()).values()),Counter({1:395,2:14,3:3}),"input multiplicity")
    return reference

def repeats(records0):
    parts=list(grouped(records0,["visible_id"]).values())
    many=[g for g in parts if len(g)>1]
    need(len(parts)==412 and len(many)==17 and sum(map(len,many))==37,"duplicate input groups")
    delta=lambda g,k:max(r["value_"+k] for r in g)-min(r["value_"+k] for r in g)
    return dict(inputs=len(parts),repeated=len(many),members=sum(map(len,many)),
           tags_equal=sum(len({r["tag"] for r in g})==1 for g in many),
           same_first_actions=sum(len({r["action"] for r in g})==1 for g in many),
           max_score_span=max(delta(g,k) for k in POSTURES for g in many))

def audit_all(path,out,deep=False,save=False):
    picks,source,outcomes,missing=cohort()
    plan=load(path/"plan.json")
    require_equal(plan,dict(source=normhash(E/"E/derived/decisions.csv"),revision=load(E/"B9/val/plan.json")["revision"],
        excluded=missing,ids=[d["case_id"] for d in picks],orders=list(VARIANTS),stride=BLOCK),"I plan")
    choices={d["case_id"]:d for d in picks}
    data=[];cost=[];clock=[]
    out.mkdir(parents=True,exist_ok=False)
    for name,order in batches(picks):
        rows0,item,t1,t2=check_block(path/name,order,source,choices,outcomes)
        data.extend(rows0);cost.append(item);clock.extend([t1,t2])
    need(clock==sorted(clock) and len(picks)*len(VARIANTS)==len(data),"coverage")
    # Keep the first case in deterministic case-id order for equal start states.
    unique=set();uids=set()
    for r in picks:
        key=tuple(r[k] for k in ("profile","scene","opponent","seed","tick","hash"))
        if key in unique:continue
        unique.add(key);uids.add(r["case_id"])
    reduced=[r for r in data if r["case_id"] in uids]
    members=visible_cases(source)
    for r in data:r["visible_id"]=members[r["case_id"]]
    visible=[r for r in data if r["visible_id"]==r["case_id"]]
    table(out/"repeated.csv",bins(data,["mode"],repeats))
    table(out/"scores.csv",data);table(out/"cost.csv",cost)
    for name,rawdata,group in [("total",data,[]),("by_map",data,["profile"]),("by_lag",data,["profile","lag"]),
                                ("by_seed",data,["profile","seed"]),("dedup",reduced,[]),("dedup_map",reduced,["profile"]),
                                ("visible",visible,[])]:
        table(out/(name+".csv"),bins(rawdata,group+["mode"],totals))
        table(out/(name+"_pairs.csv"),comparisons(rawdata,group))
    summary=dict(source_games=len(picks)+len(missing),states=len(picks),unique=len(unique),visible=len(set(members.values())),missing=len(missing),
       actual_requests=len(data),scored_items=len(data)*5,tokens=sum(e["tokens"] for e in data),
       warmup_items=sum(e["warm_inferences"] for e in cost),warmup_tokens=sum(e["warm_tokens"] for e in cost))
    write(out/"summary.json",summary)
    if save:
        need(deep and not (E/"I").exists(),"new archive location")
        archive(path,E/"I")
        for name,_ in batches(picks):archive(path/name,E/"I"/name)
        archive(out,E/"I/derived")
    elif not deep:
        for file in out.iterdir():require_equal(normhash(file),normhash(path/"derived"/file.name),file.name)
    print("I PASS",summary)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("destination",type=Path);p.add_argument("--collect",action="store_true")
    p.add_argument("--source",type=Path);p.add_argument("--archive",action="store_true")
    a=p.parse_args()
    if a.collect:collect(a.destination)
    else:audit_all(a.source or E/"I",a.destination,a.source is not None,a.archive)
