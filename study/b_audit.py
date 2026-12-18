"""Read unmodified vLLM transcripts, check pairing, and select only by the prewritten rule."""
from b_collect import *
def observations(folder):
    cfg=load(folder/"plan.json")
    data=lines(folder/"states/queries.jsonl")
    ix=[i for i,r in enumerate(data) if r["snapshot_tick"]>=20]
    ids=[ix[i] for i in np.linspace(0,len(ix)-1,num=64,dtype=int)]
    require_equal(cfg["indices"],ids,"validation sampler")
    need(len(set(ids))==64 and 2004000<=cfg["first"]<2100000,"validation ids")
    selected=[data[i] for i in ids]
    require_equal(cfg["no_cover"],inputs(selected)[1],"counterfactual ids")
    return selected

def check_cipher(v,q,r,wire):
    codes=CODES.get(v.split("-")[0],POSTURES)
    require_equal(wire["structured_outputs"]["choice"],codes,"choice order")
    need(wire["temperature"]==0 and wire["seed"]==17 and wire["model"]=="lab-qwen" and wire["max_tokens"]==8,"sampler")
    need(r["tag"] in POSTURES and r["backend"]=="vllm" and r["prompt_tokens"]>0 and r["completion_tokens"]>0 and r["inference_ms"]>0,"inference")
    need(all(q[k]==r[k] for k in ["episode","request_id","snapshot_tick"]),"route")
    if v.split("-")[0] in CODES:
        require_equal(codes[POSTURES.index(r["tag"])],r["raw"],"semantic translation")
        need(wire["logprobs"] and len(r["scores"])>=1 and all(np.isfinite(x["logprob"]) for x in r["scores"]),"score fields")
        system=wire["messages"][0]["content"];obs=wire["messages"][1]["content"]
        perm={"reverse":(4,3,2,1,0),"shift":(2,3,4,0,1),"braid":(1,3,0,4,2),"extra":(3,1,4,2,0)}
        expected=[codes[i] for i in perm.get(v.partition("-")[2],range(5))]
        require_equal([x for x in sorted(codes,key=lambda c:system.index("["+c+"]"))],expected,"legend order")
        need((("最近至多两秒" in obs) or ("近两秒" in obs))==q["history"] and ("保护耗尽" in obs)==(q["pad_distance"]<0),"observations")
        for k in ["blue_hp","red_hp","blue_alive","red_alive"]:need(str(q[k]) in obs,"state field")
        need(f'{q["distance"]:.1f}' in obs and (q["pad_distance"]<0 or f'{q["pad_distance"]:.1f}' in obs),"rounded geometry")
        need(all(s not in obs for s in OPP+POSTURES+["episode","request_id","snapshot_tick","seed","history","Counter"]),"hidden identifier")

def transcript(path,v,qs):
    cfg=load(path/"protocol.json");times=load(path/"clock.json")
    trace=lines(path/"rpc.jsonl")
    need(len(trace)==len(qs)==cfg["n"]==len(times["roundtrip_ms"]) and cfg["version"]==v,"length or version")
    for x,q in zip(trace,qs):
        require_equal(x["query"],q,str(path))
        need(x["error"]=="","backend failure")
        check_cipher(v,q,x["reply"],x["wire"])
    return trace

def decisions(rows):
    return [r["reply"]["tag"] for r in rows]
def describe(rows):
    counts=Counter(decisions(rows));n=len(rows)
    absent=[x for x in rows if x["query"]["pad_distance"]<0]
    replies=[x["reply"] for x in rows]
    ms=[x["inference_ms"] for x in replies]
    return dict(n=n,**{z:counts[z] for z in POSTURES},distinct=len(counts),dominant=max(counts.values())/n,
       entropy_bits=-sum(x/n*math.log2(x/n) for x in counts.values()),no_pad=len(absent),no_pad_hold=decisions(absent).count("Hold"),
       prefix_fragment=sum(any(not u["token"] for u in x.get("scores",[])) for x in replies),
       tokens=sum(x["prompt_tokens"]+x["completion_tokens"] for x in replies),p50_ms=float(np.median(ms)),
       p95_ms=float(np.quantile(ms,.95)),max_ms=max(ms))

