"""Package a clean local pilot snapshot. Python standard library and git only."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
from zipfile import ZipFile, ZIP_DEFLATED
from fingerprints import ROOT, audit

PREFIX = "NPC-Lab/"
NAMES = ("NPC-Lab-source-and-data.zip", "NPC-Lab-Windows.zip")
# Include runtime dependencies, neither editor state nor native-debugging archives.
PLAYER_PARTS = ("UnityPlayer.dll","UnityCrashHandler64.exe","D3D12","DirectML.dll",
                "dstorage.dll","dstoragecore.dll","MonoBleedingEdge")


def digest(path):
    h=hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda:stream.read(2**20),b""):
            h.update(chunk)
    return h.hexdigest()


def binaries():
    root=ROOT/"build"
    info=json.loads((ROOT/"results/current-player/environment.json").read_text(encoding="utf-8"))["player"]
    files=[]
    for folder,name,label in [(root,"Arena","main"),(root/"diagnostic","Probe","diagnostic")]:
        check=folder/(name+"_Data")/"Managed/Assembly-CSharp.dll"
        if digest(check)!=info[label]["sha256"]:
            raise ValueError("Player build differs from the verified local build. "+str(folder))
        for item in (*PLAYER_PARTS,name+".exe",name+"_Data"):
            p=folder/item
            if not p.exists():
                raise FileNotFoundError(p)
            for f in sorted(p.rglob("*")) if p.is_dir() else [p]:
                if f.is_file():
                    if not f.resolve().is_relative_to(folder.resolve()) or f.is_symlink():
                        raise ValueError("Link or external file "+str(f))
                    files.append(f)
    return files


def git(*args):
    return subprocess.check_output(["git","-C",str(ROOT),*args],text=True,encoding="utf-8").strip()


def create(out):
    out=out.resolve()
    if out.is_relative_to(ROOT/"results"):
        raise ValueError("Write packages outside the archive")
    if git("status","--porcelain"):
        raise ValueError("Package a reviewed local commit with a clean working tree")
    audit()
    out.mkdir(exist_ok=True,parents=True)
    files=binaries()
    base,player=(out/name for name in NAMES)
    stamp=out/"NPC-Lab-SHA256.txt"
    if any(x.exists() for x in (base,player,stamp)):
        raise FileExistsError("Output exists. Choose an unused folder with --out")
    rev=git("rev-parse","HEAD")
    git("archive","--format=zip","--prefix="+PREFIX,"-o",str(base),rev)
    shutil.copyfile(base,player)
    with ZipFile(player,"a",compression=ZIP_DEFLATED,compresslevel=6) as z:
        for file in files:
            z.write(file,PREFIX+file.relative_to(ROOT).as_posix())
    checks=[]
    for package in (base,player):
        with ZipFile(package) as z:
            names=z.namelist()
            if len(names)!=len(set(names)) or z.testzip() is not None:
                raise ValueError("ZIP integrity check failed")
            if any(not p.startswith(PREFIX) or ".." in Path(p).parts or "_BackUpThisFolder_" in p
                   or any(v in Path(p).parts for v in (".git",".tools","weights",".venv",".venv-llm"))
                   or p.lower().endswith((".docx",".log")) for p in names):
                raise ValueError("Unexpected file in package")
            for p in ["README.md","report/index.html","report/data.js","output/pdf/NPC实验手册.pdf",
                      "results/manifest.sha256","Arena/Assets/Scenes/DelayArena.unity","experiment/accept.ps1"]:
                if PREFIX+p not in names:
                    raise ValueError("Missing "+p)
            if (PREFIX+"build/Arena.exe" in names)!=(package==player):
                raise ValueError("Unexpected build configuration")
            print(package,package.stat().st_size,"bytes",len(names),"entries",flush=True)
        checks.append(digest(package)+"  "+package.name)
    stamp.write_text("\n".join(checks)+"\n",encoding="ascii")
    print("Commit",rev)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,default=ROOT/"output")
    create(p.parse_args().out)
