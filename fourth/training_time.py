"""Produce missing post-switch summaries for the local training collection without changing the original."""
from base4 import *
from controls3 import adaptation,variation
from argparse import ArgumentParser

def main(dest,keep):
    games=list(records(P/'A3a/derived','games'))
    for r in games:
        rowint(r,'switches seed lag result ticks first_switch scene')
        for k in ('response','recovery'):
            for suffix,cast in [('_event',int),('_time_s',float)]:
                f=k+suffix;r[f]=cast(r[f]) if r[f] else None
    require_equal(len(games),2880,'full A3a')
    adaptation(dest,games);variation(dest,games)
    release(dest,P/'A3a_timing',keep)
    print('COMPLETE',len(games),now(),flush=True)
if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args();main(fresh(a.out),a.keep)
