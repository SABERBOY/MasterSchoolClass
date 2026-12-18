"""Independent action probes. Each squad decision involves five actual vLLM requests."""
from b_collect import *
from b_audit import observations

PROBES=("v9c","v9e")
def run(out,select=None):
    initial=2004000 if not select else 2004200
    data=config(out,initial)
    if not select:require_equal(data,observations(E/"B/screen"),"common calibration cohort")
    issue(out/"warm","v3",[query(0),query(1)])
    if select:issue(out/"pairs/v3","v3",inputs(data)[0])
    for v in ([select] if select else PROBES):
        if not select:issue(out/"synth"/v,v,synthetic())
        issue(out/"pairs"/v,v,inputs(data)[0])
        for k in (["reverse","wording","repeat"] if select else ["reverse"]):
            issue(out/k/v,v if k=="repeat" else v+"-"+k,inputs(data,"history")[0])

if __name__=="__main__":
    sel=None
    if len(sys.argv)>2:
        sel=load(Path(sys.argv[2]))["selected"]
        need(sel,"no passed candidate")
    run(Path(sys.argv[1]),sel)
