from audit import *
from paired import contrast
from a_collect import FILES
from concurrent.futures import ProcessPoolExecutor
CONFIG={
    "same":dict(start=1004300,profiles=("sameLast","sameSpare"),selectors=("Hold",),arms=ARMS,lags=(5,),opponents=("Evasive",)),
    "handoff":dict(start=1004200,profiles=("last","spare"),selectors=("Hold",),arms=ARMS,lags=(5,),opponents=("Evasive",)),
    "available":dict(start=1004100,profiles=("base","p4","thin"),selectors=("Available",),arms=("Receipt","Full","Watch","A1","A3"),lags=LAGS,opponents=OPP)
}
def collect(root,only=None):
    for name,cfg in CONFIG.items():
        if only and name!=only:continue
        for batch in ["run","repeat"]:
            def single(s):
                path=root/name/batch/f"seed{s}"
                play(path,"run",cfg["start"],64,s,**{k:argform(v) for k,v in cfg.items() if k!="start"})
            threads(single)
if __name__=="__main__":collect(Path(sys.argv[1]),sys.argv[2] if len(sys.argv)>2 else None)
