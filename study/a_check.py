"""Stage A. Baseline reanalysis and finite oracles for activation before large simulations."""
from common import *

def original(folder):
    out=[];summ={}
    for src in ("Qwen-v3","recorded","rule","push"):
        data=read(ROOT/"results/network/verified","calls") if src=="Qwen-v3" else [
            r for r in read(ROOT/"results/matched","calls") if r["selector"]==src]
        rows={}
        for s in SEEDS:
            path=ROOT/f"results/verified-replay/network-{s}" if src=="Qwen-v3" else ROOT/f"results/matched/{src}/seed{s}/replay"
            rows.update({(r["episode"],int(r["tick"])):Scene(r) for r in records(path,"replay")})
        tally=Counter()
        for c in data:
            tally["issued"]+=1
            if not c["actual"]:continue
            episode=c["episode"]
            z=c["actual"]
            a,b,d=(rows[episode,int(c[k])] for k in ["snapshot_tick","receive_tick","first_execution"])
            old=invalid(a,d,z)
            y=invalid(a,d,z,True)
            e=current(d,z)
            require_equal((old,int(bool(old)),int(bool(y))),(c["cause"],int(c["invalid"]),int(c["relaxed_invalid"])),episode)
            tally["executed"]+=1
            tally["E1"]+=int(bool(old));tally["retarget_y"]+=int(bool(y));tally["E2"]+=int(bool(e))
            tally["deferred"]+=int(d.tick>b.tick)
            out.append(dict(source=src,episode=episode,arm=c["arm"],request=c["request_id"],tag=z,snap=a.tick,receive=b.tick,activate=d.tick,
                focus=a.focus,focus_before=float(a.p[a.focus,2]),focus_receive=float(b.p[a.focus,2]),focus_execute=float(d.p[a.focus,2]),
                current_rivals=d.n[1],origin_pad=a.pad,current_pad=d.pad,E1=old,retarget_y=y,E2=e))
        summ[src]=dict(tally)
    need(summ["Qwen-v3"]["issued"]==957 and summ["Qwen-v3"]["executed"]==642,"legacy sample")
    table(folder/"prior.csv",out);write(folder/"prior.json",summ)
    print(summ)

def cases(folder):
    rows=read(folder,"cases")
    seen={(r["case_id"],r["arm"]) for r in rows}
    need(len(rows)==len(seen)==19*7,"case matrix")
    for r in rows:
        k=r["case_id"];arm=r["arm"];t=int(r["arrival"])
        admission="accepted";end="executed";withdraw=-1
        if arm=="A1" and t>135:admission="ttl"
        if arm not in ("A1","A3"):
            admission={"timeout_before":"timeout","no_cover":"cover","bad_order":"order","cooldown":"cooldown"}.get(k,admission)
            if k=="flank_y" and arm in ("Legacy","Bound"):admission="path"
        if admission!="accepted":end="rejected"
        elif k=="end":end="no_member"
        elif k=="replace":end="replaced"
        elif arm in ("Full","Watch","Bound"):
            end={"last_pad":"blocked_cover","late":"blocked_timeout","drift":"blocked_drift"}.get(k,end)
            if arm=="Bound":end={"dead_focus":"blocked_target","other_pad":"blocked_cover"}.get(k,end)
            if arm=="Watch" and k=="continue":withdraw=130
        actual=(t if int(r["micro1"])>0 else t+5) if end=="executed" else -1
        require_equal((r["admission"],r["resolution"],int(r["activated"]),int(r["withdrawn"])),
                      (admission,end,actual,withdraw),f"{k} / {arm}")
        if k not in ("flank_x","flank_y","continue"):
            need(r["micro1"]=="0" and (int(r["micro2"])>0)==(k!="end"),"fixture BT")
        if k=="replace":need(r["owner"]=="2","same-tag replacement")
        if k in ("other_pad","dead_focus","flank_y"):need(r["snapshot_check"] and not r["final_check"],"retarget")
        if end.startswith("blocked_") or withdraw>0:need(r["source"]=="fallback" and r["owner"]=="0","blocked dispatch")
    print("case oracles",len(rows))

def reproduce(folder):
    old=next(r for r in records(ROOT/"results/matched","episodes") if r["selector"]=="push" and r["episode"]=="e97_1000000_3_5_Full")
    gs=read(folder,"games");cs=read(folder,"calls");st=read(folder,"steps")
    require_equal({r["arm"] for r in gs},set(ARMS),"reproduction matrix")
    for g in gs:
        e=g["episode"]
        c=next(x for x in cs if x["episode"]==e and x["id"]=="5")
        x={int(r["tick"]):r for r in st if r["episode"]==e}
        need((c["snap"],c["receive"],c["opportunity"])==("120","125","130"),"case time")
        need(x[125]["micro"]=="0" and x[130]["micro"]=="2","case arbitration")
        if g["arm"]=="Bound":need(c["resolution"]=="blocked_target","E1 failed")
        else:
            need(c["activation"]=="130" and x[130]["legacy"]=="target" and x[130]["condition"]=="","E2 failed")
            require_equal(g["digest"],old["digest"],"trajectory")
    print("old counterexample",old["digest"])

def preflight(folder,live=False):
    if live:
        folder.mkdir(exist_ok=False,parents=True)
        original(folder)
        play(folder/"cases","cases",1004000,1,97)
        play(folder/"repro","run",1000000,1,97,profiles="base",selectors="Push",opponents="Counter",lags=5)
    cases(folder/"cases");reproduce(folder/"repro")

if __name__=="__main__":
    preflight(Path(sys.argv[1]),"--run" in sys.argv)
