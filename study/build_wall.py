"""Isolate the real-time instrumentation. Do not change Arena or either measured binary."""
from common import *
import argparse
def prepare(folder):
    need(not folder.exists(),"new scratch project required")
    project=folder.resolve()
    for part in ["Assets","Packages","ProjectSettings"]:
        shutil.copytree(ROOT/"Arena"/part,project/part)
    lab=project/"Assets/Lab"
    shutil.copyfile(ROOT/"study/wall/Wall.cs",lab/"Wall.cs")
    shutil.copyfile(ROOT/"study/wall/WallBuild.cs",lab/"Editor/WallBuild.cs")
    main=lab/"LabEntry.cs";body=main.read_text(encoding="utf-8-sig")
    for old,new in [
        ("NetworkPilot network;","NetworkPilot network;\n        Study.Wall wall;"),
        ('else if(Arg("job")=="online")','else if(Arg("job")=="study-wall") wall=new Study.Wall();\n                else if(Arg("job")=="online")'),
        ("if(network!=null)",'''if(wall!=null)
            {
                try{if(wall.Pump()){enabled=false;Application.Quit(0);}}
                catch(Exception ex){Debug.LogException(ex);wall.Dispose();enabled=false;Application.Quit(3);}
                return;
            }
            if(network!=null)''')]:
        require_equal(body.count(old),1,"bootstrap source")
        body=body.replace(old,new)
    main.write_text(body,encoding="utf8",newline="\n")
    for asset in ("Actor","Study","World","Gate","StudyGate","NetworkPilot","Safety","FrozenTree"):
        name=asset+".cs"
        require_equal(sha(lab/name),sha(ROOT/"Arena/Assets/Lab"/name),name)
    print("wall source",project,flush=True)
    return project

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("project",type=Path)
    p.add_argument("--output",type=Path,default=ROOT/"build/wall/Wall.exe")
    p.add_argument("--prepare-only",action="store_true")
    a=p.parse_args()
    project=prepare(a.project)
    if not a.prepare_only:
        dest=a.output.resolve();need(not dest.parent.exists(),"fresh wall player directory required")
        log=ROOT/"logs"/(project.name+"-build.log")
        log.parent.mkdir(exist_ok=True)
        subprocess.run(["unity","run",str(project),"--editor-version","6000.6.4f1","--log-file",str(log),
            "--no-tail","--","-nographics","-executeMethod","Lab.WallBuild.Windows","--wall-destination",str(dest)],check=True)
        need(dest.is_file() and "WALL_BUILD_OK" in log.read_text(encoding="utf8",errors="replace"),"build log")
        print("wall player",dest,flush=True)
