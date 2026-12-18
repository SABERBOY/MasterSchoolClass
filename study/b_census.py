"""Independent count of high-level RPC decisions, low-level model calls and true token cost."""
from common import *
def census():
    rows=[]
    for folder in ("B/screen","B/val","B8/screen","B9/screen","B9/val"):
        units=raw_calls=warm=tokens=errors=0
        for f in sorted((E/folder).rglob("rpc.jsonl*")):
            d=lines(f.parent/"rpc.jsonl")
            if f.parent.name=="warm":
                warm+=len(d);continue
            units+=len(d)
            for x in d:
                errors+=int(bool(x["error"]))
                reply=x["reply"]
                raw_calls+=len(reply.get("probes",[])) or 1
                tokens+=reply["prompt_tokens"]+reply["completion_tokens"]
        rows.append(dict(batch=folder,decisions=units,inferences=raw_calls,tokens=tokens,errors=errors,warmup_extra=warm))
    need(all(x["errors"]==0 for x in rows),"unreported error")
    return rows

if __name__=="__main__":
    r=census()
    f=E/"B9/census.csv"
    if not f.exists():table(f,r)
    require_equal(read(E/"B9","census"),[{k:str(v) for k,v in a.items()} for a in r],"census")
    print({k:sum(x[k] for x in r) for k in list(r[0])[1:]})
