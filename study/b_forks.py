"""Pair a real model's frozen postures with five-way and reactive branches at identical states."""
from b_audit import *

def action_test(val,picks,folder,live=True,seed=17):
    cfg=load(val/"plan.json")
    start=cfg["first"]
    sm=folder/"source"
    if live:play(sm,"samples",start,16,seed)
    player_meta(sm,"samples",seed,start,16)
    require_equal(lines(sm/"queries.jsonl"),lines(val/"states/queries.jsonl"),"all old snapshots vs new player")
    states=read(sm,"states")
    specs=[]
    for j,k in enumerate(cfg["indices"]):
        s=states[k]
        need(s["index"]==str(k) and len(s["prefix"])*5==int(s["tick"]),"prefix length")
        specs.append(dict(case_id=j,kind="frozen",scene=s["scene"],opponent=s["opponent"],profile=s["profile"],tick=s["tick"],hash=s["hash"],
                   tags="|".join(POSTURES+["Rule"]),prefix=s["prefix"],seed=seed,eligible=s["eligible"]))
    if live:
        table(folder/"specs.csv",specs)
        for batch in ("first","repeat"):
            play(folder/batch,"forks",start,16,seed,wire="shared",branches=(folder/"specs.csv").resolve())
    else:require_equal(read(folder,"specs"),[{k:str(v) for k,v in x.items()} for x in specs],"specs")
    compare(folder/"first",folder/"repeat",["branches"])
    data=grouped(read(folder/"first","branches"),["case_id"])
    selected=read(picks,"cases")
    need(len(selected)==len(specs)==len(data)==64,"sample count")
    details=[]
    names=["old","selected","no_history","reversed","Rule"]
    for j,x in enumerate(specs):
        r=selected[j];u={y["tag"]:y for y in data[str(j),]}
        need(len(u)==6 and set(u)==set(POSTURES+["Rule"]),"all choices present")
        need(int(r["index"])==j and all(y["hash"]==x["hash"] and y["micro"]==x["eligible"] and
            y["scene"]==x["scene"] and y["opponent"]==x["opponent"] and y["tick"]==x["tick"] for y in u.values()),"identity")
        if int(x["eligible"])==0:continue
        scores={k:float(v["score"]) for k,v in u.items()}
        hi=max(scores[k] for k in POSTURES);lo=min(scores[k] for k in POSTURES)
        d=dict(index=j,scene=x["scene"],opponent=x["opponent"],tick=x["tick"],eligible=x["eligible"],
           baseline=float(u["Push"]["baseline"]),best=hi,worst=lo,
           best_tags="|".join(k for k in POSTURES if abs(hi-scores[k])<1e-4),first_variants=len(set(u[k]["actions"] for k in POSTURES)))
        for k in names:
            tag=k if k=="Rule" else r[k]
            d[k+"_tag"]=u[tag]["first"]
            d[k+"_score"]=scores[tag];d[k+"_actions"]=u[tag]["actions"]
        details.append(d)
    def delta(a,b):
        def diff(k):return k[a+"_score"]-k[b+"_score"]
        v=[diff(k) for k in details]
        return dict(x=a,y=b,n=len(v),tag_changed=sum(k[a+"_tag"]!=k[b+"_tag"] for k in details),
            action_changed=sum(k[a+"_actions"]!=k[b+"_actions"] for k in details),mean=float(np.mean(v)),
            median=float(np.median(v)),better=sum(x>1e-4 for x in v),same=sum(abs(x)<=1e-4 for x in v),worse=sum(x< -1e-4 for x in v))
    diffs=[delta("selected",k) for k in names if k!="selected"]
    overview=dict(states=len(specs),eligible=len(details),scenes=len(set(r["scene"] for r in details)),
        mean_spread=float(np.mean([d["best"]-d["worst"] for d in details])),
        max_hits={k:sum(abs(d["best"]-d[k+"_score"])<=1e-4 for d in details) for k in names[:-1]},
        mean_score={k:float(np.mean([d[k+"_score"] for d in details])) for k in names},
        possible_best={z:sum(z in d["best_tags"] for d in details) for z in POSTURES},comparisons=diffs)
    if live:
        table(folder/"details.csv",details);write(folder/"outcomes.json",overview)
    else:
        require_equal(load(folder/"outcomes.json"),overview,"branch outcomes")
        require_equal(read(folder,"details"),[{k:str(v) for k,v in x.items()} for x in details],"branch details")
    print(overview)
    return overview

if __name__=="__main__":action_test(*(Path(k) for k in sys.argv[1:4]),live="--audit" not in sys.argv)
