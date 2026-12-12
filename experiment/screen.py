"""Synthetic interface checks. Predeclared labels are subjective design hints, never policy outputs."""
from selector import ROOT, bridge, need, collections, issue, analyze, write
from no_pad import run as no_pad
from pathlib import Path
import json,sys
CASES=[
 (500,500,5,5,18.5,4.5,0,0,"Push"),
 (427,191,5,3,8.2,5.2,40,1,"Push"),
 (91,352,2,5,2.9,5.0,-40,2,"Retreat"),
 (130,289,2,4,4.4,-1,-35,1,"Retreat"),
 (405,420,5,5,7.1,.7,-3,.1,"Hold"),
 (302,290,4,4,9,1.6,-20,.4,"Hold"),
 (387,391,5,5,8.7,6.5,-3,1,"Flank"),
 (222,229,3,3,7.5,-1,2,-1,"Flank"),
 (389,385,5,5,3.2,5.8,16,.4,"Surround"),
 (321,309,5,4,2.4,-1,27,1.8,"Surround")]
def screen(path):
    path.mkdir(exist_ok=False,parents=True)
    write(path/"cases.json",CASES)
    scores={}
    for version in ("v6c","v6d","v6e"):
        out=path/version;out.mkdir()
        pairs=[];tokens=0
        with bridge(out,prompt=version,binary=ROOT/f".tools/bridge-{version}.exe",port=18473) as call:
            for j,(b,r,u,v,d,p,h,g,ref) in enumerate(CASES):
                q=dict(episode="synthetic",request_id=j+1,snapshot_tick=20,blue_hp=b,red_hp=r,
                       blue_alive=u,red_alive=v,distance=d,pad_distance=p,history=True,hp_swing=h,closing=g,active="Push")
                reply=call(q,timeout=65)
                need(reply["backend"]=="vllm","unexpected fixture")
                pairs.append([ref,reply["tag"]])
                tokens+=reply["prompt_tokens"]+reply["completion_tokens"]
        scores[version]=dict(correct=sum(a==b for a,b in pairs),tags=len(set(b for a,b in pairs)),tokens=tokens,expected_and_actual=pairs)
        print(version,scores[version],flush=True)
    chosen=max(scores,key=lambda k:(scores[k]["correct"],scores[k]["tags"],-scores[k]["tokens"]))
    write(path/"summary.json",dict(comparison=scores,choice=chosen))
    return chosen,scores[chosen]

if __name__=="__main__":
    parent=Path(sys.argv[1])
    chosen,info=screen(parent/"screen")
    if info["tags"]<3:
        print("all or best variants degenerate; stop and inspect",flush=True)
        sys.exit(0)
    out=parent/f"selector-{chosen}"
    issue(out,chosen,2003200)
    metrics=analyze(out)
    write(out/"summary.json",metrics)
    no_pad(out)
