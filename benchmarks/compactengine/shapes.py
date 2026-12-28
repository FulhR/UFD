"""Contours and grids of nozzles. Lengths in throat radii."""
import numpy as np
from scipy.interpolate import PchipInterpolator
def bell(eps,Lf,tn,te,n=140,Rd=0.382,x0=0.0):
    """Rao parabola; lengths in throat radii; Lf fraction of a 15 deg cone.  Returns x,R"""
    Re=np.sqrt(eps); L=Lf*(Re-1)/np.tan(np.radians(15)); tn,te=np.radians([tn,te])
    xn=Rd*np.sin(tn); rn=1+Rd*(1-np.cos(tn))
    m1,m2=np.tan(tn),np.tan(te); c1=rn-m1*xn;c2=Re-m2*L
    xq=(c2-c1)/(m1-m2); rq=m1*xq+c1
    if not(xn<xq<L): raise ValueError('contour')
    t=np.linspace(0,1,4000); xb=(1-t)**2*xn+2*(1-t)*t*xq+t*t*L; rb=(1-t)**2*rn+2*(1-t)*t*rq+t*t*Re
    # grid: geometric growth
    s=np.linspace(0,1,n+1); b=3.5; x=x0+(L-x0)*(np.exp(b*s)-1)/(np.exp(b)-1)
    r=np.where(x<xn,1+Rd-np.sqrt(np.maximum(Rd**2-np.minimum(x,Rd*.999)**2,0)),np.interp(x,xb,rb))
    return x,r
def nodes(x,Rfun,phi,nj):
    """Rfun(i,phi)->radius. wall-clustered"""
    s=np.linspace(0,1,nj+1); e=1-(1-s)**1.25
    R=np.array([Rfun(i,phi) for i in range(len(x))])      # ni,nk
    Y=R[:,None,:]*e[None,:,None]*np.cos(phi); Z=R[:,None,:]*e[None,:,None]*np.sin(phi)
    return Y,Z
