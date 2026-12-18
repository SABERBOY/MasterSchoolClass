from b_rank_audit import *
from b_forks import action_test
def b9_check(path,has_val=True):
    root=E/"B9"
    screen_rank(root/"screen",path/"screen-results")
    if has_val:
        selected=load(path/"screen-results/decision.json")["selected"]
        validate_rank(root/"val",path/"val-results",selected)
        action_test(root/"val",path/"val-results",root/"forks",False)
        negatives(root/"val",root/"forks",path/"val-results",selected)
    for f in path.rglob("*"):
        if f.is_file():require_equal(normhash(f),normhash(root/f.relative_to(path)),f)
def negatives(val,forks,out,v):
    # An additional descriptive check. This does not modify selection or gate thresholds.
    _,A,_,_,_=score_set(val,v,observations(val))
    items=[]
    for r in read(forks,"details"):
        i=int(r["index"]);reply=A[i]["reply"];probes=reply["probes"]
        values=sorted(item["value"] for item in probes)
        items.append(dict(index=i,scene=r["scene"],tick=r["tick"],tag=reply["tag"],all_no=int(all(p["raw"]=="N" for p in probes)),
                          high=values[-1],margin=values[-1]-values[-2],best=int(reply["tag"] in r["best_tags"]),
                          delta_vs_old=float(r["selected_score"])-float(r["old_score"]),
                          delta_vs_rule=float(r["selected_score"])-float(r["Rule_score"])))
    def stats(rs):
        return dict(n=len(rs),optimal=sum(r["best"] for r in rs),versus_v3=float(np.mean([r["delta_vs_old"] for r in rs])),
            versus_rule=float(np.mean([r["delta_vs_rule"] for r in rs])),margin=float(np.median([r["margin"] for r in rs])))
    table(out/"margin.csv",items);table(out/"by_answer.csv",bins(items,["all_no"],stats))
if __name__=="__main__":
    if sys.argv[1]=="--archive":
        for k in ["screen","screen-results","val","val-results","forks"]:copy(ROOT/f"runs/b9-{'results' if k=='screen-results' else k}",E/f"B9/{k}")
    elif sys.argv[1]=="--margin":
        negatives(ROOT/"runs/b9-val",ROOT/"runs/b9-forks",ROOT/"runs/b9-val-results",load(ROOT/"runs/b9-results/decision.json")["selected"])
    else:b9_check(Path(sys.argv[1]))
