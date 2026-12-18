"""L2: same 432 E decisions. Separate the displayed precision of geometry from the rest of a method.
Recomputation is local unless --collect is explicitly selected.
"""
from common import *
from i_ablate import cohort,variants,visible_cases,score,submit,gpu,NOW
from f_collect import crossed_schedule
from l_matched import canonical,export_matched
from datetime import datetime
import contextlib,copy,http.client,argparse

LEVELS=("direct0","direct1","numeric0","numeric1","full")
REFERENCE={"numeric1":"numeric","full":"full"}
PAIR=(("direct1","direct0"),("numeric1","numeric0"),("full","numeric1"),("full","direct1"),
      ("full","direct0"),("numeric1","direct1"),("numeric0","direct0"))
WIDTH=36
TEMPLATE_SHA="5e214d3130f7b4eab582a0e3c9a38b0ebaf9ad3296d4d89031adde093ffaf0c4"

def old_template():
    source=E/"F"/crossed_schedule()[0]["name"]/"v3/rpc.jsonl"
    wire=lines(source)[2]["wire"]
    wire["messages"][-1]["content"]=""
    require_equal(canonical(wire),TEMPLATE_SHA,"fixed v3 template and sampler")
    return wire

def direct(q,template,digits):
    need(q["history"] and digits in (0,1),"v3 operands")
    t=copy.deepcopy(template)
    d,p,v=[q[k] for k in ("distance","pad_distance","closing")]
    numbers=f'{q["blue_hp"]},{q["red_hp"]},{q["blue_alive"]},{q["red_alive"]},{d:.{digits}f},{p:.{digits}f}'
    t["messages"][-1]["content"]=numbers+f'; trend {q["hp_swing"]:+d},{v:+.{digits}f}'
    return t

def validate_old(template):
    n=0
    for b in crossed_schedule():
        for x in lines(E/"F"/b["name"]/"v3/rpc.jsonl")[2:]:
            if direct(x["query"],template,0)!=x["wire"]:raise ValueError("F direct rendering "+x["query"]["episode"])
            n+=1
    require_equal(n,13952,"all non-warm archived F direct prompts")
    return n

def payload(source,template,mode):
    need(mode in LEVELS,"L condition")
    q=source["query"]
    if mode.startswith("direct"):return [("choose",direct(q,template,int(mode[-1])))]
    if mode=="full":return list(zip(POSTURES,variants(source["wire"],"full")))
    data=variants(source["wire"],"numeric")
    def numeric(k):
        return (f'Blue {q["blue_alive"]} players with {q["blue_hp"]} HP. Red {q["red_alive"]} with {q["red_hp"]} HP. '
            f'Separation {q["distance"]:.{k}f}. Pad {q["pad_distance"]:.{k}f}.'+NOW+
            f'change in Blue HP lead {q["hp_swing"]:+d}, gap shrank by {q["closing"]:+.{k}f}.')
    for item in data:
        require_equal(item["messages"][1]["content"],numeric(1),"I displayed values")
        if mode=="numeric0":item["messages"][1]["content"]=numeric(0)
    return list(zip(POSTURES,data))

def orders(cases):
    for i in range(0,len(cases),WIDTH):
        chosen=cases[i:i+WIDTH]
        sequence=[(chosen[0]["case_id"],"direct0",True),(chosen[1]["case_id"],"numeric1",True)]
        for j,r in enumerate(chosen,i):
            offset=j%len(LEVELS)
            sequence.extend((r["case_id"],k,False) for k in LEVELS[offset:]+LEVELS[:offset])
        yield f"block{i//WIDTH+1:02d}",sequence

