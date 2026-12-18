from b_order_audit import *
def b8_check(path):
    root=E/"B8"
    calibrate(root/"screen",path)
    for f in path.rglob("*"):
        if f.is_file():require_equal(normhash(f),normhash(root/"results"/f.relative_to(path)),f)
if __name__=="__main__":
    if sys.argv[1]=="--archive":
        copy(ROOT/"runs/b8-screen",E/"B8/screen")
        copy(ROOT/"runs/b8-results",E/"B8/results")
    else:b8_check(Path(sys.argv[1]))
