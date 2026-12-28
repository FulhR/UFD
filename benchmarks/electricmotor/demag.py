"""Field that tries to demagnetize the blocks, in three dimensions. Needs magpylib."""
import numpy as np, magpylib as mp
from .design import *


def main():
    rm,w,tm,tc,beta=X[:5];p=PP;gap=1.6e-3;ri,ro=rm-w/2,rm+w/2;br=1.246
    nr=3;ed=np.linspace(ri,ro,nr+1);nb=8;Q=16;back=tc/2+gap+tm
    def build(half):
        c=[]
        for sg in(1,-1):
            for a0,a1 in zip(ed[:-1],ed[1:]):
                f0=tc/2*(rm/((a0+a1)/2))**beta+gap;t_=back-f0
                for q in range(-Q,Q):
                    a=(q+.5)*360/(nb*p);t=np.deg2rad(a);ph=np.round(((q)*360/nb))*np.pi/180 if half else p*t
                    Mt=sg*np.sin(ph);Mz=np.cos(ph)
                    c.append(mp.magnet.CylinderSegment(dimension=(a0,a1,t_,a-180/(nb*p),a+180/(nb*p)),position=(0,0,sg*(f0+t_/2)),polarization=(-br*Mt*np.sin(t),br*Mt*np.cos(t),br*Mz)))
        return mp.Collection(c)
    for half in(0,1):
        c=build(half); out=[]
        r=ed[1]+(ed[2]-ed[1])*.5; f0=tc/2*(rm/r)**beta+gap;t_=back-f0
        for q in range(0,5):
            a=(q+.5)*2*np.pi/(nb*p); ph=q*2*np.pi/nb if half else p*a
            g=np.linspace(-.46,.46,9); A,Z=np.meshgrid(a+g*2*np.pi/(nb*p),f0+t_/2+g*t_)
            A=A.ravel();Z=Z.ravel(); H=c.getH(np.c_[r*np.cos(A),r*np.sin(A),Z])/1e3
            m=np.c_[-np.sin(ph)*np.sin(a)*np.ones_like(A),np.sin(ph)*np.cos(a)*np.ones_like(A),np.cos(ph)*np.ones_like(A)]
            o=-(H*m).sum(1); out.append((round(np.degrees(ph)),round(o.max()),round(np.mean(o)),round(np.percentile(o,95))))
        print('blocks centred' if half else 'blocks offset','(angle, max, mean, 95%) opposing field kA/m',out)
    K=98e6*np.sqrt(2)*.43*tc*1.25; print('armature opposing field at the magnet face, kA/m',K/2/1e3)


if __name__=='__main__': main()