def make_plan(picks,source):
    templ=old_template()
    tally={k:set() for k in LEVELS};count=warm=0
    for _,order in orders(picks):
        for cid,mode,boot in order:
            q=payload(source[cid],templ,mode)
            if boot:warm+=len(q)
            else:
                tally[mode].add(canonical([body for _,body in q]))
                count+=len(q)
    need(count==7344 and warm==72,"expected calls")
    ids=[d["case_id"] for d in picks]
    require_equal(ids,load(E/"I/plan.json")["ids"],"same 432 states as I")
    return dict(states=ids,source=normhash(E/"E/derived/decisions.csv"),conditions=list(LEVELS),
            pairs=[list(p) for p in PAIR],stride=WIDTH,revision=load(E/"B9/val/plan.json")["revision"],
            expected=count,warm=warm,unique={k:len(v) for k,v in tally.items()},template=TEMPLATE_SHA,
            f_direct_recreated=validate_old(templ)),templ

def response(shots):
    need(len(shots) in (1,5),"one selection or five ratings")
    if len(shots)==1:
        x=shots[0];r=x["response"]
        need(len(r["choices"])==1 and r["model"]=="lab-qwen" and r["choices"][0]["finish_reason"]=="stop","direct completion")
        z=r["choices"][0]["message"]["content"]
        usage=r["usage"]
        need(z in POSTURES and x["elapsed_ms"]>0,"direct label")
        need(usage["total_tokens"]==usage["prompt_tokens"]+usage["completion_tokens"] and min(usage["prompt_tokens"],usage["completion_tokens"])>0,"direct tokens")
        return z,None,None,[None]*len(POSTURES),usage["total_tokens"]
    replies=[score(x) for x in shots]
    scores=[v for v,_,n in replies];best=max(scores)
    return POSTURES[scores.index(best)],int(all(t=="N" for v,t,n in replies)),int(scores.count(best)>1),scores,sum(n for v,t,n in replies)

def collect(dest):
    k=load(E/"K/derived/summary.json")
    require_equal([k["batches"],k["live"],k["scripts"]],[120,14976,9216],"K first")
    picks,source,_,missing=cohort()
    need(not missing,"one observation per match")
    plan,templ=make_plan(picks,source)
    if not dest.exists():
        dest.mkdir(parents=True)
        write(dest/"plan.json",plan)
    require_equal(load(dest/"plan.json"),plan,"locked conditions")
    with contextlib.closing(http.client.HTTPConnection("127.0.0.1",18471,timeout=65)) as client:
        for name,order in orders(picks):
            folder=dest/name
            if (folder/"closed.json").is_file():
                require_equal(load(folder/"closed.json")["checksum"],normhash(folder/"items.jsonl"),"saved block")
                continue
            folder.mkdir()
            client.request("GET","/version");version=json.loads(client.getresponse().read())
            require_equal(version,load(E/"B9/val/plan.json")["version"],"version")
            write(folder/"started.json",dict(utc=datetime.utcnow().isoformat()+"Z",device=gpu(),version=version))
            print("L BEGIN",name,flush=True)
            with (folder/"items.jsonl").open("x",encoding="utf8",newline="\n") as f:
                for cid,mode,boot in order:
                    shots=[]
                    for aim,body in payload(source[cid],templ,mode):
                        record=dict(case_id=cid,mode=mode,tag=aim,warm=boot,**submit(client,body))
                        f.write(json.dumps(record,ensure_ascii=False,allow_nan=False,separators=(",",":"))+"\n");f.flush()
                        shots.append(record)
                    response(shots)
            write(folder/"closed.json",dict(utc=datetime.utcnow().isoformat()+"Z",device=gpu(),checksum=normhash(folder/"items.jsonl")))
            print("L SAVED",name,flush=True)


def previous():
    proof={}
    for i in range(1,13):
        for x in lines(E/f"I/block{i:02d}/items.jsonl"):
            if not x["warm"] and x["mode"] in REFERENCE.values():
                k=x["case_id"],x["mode"],x["tag"]
                need(k not in proof,"I entry duplicate")
                proof[k]=x
    need(len(proof)==432*10,"I matching wires")
    return proof

