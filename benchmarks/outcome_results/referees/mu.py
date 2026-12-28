"""muons: rate through detector whose path crosses sender volume (3x3x8 m, 0.7 m away, receiver box 1 m3), cos^2 law 70/m2/s/sr"""
import numpy as np
r=np.random.default_rng(1);N=2000000
for (W,Dp,H) in ((1,1,1),(2,.5,1),(2.8,.35,1)):
    # directions uniform in upper hemisphere; projected area of the box; point in box centre-ish
    c=r.uniform(0,1,N);ph=r.uniform(0,2*np.pi,N);s=np.sqrt(1-c*c);dx=s*np.cos(ph);dy=s*np.sin(ph)
    Ap=W*Dp*c+W*H*abs(dx)+Dp*H*abs(dy)
    x0=-r.uniform(0,Dp,N);y0=r.uniform(-W/2,W/2,N)
    for name,zf in(('floor',0),):
        z0=r.uniform(0,H,N)
        # inside the sender 0.7<x<3.7,|y|<1.5,z<8 at mid path x=1.7..3.7
        for xs in(.8,1.5,2.5):
            t=(xs-x0)/np.where(dx>1e-6,dx,1e-6); z=z0+t*c; y=y0+t*dy
            ok=(dx>1e-6)&(z<8)&(z>0)&(abs(y)<1.5)
            rate=70*2*np.pi*np.mean(c**2*Ap*ok); area=3*7
            # shutter 3000 kg where it is best: rate per projected plane area
            h,_,_=np.histogram2d(y[ok],z[ok],bins=[6,16],range=[[-1.5,1.5],[0,8]],weights=(c**2*Ap)[ok]); h=np.sort((h*70*2*np.pi/N).ravel())[::-1]
            best=0
            for n in range(1,97):
                R=h[:n].sum(); X=3e6/(n*.25*1e4)   # g/cm2 normal to plane
                f=min(.9,.09*(X/100)**.9)            # stopped share after the wall, about 9 % per 100 g/cm2 (0.2 GeV)
                d=f*R; T=(2.33*2*np.sqrt(rate))**2/d**2; best=max(best,60/T)
            print((W,Dp,H),'plane x',xs,f'rate {rate:.0f}/s best {best:.2f} bit/min (ideal detector, one binary shutter)')
