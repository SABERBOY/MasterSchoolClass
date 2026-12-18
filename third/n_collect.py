"""Priority N. New, bounded development distribution for potential-outcome labels."""
from trial import *
FIRST=1020000
N=120
SPLITS={'fit':(0,80),'tune':(80,96),'check':(96,120)}
def partition(s):
    return next(name for name,(a,b) in SPLITS.items() if FIRST+a<=int(s)<FIRST+b)
def fixed_gate():
    m=load(D/'M2/derived/decision.json')
    need(m['passed'] and m['selected']=='Shield','M2 qualification')
    return m['selected']
def plan():
    g=fixed_gate()
    jobs=[dict(**t,stage='N0',job='v9e',kind='v9e',profiles=[MAIN],selectors=['Model'],
            arms=[g],lags=circle(list(LAGS),j),split=partition(t['start'])) for j,t in blocks(FIRST,N)]
    need(sum(map(size_k,jobs))==4320 and len(jobs)==90,'N0 design')
    return jobs
if __name__=='__main__':
    collect(Path(sys.argv[1]),plan())
