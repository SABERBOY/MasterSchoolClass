"""Read-only verifier for the actual Unity View numbers in fourth-stage batches.
Keep all old RPC checks. No changes to input data, deployed policies or earlier releases.
"""
from atlas import bind
from states import PADS
from batch3 import TraceWire as HistoricWire,read_batch as historic_read
from reduce3 import collect_data as historic_collect
from choice import report as historic_report
import numpy as np
from copy import copy

def distances(a,b):
    # Vector2.Distance as observed on this compiled assembly. Keep the horizontal
    # difference in extended precision and store the vertical difference as float.
    x=a[:,0].astype(float)-b[:,0].astype(float)
    y=(a[:,1]-b[:,1]).astype(float)
    return np.sqrt(x*x+y*y).astype(np.float32)

def for_wire(trace):
    if not hasattr(trace,'wire_state4'):
        t=copy(trace)
        t.gap=distances(t.b,t.r)
        t.gap64=t.gap.astype(float)
        sites=t.points[np.arange(len(t.b)),t.pad] if hasattr(t,'points') else PADS[t.pad]
        t.pad_d=np.where(t.pad<0,-1,distances(t.b,sites))
        trace.wire_state4=t
    return trace.wire_state4

class CheckedWire(HistoricWire):
    def check(self,ep,c,active,e,i,prior,arm):
        # Use unrounded player distances only where View is serialized to the sidecar.
        super().check(ep,c,active,for_wire(e),i,prior,arm)

read_batch=bind(historic_read,TraceWire=CheckedWire)
collect_data=bind(historic_collect,read_batch=read_batch)
report=bind(historic_report,collect_data=collect_data)
