"""Supersonic space-marching Euler solver (3-D sector, second order) for nozzles
whose wall is a radius R(x, phi).  Units: throat radius = 1, p0 = 1, rho0 = 1."""
import numpy as np
from numba import njit
from math import sqrt

@njit(cache=True,fastmath=True)
def hllc(l,r,n0,n1,n2,A,g,out):
    # primitives rho,u,v,w,p
    ql=l[1]*n0+l[2]*n1+l[3]*n2; qr=r[1]*n0+r[2]*n1+r[3]*n2
    al=sqrt(g*l[4]/l[0]); ar=sqrt(g*r[4]/r[0])
    sl=min(ql-al,qr-ar); sr=max(ql+al,qr+ar)
    sm=(r[4]-l[4]+l[0]*ql*(sl-ql)-r[0]*qr*(sr-qr))/(l[0]*(sl-ql)-r[0]*(sr-qr))
    if sm>=0: s,q,S,sg=l,ql,sl,1
    else: s,q,S,sg=r,qr,sr,-1
    E=s[4]/(g-1)+0.5*s[0]*(s[1]**2+s[2]**2+s[3]**2)
    f0=s[0]*q; f1=f0*s[1]+s[4]*n0; f2=f0*s[2]+s[4]*n1; f3=f0*s[3]+s[4]*n2; f4=(E+s[4])*q
    if (sg==1 and sl<0) or (sg==-1 and sr>0):
        c=s[0]*(S-q)/(S-sm)
        f0+=S*(c-s[0])
        f1+=S*(c*(s[1]+(sm-q)*n0)-s[0]*s[1])
        f2+=S*(c*(s[2]+(sm-q)*n1)-s[0]*s[2])
        f3+=S*(c*(s[3]+(sm-q)*n2)-s[0]*s[3])
        f4+=S*(c*(E/s[0]+(sm-q)*(sm+s[4]/(s[0]*(S-q))))-E)
    out[0]=f0*A;out[1]=f1*A;out[2]=f2*A;out[3]=f3*A;out[4]=f4*A

@njit(cache=True)
def lim(a,b):   # van Albada
    if a*b<=0: return 0.0
    return a*b*(a+b)/(a*a+b*b+1e-300)

