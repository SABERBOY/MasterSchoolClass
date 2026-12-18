from b_rank import *
from b_audit import transcript,decisions,describe,pairs
from b_files import copy

def check_scores(v,q,row,group):
    probes=row["probes"]
    need(len(probes)==len(group)==5,"probe count")
    labels={};order=POSTURES[::-1] if v.endswith("-reverse") else POSTURES
    obs=set()
    for tag,p,w in zip(order,probes,group):
        need(p["tag"]==tag and p["raw"] in ("Y","N") and p["ms"]>0,"tag or latency")
        scores={y["token"]:y["logprob"] for y in p["scores"]}
        require_equal(set(scores),{"Y","N"},"binary scores")
        need(abs(scores["Y"]-scores["N"]-p["value"])<1e-8 and len(scores)==len(p["scores"]),"score")
        need(scores[p["raw"]]>=max(scores.values())-1e-7,"non-greedy probe")
        labels[tag]=p["value"]
        need(w["model"]=="lab-qwen" and w["temperature"]==0 and w["seed"]==17 and w["logprobs"] and
            w["top_logprobs"]==2 and w["structured_outputs"]["choice"]==["Y","N"],"scoring settings")
        need(len(w["messages"])==2 and w["messages"][0]["role"]=="system" and w["messages"][1]["role"]=="user","roles")
        u=w["messages"][1]["content"];obs.add(u)
        need(("近两秒" in u or "Last up to" in u)==q["history"],"history flag")
        need(all(str(q[k]) in u for k in ["blue_hp","red_hp","blue_alive","red_alive"]),"HP")
        need(all(f'{q[k]:.1f}' in u for k in ["distance","pad_distance"]),"distance")
        if q["history"]:
            need(f'{q["hp_swing"]:+d}' in u and (f'{q["closing"]:+.1f}' in u or abs(q["closing"])<.05),"trend")
        need(all(x not in u for x in OPP+POSTURES+["request_id","episode","snapshot_tick","selector"]),"leakage")
    need(len(obs)==1,"not independent")
    for k in ("prompt_tokens","completion_tokens"):require_equal(row[k],sum(r[k] for r in probes),k)
    need(row["inference_ms"]>=sum(r["ms"] for r in probes)-.01,"bundle clock")
    choice=max(POSTURES,key=lambda k:labels[k])
    require_equal(choice,row["tag"],"independent argmax")
    need(row["backend"]=="vllm" and all(row[k]==q[k] for k in ("episode","request_id","snapshot_tick")),"RPC")
    return labels

def ranktrace(folder,v,qs):
    need(load(folder/"protocol.json")["version"]==v,"probe variant")
    rows=lines(folder/"rpc.jsonl")
    need(len(rows)==len(qs)==len(load(folder/"clock.json")["roundtrip_ms"]),"incomplete")
    for x,q in zip(rows,qs):
        need(not x["error"] and x["query"]==q,"audit query")
        check_scores(v,q,x["reply"],x["wire"])
    return rows

def score_set(folder,v,data):
    items=ranktrace(folder/"pairs"/v,v,inputs(data)[0])
    a=[];b=[];c=items[128:]
    for i in range(64):
        x,y=sorted(items[i*2:i*2+2],key=lambda r:not r["query"]["history"])
        for m,n in zip(x["wire"],y["wire"]):
            need(m["messages"][0]==n["messages"][0] and m["messages"][1]["content"].startswith(n["messages"][1]["content"]),"history pair")
        a.append(x);b.append(y)
    q=inputs(data,"history")[0]
    rev=ranktrace(folder/"reverse"/v,v+"-reverse",q)
    for x,y in zip(a,rev):require_equal(x["wire"],y["wire"][::-1],"reversal")
    n=sum(x==y for x,y in zip(decisions(a),decisions(rev)))
    r=describe(a)
    changed=sum(x!=y for x,y in zip(decisions(a),decisions(b)))
    hold=decisions(c).count("Hold")
    counts=Counter(sum(p["raw"]=="Y" for p in x["reply"]["probes"]) for x in a)
    ties=sum(sorted(p["value"] for p in x["reply"]["probes"])[-2]==max(p["value"] for p in x["reply"]["probes"]) for x in a)
    gate=r["distinct"]>=4 and r["dominant"]<=.8 and not r["no_pad_hold"] and not hold and changed>0 and n==64
    r.update(changed=changed,reverse_same=n,constructed_hold=hold,all_no=counts[0],all_yes=counts[5],ties=ties,
        over_500=sum(x["reply"]["inference_ms"]>500 for x in a),all_tokens=describe(items)["tokens"])
    return dict(version=v,**r,basic_gate=gate),a,b,c,rev

