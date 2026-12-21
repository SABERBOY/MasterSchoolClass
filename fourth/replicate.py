"""A6, locked confirmation of A2 timing and posture effects. No retraining."""
from temporal import *
from time_report import first_opportunities,v_summary,cross
from choice import export,paths,adaptation,variation
from reduce3 import publish
from wire4 import read_batch,collect_data
from a_report import validation
from math import comb
import gc
N=576
START=1032000
DEST=P/'A6'
def design():
    v=plans(START,N,24,'A6')
    require_equal((len(v),sum(map(size_k,v))),(432,124416),'registered sample')
    require_equal(Counter((t['kind'],j%6) for j,t in enumerate(v)),Counter({(k,i):12 for k in CONDITIONS for i in range(6)}),'balance')
    for f in [*D.glob('*/schedule.json'),*P.glob('*/schedule.json')]:
        if f.parent.name=='A6':continue
        for r in load(f):
            if isinstance(r,dict) and isinstance(r.get('start'),int):
                need(r['start']+r['n']<=START or r['start']>=START+N,'number overlap '+f.parent.name)
    return v

def collect_live(out):collect(out,design(),Timed(),dispatch)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path)
    collect_live(p.parse_args().out)
