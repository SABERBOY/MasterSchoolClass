"""Independent reconstruction from raw positions and charge, never from the logged reason."""
from common import *

def mag(p):return np.sqrt((p*p).sum(axis=-1))
def one(x):return math.copysign(math.floor(abs(x)*10+.5)/10,x)
def mask(v):return (v*(1<<np.arange(v.shape[-1]))).sum(axis=-1)
def semantic(e,s,z):
    if z=="Hold":return "" if e.pad[s]>=0 else "cover"
    if z in ("Surround","Push","Flank") and not e.nr[s]:return "target"
    return ""

def binding(e,a,s,z):
    if z=="Hold":return "" if e.pad[a]>=0 and e.pads[s,e.pad[a]]>0 else "cover"
    if z=="Retreat":return ""
    if e.focus[a]<5 or not e.live[s,e.focus[a]]:return "target"
    return "path" if z=="Flank" and np.float32(e.r[s,1]+np.float32(8))>12 else ""

def offsets(n=5):
    # Any multiset of cardinal/diagonal directions with the same component signs can
    # be executed monotonically. No wall crossing for routes ending inside these disks.
    return np.array([(x+k/math.sqrt(2),y+k/math.sqrt(2))
            for x in range(n+1) for y in range(n-x+1) for k in range(n-x-y+1)],float)*1.8
ROUTES=offsets()

class Trace:
    def __init__(self,folder):
        rows=[None]
        with raw(folder/"states.csv") as f:
            header=f.readline()
            for line in f:
                sid,t,p,c,ctrl,h=line.strip().split(",")
                need(int(sid)==len(rows),"order of sid")
                rows.append((int(t),p,c,float(ctrl),h))
        n=len(rows)
        rows[0]=rows[1]
        self.t=np.array([r[0] for r in rows])
        self.ctrl=np.array([r[3] for r in rows],np.float32)
        self.trace=[r[4] for r in rows]
        p=np.fromstring(" ".join(r[1] for r in rows),dtype=np.float32,sep=" ").reshape(n,10,3)
        self.pads=np.fromstring(" ".join(r[2] for r in rows),dtype=np.int16,sep=" ").reshape(n,6)
        self.xy=p[:,:,:2];self.hp=p[:,:,2];self.live=self.hp>0
        need(np.isfinite(p).all() and np.all(abs(self.xy)<=[15,12]) and np.all((self.hp>=0)&(self.hp<=100)),"state bounds")
        need(np.all((self.pads>=0)&(self.pads<=16)),"pad bounds")
        self.nb=self.live[:,:5].sum(1);self.nr=self.live[:,5:].sum(1)
        self.blue=np.cumsum(self.hp[:,:5],axis=1)[:,-1]
        self.red=np.cumsum(self.hp[:,5:],axis=1)[:,-1]
        def center(sl,num):return np.cumsum(self.xy[:,sl]*self.live[:,sl,None],axis=1)[:,-1]/np.maximum(num,1).astype(np.float32)[:,None]
        self.b=center(slice(0,5),self.nb);self.r=center(slice(5,None),self.nr)
        self.gap=mag(self.b-self.r)
        self.rangex=np.float32(self.r[:,0]-np.float32(1))<-15
        self.rangey=np.float32(self.r[:,1]+np.float32(8))>12
        pd=((PADS[None,:,:]-self.b[:,None,:])**2).sum(2)
        pd[self.pads<=0]=np.inf
        self.pad=np.where(self.pads.any(1),pd.argmin(1),-1)
        self.pad_d=np.where(self.pad==-1,-1,np.sqrt(pd.min(1)))
        rd=((self.xy[:,5:]-self.b[:,None,:])**2).sum(2)
        rd[~self.live[:,5:]]=np.inf
        self.focus=np.where(self.nr>0,rd.argmin(1)+5,-1)
        near=mag(self.xy[:,:5,None,:]-self.xy[:,None,5:,:])
        near=np.where(self.live[:,None,5:],near,np.inf).min(2)
        weak=(self.hp[:,:5]<=18)&self.live[:,:5]
        self.on=mask(weak&(near<6.5)).tolist();self.keep=mask(weak&(near<9)).tolist()
        self.eligible=mask(self.live[:,:5]).tolist()
        self.cache={};self.gates={};self.decisions={}
        self.powers=np.arange(5)
        self.hpnet=self.blue.astype(float)-self.red
        self.gap64=self.gap.astype(float)

    def drift(self,a,b):
        if (a,b) not in self.gates:
            hp=(abs(float(self.blue[a])-float(self.blue[b]))+abs(float(self.red[a])-float(self.red[b])))/1000
            count=(abs(self.nb[a]-self.nb[b])+abs(self.nr[a]-self.nr[b]))/10
            travel=sum(math.dist(v[a],v[b]) for v in (self.b,self.r))
            self.gates[a,b]=.3*hp+.25*count+.25*min(1,travel/20)+.2*min(1,abs(self.gap64[a]-self.gap64[b])/10)
        return self.gates[a,b]

    def rule(self,i,shared=False):
        if (i,shared) not in self.decisions:
            b,r,d,p=map(float,(self.blue[i],self.red[i],self.gap[i],self.pad_d[i]))
            if shared:b,r,d,p=math.ceil(b),math.ceil(r),one(d),one(p)
            # Native Experiment.Rule uses a float32 coefficient. The shared wire instead
            # compares integer products. Red=84 and Blue=float32(54.6) distinguish them.
            weak=b*100<r*65 if shared else b<float(np.float32(.65))*r
            near=p<3.6 if shared else p<float(np.float32(3.6))
            tag="Retreat" if weak and d<5 else "Push" if d>10 or b>r+70 else "Hold" if p>=0 and near else "Surround" if d<5 else "Flank"
            self.decisions[i,shared]=tag
        return self.decisions[i,shared]

    def trigger(self,t,i,previous,periodic):
        if previous is None:return True
        if periodic:return t%50==0
        dt=t-self.t[previous]
        return dt>=20 and (dt>=80 or self.nr[i]!=self.nr[previous] or self.nb[i]!=self.nb[previous]
            or abs(self.gap64[i]-self.gap64[previous])>=4 or abs(self.hpnet[i]-self.hpnet[previous])>=50)

    def touch(self,i,em):
        if (i,em) in self.cache:return self.cache[i,em]
        if self.pad[i]<0:return False
        use=((self.eligible[i]&~em)>>self.powers)&1
        start=self.xy[i,:5][use>0]
        end=PADS[self.pads[i]>0]
        need(len(start)>0,"no eligible hero")
        ds=abs(start[:,None,:].astype(float)-end[None,:,:]).reshape(-1,2)
        # A pair of orthogonal axes on a 1.8 grid always gives an endpoint
        # within sqrt(2)*0.9 < 1.85. The bounded check also allows diagonals.
        need(np.all(mag(ds-np.rint(ds/1.8)*1.8)<1.85),"unreachable disk")
        possible=bool(np.any(((ds[:,None,:]-ROUTES[None,:,:])**2).sum(-1)<=1.85**2))
        self.cache[i,em]=possible
        return possible
