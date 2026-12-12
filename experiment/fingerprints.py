"""Standard-library integrity check. Independent of Unity, ML-Agents and the model server."""
from pathlib import Path
import argparse, hashlib, json, sys

ROOT=Path(__file__).resolve().parents[1]
R=ROOT/"results"
LEDGER=R/"manifest.sha256"
BINARY=(".bin",".pt",".onnx",".gz",".check",".png",".jpg",".zip")
def clean(b,path):
    return b if path.suffix.lower() in BINARY else b.replace(b"\r\n",b"\n")
def digest(p):
    return hashlib.sha256(clean(p.read_bytes(),p)).hexdigest()
def ledger():
    return "".join(digest(p)+"  "+p.relative_to(ROOT).as_posix()+"\n"
                   for p in sorted(R.rglob("*"),key=lambda p:p.as_posix()) if p.is_file() and p!=LEDGER)
def audit():
    def parse(text):
        out={}
        for line in text.splitlines():
            hexstr,name=line.split("  ",1)
            if name in out or len(hexstr)!=64:raise ValueError("invalid ledger line "+line)
            out[name]=hexstr
        return out
    expected=parse(LEDGER.read_text(encoding="utf-8"));actual=parse(ledger())
    differences=[p for p in sorted(set(expected)|set(actual)) if expected.get(p)!=actual.get(p)]
    if differences:
        for p in differences[:25]:
            state="MISSING" if p not in actual else "NEW" if p not in expected else "CHANGED"
            print(state,p,file=sys.stderr)
        raise ValueError(f"{len(differences)} differences, keep historical data separate, inspect source files")
    print("PASS",len(actual),"data files; text CRLF normalized to LF")
def model():
    meta=json.loads((R/"current-player/environment.json").read_text(encoding="utf-8"))["server"]
    for file,item in meta["files"].items():
        p=ROOT/"weights/qwen-awq"/file
        if not p.is_file() or p.stat().st_size!=item["bytes"]:raise ValueError("missing or incomplete "+file)
        h=hashlib.sha256()
        with p.open("rb") as stream:
            for chunk in iter(lambda:stream.read(4194304),b""):h.update(chunk)
        if h.hexdigest()!=item["sha256"]:raise ValueError("wrong weights "+file)
    print("PASS",len(meta["files"]),"local files, model revision",meta["revision"])
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--model",action="store_true",help="also check the optional local model files as raw bytes")
    a=p.parse_args()
    audit()
    if a.model:model()
