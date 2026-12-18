"""Read-only, standard-library verification of phase-two data, source, reports and first pilot ledger."""
import argparse,hashlib,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
LEDGER=ROOT/"evidence/manifest.sha256"
TEXT={".csv",".json",".jsonl",".txt",".py",".cs",".css",".js",".cjs",".go",".sum",".mod",".html",".md",
      ".yml",".yaml",".ps1",".sh",".sha256",".lock",".meta",".unity",".asset",".asmdef",".mat",".proto",".xml",".svg"}
def digest(p):
    if p.suffix.lower() in TEXT:
        return hashlib.sha256(p.read_bytes().replace(b"\r\n",b"\n")).hexdigest()
    h=hashlib.sha256()
    with p.open("rb") as file:
        for chunk in iter(lambda:file.read(1<<20),b""):h.update(chunk)
    return h.hexdigest()
def items():
    roots=["evidence","phase2","study","sidecar","docs","experiment","Arena/Assets/Lab","Arena/Packages","Arena/ProjectSettings"]
    paths=[ROOT/f for f in ("README.md","results/manifest.sha256","requirements-win.lock","requirements-vllm-win.lock",
            "output/pdf/NPC第二阶段实验报告.pdf","Arena/Assets/Scenes/DelayArena.unity")]
    for base in roots:
        paths.extend(x for x in (ROOT/base).rglob("*") if x.is_file() and "__pycache__" not in x.parts and x!=LEDGER and x.suffix.lower() not in (".pyc",".tmp",".bak",".log") and not x.name.startswith("~$"))
    return sorted(paths,key=lambda p:p.as_posix())
def ledger():
    return {f.relative_to(ROOT).as_posix():digest(f) for f in items()}
def runtime():
    listing=ROOT/"build/player-files.sha256"
    if not listing.is_file():return
    names=set()
    for row in listing.read_text(encoding="utf8").splitlines():
        checksum,name=row.split("  ",1)
        f=(ROOT/name).resolve()
        if not f.is_relative_to((ROOT/"build").resolve()) or name in names:raise ValueError("runtime path")
        names.add(name)
        h=hashlib.sha256()
        with f.open("rb") as stream:
            for chunk in iter(lambda:stream.read(1<<20),b""):h.update(chunk)
        if h.hexdigest()!=checksum:raise ValueError(f"packaged file changed: {name}")
    for name in ["Arena.exe","diagnostic/Probe.exe","study/Study.exe","wall/Wall.exe","prime/Prime.exe","factors/Factors.exe","bridge/bridge-study.exe"]:
        if "build/"+name not in names:raise KeyError(name)
    print("Windows runtime integrity PASS",len(names),"files")
def check():
    expected={}
    for row in LEDGER.read_text(encoding="utf8").splitlines():
        hashval,name=row.split("  ",1)
        if name in expected or len(hashval)!=64:raise ValueError("malformed manifest")
        expected[name]=hashval
    observed=ledger()
    differences=[f for f in sorted(set(expected)|set(observed)) if expected.get(f)!=observed.get(f)]
    if differences:raise ValueError(f"{len(differences)} changed, absent or new files: {differences[:12]}")
    print("Phase 2 integrity PASS",len(observed),"files, text CRLF normalized to LF")
    runtime()
if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--create",action="store_true",help="initial publication only, refuses existing file")
    args=parser.parse_args()
    if args.create:
        value="".join(v+"  "+k+"\n" for k,v in ledger().items())
        with LEDGER.open("x",encoding="utf8",newline="\n") as f:f.write(value)
    check()
