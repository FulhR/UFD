import sys,time; sys.path.insert(0,'/home/user/UFD')
from benchmarks.carframe.model import *
DIR=4
def ground(c,mat,bars,tie,D=.040,sf=1.5,t0=.0015,panels=None,cases=None,opt=True):
    m=MATERIALS[mat]; L=np.linalg.norm(c.x[bars[:,1]]-c.x[bars[:,0]],axis=1)
    push=np.minimum(m['push'],topo.euler_push(L,m['E'],D,sf)); cost=m['rho']*(1+2*m['joint']/L)
    keep=np.ones(len(c.tri),bool) if panels is None else np.isin(c.patch,panels)
    k=c.kind[keep]; pc=np.array([SKIN['rho']*SKIN['extra']+(0 if q in('floor','sill','rib') else (PANELS[q]['core']*PANELS[q]['foam']+SKIN['glue']-CLOSE)/t0) for q in k]); least=np.array([PANELS[q]['least'] if q in('floor','sill','rib') else 0 for q in k])
    tri=c.tri[keep]; key={}; pt=[key.setdefault(min(tuple(sorted(t)),tuple(sorted(c.mirror[list(t)]))),len(key)) for t in tri]
    f=np.array([c.loads[q].ravel() for q in (cases or c.loads)])
    return topo.Ground(c.x,bars,f,(),m['pull'],push,cost,tri,SKIN['allowed'],pc,np.r_[tie,tie.max()+1+np.array(pt)],None,np.r_[np.zeros(len(bars)),least],DIR),keep
def fixedmass(c,keep):  # core and glue of floor and sill, closing sheets of the walls
    q=c.kind; a=c.area; mand=np.isin(q,('floor','sill','rib')); return float(sum(a[i]*(PANELS[q[i]]['core']*PANELS[q[i]]['foam']+SKIN['glue']/(1 if q[i]=='floor' else 2 if q[i]=='sill' else 4)) for i in np.flatnonzero(mand))+CLOSE*a[~mand & np.isin(c.patch,['front bulkhead','fire wall','rear bulkhead','upper fire wall'])].sum())
def feasible(c,g):
    import copy
    for i,k in enumerate(c.loads):
        h=copy.copy(g); h.loads=g.loads[i:i+1]; h.there=g.there[i:i+1]
        try: r=h.solve(); print('%-30s %.1f'%(k,r['mass']),flush=True)
        except Exception as e: print(k,'NO',str(e)[:60],flush=True)
if __name__=='__main__':
    step=float(sys.argv[2]) or None; c=Car(step); b,t=c.bars(float(sys.argv[3])); mat=sys.argv[1]; g,keep=ground(c,mat,b,t); print(len(c.x),len(b),'fixed',fixedmass(c,keep),flush=True)
    if len(sys.argv)>4: feasible(c,g); sys.exit()
    t0=time.time(); st=np.unique(g.tie[:len(b)][g.length<np.quantile(g.length,min(1,1200/len(b)))]); r=g.solve(st,lambda *a:print(a,'%.0f'%(time.time()-t0),flush=True))
    s=r['size'][:len(b)]; print('mass',r['mass'],'bars',(s>1e-7).sum(),'panels kg',(g.price[len(b):]*r['size'][len(b):]).sum())
    np.savez(f'/tmp/car/lp_{mat.replace(" ","_")}_{step}.npz',size=r['size'],bars=b,tie=t,x=c.x,force=r['force'])
