import numpy as np, time
from scipy import sparse
from scipy.linalg import cho_factor, cho_solve
def fast(g, ps=(2,3,4,6,8,12,16,24,32,48), per=14, note=None, eps=1e-10):
    m,p,K=len(g.bars),len(g.panels),len(g.loads); G=g.groups; tie=g.tie; free=np.flatnonzero(g.free); B=g.B[free]; P=g.P[free]; f=g.loads[:,free]
    there=g.there[:,tie]; price=g.price; rows=g.rows; nd=len(rows)
    RR=np.einsum('di,dj->dij',rows,rows).reshape(nd,9)
    wb=np.repeat(price[None,:m]/g.pull**2,K,0); wp=np.repeat((price[m:]/g.skin**2)[None,:,None],K,0).repeat(nd,2)
    # block pattern for panels
    if p:
        I=(3*np.arange(p)[:,None,None]+np.arange(3)[None,:,None]).repeat(3,2).ravel(); J=(3*np.arange(p)[:,None,None]+np.arange(3)[None,None,:]).repeat(3,1).ravel()
    best=0; bm=None; hist=[]
    Lam=np.zeros((K,len(g.free))); q=np.zeros((K,m)); n=np.zeros((K,p,3)); top=None; t0=time.time(); res=None; cheapest=np.inf
    for pw in ps:
        for it in range(per):
            for k in range(K):
                d=np.where(there[k,:m],1/wb[k],0); A=(B.multiply(d[None])@B.T).toarray()
                if p:
                    W=(wp[k]@RR).reshape(p,3,3); Wi=np.linalg.inv(W)*there[k,m:,None,None]; S=sparse.csr_matrix((Wi.ravel(),(I,J)),shape=(3*p,3*p)); A+=(P@S@P.T).toarray()
                dg=A.diagonal(); s=1/np.sqrt(np.maximum(dg,dg.max()*1e-14)); A=A*s*s[:,None]; A[np.diag_indices_from(A)]+=eps
                c=cho_factor(A,lower=True,overwrite_a=True,check_finite=False); y=s*cho_solve(c,-(s*f[k])); r=-f[k]-(B@(d*(B.T@y))+((P@(S@(P.T@y))) if p else 0)); y+=s*cho_solve(c,s*r)
                Lam[k,free]=-y; q[k]=d*(B.T@y)
                if p: n[k]=(S@(P.T@y)).reshape(p,3)
            phi=np.maximum(q/g.pull,-q/g.push); ph=np.abs(n@rows.T)/g.skin if p else np.zeros((K,0,nd))
            full=np.concatenate([phi,ph.max(2)],1) if p else phi
            size=np.maximum(np.zeros(G),g.least); np.maximum.at(size,np.broadcast_to(tie,full.shape).ravel(),full.ravel()); mass=float(g.group_price@size)
            b=g.bound(Lam)
            if b>best: best,bm=b,Lam.copy()
            if mass<cheapest: cheapest=mass; res=(size.copy(),q.copy(),n.copy())
            # new weights
            floor=1e-7*size.max(); u=np.maximum(size,floor)
            rb=np.maximum(phi/u[tie[:m]],1e-9); rp=np.maximum(ph/u[tie[m:]][None,:,None],1e-9)
            sm=np.zeros(G); np.add.at(sm,np.broadcast_to(tie[:m],rb.shape).ravel(),(rb**pw).ravel())
            if p: np.add.at(sm,np.broadcast_to(tie[m:],(K,p)).ravel(),(rp**pw).sum(2).ravel())
            sm+=(g.least/u)**pw; norm=sm**(1/pw)      # s_i=u*norm
            side=np.where(q>=0,g.pull,g.push)
            # d/dq : c * (phi/s)^(p-1)/sigma ; per member count of the group through price
            tb=g.group_price[tie[:m]]*(rb/norm[tie[:m]])**(pw-1)/(rb*u[tie[:m]])/side**2
            tp=g.group_price[tie[m:]][None,:,None]*(rp/norm[tie[m:]][None,:,None])**(pw-1)/(rp*u[tie[m:]][None,:,None])/g.skin**2 if p else wp
            e=1/max(1,pw-1) if pw>2 else 1.; e=max(e,.12)
            tb=np.maximum(tb,1e-12*np.median(tb)); 
            wb=np.exp((1-e)*np.log(wb)+e*np.log(np.maximum(tb,1e-300)))
            if p: wp=np.exp((1-e)*np.log(wp)+e*np.log(np.maximum(tp,1e-300)))
        if note: note(pw,mass,cheapest,best,'%.0fs'%(time.time()-t0))
    return dict(mass=cheapest,bound=best,size=res[0][tie],force=res[1],plane=res[2].reshape(K,-1),moves=bm)
if __name__=='__main__':
    import sys; sys.path.insert(0,'/home/user/UFD/universal-form-discovery/tools'); import ufd_topology as T
    i=T.EXAMPLES['layout']['input']; x,bars,loads,names,held,pull,push,rho=T._layout_ground(i); g=T.Ground(x,bars,loads,held,pull,push,rho); r=fast(g,note=print); print('exact .1050688',g.audit(r['size'],r['force']))
