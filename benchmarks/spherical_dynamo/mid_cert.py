"""Certified R_mid(K0,K): sup over |curl u|=1, no-slip u of harmonic degree lu, of V*sum |e_ab(u)|^2 over ordered mode pairs
with K0<max(k_a,k_b)<=K.   mid_cert.py K D part nparts   -> one line per (lu,type) with certified upper bounds.
Floating point is used only for matrix products; every rounding is covered by the a-priori bound `dF`."""
import sys,os,time
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
import numpy as np
from math import sqrt,pi,factorial,exp,log
from flint import arb,arb_mat,fmpq,fmpz,ctx
import modes,ub
LAM=[150,200,400]; UR=2.**-53
up=lambda x:float(arb(x).upper())*(1+1e-15)
def tof(rows):
    """arb rows -> doubles; checks radius; returns array and row maxima (upper bounds)"""
    A=np.array([[float(v.mid()) for v in r] for r in rows]);mx=np.abs(A).max(1)*(1+1e-12)
    rad=np.array([max(float(v.rad()) for v in r) for r in rows]);assert (rad<=UR*mx+1e-300).all(),'radius'
    return A,mx
FC=[fmpz(1)]
for i in range(1,900): FC.append(FC[-1]*i)
def w3(a,b,c,m1,m2,m3):
    """3j symbol as a ball (Racah, exact integers under one square root)"""
    lo=max(0,b-c-m1,a-c+m2);hi=min(a+b-c,a-m1,b+m2);F=FC
    s=fmpz(0); d=lambda t:F[t]*F[c-b+t+m1]*F[c-a+t-m2]*F[a+b-c-t]*F[a-t-m1]*F[b-t+m2]
    t=fmpz(1);q=fmpq(0)
    # sum via term ratios
    term=fmpq(1)
    for k in range(lo,hi+1):
        q+=term if k%2==0 else -term
        if k<hi: term*=fmpq((a+b-c-k)*(a-k-m1)*(b-k+m2),(k+1)*(c-b+k+1+m1)*(c-a+k+1-m2))
    q/=d(lo)
    if q==0: return arb(0)
    p=fmpq(F[a+b-c]*F[a-b+c]*F[-a+b+c]*F[a+m1]*F[a-m1]*F[b+m2]*F[b-m2]*F[c+m3]*F[c-m3],F[a+b+c+1])
    r=(arb(p*q*q)).sqrt(); sg=(1 if q>0 else -1)*(-1)**((a-b-m3)%2)
    return r*sg
def modes_data(K,x):
    """dict (l,t)-> k array, (X0,X1,maxX0,maxX1) of E, (Y0,Y1,..) of curl E ; 0 radial, 1 tangential amplitude"""
    ctx.prec=200; xm=[v.mid() for v in x]; M=modes.all_modes(K);o={};sa=arb(0);Pm=0.
    for (l,t),ks in M.items():
        L=l*(l+1);s=arb(L).sqrt();T1=[];P0=[];P1=[];kk=[]
        for k in ks:
            n2=modes.norm2(l,t,k);n=1/n2.sqrt();sa+=(2*l+1)*L*(1 if t=='T' else k*k)/(4*arb.pi()*n2)
            Pm=max(Pm,up(4*L*k**3*n))
            a=[];b=[];c=[]
            for r in xm:
                y=k*r;S,d=modes.SS(l,y);f=S/y
                a.append(s*f*n);b.append(L*f/r*n);c.append(s*d/r*n)
            T1.append(a);P0.append(b);P1.append(c);kk.append(k)
        T=(None,)+tof(T1)[:1]+(None,tof(T1)[1]);P0,m0=tof(P0);P1,m1=tof(P1);Pd=(P0,P1,m0,m1)
        kf=np.array([float(k.mid()) for k in kk])
        if t=='T': E,C=T,Pd
        else: k2=kf*kf;E=Pd;C=(None,T[1]*k2[:,None],None,T[3]*k2*(1+1e-14))    # two extra roundings, inside g
        o[l,t]=(kf,E,C)
    return o,sa,Pm
