"""Isolated, script-only extra delays. Extend the existing fork instead of reimplementing its prefix."""
from build3 import *
SIDE=ROOT/'build/horizon/Horizon.exe'
def stress_project(folder):
    proj=prepare(folder)
    src=proj/'Assets/Lab'
    edit(src/'Study.cs',[
        ('using var test=new Study(dir,actor);','if(Arg("port")!="")throw new ArgumentException("script-only");\n            using var test=new Study(dir,actor);'),
        ('if(!lags.All(x=>x==5||x==15||x==30))','if(selectors.Contains("Model"))throw new ArgumentException("no model in stress binary");\n            if(!lags.All(x=>x>=5 && x<=40 && x%5==0))')])
    edit(src/'StudyChecks.cs',[
        ('foreach(var line in File.ReadLines(Arg("branches")).Skip(1))',
          '''using var ends=File.CreateText(Path.Combine(dir,"endings.csv"));
            ends.WriteLine("case_id,tag,lease,invalid_steps,ticks,final_score,result,finish,hash,own_alive,enemy_alive");
            int lease=Number("lease",25);
            if(lease<5||lease>25||lease%5!=0)throw new InvalidDataException("unsupported duration");
            foreach(var line in File.ReadLines(Arg("branches")).Skip(1))'''),
        ('int t=w.tick,micro=0;', 'int t=w.tick,micro=0,bad=0;'),
        ('Z z=label!="Rule"?','Z z=label!="Rule" && w.tick<t+lease?'),
        ('w.BlueStep(i=>{if(w.tick==t)micro++;return actor.Pick(w,i,z);});',
         '''bool used=false;
                        w.BlueStep(i=>{used=true;if(w.tick==t)micro++;return actor.Pick(w,i,z);});
                        if(used && StudyGate.Current(v,z)!="")bad++;'''),
        ('{w.Advantage:R},{w.tick-t},{w.hash:x16}");',
         '''{w.Advantage:R},{w.tick-t},{w.hash:x16}");
                    while(!w.Done)
                    {
                        var v=new View(w);
                        Z z=View.Rule(View.CommonPrecision(v.ToQuery("rule",1,Z.Push,v,false)));
                        w.BlueStep(i=>actor.Pick(w,i,z));
                        w.Advance(true);
                    }
                    ends.WriteLine($"{x[0]},{label},{lease},{bad},{w.tick},{w.Advantage:R},{w.Outcome},{w.Finish},{w.hash:x16},{w.blueLive},{w.redLive}");''')])
    for f in ('StudyGate.cs','ThirdGate.cs'):
        ref=ROOT/'tmp/ThirdM1/Assets/Lab'/f
        if ref.exists():require_equal(normhash(src/f),normhash(ref),'unchanged gate')
    return proj
if __name__=='__main__':
    p=ArgumentParser();p.add_argument('project',type=Path);p.add_argument('--output',type=Path,default=SIDE);p.add_argument('--prepare-only',action='store_true')
    a=p.parse_args();proj=stress_project(a.project)
    if not a.prepare_only:build(proj,a.output.resolve())
