"""Second player. Independently count struck pawns, protection, drain oversubscription and final state."""
from atlas_build import *
import re

METER=ROOT/'build/meter/Meter.exe'
METER_DOC=P/'meter'
ADD_FIELDS="""internal int protectedBlue,protectedRed,rawBlue,rawRed;
        internal int blueHits,redHits,spent,excess,checkedHits,zeroBefore=-1;
        internal int observedB,observedR,damageB,damageR;
        readonly int[] observed=new int[6];
        readonly float[] expected=new float[10];
        internal void Confirm(V p,int j,int k,bool hit,int raw)
        {
            // Sites are disjoint. Enumerate each circle without calling Pad or Sheltered.
            int site=-1;
            for(int ix=0;ix<6;ix++)
            {
                float dx=p.x-Sites[ix].x, dy=p.y-Sites[ix].y;
                if(charge[ix]<=0 || dx*dx+dy*dy>1.85f*1.85f)continue;
                if(site!=-1)throw new InvalidOperationException("overlap");
                site=ix;
            }
            if((site>=0)!=hit || (site>=0 && site!=k))throw new InvalidOperationException("wrong coverage");
            checkedHits++;
            if(j<5)blueHits++;else redHits++;
            expected[j]+=site<0?raw:raw*coveredFactor;
            if(site<0)return;
            observed[site]++;
            if(j<5){observedB++;damageB+=raw;}
            else{observedR++;damageR+=raw;}
        }
        internal void Reconcile()
        {
            bool live=false;
            for(int ix=0;ix<6;ix++)
            {
                if(observed[ix]!=drain[ix])throw new InvalidOperationException("drain count");
                int used=Math.Min(observed[ix],charge[ix]);
                excess+=observed[ix]-used;
                spent+=used;
                if(charge[ix]>used)live=true;
                observed[ix]=0;
            }
            if(!live && zeroBefore<0)zeroBefore=tick;
            for(int ix=0;ix<10;ix++)
            {
                if(delta[ix]!=expected[ix])throw new InvalidOperationException("damage mismatch");
                expected[ix]=0;
            }
            if(protectedBlue!=observedB || protectedRed!=observedR || rawBlue!=damageB || rawRed!=damageR)
                throw new InvalidOperationException("hit count");
        }"""
HEAD="episode,blue_hits,red_hits,blue_covered,red_covered,raw_blue,raw_red,spent,excess,left_charge,empty_tick,checked_hits,ticks,outcome,control,blue,red,damage,digest"
WRITE='meter.WriteLine($"{key},{w.blueHits},{w.redHits},{w.protectedBlue},{w.protectedRed},{w.rawBlue},{w.rawRed},{w.spent},{w.excess},{w.charge.Sum()},{w.zeroBefore},{w.checkedHits},{w.tick},{w.Outcome},{w.control:R},{w.blue:R},{w.red:R},{w.coveredFactor:R},{w.hash:x16}");'

def instrument(folder):
    p=project(folder)
    require_equal(sources(p),load(RECEIPT4/'build.json')['sources'],'original assembly source')
    lab=p/'Assets/Lab'
    insert='float amount=5+Mathf.Floor(4*Draw(tick,i,3));'
    check='for(int k=0;k<6;k++) charge[k]=Math.Max(0,charge[k]-drain[k]);'
    edit(lab/'World.cs',[('internal int protectedBlue,protectedRed,rawBlue,rawRed;',ADD_FIELDS),
                          (insert,insert+'\n                Confirm(a[j].pos,j,k,cover,(int)amount);'),
                          (check,'Reconcile();\n            '+check)])
    edit(lab/'Study.cs',[('readonly StreamWriter games,steps,calls,states;', 'readonly StreamWriter games,steps,calls,states,meter;'),
        ('games=File.CreateText(', 'meter=File.CreateText(Path.Combine(dir,"meter.csv"));\n            meter.WriteLine("'+HEAD+'");\n            games=File.CreateText('),
        ('games.WriteLine($"{key},',WRITE+'\n            games.WriteLine($"{key},'),
        ('games.Dispose();','meter.Dispose();games.Dispose();')])
    return p

def confirm(out,proj=None,keep=False):
    if proj:
        txt=ROOT/'logs'/(proj.name+'-build.log')
        data=txt.read_text(encoding='utf8',errors='replace')
        w,e=map(int,re.search(r'STUDY_BUILD_OK warnings=(\d+) errors=(\d+)',data).groups())
        need(e==0 and 'error CS' not in data,'compile error')
        receipt=dict(warnings=w,errors=e,shader_lines=data.count('Shader warning'),log=sha(txt),
           exe=sha(METER),assembly=sha(METER.parent/'Meter_Data/Managed/Assembly-CSharp.dll'),sources=sources(proj))
    else:receipt=load(METER_DOC/'build.json')
    keys={n for n,v in load(RECEIPT4/'build.json')['sources'].items() if receipt['sources'].get(n)!=v}
    require_equal(keys,{'World.cs','Study.cs'},'only counters')
    need(receipt['errors']==0 and receipt['assembly']!=load(RECEIPT4/'build.json')['assembly'],'separate build')
    require_equal(receipt['sources'],sources(instrument(out/'scratch'/'proof')),'second source rebuild')
    write(out/'build.json',receipt)
    if keep:need(proj,'live receipt')
    if keep:archive(out,METER_DOC)
    else:require_equal(normhash(out/'build.json'),normhash(METER_DOC/'build.json'),'independent player receipt')
    print('INSPECTED',receipt['assembly'],receipt['warnings'],'warnings',receipt['shader_lines'],'shader lines',now(),flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('mode',choices=['prepare','build','audit'])
    p.add_argument('out',type=Path);p.add_argument('--project',type=Path);p.add_argument('--keep',action='store_true');a=p.parse_args()
    if a.mode=='audit':confirm(fresh(a.out),a.project,a.keep)
    else:
        proj=instrument(a.out.resolve())
        print('SOURCES',len(sources(proj)),now(),flush=True)
        if a.mode=='build':build(proj,METER)
