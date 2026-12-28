"""Checks of the field solver against magpylib, and torque against loss and reciprocity."""
import numpy as np, magpylib as mp
from .field import *


def main():
    # check: ring of two Halbach discs vs magpylib
    p=12;h=1e-3;s=Section(.05,.15,-.045,.045,h,p)
    R=s.R; Z=np.repeat(s.zc[None],s.nr,0)
    ring=(R>.083)&(R<.118); up=ring&(Z>.004)&(Z<.012); dn=ring&(Z<-.004)&(Z>-.012)
    Ms=1.3/MU0
    m=np.zeros((3,s.ne)); m[2]=((up|dn)*Ms).reshape(-1); m[1]=((up*-1.+dn*1.)*Ms).reshape(-1)
    B=s.field(m); bz=s.cell(B[2]).reshape(s.nr,s.nz)
    i=np.argmin(abs(s.rc-.1005)); k=np.argmin(abs(s.zc-.0005)); print('FE Bz mid',bz[i,k], bz[i,k+3])
    def mag(n=16):
        c=mp.Collection(); 
        for z0,sg in((.004,-1),(-.012,1)):
            for q in range(n*p):
                a=(q+.5)*360/(n*p); th=np.deg2rad(a); ph=p*th
                Mt=sg*np.sin(ph); Mz=np.cos(ph)
                c.add(mp.magnet.CylinderSegment(dimension=(.083,.118,.008,a-180/(n*p),a+180/(n*p)),position=(0,0,z0+.004),polarization=(-1.3*Mt*np.sin(th),1.3*Mt*np.cos(th),1.3*Mz)))
        return c
    c=mag(); th=np.linspace(0,2*np.pi/p,24,endpoint=False)
    for z in(.0005,.0035):
        b=c.getB(np.c_[.1005*np.cos(th),.1005*np.sin(th),0*th+z]); print('magpylib',2*np.mean(b[:,2]*np.cos(p*th)))
    cu=(ring&(abs(Z)<.003)).reshape(-1)
    import time; t=time.time()
    j,f=s.current(B,cu); T=s.torque(j,B); L=np.pi*sum((s.W*x*x).sum() for x in j); print('T,int j2 (must match)',T,L,time.time()-t)
    g=s.sensitivity(j); print('reciprocity',(g*m).sum(),T)


if __name__=='__main__': main()