def check_block(folder,order,src,templ,original,cases,branches):
    begin=load(folder/"started.json");end=load(folder/"closed.json")
    require_equal(begin["version"],load(E/"B9/val/plan.json")["version"],"vllm release")
    need(begin["utc"]<end["utc"] and end["checksum"]==normhash(folder/"items.jsonl"),"L file integrity")
    stream=lines(folder/"items.jsonl")
    data=[];j=0;warm=Counter()
    for cid,mode,boot in order:
        expected=payload(src[cid],templ,mode)
        group=stream[j:j+len(expected)];j+=len(expected)
        need(len(group)==len(expected),"L missing response")
        for point,(tag,wire) in zip(group,expected):
            require_equal((point["case_id"],point["mode"],point["tag"],point["warm"]),(cid,mode,tag,boot),"L order")
            if point["wire"]!=wire:raise ValueError("changed input "+cid+"/"+mode+"/"+tag)
        selected,all_no,tie,scores,tokens=response(group)
        if boot:
            warm.update(requests=1,inferences=len(group),tokens=tokens)
            continue
        historical=None;change=None
        if mode in REFERENCE:
            reference=[original[cid,REFERENCE[mode],z] for z in POSTURES]
            need(all(x["wire"]==y["wire"] for x,y in zip(group,reference)),"I wire mismatch")
            historical,_,_,past,_=response(reference)
            change=max(abs(a-b) for a,b in zip(scores,past))
        b=branches[cid];ctx=cases[cid]
        need(b["Rule"]["hash"]==ctx["hash"],"E branch identity")
        best=max(b[v]["score"] for v in POSTURES)
        data.append(dict(**{k:ctx[k] for k in ("case_id","profile","seed","opponent","scene","lag","tick","hash","immediate","episode","id")},
            mode=mode,tag=selected,action=b[selected]["actions"],rule_action=b["Rule"]["actions"],score=b[selected]["score"],
            rule_score=b["Rule"]["score"],local_best=int(abs(best-b[selected]["score"])<=.0001),
            all_no=all_no,tie=tie,wire=canonical([x["wire"] for x in group]),old=historical,max_difference=change,
            tokens=tokens,ms=sum(x["elapsed_ms"] for x in group),inferences=len(group),
            **{"value_"+z:d for z,d in zip(POSTURES,scores)}))
    need(j==len(stream)==618 and len(data)==180 and warm["inferences"]==6 and warm["requests"]==2,"L exact block count")
    budget=dict(block=folder.name,begin=begin["utc"],end=end["utc"],requests=len(data),inferences=len(stream)-warm["inferences"],
         tokens=sum(x["tokens"] for x in data),warm_requests=warm["requests"],warm_inferences=warm["inferences"],warm_tokens=warm["tokens"])
    return data,budget

def describe(items):
    n=len(items);freq=Counter(r["tag"] for r in items)
    rep=grouped(items,["wire"]);multiple=[rows for rows in rep.values() if len(rows)>1]
    again=[r for r in items if r["old"] is not None]
    rating=items[0]["mode"] not in ("direct0","direct1")
    return dict(n=n,distinct=len(freq),main=max(POSTURES,key=lambda k:freq[k]),dominant=max(freq.values())/n,
        **{z:freq[z] for z in POSTURES},
        unique=len(rep),repeated=len(multiple),repeated_same=sum(len({r["tag"] for r in g})==1 for g in multiple),
        all_no=sum(r["all_no"] for r in items) if rating else None,ties=sum(r["tie"] for r in items) if rating else None,
        rule_same=sum(r["tag"]==r["immediate"] for r in items),rule_action_same=sum(r["action"]==r["rule_action"] for r in items),
        best=sum(r["local_best"] for r in items),mean_score=float(np.mean([r["score"] for r in items])),
        minus_rule=float(np.mean([r["score"]-r["rule_score"] for r in items])),
        reference=len(again),same_as_I=sum(r["tag"]==r["old"] for r in again) if again else None,
        max_score_change=max(r["max_difference"] for r in again) if again else None,
        tokens=sum(r["tokens"] for r in items),mean_tokens=float(np.mean([r["tokens"] for r in items])),
        calls=sum(r["inferences"] for r in items),median_ms=float(np.median([r["ms"] for r in items])),
        p95_ms=float(np.quantile([r["ms"] for r in items],.95)))

