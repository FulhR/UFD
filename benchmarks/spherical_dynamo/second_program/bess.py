import numpy as np
def jl_all(lmax,x):
    """spherical Bessel j_0..j_lmax at array x>0, Miller downward recurrence"""
    x=np.asarray(x,float);N=int(max(lmax,x.max()))+60+int(4*max(lmax,x.max())**(1/3)*3)
    o=np.zeros((lmax+2,)+x.shape);a=np.zeros_like(x);b=np.full_like(x,1e-300)
    for n in range(N,0,-1):          # j_{n-1}=(2n+1)/x j_n - j_{n+1}
        a,b=b,(2*n+1)/x*b-a
        big=np.abs(b)>1e200
        if big.any(): a=np.where(big,a*1e-200,a);b=np.where(big,b*1e-200,b);o[:,big]*=1e-200
        if n-1<=lmax+1:o[n-1]=b
    # normalise with j0 or j1 whichever is larger
    j0=np.sin(x)/x;j1=np.sin(x)/x**2-np.cos(x)/x
    s=np.where(np.abs(j0)>np.abs(j1),j0/np.where(o[0]==0,1,o[0]),j1/np.where(o[1]==0,1,o[1]))
    return o*s
def modes(K,h=.02):
    """{(l,t):k array}; t=0 toroidal j_l(k)=0, t=1 poloidal (x j_l)'=0"""
    L=int(K)+1;x=np.arange(1.0,K+h,h);x=x[x<K];x=np.append(x,K);J=jl_all(L+1,x);out={}
    for l in range(1,L+1):
        F=(J[l],(l+1)*J[l]-x*J[l+1])
        for t in (0,1):
            f=F[t];i=np.where((f[:-1]*f[1:]<0)&(x[1:]>np.sqrt(l*(l+1))))[0]
            if len(i)==0: continue
            out[l,t]=(x[i].copy(),x[i+1].copy(),np.sign(f[i]))
    # joint bisection
    keys=list(out);A=np.concatenate([out[k][0] for k in keys]);B=np.concatenate([out[k][1] for k in keys]);S=np.concatenate([out[k][2] for k in keys])
    ls=np.concatenate([np.full(len(out[k][0]),k[0]) for k in keys]);ts=np.concatenate([np.full(len(out[k][0]),k[1]) for k in keys]);ix=np.arange(len(A))
    for _ in range(50):
        m=(A+B)/2;J=jl_all(L+1,m);a=J[ls,ix];f=np.where(ts==0,a,(ls+1)*a-m*J[ls+1,ix]);left=np.sign(f)==S
        A=np.where(left,m,A);B=np.where(left,B,m)
    z=(A+B)/2;return {k:z[(ls==k[0])&(ts==k[1])] for k in keys}
if __name__=='__main__':
    for K in(200**.5,60,100):
        M=modes(K);print(K,len(M),sum(len(v) for v in M.values()),sum(len(v)*(2*k[0]+1) for k,v in M.items()),max(k[0] for k in M))
    print(M[1,0][:3],M[1,1][:3])