def screen_rank(folder,out,variants=PROBES):
    data=observations(folder);out.mkdir(exist_ok=False,parents=True)
    require_equal(data,observations(E/"B/screen"),"calibration batch")
    transcript(folder/"warm","v3",[query(0),query(1)])
    rows=[];cases=[]
    for v in variants:
        syn=ranktrace(folder/"synth"/v,v,synthetic())
        expected=[x[-1] for x in load(ROOT/"results/screen/cases.json")]
        good=sum(x==y for x,y in zip(expected,decisions(syn)))
        r,A,B,C,R=score_set(folder,v,data)
        r.update(synthetic=good,coverage=len(set(decisions(syn))),eligible=r["basic_gate"] and good>=8 and len(set(decisions(syn)))==5)
        rows.append(r)
        for kind,t in zip(("synthetic","history","no_history","no_pad","reverse"),(syn,A,B,C,R)):
            for j,x in enumerate(t):
                reply=x["reply"];p=reply["probes"]
                cases.append(dict(version=v,condition=kind,i=j,expected=expected[j] if kind=="synthetic" else "",choice=reply["tag"],
                    positive=sum(i["raw"]=="Y" for i in p),**{i["tag"]:i["value"] for i in p},ms=reply["inference_ms"]))
        print(r)
    passed=sorted([r for r in rows if r["eligible"]],key=lambda r:(-r["synthetic"],-r["distinct"],r["dominant"],r["all_tokens"],variants.index(r["version"])))
    table(out/"screen.csv",rows);table(out/"scores.csv",cases)
    write(out/"decision.json",dict(selected=passed[0]["version"] if passed else None,screen=rows))
def validate_rank(folder,out,v):
    out.mkdir(parents=True,exist_ok=False)
    data=observations(folder);qs=inputs(data,"history")[0]
    baseline,V,W,Y=pairs(folder,"v3",data)
    rec,A,B,C,R=score_set(folder,v,data)
    T=ranktrace(folder/"repeat"/v,v,qs);H=ranktrace(folder/"wording"/v,v+"-wording",qs)
    for x,t,h in zip(A,T,H):
        need(x["wire"]==t["wire"],"identical repeat")
        for a,b in zip(x["wire"],h["wire"]):
            need(a["messages"][1]==b["messages"][1] and a["messages"][0]["content"].splitlines()[:-1]==b["messages"][0]["content"].splitlines()[:-1]
                 and a["messages"][0]!=b["messages"][0],"changed wording")
    same=sum(x==y for x,y in zip(decisions(A),decisions(T)))
    order=sum(x==y for x,y in zip(decisions(A),decisions(H)))
    result=dict(baseline=baseline,selected=rec,repeat=same,wording_same=order,passed=rec["basic_gate"] and same==64 and order>=48)
    table(out/"cases.csv",[dict(index=j,old=V[j]["reply"]["tag"],selected=A[j]["reply"]["tag"],no_history=B[j]["reply"]["tag"],
        reversed=R[j]["reply"]["tag"],wording=H[j]["reply"]["tag"],repeat=T[j]["reply"]["tag"]) for j in range(64)])
    write(out/"decision.json",result);print(result)

if __name__=="__main__":
    folder,out=map(Path,sys.argv[1:3])
    if len(sys.argv)==3:screen_rank(folder,out)
    else:validate_rank(folder,out,load(Path(sys.argv[3]))["selected"])
