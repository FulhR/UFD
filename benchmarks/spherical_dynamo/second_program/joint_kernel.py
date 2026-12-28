"""Third route to S(u) (signed pair weights): the form in u is assembled from products of radial kernels summed over the modes of one degree,
R(r,r') = sum_{la,lb} coupling^2 * A_la(r,r') * B_lb(r,r'), so no matrix element e_ab is ever formed.
joint_kernel.py K LAMBDA nproc T1,P1,...|all  -> degree, type, basis size, V*lambda_max of S_LH+.4 S_HH, of S_LH+.5 S_HH and of S_LH alone, time"""
import os,sys
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np,time
from math import pi,sqrt
from mid import fields,ubasis,ang
from multiprocessing import Pool
# labels of a mode: (field, component), field 0 = E, 1 = curl E ; components 0 radial, 1 gradient, 2 rotated gradient
LAB={0:((0,2),(1,0),(1,1)),1:((0,0),(0,1),(1,2))}
def setup(K,LAM,N,plain=None):
    global fam,r,w,IU,Ka,Kb,LM,KK,NW
    KK=K;x,w=np.polynomial.legendre.leggauss(N);r=(x+1)/2;w=w/2;fam=fields(K,r);LM=max(k[0] for k in fam);IU=np.tril_indices(N)
    K0=sqrt(LAM);Ka={};Kb={};nh=len(IU[0])
    for t in(0,1):
        for p in range(3):
            for q in range(3):
                for wt in(0,1): Ka[t,p,q,wt]=np.zeros((LM+1,nh),np.float32);Kb[t,p,q,wt]=np.zeros((LM+1,nh),np.float32)
    for (l,t),(k,E,J) in fam.items():
        X=[(E,J)[f][c] for f,c in LAB[t]];hi=(k>K0)*1.
        aw=(1-hi,hi)                                            # a low , a high
        bw=(hi-(k/K)**2,hi-2*(k/K)**2) if plain is None else (hi,hi)   # b weight for each ; plain: the bare sums over k<=K
        for p in range(3):
            for q in range(3):
                for wt in(0,1):
                    Ka[t,p,q,wt][l]=((X[p]*aw[wt][:,None]).T@X[q])[IU];Kb[t,p,q,wt][l]=((X[p]*bw[wt][:,None]).T@X[q])[IU]
def terms(even,La,Lb,Lu):
    """(u component, a (field,comp), b (field,comp), coefficient matrix)"""
    o=[]
    for (fa,fb,sg) in((0,1,.5),(1,0,-.5)):
        if even:
            cu,ca,cb=(La+Lb-Lu)/2,(Lb+Lu-La)/2,(Lu+La-Lb)/2
            T=[(0,1,2,cu),(0,2,1,-cu),(2,0,1,ca),(1,0,2,-ca),(1,2,0,cb),(2,1,0,-cb)]
        else:
            z=np.ones_like(La+Lb);T=[(0,1,1,z),(0,2,2,z),(1,0,1,z),(2,0,2,z),(1,1,0,z),(2,2,0,z)]
        o+=[(i,(fa,j),(fb,k),sg*c) for i,j,k,c in T]
    return o
def form(L,tu,n):
    N=len(r);la=np.arange(LM+1)[:,None];lb=np.arange(LM+1)[None,:];Lu=L*(L+1);La=la*(la+1.);Lb=lb*(lb+1.)
    g=np.zeros((LM+1,LM+1))
    for a in range(1,LM+1):
        for b in range(max(1,abs(L-a)),min(LM,a+L)+1):
            if b>=a: g[a,b]=g[b,a]=ang(L,a,b)
    comp=(2,) if tu==0 else (0,1);R={}
    par=(la+lb+L)%2==0;nh=len(IU[0])
    for i in comp:
        for i2 in comp: R[i,i2]=[np.zeros(nh),np.zeros(nh)]
    for ev in(True,False):
        G=g*(par if ev else ~par);TT=terms(ev,La,Lb,Lu)
        for ta in(0,1):
            for tb in(0,1):
                P=[(i,LAB[ta].index(x),LAB[tb].index(y),c) for i,x,y,c in TT if i in comp and x in LAB[ta] and y in LAB[tb]]
                for i,p,q,c in P:
                    for i2,p2,q2,c2 in P:
                        C=(G*c*c2).astype(np.float32)
                        if not C.any(): continue
                        for wt in(0,1):
                            A=Ka[ta,p,p2,wt];B=Kb[tb,q,q2,wt];acc=R[i,i2][wt]
                            for s in range(1,LM+1,12):
                                e=min(LM+1,s+12);nz=np.nonzero(C[s:e].any(0))[0]
                                if len(nz)==0: continue
                                x,y=nz[0],nz[-1]+1
                                if not (wt or A[s:e].any()): continue
                                acc+=np.einsum('ij,ij->j',A[s:e],C[s:e,x:y]@B[x:y])
    U=ubasis(L,tu,n,r,w);W=w*r*r;Q=[]
    for wt in(0,1):
        S=0.
        for i in comp:
            for i2 in comp:
                M=np.zeros((N,N));M[IU]=R[i,i2][wt];M=M.T;M[IU]=R[i2,i][wt];M=M.T   # upper part from the transposed combination
                S=S+(U[i]*W)@M@(U[i2]*W).T
        Q.append(4*pi/3*(S+S.T)/2)
    return Q
def one(z):
    L,tu=z;t0=time.time();n=max(4,int((2.7*KK-L)/2)+4);Q=form(L,tu,n);m=lambda A:max(0.,np.linalg.eigvalsh(A)[-1])
    return '%d %s %d %.9f %.9f %.9f %.0fs'%(L,'TP'[tu],n,m(Q[0]+.4*Q[1]),m(Q[0]+.5*Q[1]),m(Q[0]),time.time()-t0)
if __name__=='__main__':
    K,LAM,npr=float(sys.argv[1]),float(sys.argv[2]),int(sys.argv[3]);t0=time.time();setup(K,LAM,int(1.45*K)+130);print('setup %.0fs lmax %d'%(time.time()-t0,LM),flush=True)
    td=[(l,t) for l in range(1,2*LM+1) for t in(0,1)] if sys.argv[4]=='all' else [(int(s[1:]),'TP'.index(s[0])) for s in sys.argv[4].split(',')]
    with Pool(npr) as p:
        for s in p.imap_unordered(one,td): print(s,flush=True)
