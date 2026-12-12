"""Extract the fixed feedforward actor from our own ML-Agents checkpoints. No scaling."""
import sys, struct, json, hashlib, pathlib, shutil
import torch
import numpy as np
import onnx
from tensorboard.backend.event_processing.event_accumulator import EventAccumulator
from pathlib import Path

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def export(run, out):
    meta=json.loads((run/"metadata.json").read_text(encoding="utf-8-sig"))
    seed=meta["seed"]
    paths=list((run/"Posture").glob("Posture-*.pt"))
    p=max(paths,key=lambda f:int(f.stem.split("-")[-1]))
    meta["steps"]=int(p.stem.split("-")[-1])
    state=torch.load(p,map_location="cpu",weights_only=True)
    actor=state["Policy"]
    names=["network_body._body_endoder.seq_layers.0","network_body._body_endoder.seq_layers.2","action_model._discrete_distribution.branches.0"]
    parts=[actor[name+"."+param].contiguous().float().cpu() for name in names for param in ("weight","bias")]
    assert [tuple(t.shape) for t in parts]==[(64,23),(64,),(64,64),(64,),(9,64),(9,)]
    assert all(t.isfinite().all() for t in parts)
    onnx.checker.check_model(onnx.load(str(run/"Posture.onnx")))
    out.mkdir(parents=True,exist_ok=False)
    with (out/"policy.bin").open("wb") as f:
        f.write(struct.pack("<ii",0x50504f31,seed))
        for t in parts:
            f.write(t.numpy().astype("<f4").tobytes())
    # Independent torch operations. Compare logits, not just the winning category.
    x=torch.randn((256,23),generator=torch.Generator().manual_seed(20261213))
    x[:,18:]=torch.nn.functional.one_hot(torch.arange(256)%5,5).float()
    y=x
    for i in (0,2,4):
        y=torch.nn.functional.linear(y,*parts[i:i+2])
        if i<4:y=y*torch.sigmoid(y)
    torch.cat([x,y],1).numpy().astype("<f4").tofile(out/"policy.bin.check")
    meta.update(checkpoint_sha256=sha(p),actor_sha256=sha(out/"policy.bin"),onnx_sha256=sha(run/"Posture.onnx"))
    shutil.copy2(run/"Posture.onnx", out/"Posture.onnx")
    shutil.copy2(p,out/p.name)
    steps=EventAccumulator(str(run/"Posture"),size_guidance={"scalars":0}).Reload()
    curves={key:[[v.step,v.value] for v in steps.Scalars(key)] for key in steps.Tags()["scalars"]}
    (out/"curves.json").write_text(json.dumps(curves,indent=2,allow_nan=False))
    (out/"metadata.json").write_text(json.dumps(meta,indent=2))
    print(json.dumps(meta,indent=2))

if __name__=="__main__":
    export(*map(Path,sys.argv[1:]))