def paired(data,by):
    for keys,subset in grouped(data,by).items():
        points=grouped(subset,["case_id"])
        groups=[{r["mode"]:r for r in rs} for rs in points.values()]
        need(all(set(k)==set(LEVELS) for k in groups) and len(groups)*len(LEVELS)==len(subset),"complete L cases")
        for x,y in PAIR:
            links=[(g[x],g[y]) for g in groups]
            scores=[a["score"]-b["score"] for a,b in links]
            which=sum(a["tag"]!=b["tag"] for a,b in links)
            action=sum(a["action"]!=b["action"] for a,b in links)
            need(action<=which,"action requires choice difference")
            yield dict(**dict(zip(by,keys)),x=x,y=y,n=len(links),changed=which,action_changed=action,
              push_delta=sum((a["tag"]=="Push")-(b["tag"]=="Push") for a,b in links)/len(links),
              higher=sum(t>.0001 for t in scores),same=sum(abs(t)<=.0001 for t in scores),lower=sum(t<-.0001 for t in scores),
              mean_score_delta=float(np.mean(scores)),median=float(np.median(scores)),
              mean_token_delta=float(np.mean([a["tokens"]-b["tokens"] for a,b in links])))

def audit(source,dest,save=False):
    is_archive=source.resolve()==(E/"L").resolve()
    need(not save or (not is_archive and not (E/"L").exists()),"new archive")
    picks,inputs,forks,miss=cohort()
    need(not miss,"coverage")
    plan,templ=make_plan(picks,inputs)
    require_equal(load(source/"plan.json"),plan,"L protocol")
    original=previous()
    cases={r["case_id"]:r for r in picks}
    ids=visible_cases(inputs)
    rows=[];cost=[]
    last=load(E/"K/derived/summary.json")["last"]
    for folder,order in orders(picks):
        z,m=check_block(source/folder,order,inputs,templ,original,cases,forks)
        need(last<m["begin"]<m["end"],"K and L production sequence")
        rows.extend(z);cost.append(m);last=m["end"]
    for r in rows:r["visible_id"]=ids[r["case_id"]]
    kept=[r for r in rows if r["visible_id"]==r["case_id"]]
    need(len(rows)==2160 and len(kept)==2060,"L cases and visible rows")
    totals=bins(rows,["mode"],describe)
    require_equal({r["mode"]:r["unique"] for r in totals},plan["unique"],"L prompt multiplicities")
    bill={k:sum(x[k] for x in cost) for k in ("requests","inferences","tokens","warm_requests","warm_inferences","warm_tokens")}
    require_equal((bill["requests"],bill["inferences"],bill["warm_requests"],bill["warm_inferences"]),(2160,7344,24,72),"L accounts")
    summary=dict(states=len(cases),unique=len(set(ids.values())),first=cost[0]["begin"],last=last,**bill)
    dest.mkdir(parents=True,exist_ok=False)
    for title,units,by in [("total",rows,[]),("visible",kept,[]),("by_map",rows,["profile"])]:
        table(dest/(title+".csv"),bins(units,by+["mode"],describe))
        table(dest/(title+"_pairs.csv"),paired(units,by))
    table(dest/"states.csv",rows);table(dest/"cost.csv",cost)
    write(dest/"summary.json",summary)
    export_matched(dest/"prefixes")
    if save:
        archive(source,E/"L")
        for folder,_ in orders(picks):archive(source/folder,E/"L"/folder)
        archive(dest,E/"L/derived");archive(dest/"prefixes",E/"L/derived/prefixes")
    elif is_archive:
        for file in dest.rglob("*"):
            if file.is_file():require_equal(normhash(file),normhash(E/"L/derived"/file.relative_to(dest)),file.name)
    print("L PASS",summary,flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("dest",type=Path)
    p.add_argument("--source",type=Path)
    p.add_argument("--collect",action="store_true")
    p.add_argument("--archive",action="store_true")
    a=p.parse_args()
    if a.collect:collect(a.dest)
    else:audit(a.source or E/"L",a.dest,a.archive)
