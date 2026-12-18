"""K: construct an isolated copy of the previously measured Study player, with three additional arms."""
from common import *
import argparse

STUDY_FILES={
    "StudyGate":("228fbd4c198ebbf30540a0989578192b4130b3b3ad39aec421c5853e3a739a8f",[
        ('return c.origin.Drift(v)>=Theta?', 'return arm!="NoDrift" && arm!="Core" && c.origin.Drift(v)>=Theta?'),
        ('if(c.z!=current && v.tick-lastChange<Gate.Cooldown)', 'if(arm!="NoCooldown" && arm!="Core" && c.z!=current && v.tick-lastChange<Gate.Cooldown)'),
        ('(arm=="Watch" || arm=="B4" || arm=="A2")', '(arm=="Watch" || arm=="B4" || arm=="A2" || arm=="NoDrift" || arm=="NoCooldown" || arm=="Core")')]),
    "Study":("3106fd54fb44cb83343962b2bcf8890eaf46cdb6ca0b78237d9ab68c4475c2d1",[
        ('if(first>=2000000 && selectors.Contains("Model"))throw new ArgumentException("closed loop: development only");',
         '''bool kValidation=first>=2070000 && first<=2070028 && (first-2070000)%4==0 && n==4;
            if(first>=2000000 && selectors.Contains("Model") && !kValidation)throw new ArgumentException("closed loop: outside registered K blocks");'''),
        ('"Legacy Bound Receipt Full Watch B4 A1 A2 A3"', '"Legacy Bound Receipt Full Watch B4 A1 A2 A3 NoDrift NoCooldown Core"')]),
    "Editor/StudyBuild":("86f5a720182aae2d7a0e64769407f902e17779499419e67931aae48d7f19de54",[
        ('Path.GetFullPath("../build/study/Study.exe")','Path.GetFullPath(Environment.GetEnvironmentVariable("LAB_FACTORS_PATH"))')])}
def prepare(folder):
    need(not folder.exists(),"new temporary project")
    project=folder.resolve()
    for part in ["Assets","Packages","ProjectSettings"]:
        shutil.copytree(ROOT/"Arena"/part,project/part)
    source=ROOT/"Arena/Assets/Lab"
    for name,(expected,edits) in STUDY_FILES.items():
        path=project/"Assets/Lab"/(name+".cs")
        require_equal(normhash(path),expected,name+" source")
        code=path.read_text(encoding="utf8")
        for before,after in edits:
            require_equal(code.count(before),1,name+" hook")
            code=code.replace(before,after)
        path.write_text(code,encoding="utf8",newline="\n")
    for path in source.rglob("*.cs"):
        rel=path.relative_to(source)
        require_equal((normhash(path)!=normhash(project/"Assets/Lab"/rel)),rel.with_suffix("").as_posix() in STUDY_FILES,str(rel))
    print("K project source isolated",project,flush=True)
    return project

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("project",type=Path)
    p.add_argument("--output",type=Path,default=ROOT/"build/factors/Factors.exe")
    p.add_argument("--prepare-only",action="store_true")
    a=p.parse_args()
    project=prepare(a.project)
    if not a.prepare_only:
        dest=a.output.resolve();need(not dest.parent.exists(),"new build folder required")
        log=ROOT/"logs"/(project.name+"-build.log")
        log.parent.mkdir(exist_ok=True)
        env=dict(os.environ,LAB_FACTORS_PATH=str(dest))
        subprocess.run(["unity","run",str(project),"--editor-version","6000.6.4f1","--log-file",str(log),
                        "--no-tail","--","-nographics","-executeMethod","Lab.StudyBuild.Windows"],env=env,check=True)
        need(dest.is_file() and "STUDY_BUILD_OK" in log.read_text(encoding="utf8",errors="replace"),"isolated build log")
        print("K player",dest,flush=True)
