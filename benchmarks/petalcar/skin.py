"""Skins of the car for the 3D model (mm; x lateral, y backwards from 2.4 m behind the nose, z up), made from the same shape that the air simulation uses."""
import numpy as np,trimesh,sys
from .cars import *
from . import cars
from skimage.measure import marching_cubes
Y0=2.4
def dist(base):
    def full(x,y,z): return base(x,np.abs(y),z)
    return full
def well(x,y,z):
    a=np.abs(y)-YT
    f=np.maximum(np.hypot(x-XF,z-RF)-(RF+.028),np.abs(a)-(WF+.012)); r=np.maximum(np.hypot(x-XR,z-RR)-(RR+.028),np.abs(a)-(WR+.010))
    return np.minimum(f,r)
def sill(x): return .60+.055*np.clip(x-.8,0,3)       # lower rim of the glass
def glass(x,y,z): return np.maximum(np.maximum(sill(x)-z,np.maximum(.86-x-.35*(z-.6),x-3.32-.25*(z-.8))),np.abs(y)-.42)
def mesh(f,name,X,Y=(-.95,.95),Z=(.02,1.2),h=.009,faces=60000,least=.02):
    x=np.arange(X[0],X[1],h);y=np.arange(Y[0],Y[1],h);z=np.arange(Z[0],Z[1],h); v=np.empty((len(x),len(y),len(z)),np.float32); YY,ZZ=np.meshgrid(y,z,indexing='ij')
    for i in range(0,len(x),16):
        xs=x[i:i+16][:,None,None]; v[i:i+16]=f(np.broadcast_to(xs,(len(xs),)+YY.shape),YY[None],ZZ[None])
    v[0]=v[-1]=h;v[:,0]=v[:,-1]=h;v[:,:,0]=v[:,:,-1]=h
    s=np.abs(v)<.03*h; v[s]=np.where(v[s]<0,-.03*h,.03*h)     # no slivers, so that the surface closes
    p,t,_,_=marching_cubes(v,0.,spacing=(h,)*3); p=p+[x[0],y[0],z[0]]
    m=trimesh.Trimesh(np.c_[p[:,1],p[:,0]-Y0,p[:,2]]*1000,t,process=True)
    if m.volume<0: m.invert()

    q=[c for c in m.split(only_watertight=False) if abs(c.area)>least*1e6]; m=trimesh.util.concatenate(q) if len(q)>1 else q[0]
    if len(m.faces)>faces:
        import manifold3d as mf
        q=mf.Manifold(mf.Mesh(m.vertices.astype(np.float32),m.faces.astype(np.uint32)))
        for tol in(.15,.3,.5,.8,1.2):      # mm; keeps the surface closed
            r=q.simplify(tol)
            if r.num_tri()<=faces: break
        o=r.to_mesh(); print(tol,'mm',r.num_tri(),r.status()); m=trimesh.Trimesh(o.vert_properties[:,:3],o.tri_verts,process=True)
    m.export(name); print(name,len(m.faces),m.is_watertight,m.bounds.round(0).tolist(),len(m.split(only_watertight=False)),flush=True); return m
def skins(base,out,t=.018,**k):
    d=dist(base); shell=lambda x,y,z:(lambda q:np.maximum(q,-(q+np.where((np.abs(y)>np.where(np.minimum(np.abs(x-XF),np.abs(x-XR))<.2,.2,.30))&(np.abs(y)<.585)&(z<.36)&(z>.225),.0110,t))))(d(x,y,z)); cut=lambda f:(lambda x,y,z:np.maximum(f(x,y,z),-np.maximum(well(x,y,z),np.where(z<.137,-1.,d(x,y,z)+.009))))
    cut0=cut; cut=lambda f:(lambda x,y,z:np.maximum(cut0(f)(x,y,z),-np.maximum(np.maximum(np.maximum(np.minimum(np.abs(x-XF),np.abs(x-XR))-.112,np.abs(z-.292)-.047),np.maximum(.19-np.abs(y),np.abs(y)-.64)),d(x,y,z)+.0115)))
    low=lambda y:np.where(np.abs(y)<.47,-1.,.135)
    mesh(cut(lambda x,y,z:np.maximum(np.maximum(shell(x,y,z),-glass(x,y,z)),low(y)-z)),out+'/skin_upper.stl',(-.06,5.2),**k)
    mesh(cut(lambda x,y,z:np.maximum(shell(x,y,z),z-low(y)+.004)),out+'/skin_lower.stl',(-.06,5.2),**dict(k,faces=50000))
    mesh(lambda x,y,z:np.maximum((lambda q:np.maximum(q,-(q+.012)))(d(x,y,z)),glass(x,y,z)+.004),out+'/skin_glass.stl',(.5,3.8),Y=(-.45,.45),Z=(.5,1.2),h=.008,faces=24000)
def lights(base,out):
    d=dist(base); lay=lambda q:np.maximum(q-.0052,.0004-q)
    front=lambda x,y,z:np.maximum(np.maximum(lay(d(x,y,z)),np.abs(z-.30-.22*(x-.25))-.011),np.maximum(x-.62,.60-np.abs(y)))
    tail=lambda x,y,z:np.maximum(np.maximum(lay(d(x,y,z)),np.maximum(np.abs(z-.44)-.012*(np.abs(y)>.5)-.012,4.55-x)),.0-np.abs(y))
    mesh(front,out+'/light_front.stl',(.15,.7),h=.003,faces=9000,least=.002); mesh(tail,out+'/light_tail.stl',(4.4,5.15),h=.0032,faces=12000,least=.002)
def bridges(base):
    f=base
    def g(x,y,z):
        # the last part of each bridge is the flap, a part of its own
        gap=np.maximum(np.minimum(np.maximum(1.19-x,x-1.46),np.maximum(3.955-x,x-4.27)),np.maximum(np.maximum(np.where(x<2,.315,.215)-y,y-.60),z-.40))
        return np.maximum(f(x,y,z),-gap)
    return g
if __name__=='__main__':
    b=bridges(cars.S["triH"]()); skins(b,sys.argv[1],h=.0075,faces=150000); lights(b,sys.argv[1])
