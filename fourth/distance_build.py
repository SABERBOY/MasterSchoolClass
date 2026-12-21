"""Instrument a new isolated player to resolve the unrounded View values without changing the primary scheme."""
from atlas_build import *
DIST=ROOT/'build/distance/Distance.exe'
DIST_DOC=P/'dist_check'
def assemble(folder):
    p=project(folder)
    require_equal(sources(p),load(RECEIPT4/'build.json')['sources'],'base geometry')
    file=p/'Assets/Lab/Study.cs'
    line='var v=new View(w);history.Add(v);'
    edit(file,[('readonly StreamWriter games,steps,calls,states;', 'readonly StreamWriter games,steps,calls,states,probe;'),
        ('games=File.CreateText(', '''probe=File.CreateText(Path.Combine(dir,"geometry.csv"));
            probe.WriteLine("episode,sid,tick,bx,by,rx,ry,gap,pad,blue,red");
            games=File.CreateText('''),
        (line,line+'''
                probe.WriteLine($"{key},{pre},{v.tick},{v.b.x:R},{v.b.y:R},{v.r.x:R},{v.r.y:R},{v.range:R},{v.padDistance:R},{v.blue:R},{v.red:R}");'''),
        ('games.Dispose();','probe.Dispose();games.Dispose();')])
    return p
if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);a=p.parse_args()
    proj=assemble(a.out.resolve())
    build(proj,DIST)
