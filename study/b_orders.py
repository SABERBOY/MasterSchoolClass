"""A separate, prespecified interface test on the original calibration split."""
from b_audit import *
from b_forks import action_test
from b_files import copy

CARDS=("v8c","v8a","v8d")
ORDERS=("reverse","shift","braid")
def issue_panel(root,vs=CARDS,first=2004000):
    data=config(root,first)
    require_equal(data,observations(E/"B/screen"),"must reuse original screen")
    issue(root/"warm","v3",[query(0),query(1)])
    for v in vs:
        issue(root/"synth"/v,v,synthetic())
        issue(root/"pairs"/v,v,inputs(data)[0])
        for layout in ORDERS:issue(root/layout/v,v+"-"+layout,inputs(data,"history")[0])
def held(root,v,first=2004200):
    validation(root,v,first)
    for order in ("shift","braid","extra"):
        issue(root/order,v+"-"+order,inputs(observations(root),"history")[0])

if __name__=="__main__":
    p=Path(sys.argv[1])
    if len(sys.argv)==2:issue_panel(p)
    else:
        v=load(Path(sys.argv[2]))["selected"]
        need(v,"no qualification");held(p,v)