@njit(cache=True,fastmath=True)
def march(X,Y,Z,g,M0,nit,tol):
    # X[i]; Y,Z[i,j,k] nodes: j=0 axis..nj wall, k=0..nk azimuth. symmetry on both k sides
    ni=X.size-1; nj=Y.shape[1]-1; nk=Y.shape[2]-1
    W=np.zeros((ni,nj,nk,5)); pw=np.zeros((ni,nk)); Aw=np.zeros((ni,nk,3)); its=np.zeros(ni)
    t=1/(1+(g-1)/2*M0**2); r0=t**(1/(g-1)); p0=t**(g/(g-1)); u0=M0*sqrt(g*p0/r0)
    up=np.zeros((nj,nk,5)); up[:,:,0]=r0; up[:,:,4]=p0
    # initial flow: velocity along rays set by wall slope at start
    for j in range(nj):
        for k in range(nk):
            y=0.25*(Y[0,j,k]+Y[0,j+1,k]+Y[0,j,k+1]+Y[0,j+1,k+1]); z=0.25*(Z[0,j,k]+Z[0,j+1,k]+Z[0,j,k+1]+Z[0,j+1,k+1])
            y1=0.25*(Y[1,j,k]+Y[1,j+1,k]+Y[1,j,k+1]+Y[1,j+1,k+1]); z1=0.25*(Z[1,j,k]+Z[1,j+1,k]+Z[1,j,k+1]+Z[1,j+1,k+1])
            dx=X[1]-X[0]; a=(y1-y)/dx; b=(z1-z)/dx; c=1/sqrt(1+a*a+b*b)
            up[j,k,1]=u0*c; up[j,k,2]=u0*c*a; up[j,k,3]=u0*c*b
    upp=up.copy()
    Ax=np.zeros((2,nj,nk)); Nj=np.zeros((nj+1,nk,4)); Nk=np.zeros((nj,nk+1,4)); V=np.zeros((nj,nk))
    q=np.zeros((nj,nk,5)); res=np.zeros((nj,nk,5)); L=np.zeros(5);R=np.zeros(5);f=np.zeros(5)
    Fin=np.zeros((nj,nk,5)); lam=np.zeros((nj,nk)); s=np.zeros(5); s2=np.zeros(5); q0=np.zeros((nj,nk,5)); G=np.zeros((nj,nk,5))
    for i in range(ni):
        dx=X[i+1]-X[i]; rat=dx/(X[i]-X[i-1]) if i>0 else 1.0
        for m in range(2):
            ii=i+m
            for j in range(nj):
                for k in range(nk):
                    Ax[m,j,k]=0.5*abs((Y[ii,j+1,k+1]-Y[ii,j,k])*(Z[ii,j,k+1]-Z[ii,j+1,k])-(Y[ii,j,k+1]-Y[ii,j+1,k])*(Z[ii,j+1,k+1]-Z[ii,j,k]))
        for j in range(nj):
            for k in range(nk): V[j,k]=0.5*(Ax[0,j,k]+Ax[1,j,k])*dx
        for j in range(nj+1):
            for k in range(nk):
                # diagonals of quad: (i,k)->(i+1,k+1) and (i,k+1)->(i+1,k)
                a1=dx;a2=Y[i+1,j,k+1]-Y[i,j,k];a3=Z[i+1,j,k+1]-Z[i,j,k]
                b1=dx;b2=Y[i+1,j,k]-Y[i,j,k+1];b3=Z[i+1,j,k]-Z[i,j,k+1]
                n0=-0.5*(a2*b3-a3*b2);n1=-0.5*(a3*b1-a1*b3);n2=-0.5*(a1*b2-a2*b1)
                yy=Y[i,j,k]+Y[i,j,k+1];zz=Z[i,j,k]+Z[i,j,k+1]
                if n1*yy+n2*zz<0: n0,n1,n2=-n0,-n1,-n2
                A=sqrt(n0*n0+n1*n1+n2*n2)
                if A>1e-14: Nj[j,k,0]=n0/A;Nj[j,k,1]=n1/A;Nj[j,k,2]=n2/A
                else: Nj[j,k,0]=0;Nj[j,k,1]=1;Nj[j,k,2]=0
                Nj[j,k,3]=A
        for j in range(nj):
            for k in range(nk+1):
                a1=dx;a2=Y[i+1,j+1,k]-Y[i,j,k];a3=Z[i+1,j+1,k]-Z[i,j,k]
                b1=dx;b2=Y[i+1,j,k]-Y[i,j+1,k];b3=Z[i+1,j,k]-Z[i,j+1,k]
                n0=0.5*(a2*b3-a3*b2);n1=0.5*(a3*b1-a1*b3);n2=0.5*(a1*b2-a2*b1)
                # orient toward +phi
                yy=0.5*(Y[i,j,k]+Y[i,j+1,k])+1e-30;zz=0.5*(Z[i,j,k]+Z[i,j+1,k])
                if -zz*n1+yy*n2<0: n0,n1,n2=-n0,-n1,-n2
                A=sqrt(n0*n0+n1*n1+n2*n2)
                Nk[j,k,0]=n0/A;Nk[j,k,1]=n1/A;Nk[j,k,2]=n2/A;Nk[j,k,3]=A
        if i==0:
            for j in range(nj):
                for k in range(nk):
                    for m in range(5): s[m]=up[j,k,m]
                    A=Ax[0,j,k]; E=s[4]/(g-1)+0.5*s[0]*(s[1]**2+s[2]**2+s[3]**2)
                    Fin[j,k,0]=s[0]*s[1]*A;Fin[j,k,1]=(s[0]*s[1]**2+s[4])*A;Fin[j,k,2]=s[0]*s[1]*s[2]*A;Fin[j,k,3]=s[0]*s[1]*s[3]*A;Fin[j,k,4]=(E+s[4])*s[1]*A
        else: Fin[:]=G
        q[:]=up
        for it in range(nit):
            q0[:]=q; chg=0.0
            for st in range(2):
                # -- residual
                res[:]=Fin
                for j in range(nj):
                    for k in range(nk):
                        if i>0:
                            for m in range(5): s[m]=q[j,k,m]+0.5*rat*lim((q[j,k,m]-up[j,k,m]),(up[j,k,m]-upp[j,k,m])*rat)
                            if i==1:
                                for m in range(5): s[m]=q[j,k,m]
                        else:
                            for m in range(5): s[m]=q[j,k,m]
                        A=Ax[1,j,k]; E=s[4]/(g-1)+0.5*s[0]*(s[1]**2+s[2]**2+s[3]**2)
                        G[j,k,0]=s[0]*s[1]*A;G[j,k,1]=(s[0]*s[1]**2+s[4])*A;G[j,k,2]=s[0]*s[1]*s[2]*A;G[j,k,3]=s[0]*s[1]*s[3]*A;G[j,k,4]=(E+s[4])*s[1]*A
                        for m in range(5): res[j,k,m]-=G[j,k,m]
                        c=sqrt(g*q[j,k,4]/q[j,k,0]); lam[j,k]=(abs(q[j,k,1])+c)*A
                # j faces
                for k in range(nk):
                    for j in range(1,nj+1):
                        n0,n1,n2,A=Nj[j,k,0],Nj[j,k,1],Nj[j,k,2],Nj[j,k,3]
                        if j<nj:
                            for m in range(5):
                                d=q[j,k,m]-q[j-1,k,m]
                                dl=q[j-1,k,m]-q[j-2,k,m] if j>1 else 0.0
                                dr=q[j+1,k,m]-q[j,k,m] if j<nj-1 else d
                                L[m]=q[j-1,k,m]+0.5*lim(dl,d); R[m]=q[j,k,m]-0.5*lim(d,dr)
                            hllc(L,R,n0,n1,n2,A,g,f)
                            for m in range(5): res[j-1,k,m]-=f[m]; res[j,k,m]+=f[m]
                            for jj in (j-1,j):
                                c=sqrt(g*q[jj,k,4]/q[jj,k,0]); lam[jj,k]+=0.5*(abs(q[jj,k,1]*n0+q[jj,k,2]*n1+q[jj,k,3]*n2)+c)*A
                        else:
                            for m in range(5): L[m]=q[j-1,k,m]+0.5*lim(q[j-1,k,m]-q[j-2,k,m],q[j-1,k,m]-q[j-2,k,m]) 
                            qn=L[1]*n0+L[2]*n1+L[3]*n2; c=sqrt(g*L[4]/L[0])
                            for m in range(5): R[m]=L[m]
                            R[1]-=2*qn*n0;R[2]-=2*qn*n1;R[3]-=2*qn*n2
                            # exact wall pressure (linear + isentropic)
                            x=1+(g-1)/2*qn/c
                            if x<0.05: x=0.05
                            if qn>0:
                                Ag=2/((g+1)*L[0]);Bg=(g-1)/(g+1)*L[4]
                                pwall=L[4]+qn/(2*Ag)*(qn+sqrt(qn*qn+4*Ag*(L[4]+Bg)))
                            else: pwall=L[4]*x**(2*g/(g-1))
                            res[j-1,k,1]-=pwall*n0*A;res[j-1,k,2]-=pwall*n1*A;res[j-1,k,3]-=pwall*n2*A
                            lam[j-1,k]+=0.5*(abs(qn)+c)*A
                            pw[i,k]=pwall;Aw[i,k,0]=n0*A;Aw[i,k,1]=n1*A;Aw[i,k,2]=n2*A
                # k faces
                for j in range(nj):
                    for k in range(nk+1):
                        n0,n1,n2,A=Nk[j,k,0],Nk[j,k,1],Nk[j,k,2],Nk[j,k,3]
                        if k==0 or k==nk:
                            kk=0 if k==0 else nk-1; sg=1.0 if k==0 else -1.0
                            for m in range(5): L[m]=q[j,kk,m]
                            qn=L[1]*n0+L[2]*n1+L[3]*n2
                            qn=-qn if k==0 else qn
                            c=sqrt(g*L[4]/L[0]); x=1+(g-1)/2*qn/c
                            pwall=L[4]
                            res[j,kk,1]+=sg*pwall*n0*A;res[j,kk,2]+=sg*pwall*n1*A;res[j,kk,3]+=sg*pwall*n2*A
                            lam[j,kk]+=0.5*(abs(qn)+c)*A
                        else:
                            if k==1:
                                gn0,gn1,gn2=Nk[j,0,0],Nk[j,0,1],Nk[j,0,2]; vn=q[j,0,1]*gn0+q[j,0,2]*gn1+q[j,0,3]*gn2
                                s[0]=q[j,0,0];s[4]=q[j,0,4];s[1]=q[j,0,1]-2*vn*gn0;s[2]=q[j,0,2]-2*vn*gn1;s[3]=q[j,0,3]-2*vn*gn2
                            if k==nk-1:
                                gn0,gn1,gn2=Nk[j,nk,0],Nk[j,nk,1],Nk[j,nk,2]; vn=q[j,nk-1,1]*gn0+q[j,nk-1,2]*gn1+q[j,nk-1,3]*gn2
                                s2[0]=q[j,nk-1,0];s2[4]=q[j,nk-1,4];s2[1]=q[j,nk-1,1]-2*vn*gn0;s2[2]=q[j,nk-1,2]-2*vn*gn1;s2[3]=q[j,nk-1,3]-2*vn*gn2
                            for m in range(5):
                                d=q[j,k,m]-q[j,k-1,m]
                                dl=q[j,k-1,m]-(q[j,k-2,m] if k>1 else s[m])
                                dr=(q[j,k+1,m] if k<nk-1 else s2[m])-q[j,k,m]
                                L[m]=q[j,k-1,m]+0.5*lim(dl,d);R[m]=q[j,k,m]-0.5*lim(d,dr)
                            hllc(L,R,n0,n1,n2,A,g,f)
                            for m in range(5): res[j,k-1,m]-=f[m];res[j,k,m]+=f[m]
                            for kk in (k-1,k):
                                c=sqrt(g*q[j,kk,4]/q[j,kk,0]); lam[j,kk]+=0.5*(abs(q[j,kk,1]*n0+q[j,kk,2]*n1+q[j,kk,3]*n2)+c)*A
                # update
                cfl=0.45 if st==0 else 0.9
                for j in range(nj):
                    for k in range(nk):
                        a=cfl/lam[j,k]
                        o=q0[j,k]
                        r_=o[0]+a*res[j,k,0]
                        ru=o[0]*o[1]+a*res[j,k,1];rv=o[0]*o[2]+a*res[j,k,2];rw=o[0]*o[3]+a*res[j,k,3]
                        E=o[4]/(g-1)+0.5*o[0]*(o[1]**2+o[2]**2+o[3]**2)+a*res[j,k,4]
                        r_=max(r_,0.2*o[0]); p=(g-1)*(E-0.5*(ru*ru+rv*rv+rw*rw)/r_); p=max(p,0.2*o[4])
                        q[j,k,0]=r_;q[j,k,1]=ru/r_;q[j,k,2]=rv/r_;q[j,k,3]=rw/r_;q[j,k,4]=p
            for j in range(nj):
                for k in range(nk): chg=max(chg,abs(q[j,k,4]-q0[j,k,4])/q0[j,k,4])
            its[i]=it
            if chg<tol: break
        W[i]=q; upp[:]=up; up[:]=q
    return W,pw,Aw,its,G

def eps_of_M(M,g): return 1/M*((2/(g+1))*(1+(g-1)/2*M*M))**((g+1)/2/(g-1))
def ideal(eps,g):
    from scipy.optimize import brentq
    M=brentq(lambda m:eps_of_M(m,g)-eps,1.0001,30); t=1/(1+(g-1)/2*M*M); p=t**(g/(g-1))
    return M,p,eps*p*(1+g*M*M)      # vacuum CF
