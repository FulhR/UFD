# Unit cell of the folded graphite fin: 2-D cross-section normal to the flow (x across, z up).
# Solves (1) laminar velocity in both channel types, (2) fully developed conjugate heat transfer
# with uniform axial heating (H1), heat entering through the LOWER face of the plate.
import numpy as np
def grid(segs):
    e=[0.]
    for L,n in segs:
        for i in range(n): e.append(e[-1]+L/n)
    return np.array(e)
def cell(p,tf,H,kg=1700.,kgn=10.,tb=10e-6,kb=16.,Rc=1e-6,kw=0.64,mu=5.445e-4,rc=4.138e6,tp=0.5e-3,kp=35.,q=95556.,nx=11,nz=26):
    """cell: x in [0,p]: 0..p/2 half bottom foot, wall centred at p/2, then half top foot. u solved per unit dp/dy=1.
    returns R=(Tplate_mean-Tbulk)/q, flow area per width, G (flow per width per unit dp/dy)"""
    a=(p-tf)/2
    xe=grid([(a,nx),(tf,3),(a,nx)]); 
    ze=grid([(tp,8),(tb,2),(tf,3),(H-2*tf,nz),(tf,3)])  # H = total outer fin height
    NX=len(xe)-1; NZ=len(ze)-1
    xc=(xe[1:]+xe[:-1])/2; zc=(ze[1:]+ze[:-1])/2; dx=np.diff(xe); dz=np.diff(ze)
    kx=np.zeros((NX,NZ)); kz=np.zeros((NX,NZ)); w=np.zeros((NX,NZ),bool)
    z1=tp; z2=tp+tb; z3=z2+tf; z4=z3+H-2*tf
    for i in range(NX):
        for j in range(NZ):
            x,z=xc[i],zc[j]
            wall=a<x<a+tf
            if z<z1: K=(kp,kp)
            elif z<z2: K=(kb,kb) if x<a+tf else 'w'
            elif wall: K=(kgn,kg)
            elif z<z3: K=(kg,kgn) if x<a else 'w'
            elif z>z4: K=(kg,kgn) if x>a else 'w'
            else: K='w'
            if K=='w': w[i,j]=True; K=(kw,kw)
            kx[i,j],kz[i,j]=K
    # corner turns: graphite film bent, conduction follows the film -> both directions high in the corner cells
    for i in range(NX):
        for j in range(NZ):
            if a<xc[i]<a+tf and (z2<zc[j]<z3 or zc[j]>z4): kx[i,j]=kz[i,j]=kg
    idx=lambda i,j:i*NZ+j
    N=NX*NZ
    # velocity: mu lap u = -1
    A=np.zeros((N,N)); b=np.zeros(N)
    def nb(i,j):
        for di,dj in((1,0),(-1,0),(0,1),(0,-1)): yield di,dj,i+di,j+dj
    for i in range(NX):
        for j in range(NZ):
            n=idx(i,j)
            if not w[i,j]: A[n,n]=1; continue
            b[n]=dx[i]*dz[j]/mu
            for di,dj,k,l in nb(i,j):
                ar=dz[j] if di else dx[i]; h=dx[i] if di else dz[j]
                if k<0 or k>=NX: continue      # symmetry
                if l<0 or l>=NZ: A[n,n]+=ar/(h/2); continue  # cover = wall
                if w[k,l]:
                    h2=(h+(dx[k] if di else dz[l]))/2; A[n,n]+=ar/h2; A[n,idx(k,l)]-=ar/h2
                else: A[n,n]+=ar/(h/2)
    u=np.linalg.solve(A,b).reshape(NX,NZ)
    dA=np.outer(dx,dz); G=(u*dA).sum()
    A=np.zeros((N,N)); b=np.zeros(N)
    for i in range(NX):
        for j in range(NZ):
            n=idx(i,j)
            if w[i,j]: b[n]=-q*p*u[i,j]*dA[i,j]/G
            if j==0: b[n]+=q*dx[i]
            for di,dj,k,l in nb(i,j):
                if not(0<=k<NX and 0<=l<NZ): continue
                m=idx(k,l)
                if di: R=dx[i]/2/kx[i,j]+dx[k]/2/kx[k,l]; ar=dz[j]
                else:
                    R=dz[j]/2/kz[i,j]+dz[l]/2/kz[k,l]; ar=dx[i]
                    jj=max(j,l)
                    if abs(ze[jj]-z2)<1e-12 and xc[i]<a+tf: R+=Rc
                A[n,n]+=ar/R; A[n,m]-=ar/R
    A[0]+=0; A[0,0]+=1e-3*A[0,0]  # pin
    T=np.linalg.solve(A,b).reshape(NX,NZ)
    Tb=(T*u*dA).sum()/G
    Tp=(T[:,:8]*dA[:,:8]).sum()/dA[:,:8].sum()
    Ttop=(T[:,7]*dx).sum()/dx.sum()
    return dict(R=(Tp-Tb)/q,Rtop=(Ttop-Tb)/q,area=dA[w].sum()/p,G=G/p,p=p)
if __name__=='__main__':
    # check: bare parallel gap p large -> compare
    for nx,nz in((8,20),(11,26),(16,36)):
        r=cell(.3e-3,17e-6,1.2e-3,nx=nx,nz=nz); print(nx,nz,r)
    r=cell(.3e-3,17e-6,1.2e-3); g=.283e-3
    print('slit theory G',(1.2e-3-34e-6)*g**3/12/5.445e-4/.3e-3)
