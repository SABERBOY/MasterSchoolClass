"""C6x. Dedicated diagnostic harness on the unchanged Field world, actors and map registry."""
from field_build import prepare,check_sources,project,build,sources
from field_design import *
from build3 import edit
import re

CHARGE_EXE=ROOT/'build/charge/Charge.exe'
CHARGE_BUILD=P/'charge_player'

def charge_project(place):
    prepare()
    proj=project(place.resolve())
    check_sources(proj)
    lab=proj/'Assets/Lab'
    # The restored array is applied after damage and before the original cover read.
    # Deliberately do not change World, its RNG, hashing function, or the posture metrics.
    path=lab/'Diagnostics.cs'
    code=path.read_text(encoding='utf8')
    pre,tail=code.split('        public static void Middle(')
    mid,end=tail.split('        public static void Replay(')
    edits=[
        ('non_preempted,trace"', 'non_preempted,trace,mode,remaining,at_start,at_end,blue_hits,red_hits"'),
        ('foreach(Z z in Enum.GetValues(typeof(Z)))','''foreach(Z z in new[]{Z.Push,Z.Hold})
            for(int mode=0;mode<4;mode++)'''),
        ('while(w.tick<origin', '''var initial=(int[])w.charge.Clone();
                while(w.tick<origin'''),
        ('csv.WriteLine(key+",0,,,,,,,,,");continue;', 'throw new InvalidOperationException("C6 root not eligible");'),
        ('int[] group=', '''var previous=string.Join(" ",w.charge);
                if((mode & 1)!=0) Array.Copy(initial,w.charge,6);
                var stock=(int[])w.charge.Clone();
                int pb=w.protectedBlue,pr=w.protectedRed;
                int[] group='''),
        ('w.Advance(true);\n                        if(w.redLive', '''w.Advance(true);
                        if((mode & 2)!=0) Array.Copy(stock,w.charge,6);
                        if(w.redLive'''),
        ('{calls},{w.hash:x16}"','{calls},{w.hash:x16},{mode},{previous},{string.Join(" ",stock)},{string.Join(" ",w.charge)},{w.protectedBlue-pb},{w.protectedRed-pr}"')]
    for before,after in edits:
        require_equal(mid.count(before),1,'C6x scoped edit')
        mid=mid.replace(before,after)
    path.write_text(pre+'        public static void Middle('+mid+'        public static void Replay('+end,encoding='utf8',newline='\n')
    branch='Diagnostics.Middle(dir,first,n,actor,"middle-"+profile+".csv",(s,o)=>Create(s,o,profile));'
    edit(lab/'StudyBench.cs',[('if(middle)'+branch,'if(middle){'+branch+'continue;}')])
    legacy=load(FIELD_BUILD/'build.json')['sources'];current=sources(proj)
    require_equal(set(current),set(legacy),'same files')
    require_equal(sorted(k for k in current if current[k]!=legacy[k]),['Diagnostics.cs','StudyBench.cs'],'two modifications')
    return proj

def verify(out,proj,keep):
    temp=charge_project(out/'source-check')
    if proj:
        txt=ROOT/'logs'/(proj.name+'-build.log');log=txt.read_text(encoding='utf8',errors='replace')
        w,e=map(int,re.search(r'STUDY_BUILD_OK warnings=(\d+) errors=(\d+)',log).groups())
        need(e==0 and 'error CS' not in log,'compilation')
        meta=dict(warnings=w,errors=e,shader_lines=log.count('Shader warning'),log=sha(txt),
            exe=sha(CHARGE_EXE),assembly=sha(CHARGE_EXE.parent/'Charge_Data/Managed/Assembly-CSharp.dll'),sources=sources(proj))
    else:meta=load(CHARGE_BUILD/'build.json')
    require_equal(sources(temp),meta['sources'],'reconstructed diagnostic sources')
    need(meta['assembly']!=load(FIELD_BUILD/'build.json')['assembly'] and not meta['errors'],'isolated')
    write(out/'build.json',meta)
    if keep:
        need(proj is not None,'live build')
        archive(out,CHARGE_BUILD)
    else:require_equal(normhash(out/'build.json'),normhash(CHARGE_BUILD/'build.json'),'build receipt')
    print('VERIFIED charge project',meta['assembly'],meta['warnings'],meta['errors'],now(),flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('job',choices=['build','verify']);p.add_argument('path',type=Path)
    p.add_argument('--project',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args()
    if a.job=='build':build(charge_project(a.path),CHARGE_EXE)
    else:verify(fresh(a.path),a.project,a.keep)
