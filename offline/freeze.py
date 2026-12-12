import json, hashlib, sys
from pathlib import Path
from verify import ROOT, A, G, PROPS, VALS, run

def freeze(directory):
    report=json.loads((directory/"verification.json").read_text())
    if set(report["final_checks"])!=set(PROPS) or not all(report["final_checks"].values()):
        raise RuntimeError("refuse unverified tree")
    tree=report["final"]
    if tree!=[f"{g}:{a}" for g,a in zip(G,A)]:
        raise RuntimeError("Deployment is restricted to the predeclared canonical task 01")
    digest=hashlib.sha256("|".join(tree).encode()).hexdigest()
    rows=[f'            new Branch({G.index(g)}, Leaf.{a}),' for g,a in (s.split(":") for s in tree)]
    src="""// Generated from the checked task 01 candidate by offline/freeze.py.
namespace Lab
{
    public static partial class Safety
    {
        public const string FrozenId = "%s";
        static readonly Branch[] Tree = {
%s
        };
    }
}
"""%(digest,"\n".join(rows))
    (ROOT/"Arena/Assets/Lab/FrozenTree.cs").write_text(src,encoding="utf-8")
    print("frozen",digest)

if __name__=="__main__":freeze(Path(sys.argv[1]))
