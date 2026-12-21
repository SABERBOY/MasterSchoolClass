"""Isolated Unity assembly. Old registries and old archives remain bit-for-bit unchanged."""
from atlas import *
from decision_build import decision_project
from stress_build import stress_project
from build3 import build,edit
from argparse import ArgumentParser

def mapblock():
    rows=['static bool SpecialLayout(World w,string key)','{','    switch(key)','    {']
    for k in NEW:
        q,f=resources(k)
        encoded=','.join('new Vector2('+str(x)+'f,'+str(y)+'f)' for x,y in sites(k).tolist())
        rows+=[f'        case "{k}":','            w.Sites=new Vector2[]{'+encoded+'};',
               f'            Array.Fill(w.charge,{q[0]}); w.coveredFactor={f}/100f; return true;']
    rows+=['        default:return false;','    }','}']
    return '\n        '.join(rows)

VISIBLE="""static void ObserveCover(World w, View v, Query q)
        {
            q.guard_percent=100-Mathf.RoundToInt(100f*w.coveredFactor);
            q.nearest_charge=v.pad<0?0:w.charge[v.pad];
            q.live_count=0;
            for(int i=0;i<6;i++) if(w.charge[i]>0) q.live_count++;
            q.blue_shelter=q.red_shelter=0;
            for(int i=0;i<10;i++)
            {
                if(!w.a[i].Alive) continue;
                var p=w.a[i].pos;
                if(!w.Sheltered(p,w.Pad(p)))continue;
                if(i<5) q.blue_shelter++;
                else q.red_shelter++;
            }
            q.toward=0;
            q.radial=-1;
            if(v.pad>=0)
            {
                var site=w.Sites[v.pad];
                float advance=Vector2.Dot(site-v.b,v.r-v.b)/Mathf.Max(v.range,1e-5f);
                q.toward=Mathf.RoundToInt(advance*10f);
                q.radial=Mathf.RoundToInt(site.magnitude*10f);
            }
        }"""

def rewrite(src,before,after,n):
    s=src.read_text(encoding='utf8')
    require_equal(s.count(before),n,src.name+' coverage')
    src.write_text(s.replace(before,after),encoding='utf8',newline='\n')

def project(folder):
    a=decision_project(folder)
    b=stress_project(folder.with_name(folder.name+'Fork'))
    lab=a/'Assets/Lab'
    shutil.copyfile(b/'Assets/Lab/StudyChecks.cs',lab/'StudyChecks.cs')
    edit(lab/'World.cs',[('public static readonly V[] Pads=', 'internal V[] Sites=Pads;\n        public static readonly V[] Pads=')])
    rewrite(lab/'World.cs','Pads[k]','Sites[k]',3)
    for name,n in [('Gate',1),('ActionRegistry',3),('Experiment',1),('PilotAgent',1)]:
        rewrite(lab/(name+'.cs'),'World.Pads[','w.Sites[',n)
    edit(lab/'Gate.cs',[('public bool history;', 'public bool history;\n        public int '+','.join(EXTRA)+';')])
    edit(lab/'Study.cs',[('static World Create(int seed,Style style,string profile)',mapblock()+'\n        '+VISIBLE+
                                '\n        static World Create(int seed,Style style,string profile)'),
        ('var w=new World(seed,style);','var w=new World(seed,style);\n            if(SpecialLayout(w,profile))return w;'),
        ('if(shared)q=View.CommonPrecision(q);','if(shared)q=View.CommonPrecision(q);\n                    ObserveCover(w,v,q);')])
    for f in sorted(lab.glob('*.cs')):
        if f.name!='Viewer.cs':need('World.Pads[' not in f.read_text(encoding='utf8'),'unused static pad reference '+f.name)
    return a

def sources(proj):
    return {p.name:normhash(p) for p in sorted((proj/'Assets/Lab').glob('*.cs'))}

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('project',type=Path);p.add_argument('--output',type=Path,default=ATLAS)
    p.add_argument('--prepare-only',action='store_true');a=p.parse_args()
    proj=project(a.project.resolve())
    print('SOURCES',len(sources(proj)),len(list(catalog())),'rows',now(),flush=True)
    if not a.prepare_only:build(proj,a.output.resolve())
