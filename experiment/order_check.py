"""Diagnostic for lexical and position bias on validation-only examples. Never select on test wins."""
import json,sys,collections,urllib.request
from pathlib import Path
from evaluate import ROOT, POSTURES, np, write, need

labels="ABCDE"
sysmsg="Classify the current state of a team video game. Pick the best next move for Blue. A team wins by retaining more hit points (HP) and occupying the middle. Positions are in game units. A protection pad reduces health loss. The range of pressure is 10. HP swing is Blue's change minus Red's change. Positive closing means the distance got smaller."
desc={"Push":"Push: close a wide gap to contest the middle or capitalize on a clear advantage.",
      "Hold":"Hold: keep protection when close to a pad while opponents are in range.",
      "Retreat":"Retreat: separate if nearly eliminated and losing at close range.",
      "Flank":"Flank: change the approach angle in an even contest outside cover.",
      "Surround":"Surround: spread out around nearby opponents to keep them inside."}

def content(q,order):
    obs=f"BLUE HP {q['blue_hp']}, {q['blue_alive']} active. RED HP {q['red_hp']}, {q['red_alive']} active. Team distance {q['distance']:.1f}. Pad distance {q['pad_distance']:.1f} (-1 if none). Active move {q['active']}."
    if q["history"]:obs+=f" HP swing {q['hp_swing']:+d}. Closing {q['closing']:+.1f}."
    return obs+"\n"+"\n".join(k+". "+desc[z] for k,z in zip(labels,order))+"\nWhich move fits these numbers? Answer with one letter."

def ask(messages,opts=None,tokens=6):
    q=dict(model="lab-qwen",messages=messages,temperature=0,seed=17,max_tokens=tokens)
    if opts:q["structured_outputs"]={"choice":list(opts)}
    r=urllib.request.Request("http://127.0.0.1:18471/v1/chat/completions",data=json.dumps(q).encode(),headers={"Content-Type":"application/json"})
    x=json.load(urllib.request.urlopen(r,timeout=60))
    return {"request":q,"answer":x["choices"][0]["message"]["content"].strip(),"usage":x["usage"]}

def main(out):
    out.mkdir(exist_ok=False)
    data=[json.loads(x) for x in (ROOT/"results/checked/transfer/queries.jsonl").read_text().splitlines()]
    indices=np.linspace(0,len(data)-1,num=12,dtype=int).tolist()
    summary={}
    with (out/"answers.jsonl").open("x") as f:
        for case,answer in [("What is 38 minus 7? Reply with just the digits.","31"),("A=1 B=2 C=3 D=4 E=5. What letter has the smallest value? Write just the letter.","A"),("A=5 B=2 C=1 D=4 E=3. What letter has the smallest value? Write just the letter.","C")]:
            x=ask([dict(role="user",content=case)])
            x["expected"]=answer
            print("control",case,x["answer"],flush=True)
            f.write(json.dumps(x)+"\n")
        for j in indices:
            for shift in range(5):
                order=POSTURES[shift:]+POSTURES[:shift]
                x=ask([dict(role="system",content=sysmsg),dict(role="user",content=content(data[j],order))],labels)
                x.update(index=j,shift=shift,decoded=order[labels.index(x["answer"])])
                f.write(json.dumps(x)+"\n");f.flush()
                summary.setdefault(j,[]).append(x["decoded"])
            print(j,summary[j],flush=True)
    write(out/"summary.json",dict(sets=summary,modal_agreement=sum(max(collections.Counter(r).values()) for r in summary.values())/60,
           decoded=collections.Counter(z for r in summary.values() for z in r)))
if __name__=="__main__":main(Path(sys.argv[1]))
