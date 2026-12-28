"""Certified finite part of the pair bound: for each harmonic degree and type of the no-slip velocity u (|curl u|=1),
upper bounds of V*lambda_max of S_LH + t*S_HH for t in TG, where over ORDERED mode pairs with k<=K
  S_LH = sum_{a low} e_ab^2 ([b high] - k_b^2/K^2),   S_HH = sum_{a high} e_ab^2 ([b high] - 2 k_b^2/K^2),   low: k<=sqrt(Lambda).
The parts with a mode above K are the constants of jtail.py.  joint.py K D part nparts LAMBDA [T1,P1,...]   (first `joint.py K D prep 1 LAMBDA` to store the modes once)
Finished degrees already in the output file (joint_K_LAMBDA_part.log) are skipped, so an interrupted run can be repeated.
Floating point is used only for matrix products; every rounding is covered by the a-priori bound `dF`."""
import sys,os,time,pickle
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
import numpy as np
from math import sqrt,pi,factorial,exp,log
from flint import arb,arb_mat,fmpq,fmpz,ctx
import modes,ub
TG=[.3,.35,.4,.45,.5,.55,.6,.65,.7,.8]; UR=2.**-53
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
    ctx.prec=200+int(2.2*K); xm=[v.mid() for v in x]; M=modes.all_modes(K);o={};sa=arb(0);Pm=0.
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
    """rigorous upper bound of the largest eigenvalue of any symmetric matrix within `extra` (spectral norm) of (R+R^T)/2"""
    n=len(R);S=(R+R.T)/2;ev=np.linalg.eigvalsh(S);sc=float(np.abs(ev).sum())*1.01+1e-30
    lam=float(ev[-1])+1e-9*sc;A=lam*np.eye(n)-S
    np.linalg.cholesky(A-4*(n+3)*UR*float(np.trace(np.abs(A)))*np.eye(n)) # Rump: success proves A positive semidefinite
    return lam+1e-15*sc+extra
