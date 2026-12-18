"""Build and test local offline archives without bundling an engine cache or model weights."""
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
import json,subprocess,shutil,sys,argparse
from integrity import ROOT,check,digest
sys.path.append(str(ROOT/"experiment"))
from package_lab import binaries,PLAYER_PARTS,git,digest as raw_hash
from fingerprints import audit

PREFIX="NPC-Phase2/"
BINARY_TARGETS=("study/Study","wall/Wall","prime/Prime","factors/Factors")
def players():
    members={f.relative_to(ROOT).as_posix():f for f in binaries()}
    for ref,key in zip(BINARY_TARGETS,["D","G","J","K"]):
        folder,name=ref.split("/")
        src=ROOT/"build"/folder
        assembly=src/(name+"_Data")/"Managed/Assembly-CSharp.dll"
        expected=json.loads((ROOT/f"evidence/{key}/derived/summary.json").read_text(encoding="utf8"))["assembly"]
        if raw_hash(assembly)!=expected:raise ValueError(ref)
        for item in (*PLAYER_PARTS,name+".exe",name+"_Data"):
            here=src/item
            if not here.exists():raise FileNotFoundError(here)
            for f in sorted(here.rglob("*")) if here.is_dir() else [here]:
                if not f.is_file():continue
                if f.is_symlink() or not f.resolve().is_relative_to(src.resolve()):raise ValueError(f)
                members[f.relative_to(ROOT).as_posix()]=f
    bridge=ROOT/".tools/bridge-study.exe"
    if raw_hash(bridge)!=json.loads((ROOT/"evidence/B9/val/plan.json").read_text(encoding="utf8"))["bridge"]:raise ValueError("wrong binary")
    members["build/bridge/bridge-study.exe"]=bridge
    return members

def create(out):
    if git("status","--porcelain"):raise RuntimeError("Bundle from a clean, reviewed local commit")
    check();audit()
    rev=git("rev-parse","HEAD");members=players()
    out.mkdir(parents=True,exist_ok=True)
    source=out/"NPC-Phase2-source-and-data.zip";win=out/"NPC-Phase2-Windows.zip"
    stamp=out/"NPC-Phase2-SHA256.txt"
    if any(x.exists() for x in (source,win,stamp)):raise FileExistsError("Select a new output directory")
    html=ROOT/"output/NPC-Phase2.html";pdf=ROOT/"output/pdf/NPC第二阶段实验报告.pdf"
    git("archive","--format=zip","--prefix="+PREFIX,"-o",str(source),rev)
    with ZipFile(source,"a",compression=ZIP_DEFLATED,compresslevel=6) as z:
        z.writestr(PREFIX+"archive-version.txt",rev+"\n")
        z.write(html,PREFIX+"output/NPC-Phase2.html")
    shutil.copyfile(source,win)
    with ZipFile(win,"a",compression=ZIP_DEFLATED,compresslevel=6) as z:
        for name,f in sorted(members.items()):z.write(f,PREFIX+name)
        z.writestr(PREFIX+"build/player-files.sha256","".join(raw_hash(f)+"  "+name+"\n" for name,f in sorted(members.items())))
    for package in (source,win):
        with ZipFile(package) as z:
            names=z.namelist()
            if len(names)!=len(set(names)) or z.testzip() is not None:raise ValueError("CRC or duplicate")
            for name in names:
                if not name.startswith(PREFIX) or set(Path(name).parts)&{"..","weights",".git",".cache",".venv",".venv-llm",".tools","runs","logs","__pycache__"} or "_BackUpThisFolder_" in name or name.lower().endswith((".docx",".log",".pyc")):raise ValueError(name)
            for name in ("README.md","output/pdf/NPC第二阶段实验报告.pdf","output/NPC-Phase2.html","phase2/index.html","phase2/traces/block90.js","evidence/manifest.sha256","results/manifest.sha256","study/verify.py","docs/31-第二阶段复现指南.md"):
                if PREFIX+name not in names:raise KeyError(name)
            for name in ("study/Study.exe","wall/Wall.exe","prime/Prime.exe","factors/Factors.exe","bridge/bridge-study.exe","Arena.exe","diagnostic/Probe.exe"):
                if (PREFIX+"build/"+name in names)!=(package==win):raise ValueError(name)
            print(package.name,package.stat().st_size,"bytes",len(names),"entries",flush=True)
    stamp.write_text("".join(raw_hash(f)+"  "+("pdf/" if f==pdf else "")+f.name+"\n" for f in [source,win,html,pdf]),encoding="utf8",newline="\n")
    print("commit",rev)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,default=ROOT/"output")
    create(p.parse_args().out.resolve())
