"""Two-layer winding whose conductors follow a free curve theta(r). Layer A leans one way, layer B is its mirror."""
import numpy as np
from scipy.interpolate import PchipInterpolator as PI
from scipy.optimize import minimize
KD=3/np.pi                       # 60 degree phase belts
def curve(v,ri,ro,p):
    """v = inner reach, outer reach, lean at ri, at ro (0..1 of half a pole pitch), and at quarter points"""
    oi,oo,ui,uo,qi,qo=v; w=ro-ri
    r=np.array([ri-oi,ri,ri+w/4,ri+w/2,ro-w/4,ro,ro+oo]); u=np.array([1,ui,ui*qi,0,uo*qo,uo,1.])
    return PI(r,u*np.pi/2/p),r[0],r[-1]
def perf(v,Bz,ri,ro,tc,p,ff,rho,n=160,tend=2.2,full=False,beta=0.,rmid=None):
    f,r1,r2=curve(v,ri,ro,p); r=np.linspace(r1,r2,n+1); rm=(r[1:]+r[:-1])/2; dr=np.diff(r)
    th=f(rm); dth=f.derivative()(rm); cosp=1/np.sqrt(1+(rm*dth)**2)
    K=np.sum(rm*Bz(rm)*np.cos(p*th)*dr); ln=np.sum(dr/cosp)+tc
    act=(rm>ri-2e-3)&(rm<ro+2e-3)                      # between the magnets the sheet cannot be thicker than tc
    rmid=rmid or (ri+ro)/2; sh=(rmid/np.clip(rm,ri,ro))**beta; room=rm*cosp*np.where(act,sh,tend)
    NA=2*np.pi*room.min()*tc/2*ff                       # copper area of one layer (all wires together)
    G=K**2*KD**2*NA/(rho*ln)
    if full: return dict(G=G,K=K,len=ln,NA=NA,Vcu=2*NA*ln,cosmin=cosp.min(),thick=np.max(NA/ff/(2*np.pi*rm*cosp)*2),r1=r1,r2=r2)
    return G
def best(Bz,ri,ro,tc,p,ff,rho,v0=(.007,.008,.45,.45,.4,.4),reach=.014,it=250,beta=0.,rm=None):
    lo=np.array([.002,.002,0,0,0,0]);hi=np.array([reach,reach,.98,.98,1,1])
    g=lambda v:-perf(np.clip(v,lo,hi),Bz,ri,ro,tc,p,ff,rho,beta=beta,rmid=rm)+50*np.sum(np.maximum(0,lo-v)+np.maximum(0,v-hi))
    r=minimize(g,v0,method='Nelder-Mead',options=dict(maxiter=it,xatol=1e-4,fatol=1e-4)); return np.clip(r.x,lo,hi)