SIG={'T':1,'P':-1};FL={'T':'P','P':'T'}
def coef(lu,la,lb):
    q=((2*lu+1)*(2*la+1)*(2*lb+1)/(4*arb.pi())).sqrt() if False else (arb((2*lu+1)*(2*la+1)*(2*lb+1))/(4*arb.pi())).sqrt()
    e=(-1)**(lu+la+lb)
    return e,[q*w3(lu,la,lb,*m) for m in((0,-1,1),(1,0,-1),(-1,1,0))]
def kinds(e,c,su,sa,sb):
    """det(u,A,B) reduced: coefficients of U0 A1 B1, U1 A0 B1, U1 A1 B0.
    component index 1 has amplitude sigma*X1, index 2 has X1; (0,1,2)+ (0,2,1)- ; (2,0,1)+ (1,0,2)- ; (1,2,0)+ (2,1,0)-"""
    return (c[0]*(sa-e*sb), c[1]*(sb-e*su), c[2]*(su-e*sa))
def psd_upper(R,extra):
    """rigorous upper bound of the largest eigenvalue of any symmetric matrix within `extra` (trace-norm) of R"""
    n=len(R);S=(R+R.T)/2;t=float(np.linalg.eigvalsh(S)[-1]);tr=float(np.trace(np.abs(S)))
    lam=t*(1+1e-9)+1e-12*tr+1e-30
    A=lam*np.eye(n)-S
    np.linalg.cholesky(A-2*(n+3)*UR*(float(np.trace(A)))*np.eye(n)) # Rump: success proves A positive semidefinite
    return lam*(1+1e-14)+extra
