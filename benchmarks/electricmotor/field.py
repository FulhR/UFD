"""Harmonic field of a rotating magnetic machine without iron, on the (r,z) section.

Everything varies as cos/sin(p*theta). Finite elements (bilinear squares).
M = (mr cos, mt sin, mz cos)  -> phi cos ;  J = (jr cos, jt sin, jz cos) from psi cos.
Torque = pi * int (jr*fr + jz*fz) r dr dz with f = r*(-Bz, Br).
"""
import numpy as np, scipy.sparse as sp
from scipy.sparse.linalg import splu
MU0=4e-7*np.pi
class Section:
    def __init__(s,r0,r1,z0,z1,h,p):
        s.h,s.p=h,p
        s.nr=int(round((r1-r0)/h)); s.nz=int(round((z1-z0)/h))
        s.rc=r0+h*(np.arange(s.nr)+.5); s.zc=z0+h*(np.arange(s.nz)+.5)
        s.R=np.repeat(s.rc[:,None],s.nz,1)
        N=(s.nr+1)*(s.nz+1); s.N=N
        i,j=np.meshgrid(np.arange(s.nr),np.arange(s.nz),indexing='ij')
        n=lambda a,b:(i+a)*(s.nz+1)+j+b
        s.el=np.stack([n(0,0),n(1,0),n(0,1),n(1,1)],-1).reshape(-1,4)
        g=np.array([-1,1])/np.sqrt(3)
        ne=s.nr*s.nz; s.ne=ne
        rows=[];cols=[];vals=[[],[],[]]
        # gauss operators: gr, gt(p/r*w), gz at 4 points -> sparse G (3*4*ne x N), weight r*h^2/4
        G=[[],[],[]];W=[];ro=[];co=[]
        R=s.R.reshape(-1)
        for a,(x,y) in enumerate([(x,y) for x in g for y in g]):
            Nn=np.array([(1-x)*(1-y),(1+x)*(1-y),(1-x)*(1+y),(1+x)*(1+y)])/4
            dr=np.array([-(1-y),(1-y),-(1+y),(1+y)])/4*2/h
            dz=np.array([-(1-x),-(1+x),(1-x),(1+x)])/4*2/h
            rr=R+x*h/2
            ro.append(np.repeat(np.arange(ne)+a*ne,4)); co.append(s.el.reshape(-1))
            G[0].append(np.tile(dr,ne)); G[2].append(np.tile(dz,ne))
            G[1].append((p/rr[:,None]*Nn).reshape(-1)); W.append(rr*h*h/4)
        ro=np.concatenate(ro);co=np.concatenate(co)
        s.G=[sp.csr_matrix((np.concatenate(v),(ro,co)),(4*ne,N)) for v in G]
        s.W=np.concatenate(W); s.P=sp.csr_matrix((np.ones(4*ne),(np.arange(4*ne),np.tile(np.arange(ne),4))),(4*ne,ne))
        s.rg=np.concatenate([R+x*h/2 for x in g for y in g])
        A=sum(g_.T@sp.diags(s.W)@g_ for g_ in s.G)
        s.lu=splu(A.tocsc())     # natural boundary; box must be several decay lengths away
        s.area=(s.P.T@s.W)       # int r dr dz per cell
    # grad components: (dphi/dr cos, -(p/r) phi sin, dphi/dz cos)
    def field(s,m):
        """m: 3 x ne amplitudes (A/m). returns B at gauss points (r,t,z amplitudes)"""
        mg=[s.P@x for x in m]
        b=s.G[0].T@(s.W*mg[0])-s.G[1].T@(s.W*mg[1])+s.G[2].T@(s.W*mg[2])
        s.phi=s.lu.solve(b)
        H=[-(s.G[0]@s.phi),s.G[1]@s.phi,-(s.G[2]@s.phi)]
        return [MU0*(H[k]+mg[k]) for k in range(3)]
    def current(s,B,cu):
        """best current per unit (1/lambda) in cells cu: j=f-grad psi. returns j(gauss), gamma=int |j|^2 dV/..."""
        f=[-s.rg*B[2],0*B[0],s.rg*B[0]]
        idx=np.flatnonzero(cu); mask=s.P@cu.astype(float); w=s.W*mask
        nodes=np.unique(s.el[idx]); 
        A=sum(g.T@sp.diags(w)@g for g in s.G)[nodes][:,nodes]
        b=(s.G[0].T@(w*f[0])+s.G[2].T@(w*f[2]))[nodes]
        psi=np.zeros(s.N); psi[nodes]=splu(A.tocsc()).solve(b)
        j=[(f[0]-s.G[0]@psi)*mask,(s.G[1]@psi)*mask,(f[2]-s.G[2]@psi)*mask]
        return j,f
    def sensitivity(s,j):
        """dT/dm per cell (3 x ne), T=pi*int j.f"""
        # T=pi*sum W rg*(-jr*Bz + jz*Br)
        cr=np.pi*MU0*s.W*s.rg*j[2]; cz=-np.pi*MU0*s.W*s.rg*j[0]
        lam=s.lu.solve(-(s.G[0].T@cr)-(s.G[2].T@cz))
        g=[s.P.T@(s.W*(s.G[0]@lam)+cr),s.P.T@(-s.W*(s.G[1]@lam)),s.P.T@(s.W*(s.G[2]@lam)+cz)]
        return np.array(g)
    def torque(s,j,B): return np.pi*np.sum(s.W*s.rg*(-j[0]*B[2]+j[2]*B[0]))
    def cell(s,x): return (s.P.T@(s.W*x))/s.area
_t=np.linspace(0,2*np.pi,65)[:-1]
_ra=np.linspace(0,1,201); _c,_s=np.cos(_t),np.sin(_t)
_d=np.sqrt(np.maximum(_c[None]**2+(_ra[:,None]*_s[None])**2,1e-12))
_A=2*np.mean(_c**2/_d,1); _B=2*np.mean(_ra[:,None]*_s**2/_d,1)
def best_m(g,Ms):
    """fundamental of the pointwise best unit magnetization; returns m, value per cell(torque per that cell)"""
    a=np.hypot(g[0],g[2]); t=np.abs(g[1]); hi=np.maximum(a,t)+1e-300; x=np.minimum(a,t)/hi
    big=np.interp(x,_ra,_A); sm=np.interp(x,_ra,_B)
    ma=np.where(a>=t,big,sm)*Ms; mt=np.where(a>=t,sm,big)*Ms
    m=np.array([ma*g[0]/(a+1e-300),mt*np.sign(g[1]),ma*g[2]/(a+1e-300)])
    return m,(m*g).sum(0)
