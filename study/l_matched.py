"""L1: pair actual issued requests before the two controllers have changed the physical history."""
from common import *
from online_audit import Wire
from states import Trace
from f_collect import crossed_schedule
from k_collect import jobs_k,location,NATIVE_MAPS
import argparse

OBS="blue_hp red_hp blue_alive red_alive distance pad_distance history hp_swing closing".split()
DIM="profile seed scene opponent lag".split()
CODES=("missing","time","history","observation","matched")

def canonical(obj):
    return hashlib.sha256(json.dumps(obj,ensure_ascii=False,separators=(",",":"),sort_keys=True,allow_nan=False).encode()).hexdigest()

def histories(folder,method):
    source=folder/"original"
    wire=Wire(folder,method)
    steps=grouped(records(source,"steps"),["episode"])
    calls=grouped(records(source,"calls"),["episode"])
    physical=[None]+[tuple(r[k] for k in ("tick","pawns","pads","control","trace")) for r in records(source,"states")]
    world=Trace(source)
    for game in records(source,"games"):
        if game["profile"] not in NATIVE_MAPS or game["arm"]!="Watch":continue
        need(game["selector"]=="Model","LLM only")
        ep=game["episode"];run=steps[ep,];ids=calls[ep,]
        a={k:game[k] for k in DIM}
        a.update(episode=ep)
        need(len(ids)>=1 and ids[0]["snap"]=="0","opening availability")
        picked=[]
        for j,c in enumerate(ids[:2],1):
            packet=wire.rows[ep,j];q=packet["query"]
            t=q["snapshot_tick"]
            require_equal((int(c["id"]),int(c["snap"]),c["tag"]),(j,t,packet["reply"]["tag"]),"ticket join")
            require_equal(set(q),set(OBS+["episode","request_id","snapshot_tick","active"]),"query fields")
            need(q["history"] and t%5==0 and (t==0)==(j==1) and int(run[t//5]["tick"])==t,"observation time")
            ids0=[int(r["pre"]) for r in run[:t//5+1]]
            prefix=([physical[i] for i in ids0],[r["actions"] for r in run[:t//5]])
            picked.append(dict(t=t,prior=prefix,observed={k:q[k] for k in OBS},visible=canonical(packet["wire"]),
                         active=q["active"],trace=physical[ids0[-1]][-1],tag=c["tag"],instant=world.rule(ids0[-1],True)))
        yield a,picked

def matches(a,b):
    if not a or not b:return "missing"
    if a["t"]!=b["t"]:return "time"
    if a["prior"]!=b["prior"]:return "history"
    if a["observed"]!=b["observed"]:return "observation"
    return "matched"

def couple(stage,left,right):
    rows=[]
    for ep in sorted(left):
        keys,first=left[ep]
        other,second=right[ep]
        require_equal(keys,other,"counterpart metadata")
        for j in (1,2):
            a=first[j-1] if len(first)>=j else None
            b=second[j-1] if len(second)>=j else None
            status=matches(a,b)
            if j==1:require_equal(status,"matched","opening "+ep)
            ok=status=="matched"
            if ok:require_equal(a["instant"],b["instant"],"instant rule")
            meta={}
            for k,side in [("v3",a),("v9e",b)]:
                for field in ("t","trace","visible","tag","active"):
                    meta[k+"_"+field]=side[field] if side else None
            rows.append(dict(stage=stage,**keys,id=j,status=status,**meta,
                  instant=a["instant"] if ok else None,
                  history_digest=canonical(a["prior"]) if ok else None,
                  key=canonical([a["visible"],b["visible"]]) if ok else None))
    return rows

def blocks(stage):
    if stage=="F":
        for t in crossed_schedule():
            group=E/stage/t["name"]
            yield [group/"v3"],[group/"v9e"]
    else:
        require_equal(stage,"K","stage")
        for batch in grouped(jobs_k(),["block"]).values():
            yield tuple([E/stage/location(t) for t in batch if t["kind"]==mode and t["job"]!="thin"] for mode in ("v3","v9e"))

def pairs(stage):
    common=[]
    for group in blocks(stage):
        data=[]
        for method,sources in zip(["v3","v9e"],group):
            units={}
            for path in sources:
                for meta,answers in histories(path,method):
                    ep=meta["episode"];need(ep not in units,"episode identity")
                    units[ep]=(meta,answers)
            need(len(units)==96,"per-method cohort")
            data.append(units)
        require_equal(set(data[0]),set(data[1]),"all cells")
        common.extend(couple(stage,*data))
    need(len(common)==4608 and len({(r["episode"],r["id"]) for r in common})==4608,"matched panel")
    return common

def describe(group,reduce=False):
    coverage=Counter(r["status"] for r in group)
    rows=[r for r in group if r["status"]=="matched"]
    if reduce:
        representatives={}
        for row in sorted(rows,key=lambda r:r["episode"]):
            representatives.setdefault(row["key"],row)
        rows=list(representatives.values())
    stats={}
    for m in ("v3","v9e","rule"):
        col=m+"_tag" if m!="rule" else "instant"
        count=Counter(row[col] for row in rows)
        stats.update({m+"_"+k:count[k] for k in POSTURES})
        stats[m+"_distinct"]=len(count)
        stats[m+"_main"]=max(POSTURES,key=lambda k:count[k]) if rows else None
        stats[m+"_share"]=max(count.values())/len(rows) if rows else None
        if m!="rule":
            stats[m+"_same_rule"]=sum(row[col]==row["instant"] for row in rows)
            stats[m+"_unique"]=len({row[m+"_visible"] for row in rows})
    return dict(total=len(group),**{k:coverage[k] for k in CODES},n=len(rows),
        unique=len({r["key"] for r in rows}),active_same=sum(r["v3_active"]==r["v9e_active"] for r in rows),
        agree=sum(r["v3_tag"]==r["v9e_tag"] for r in rows),**stats)

def export_matched(dest,stages="FK"):
    data=[]
    for stage in stages:
        data.extend(pairs(stage))
        print("L paired pre-decision histories",stage,2304,"pairs",flush=True)
    table(dest/"matches.csv",data)
    for title,fields in [("total",[]),("profile",["profile"]),("lag",["profile","lag"])]:
        for reduced in (False,True):
            table(dest/(title+("_unique" if reduced else "")+".csv"),
                  bins(data,["stage","id"]+fields,lambda g:describe(g,reduced)))

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("out",type=Path)
    parser.add_argument("--only-f",action="store_true")
    a=parser.parse_args()
    a.out.mkdir(parents=True,exist_ok=False)
    export_matched(a.out,"F" if a.only_f else "FK")