def main(K,D,pt,npt,lus=None):
    t0=time.time();NR=max(D+12,(D+12+int(2.4*K)+2)//2+1);ctx.prec=ub.PREC
    x,w=ub.gauss(NR);xd=[v.mid() for v in x];fam,sa,Pm=modes_data(K,x)
    V=4*arb.pi()/3; W=np.array([float((a*b*b).mid()) for a,b in zip(w,x)])
    # remainder 1: velocity beyond polynomial degree D (plane waves, |kappa|<=2K)
    ctx.prec=300
    J=sum((arb(2*K).bessel_j(arb(n)) for n in range(D+1,D+200)),arb(0));J+=arb(2)**(-900)*0+arb(K)**(D+200)/arb(D+201).gamma()*2
    eps=2*J; dD=(V*V).sqrt()/arb.pi()*eps*K*sa; dD=up(dD.abs_upper())
    # remainder 2: Gauss quadrature on the entire integrand (Bernstein ellipse rho=4.4)
    nq=2*NR-1-(D+12); rho=arb('4.4'); ctx.prec=128
    M=arb(Pm)**2*(arb(K)/2*(rho-1/rho)).exp(); En=2*M*rho**(-nq)/(rho-1)
    if pt==0: print('K',K,'D',D,'NR',NR,'modes',sum(len(v[0]) for v in fam.values()),'dD %.2e'%dD,'quad E_n %.2e'%up(En),'setup %.0f'%(time.time()-t0),flush=True)
    K0=[sqrt(v) for v in LAM]; g=(6*NR+60)*UR*1.01
    lmax=max(l for l,_ in fam);todo=[(l,t) for l in range(1,2*lmax+1) for t in'TP'][pt::npt] if lus is None else lus
    for lu,tu in todo:
        t1=time.time();ctx.prec=ub.PREC;A,B,G=ub.basis(lu,tu,D,x);nc=len(A);rep=len(G[0])//NR
        sw=[v.sqrt() for v in w for _ in range(rep)]
        GM=arb_mat(nc,len(sw),[a*b for r in G for a,b in zip(r,sw)]);Q=GM*GM.transpose()
        gd=max(sum(float((Q[i,j]-(i==j)).abs_upper()) for j in range(nc)) for i in range(nc));assert gd<1e-9
        ctx.prec=128
        U1,mu1=tof(B);U0,mu0=(None,None) if tu=='T' else tof(A)
        U1W=U1*W;U0W=None if U0 is None else U0*W;nU=[0 if U0 is None else np.linalg.norm(mu0),np.linalg.norm(mu1)]
        R=np.zeros((3,nc,nc));err2=0.;Cs2=0.;su=SIG[tu];nb=0;mcol=0
        for (la,ta),(ka,Ea,Ca) in fam.items():
            for (lb,tb),(kb,Eb,Cb) in fam.items():
                if abs(la-lb)>lu or la+lb<lu or (lb,tb)<(la,ta): continue
                m=np.maximum.outer(ka,kb).ravel()
                if m.max()<=K0[0]: continue
                # inversion parity: if every bracket with a nonzero radial factor vanishes, the pair contributes exactly zero
                e=(-1)**(lu+la+lb)
                alive=lambda x,y:any(k!=0 and v<0 for k,v in zip(kinds(e,(1,1,1),su,x,y),(su,x,y)))   # radial part exists only for P (sigma=-1)
                if not alive(SIG[ta],SIG[FL[tb]]) and not alive(SIG[FL[ta]],SIG[tb]): continue
                e,c=coef(lu,la,lb); sg=-1 if ta!=tb else 1;T=0;eb=0.;na,nb_=len(ka),len(kb)
                for (Xa,sa_,Xb,sb_,s0) in((Ea,SIG[ta],Cb,SIG[FL[tb]],1),(Ca,SIG[FL[ta]],Eb,SIG[tb],-sg)):
                    kc=kinds(e,c,su,sa_,sb_)
                    for (iu,ia,ib),cc in zip(((0,1,1),(1,0,1),(1,1,0)),kc):
                        UW=(U0W,U1W)[iu]
                        if UW is None or Xa[ia] is None or Xb[ib] is None: continue
                        cf=float(cc.mid())*s0
                        if cf==0: continue
                        Z=(Xa[ia][:,None,:]*Xb[ib][None,:,:]).reshape(-1,NR)
                        T=T+(cf*UW)@Z.T
                        eb+=abs(cf)*nU[iu]*np.linalg.norm(Xa[2+ia])*np.linalg.norm(Xb[2+ib]);Cs2+=abs(cf)
                if np.isscalar(T): continue
                f=1 if (la,ta)==(lb,tb) else 2
                err2+=f*(eb/3/4)**2; T=T/4; nb+=1;mcol=max(mcol,T.shape[1])
                cl=(m>K0[0]).astype(int)+(m>K0[1])+(m>K0[2])
                for i in(1,2,3):
                    z=T[:,cl==i]
                    if z.shape[1]: R[i-1]+=f*(z@z.T)
        S=[R[0]+R[1]+R[2],R[1]+R[2],R[2]]; fac=V/(2*lu+1); out=[]
        # entry error -> Frobenius -> (sqrt(lam)+dF)^2 ; quadrature remainder uses |integral error|<=2*maxU*E_n*(sum of |cf|)
        dF=g*1.05*sqrt(err2)+2*sqrt(2.*nc)*max(nU)*up(En)*Cs2*max(len(v[0]) for v in fam.values())
        for M_ in S:
            lam=psd_upper(M_,(mcol+nb+10)*UR*1.1*float(np.trace(M_)))/(1-gd)
            v=(((arb(lam).sqrt()+dF)*fac.sqrt())+dD)**2; out.append(up(v))
        print(lu,tu,'nc',nc,'R_mid<=',['%.8f'%(o+1e-8) for o in out],'dF %.1e'%dF,'gram %.0e'%gd,'t %.0f'%(time.time()-t1),flush=True)
if __name__=='__main__':
    a=sys.argv; main(float(a[1]),int(a[2]),int(a[3]),int(a[4]),[(int(s[1:]),s[0]) for s in a[5].split(',')] if len(a)>5 else None)
