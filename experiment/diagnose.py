"""Instruction-following negative control, not a game benchmark."""
import json, urllib.request, sys
from pathlib import Path
from evaluate import POSTURES,write
def chat(messages,mode):
    q={"model":"lab-qwen","max_tokens":12,"temperature":0,"messages":messages,"seed":17}
    if mode=="choice":q["structured_outputs"]={"choice":POSTURES}
    if mode=="short":q["structured_outputs"]={"choice":list("ABCDE")}
    req=urllib.request.Request("http://127.0.0.1:18471/v1/chat/completions",data=json.dumps(q).encode(),headers={"Content-Type":"application/json"})
    x=json.load(urllib.request.urlopen(req,timeout=70))
    return dict(prompt=messages,mode=mode,text=x["choices"][0]["message"]["content"],usage=x["usage"])
if __name__=="__main__":
    out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=False)
    rows=[]
    for mode in ["free","choice","short"]:
        for z in (POSTURES if mode!="short" else "ABCDE"):
            row=chat([dict(role="user",content="Return only the following word with exactly this spelling and no other text: "+z)],mode)
            row["expected"]=z;row["pass"]=row["text"].strip()==z
            rows.append(row);print(mode,z,repr(row["text"]),flush=True)
    for raw in (Path(sys.argv[2])/"rpc.jsonl").read_text().splitlines()[:6]:
        q=json.loads(raw)["wire"]
        row=chat(q["messages"]+[dict(role="user",content="Choose one of Surround, Push, Flank, Hold, Retreat. Output only its name.")],"free")
        rows.append(row);print("open posture",repr(row["text"]),flush=True)
    write(out/"diagnostics.json",rows)