def pairs(folder,v,data):
    trace=transcript(folder/"pairs"/v,v,inputs(data)[0])
    A=[];B=[]
    for j in range(64):
        a,b=sorted(trace[j*2:j*2+2],key=lambda x:not x["query"]["history"])
        A.append(a);B.append(b)
        x,y=a["wire"]["messages"],b["wire"]["messages"]
        need(x[:-1]==y[:-1] and x[-1]["content"].startswith(y[-1]["content"]) and x[-1]!=y[-1],"history content")
        need(b["query"]["closing"]==b["query"]["hp_swing"]==0,"history leakage")
    C=trace[128:]
    ca=describe(A);cb=describe(B);cc=describe(C)
    changed=sum(x!=y for x,y in zip(decisions(A),decisions(B)))
    passed=ca["distinct"]>=4 and ca["dominant"]<=.8 and ca["no_pad_hold"]==0 and cc["no_pad_hold"]==0 and changed>=1
    return dict(version=v,**ca,changed=changed,constructed_hold=cc["no_pad_hold"],passed=passed,
                all_tokens=ca["tokens"]+cb["tokens"]+cc["tokens"]),A,B,C

def screen(folder,out,variants=SCREEN):
    out.mkdir(parents=True,exist_ok=False)
    data=observations(folder)
    transcript(folder/"warm","v3",[query(0),query(1)])
    lab=[];rows=[];unit=[]
    for v in variants:
        synth=transcript(folder/"synth"/v,v,synthetic())
        target=[x[-1] for x in load(ROOT/"results/screen/cases.json")]
        correct=sum(x==y for x,y in zip(decisions(synth),target))
        for i,(x,y) in enumerate(zip(decisions(synth),target)):unit.append(dict(version=v,i=i+1,target=y,choice=x,match=int(x==y)))
        r,a,b,c=pairs(folder,v,data)
        rows.append(dict(**r,synthetic_match=correct))
        for k,m in zip(("history","current","counterfactual","synthetic"),(a,b,c,synth)):lab.append(dict(version=v,condition=k,**describe(m)))
    candidates=[r for r in rows if r["passed"] and r["version"] in ("v7h","v7a","v7n")]
    candidates.sort(key=lambda r:(-r["synthetic_match"],-r["distinct"],r["dominant"],r["all_tokens"],variants.index(r["version"])))
    selected=candidates[0]["version"] if candidates else None
    table(out/"screen.csv",rows);table(out/"conditions.csv",lab);table(out/"unit.csv",unit)
    write(out/"decision.json",dict(selected=selected,order=[r["version"] for r in candidates],screen=rows))
    for r in rows:print(*(r[x] for x in ["version",*POSTURES,"changed","constructed_hold","synthetic_match","passed"]))
    print("selected",selected)

def validate(folder,out,selected):
    out.mkdir(exist_ok=False,parents=True)
    data=observations(folder)
    transcript(folder/"warm","v3",[query(0),query(1)])
    baseline,V,W,Y=pairs(folder,"v3",data);item,A,B,C=pairs(folder,selected,data)
    qs=inputs(data,"history")[0]
    R=transcript(folder/"reverse",selected+"-reverse",qs);T=transcript(folder/"repeat",selected,qs)
    n=sum(x==y for x,y in zip(decisions(A),decisions(R)))
    repeat=sum(x==y for x,y in zip(decisions(A),decisions(T)))
    need([x["wire"] for x in A]==[x["wire"] for x in T],"identical presentation")
    need([x["wire"]["messages"][-1] for x in A]==[x["wire"]["messages"][-1] for x in R],"order changed the observation")
    result=dict(baseline=baseline,selection=item,stable=repeat,reverse_same=n,reverse_fraction=n/64,reverse=describe(R),
          passed=item["passed"] and n>=48 and repeat==64)
    table(out/"conditions.csv",[dict(version=v,condition=c,**describe(rows)) for v,c,rows in [
        ("v3","history",V),("v3","current",W),("v3","counterfactual",Y),(selected,"history",A),(selected,"current",B),
        (selected,"counterfactual",C),(selected,"reversed",R),(selected,"repeat",T)]])
    table(out/"cases.csv",[dict(index=i,**{k:A[i]["query"][k] for k in ["blue_hp","red_hp","blue_alive","red_alive","distance","pad_distance","hp_swing","closing"]},
        old=V[i]["reply"]["tag"],selected=A[i]["reply"]["tag"],no_history=B[i]["reply"]["tag"],
        reversed=R[i]["reply"]["tag"],repeat=T[i]["reply"]["tag"]) for i in range(64)])
    write(out/"decision.json",result)
    print(result)
if __name__=="__main__":
    folder=Path(sys.argv[1]);out=Path(sys.argv[2])
    if len(sys.argv)==3:screen(folder,out)
    else:validate(folder,out,load(Path(sys.argv[3]))["selected"])
