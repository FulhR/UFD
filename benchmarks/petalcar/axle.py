"""Drag area and down force area of each axle (m2, whole car) from the forces and moments of a finished run"""
import sys,glob,numpy as np
def axles(name,last=100,xf=.85,xr=3.65,U=30.):
    def rd(p,k):
        a=np.array([[float(v) for v in l.split()[:4]] for l in open(glob.glob(f'{name}/postProcessing/f_{p}/0/{k}.dat')[0]) if l[0]!='#' and len(l.split())>3]); return a[:,1:]
    F=[rd(p,'force') for p in(name,name+'_wf',name+'_wr')];M=[rd(p,'moment') for p in(name,name+'_wf',name+'_wr')]
    n=min(map(len,F+M)); F=sum(f[:n] for f in F);M=sum(m[:n] for m in M); q=.5*1.2*U*U
    down=-2*F[:,2]/q; m=2*M[:,1]/q; r=(m-xf*down)/(xr-xf); f=down-r
    s=slice(-last,None); return n,2*F[s,0].mean()/q,f[s].mean(),r[s].mean(),f[s].std(),r[s].std()
if __name__=='__main__':
    for a in sys.argv[1:]: print(a,'steps %d CdA %.4f down front %.3f rear %.3f (spread %.3f %.3f)'%axles(a,int(20) if a=='flapH' and 0 else 60))
