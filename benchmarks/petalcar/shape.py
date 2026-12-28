"""Signed-distance description of the car, in metres. x backwards from the nose, y to the right side, z up, road at 0."""
import numpy as np
from scipy.interpolate import PchipInterpolator as PI
def smin(a,b,k):
    h=np.clip(.5+.5*(b-a)/k,0,1); return b+(a-b)*h-k*h*(1-h)
def slender(x,y,z,st,n=2.4,y0=0.):
    """body given by stations (x, half width, bottom, top, [centre y]); superellipse sections; approximate distance"""
    st=np.array(st,float); s=PI(st[:,0],st[:,1:]);xc=np.clip(x,st[0,0],st[-1,0]);q=s(xc)
    w=np.maximum(q[...,0],1e-3);b=q[...,1];t=q[...,2];h=np.maximum((t-b)/2,1e-3);cz=(t+b)/2
    cy=y0 if st.shape[1]<5 else q[...,3]
    a=np.abs(y-cy)/w;c=np.abs(z-cz)/h; r=(a**n+c**n)**(1/n)+1e-9
    # first-order distance: f/|grad f|
    ga=(a**(n-1))*r**(1-n)/w; gc=(c**(n-1))*r**(1-n)/h
    d=(r-1)/np.sqrt(ga**2+gc**2+1e-9)
    d=np.where(r<.3,-np.minimum(w,h)*(1-r),d)
    return np.maximum(d,np.maximum(st[0,0]-x,x-st[-1,0]))
def wing(x,y,z,x0,chord,zc,thick,y1,y2,tilt=0.):
    u=np.clip((x-x0)/chord,0,1); th=thick*2.6*(.2969*np.sqrt(u)-.126*u-.3516*u**2+.2843*u**3-.1015*u**4)*2
    d=np.abs(z-zc-tilt*(u-.5)*chord)-th/2
    return np.maximum(np.maximum(d,np.maximum(x0-x,x-x0-chord)),np.maximum(y1-y,y-y2))
def grid(f,h=.0125,X=(-.1,5.25),Y=(-.06,1.05),Z=(.02,1.35)):
    import skimage.measure as M,trimesh
    x=np.arange(X[0],X[1],h);y=np.arange(Y[0],Y[1],h);z=np.arange(Z[0],Z[1],h)
    v=np.empty((len(x),len(y),len(z)),np.float32)
    YY,ZZ=np.meshgrid(y,z,indexing='ij')
    for i in range(0,len(x),20):
        xs=x[i:i+20][:,None,None]; v[i:i+20]=f(np.broadcast_to(xs,(len(xs),)+YY.shape),YY[None],ZZ[None])
    v[:,0]=np.maximum(v[:,0],h);v[0]=v[-1]=h;v[:,:,0]=h;v[:,:,-1]=h;v[:,-1]=h
    p,t,_,_=M.marching_cubes(v,0.,spacing=(h,)*3); m=trimesh.Trimesh(p+[x[0],y[0],z[0]],t[:,::-1],process=True)
    if m.volume<0: m.invert()
    parts=m.split(only_watertight=True); return max(parts,key=lambda q:q.volume) if len(parts)>1 else m
def plate(x,y,z,xa,za,xb,zb,thick,y1,y2,bow=0.):
    """deployed flap: a bowed blade from its leading edge (xa,za) to its trailing edge (xb,zb), span y1..y2"""
    L=np.hypot(xb-xa,zb-za);c,s=(xb-xa)/L,(zb-za)/L; u=(x-xa)*c+(z-za)*s; w=-(x-xa)*s+(z-za)*c
    q=np.clip(u/L,0,1); w=w+4*bow*q*(1-q)
    th=thick*(1.2*np.sqrt(np.clip(q*4,0,1))*(1-q)+.35*q)
    return np.maximum(np.maximum(np.abs(w)-th/2,np.maximum(-u,u-L)),np.maximum(y1-y,y-y2))
