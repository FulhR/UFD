"""Torque of real coils: concentrated coils in one layer pair, blocks of magnet, magpylib field."""
import numpy as np, magpylib as mp
def rotor(rm,p,w,tm,tc,gap,br,nb=8,sector=None):
    c=mp.Collection(); n=nb*p
    for sg,z in((1,1),(-1,-1)):
        z0=z*(tc/2+gap+tm/2)
        for q in range(n):
            a=q*360/n; t=np.deg2rad(a); ph=p*t; Mt=sg*np.sin(ph);Mz=np.cos(ph)
            c.add(mp.magnet.CylinderSegment(dimension=(rm-w/2,rm+w/2,tm,a-180/n*.985,a+180/n*.985),position=(0,0,z0),polarization=(-br*Mt*np.sin(t),br*Mt*np.cos(t),br*Mz)))
    return c
def coil_points(ri,ro,oi,oo,nc,ang0,clear=.0004,ns=7,nl=14,nt=9):
    """one trapezoidal coil that fills its sector: turns are nested loops. returns midpoints, dl vectors, weights(share of the side width)"""
    P=[];D=[];W=[]
    half=np.pi/nc
    for k in range(ns):
        u=(k+.5)/ns                         # 0 outer turn, 1 inner turn (at the eye)
        r1,r2=ri-oi*(1-u),ro+oo*(1-u)
        # side half-angle: sides run from the sector edge to a small eye
        def side(r): 
            hw=r*half-clear; e=.0012        # eye half width
            return (hw-(hw-e)*u)/r
        rr=np.linspace(r1,r2,nl+1); a=np.array([side(r) for r in rr])
        th_o=np.linspace(a[-1],-a[-1],nt+1); th_i=np.linspace(-a[0],a[0],nt+1)
        path=np.concatenate([np.c_[rr,a],np.c_[np.full(nt,r2),th_o[1:]],np.c_[rr[::-1][1:],-a[::-1][1:]],np.c_[np.full(nt,r1),th_i[1:]]])
        xy=np.c_[path[:,0]*np.cos(path[:,1]+ang0),path[:,0]*np.sin(path[:,1]+ang0),0*path[:,0]]
        P.append((xy[1:]+xy[:-1])/2);D.append(xy[1:]-xy[:-1]);W.append(np.full(len(xy)-1,1/ns))
    return np.concatenate(P),np.concatenate(D),np.concatenate(W)
def flux_k(rm,p,w,tm,tc,oi,oo,gap,br,nc,npos=12,nz=3,sectors=1):
    """torque per amp-turn of each coil against rotor angle (k_t = r x (dl x B))"""
    c=rotor(rm,p,w,tm,tc,gap,br); P,D,W=coil_points(rm-w/2,rm+w/2,oi,oo,nc,0.)
    pos=np.linspace(0,2*np.pi/p,npos,endpoint=False); K=[]
    zz=(np.arange(nz)+.5)/nz*tc-tc/2
    pts=np.concatenate([np.c_[P[:,:2],np.full(len(P),z)] for z in zz])
    for q in pos:
        R=np.array([[np.cos(q),-np.sin(q),0],[np.sin(q),np.cos(q),0],[0,0,1]])
        B=c.getB(pts@R)@R.T          # rotate rotor by q
        B=B.reshape(nz,-1,3).mean(0)
        F=np.cross(D,B); t=P[:,0]*F[:,1]-P[:,1]*F[:,0]; K.append((t*W).sum())
    # copper section and length -> loss
    ls=np.linalg.norm(D,axis=1); 
    return pos,np.array(K),(ls*W).sum()
