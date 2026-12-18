"""Package and recalculate the position-sensitivity study without a running server."""
from b_forks import *
def copy(src,dst):
    archive(src,dst)
    for x in src.iterdir():
        if x.is_dir():copy(x,dst/x.name)
def b7_check(path):
    root=E/"B"
    screen(root/"screen",path/"screen-results")
    d=load(path/"screen-results/decision.json")
    validate(root/"val",path/"val-results",d["selected"])
    action_test(root/"val",path/"val-results",root/"forks",False)
    for f in path.rglob("*"):
        if f.is_file():
            require_equal(normhash(f),normhash(root/f.relative_to(path)),f)
if __name__=="__main__":
    if sys.argv[1]=="--archive":
        for k in ["screen","screen-results","val","val-results","forks"]:copy(ROOT/f"runs/b-{k}",E/f"B/{k}")
    else:b7_check(Path(sys.argv[1]))
