"""Use the C5 build and the original parity tests with a different map registry only."""
from route_layout import *
import field_build as shared
from atlas_build import project,build,sources

def prepare():
    bind(shared.prepare,register5=register11,FIELD_IN=INDEX)()
    need(len(NEW)==106 and all('Field' not in k for k in NEW),'standalone Range registry')

check=bind(shared.check_sources,fieldkeys=keys11)
verify=bind(shared.verify,check_sources=check,FIELD_BUILD=TRANSIT,FIELD_EXE=RANGE_EXE)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('job',choices=['build','source','verify']);p.add_argument('path',type=Path)
    p.add_argument('--project',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args();prepare()
    if a.job=='verify':verify(fresh(a.path),a.project,a.keep)
    else:
        game=project(a.path.resolve())
        check(game)
        print('RANGE SOURCE PASS',len(NEW),len(sources(game)),now(),flush=True)
        if a.job=='build':build(game,RANGE_EXE)
