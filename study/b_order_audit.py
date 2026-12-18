from b_orders import *

def order_table(folder,vs,confirmation=False):
    data=observations(folder)
    if not confirmation:require_equal(data,observations(E/"B/screen"),"screen identity")
    entries=[];cases=[]
    for v in vs:
        row,A,B,C=pairs(folder,v,data)
        if not confirmation:
            actual=decisions(transcript(folder/"synth"/v,v,synthetic()))
            target=[x[-1] for x in load(ROOT/"results/screen/cases.json")]
            row.update(synthetic=sum(x==y for x,y in zip(target,actual)),coverage=len(set(actual)))
        outputs=dict(standard=decisions(A),current=decisions(B))
        loop=ORDERS+("extra",) if confirmation else ORDERS
        for layout in loop:
            loc=folder/layout if confirmation else folder/layout/v
            alt=transcript(loc,v+"-"+layout,inputs(data,"history")[0])
            for x,y in zip(A,alt):
                a=x["wire"]["messages"];b=y["wire"]["messages"]
                require_equal(a[-1],b[-1],"fixed user text")
                require_equal(sorted(a[0]["content"].splitlines()),sorted(b[0]["content"].splitlines()),"legend changed")
            outputs[layout]=decisions(alt)
            row[layout+"_same"]=sum(a==b for a,b in zip(outputs["standard"],outputs[layout]))
        row["worst"]=min(row[k+"_same"] for k in loop)/64
        row["eligible"]=row["passed"] and row["worst"]>=.75 and (confirmation or (row["synthetic"]>=8 and row["coverage"]==5))
        entries.append(row)
        for i in range(64):
            cases.append(dict(version=v,i=i,**{k:y[i] for k,y in outputs.items()}))
    return entries,cases

def calibrate(folder,out,vs=CARDS):
    out.mkdir(parents=True,exist_ok=False)
    transcript(folder/"warm","v3",[query(0),query(1)])
    rows,cases=order_table(folder,vs)
    table(out/"screen.csv",rows);table(out/"decisions.csv",cases)
    order=sorted([r for r in rows if r["eligible"]],key=lambda r:
        (-r["worst"],-r["synthetic"],-r["distinct"],r["dominant"],r["all_tokens"],vs.index(r["version"])))
    selected=order[0]["version"] if order else None
    print("selected",selected)
    for r in rows:print(*(r[k] for k in ["version",*POSTURES,"changed","constructed_hold","synthetic","coverage","reverse_same","shift_same","braid_same","eligible"]))
    write(out/"decision.json",dict(selected=selected,screen=rows))

def final_audit(folder,out,v):
    validate(folder,out,v)
    entries,details=order_table(folder,[v],True)
    table(out/"orders.csv",entries);table(out/"permutations.csv",details)
    bundle=load(out/"decision.json")
    bundle["passed"]=bundle["passed"] and entries[0]["eligible"]
    bundle["order_sensitivity"]=entries[0]
    write(out/"final.json",bundle)
    print("gate",bundle["passed"],entries[0])

if __name__=="__main__":
    folder,out=map(Path,sys.argv[1:3])
    if len(sys.argv)==3:calibrate(folder,out)
    else:final_audit(folder,out,load(Path(sys.argv[3]))["selected"])
