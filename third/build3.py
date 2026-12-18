"""Create a third, isolated study build. Never patch the archived Unity project."""
from lab3 import *
import build_factors
CLI=ROOT/'.tools/phase3/unity.exe'
GATES='Dispatch Owned Context Shield Pulse'

def edit(file,edits):
    s=file.read_text(encoding='utf8')
    for old,new in edits:
        require_equal(s.count(old),1,f'{file.name}: {old}')
        s=s.replace(old,new)
    file.write_text(s,encoding='utf8',newline='\n')

def prepare(folder):
    need(folder.resolve().is_relative_to(ROOT/'tmp'),'isolate')
    proj=build_factors.prepare(folder)
    src=proj/'Assets/Lab'
    edit(src/'StudyGate.cs',[
        ('internal sealed class StudyGate','internal sealed partial class StudyGate'),
        ('public Z z;', 'public Z z;\n        public bool high;'),
        ('return arm!="NoDrift" && arm!="Core" && c.origin.Drift(v)>=Theta?"drift":"";','return Screen(c,v);'),
        ('if(arm!="NoCooldown" && arm!="Core" && c.z!=current && v.tick-lastChange<Gate.Cooldown)','if(Cooling(c.z,v.tick))'),
        ('else if((arm=="Watch" || arm=="B4" || arm=="A2" || arm=="NoDrift" || arm=="NoCooldown" || arm=="Core") && Condition(c,v)!="")',
         'else if(Release(c,v))'),
        ('if(micro++==0)FirstMember(w,v);','if(micro++==0){FirstMember(w,v);if(Third)Used(v.tick);}')])
    edit(src/'Study.cs',[
        ('if(job=="study-cases")','if(job=="study-guard"){StudyGate.ThirdCases(dir);return;}\n            if(job=="study-cases")'),
        ('A3 NoDrift NoCooldown Core"', 'A3 NoDrift NoCooldown Core '+GATES+'"'),
        ('if(first>=2000000 && selectors.Contains("Model") && !kValidation)throw new ArgumentException("closed loop: outside registered K blocks");',
         '''bool thirdBlocks=n==4 && first%4==0 && ((first>=2080000 && first<=2080028) ||
                (first>=2081000 && first<=2081060) || (first>=2090000 && first<=2090060));
            if(first>=2000000 && selectors.Contains("Model") && !kValidation && !thirdBlocks)
                throw new ArgumentException("closed loop: outside phase three blocks");''')])
    shutil.copyfile(T/'unity/ThirdGate.cs',src/'ThirdGate.cs')
    return proj

def build(proj,dest,method='Lab.StudyBuild.Windows'):
    log=ROOT/'logs'/(proj.name+'-build.log')
    need(not dest.parent.exists() and not log.exists() and dest.resolve().is_relative_to(ROOT/'build'),'new build path')
    log.parent.mkdir(exist_ok=True)
    args=[str(CLI),'run',str(proj),'--editor-version','6000.6.4f1','--log-file',str(log),
          '--no-tail','--','-nographics','-executeMethod',method]
    print('CLI',subprocess.check_output([str(CLI),'--version'],text=True).strip(),args,now(),flush=True)
    subprocess.run(args,env=dict(os.environ,LAB_FACTORS_PATH=str(dest.resolve())),check=True)
    txt=log.read_text(encoding='utf8',errors='replace')
    need(dest.is_file() and 'STUDY_BUILD_OK' in txt,'completion')
    errors=[l for l in txt.splitlines() if 'error CS' in l or 'BuildFailedException' in l]
    need(not errors,'build errors')
    print('OK',dest,sha(dest.parent/(dest.stem+'_Data/Managed/Assembly-CSharp.dll')),now(),flush=True)
if __name__=='__main__':
    p=ArgumentParser();p.add_argument('project',type=Path);p.add_argument('--output',type=Path,default=NEW)
    p.add_argument('--prepare-only',action='store_true');a=p.parse_args()
    project=prepare(a.project)
    if not a.prepare_only:build(project,a.output.resolve())