def main(K,D,pt,npt,LAM,out,lus=None):
    t0=time.time();NR=max(D+12,(D+12+int(2.4*K)+2)//2+1);ctx.prec=ub.PREC
    x,w=ub.gauss(NR);xd=[v.mid() for v in x];cf='modes_%g_%d.pkl'%(K,NR)
    if os.path.exists(cf): fam,z,Pm=pickle.load(open(cf,'rb'));ctx.prec=200;sa=arb(z)
    else:
        fam,sa,Pm=modes_data(K,x);z=sa.upper().str(40);sa=arb(z);tmp=cf+'.%d'%os.getpid();pickle.dump((fam,z,Pm),open(tmp,'wb'));os.replace(tmp,cf)
    V=4*arb.pi()/3; W=np.array([float((a*b*b).mid()) for a,b in zip(w,x)])
    # remainder 1: velocity beyond polynomial degree D (plane waves, |kappa|<=2K)
    ctx.prec=300+4*int(K)
    J=sum((arb(2*K).bessel_j(arb(n)) for n in range(D+1,D+200)),arb(0));J+=arb(2)**(-900)*0+arb(K)**(D+200)/arb(D+201).gamma()*2
    eps=2*J; dD=(V*V).sqrt()/arb.pi()*eps*K*sa; dD=up(dD.abs_upper())
    # remainder 2: Gauss quadrature on the entire integrand (Bernstein ellipse rho=4.4)
    nq=2*NR-1-(D+12); rho=arb('4.4'); ctx.prec=128
    M=arb(Pm)**2*(arb(K)/2*(rho-1/rho)).exp(); En=2*M*rho**(-nq)/(rho-1)
    if pt==0: print('K',K,'D',D,'NR',NR,'modes',sum(len(v[0]) for v in fam.values()),'dD %.2e'%dD,'quad E_n %.2e'%up(En),'setup %.0f'%(time.time()-t0),flush=True)
    K0=sqrt(LAM); g=(6*NR+60)*UR*1.01
    lmax=max(l for l,_ in fam);todo=[(l,t) for l in range(1,2*lmax+1) for t in'TP'][pt::npt] if lus is None else lus
    done=set()
    if os.path.exists(out):
        for z in open(out):
            q=z.split()
            if q and q[-1]=='END': done.add((int(q[0]),q[1]))
    todo=[z for z in todo if z not in done]; fo=open(out,'a')
    for lu,tu in todo:
        t1=time.time();ctx.prec=ub.PREC;A,B,G=ub.basis(lu,tu,D,x);nc=len(A);rep=len(G[0])//NR
        sw=[v.sqrt() for v in w for _ in range(rep)]
        GM=arb_mat(nc,len(sw),[a*b for r in G for a,b in zip(r,sw)]);Q=GM*GM.transpose()
        gd=max(sum(float((Q[i,j]-(i==j)).abs_upper()) for j in range(nc)) for i in range(nc));assert gd<1e-9
        ctx.prec=128
        U1,mu1=tof(B);U0,mu0=(None,None) if tu=='T' else tof(A)
        U1W=U1*W;U0W=None if U0 is None else U0*W;nU=[0 if U0 is None else np.linalg.norm(mu0),np.linalg.norm(mu1)]
        R=np.zeros((2,nc,nc));tz=0.;err2=0.;Cs2=0.;su=SIG[tu];nb=0;mcol=0
        for (la,ta),(ka,Ea,Ca) in fam.items():
            for (lb,tb),(kb,Eb,Cb) in fam.items():
                if abs(la-lb)>lu or la+lb<lu or (lb,tb)<(la,ta): continue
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
                A2=(ka/K)**2;B2=(kb/K)**2;ah=(ka>K0)*1.;bh=(kb>K0)*1.
                # ordered weights averaged over both orders, times f
                lh=f/2*(np.outer(1-ah,bh-B2)+np.outer(ah-A2,1-bh)).ravel()
                hh=f/2*(np.outer(ah,bh-2*B2)+np.outer(ah-2*A2,bh)).ravel()
                R[0]+=(T*lh)@T.T;R[1]+=(T*hh)@T.T;tz+=f*float((T*T).sum())
        fac=up(V)/(2*lu+1)*(1+1e-14); res=[]
        dF=g*1.05*sqrt(err2)+2*sqrt(2.*nc)*max(nU)*up(En)*Cs2*max(len(v[0]) for v in fam.values())
        # |weights|<=2 per ordered pair for each of the two forms; e=true, z=computed: |sum w(e e'-z z')| <= 2(2|z|dF+dF^2); products: gamma*2|z|^2
        zn=sqrt(tz*(1+1e-9)); big=zn+dF
        ex=2*(2*zn*dF+dF*dF)+2*(mcol+nb+20)*UR*1.1*tz
        # part of u beyond degree D: |e(q)|<=dD/sqrt(V)|q|, so the form changes by at most 2(2 big dDv+dDv^2)
        dDv=dD/sqrt(4.18); ex2=2*(2*big*dDv+dDv*dDv)
        for t in TG:
            lam=max(0.,psd_upper(R[0]+t*R[1],(1+t)*(ex+ex2*(2*lu+1))))/(1-gd)
            res.append(lam*fac)
        zz=' '.join('%.9f'%(v+2e-9) for v in res)
        print(lu,tu,'nc',nc,'S<=',zz,'dF %.1e'%dF,'ex %.1e'%(fac*(ex+ex2*(2*lu+1))),'gram %.0e'%gd,'t %.0f'%(time.time()-t1),'END',file=fo,flush=True)
    print('PART',pt,npt,'finished in %.0f s'%(time.time()-t0),flush=True)
if __name__=='__main__':
    a=sys.argv;K=float(a[1]);L=float(a[5]);lus=[(int(z[1:]),z[0]) for z in a[6].split(',')] if len(a)>6 else None
    if a[3]=='prep': lus=[]
    main(K,int(a[2]),0 if a[3]=='prep' else int(a[3]),int(a[4]),L,'joint_%g_%g_%s.log'%(K,L,'test' if lus is not None else a[3]),lus); sys.exit()
