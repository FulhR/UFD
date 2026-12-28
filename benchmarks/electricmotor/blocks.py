"""The winding constant with real square blocks in three dimensions, against the section model. Needs magpylib."""
import numpy as np, magpylib as mp, time
from . import petal
from .design import *


def main():
    d=D(); rm,w,tm,tc,beta=X[:5]; p=PP; gap=1.6e-3; ri,ro=rm-w/2,rm+w/2
    br=1.36*(1-.0012*70)*.975; f,r1,r2=petal.curve(d['v'],ri,ro,p); n=60
    r=np.linspace(r1,r2,n+1); rc=(r[1:]+r[:-1])/2; dr=np.diff(r); th=f(rc)
    nr=4; ed=np.linspace(ri,ro,nr+1); nb=8; Q=8*4
    c=[]
    back=tc/2+gap+tm
    for sg in(1,-1):
      for a0,a1 in zip(ed[:-1],ed[1:]):
        f0=tc/2*(rm/((a0+a1)/2))**beta+gap; t_=back-f0
        for q in range(-Q,Q):
            a=(q+.5)*360/(nb*p); t=np.deg2rad(a); ph=p*t; Mt=sg*np.sin(ph); Mz=np.cos(ph)
            c.append(mp.magnet.CylinderSegment(dimension=(a0,a1,t_,a-180/(nb*p)*.985,a+180/(nb*p)*.985),position=(0,0,sg*(f0+t_/2)),polarization=(-br*Mt*np.sin(t),br*Mt*np.cos(t),br*Mz)))
    c=mp.Collection(c); t0=time.time()
    K=0
    for z in(1/6,1/2,5/6):                     # depth inside layer A, from the middle of the sheet to its surface
        zz=z*tc/2*(rm/np.clip(rc,ri,ro))**beta
        for k in range(4):                     # four rotor positions a quarter period apart -> fundamental
            q=k*2*np.pi/p/4; an=th+q
            B=c.getB(np.c_[rc*np.cos(an),rc*np.sin(an),zz])
            K+=np.sum(rc*B[:,2]*dr)*np.exp(1j*k*np.pi/2)*2/4/3
    print('3-D blocks: K',abs(K),' section model: K',d['g']['K'],' ratio',abs(K)/d['g']['K'],time.time()-t0)


if __name__=='__main__': main()
