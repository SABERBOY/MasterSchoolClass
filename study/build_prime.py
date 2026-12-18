"""J only: create a fresh scratch copy of G and add a pre-game preparation hook."""
from build_wall import prepare,ROOT,Path,shutil,argparse,need,require_equal,subprocess

def prime_source(folder):
    project=prepare(folder)
    lab=project/"Assets/Lab"
    wall=lab/"Wall.cs"
    source=wall.read_text(encoding="utf8")
    body=source
    for old,new in [("internal sealed class Wall:IDisposable","internal sealed partial class Wall:IDisposable"),
                    ("public bool Pump()\n            {","public bool Pump()\n            {\n                if(PrepareDuringLoad())return false;")]:
        require_equal(body.count(old),1,"preflight hook")
        body=body.replace(old,new)
    require_equal(body[body.index("if(w==null)"):],source[source.index("if(w==null)"):],"G timing code")
    wall.write_text(body,encoding="utf8",newline="\n")
    shutil.copyfile(ROOT/"study/prime/Startup.cs",lab/"Startup.cs")
    return project

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("project",type=Path)
    p.add_argument("--output",type=Path,default=ROOT/"build/prime/Prime.exe")
    p.add_argument("--prepare-only",action="store_true")
    a=p.parse_args()
    project=prime_source(a.project)
    if not a.prepare_only:
        dest=a.output.resolve()
        need(not dest.parent.exists(),"new J build directory required")
        log=ROOT/"logs"/(project.name+"-build.log")
        log.parent.mkdir(exist_ok=True)
        subprocess.run(["unity","run",str(project),"--editor-version","6000.6.4f1","--log-file",str(log),
            "--no-tail","--","-nographics","-executeMethod","Lab.WallBuild.Windows","--wall-destination",str(dest)],check=True)
        need(dest.is_file() and "WALL_BUILD_OK" in log.read_text(encoding="utf8",errors="replace"),"build log")
        print("J player",dest,flush=True)
