"""The same machine with ordinary concentrated coils, optimized with the same freedom."""
import sys,multiprocessing as mup
from .machine import *
from . import coils,petal
from scipy.optimize import differential_evolution as DE
NC={16:36,12:27,8:24,10:24,14:30,20:45}
def tooth(Bzfun,e,x,p,nc,ff):
    rm,w,tm,tc=x[:4]; s=e['s']; return coils.performance(s,e['B'],rm-w/2,rm+w/2,tc,p,nc,ff,RHO_E)
def des(x,p,nc,h=1e-3):
    rm,w,tm,tc=x; e=em(rm,p,w,tm,tc,1.6e-3,h); r=tooth(None,e,x,p,nc,.43)
    old=petal.perf; ob=petal.best
    petal.best=lambda *a,**k:np.array([r['a'],r['a'],.2,.2,.2,.2]); petal.perf=lambda *a,**k:dict(G=r['G'],Vcu=r['Vcu'],len=r['len'])
    try: return design((rm,w,tm,tc,0.),p,2,om=1953.,h=h)
    finally: petal.perf,petal.best=old,ob
def f(x,p,nc):
    try:d=des(x,p,nc)
    except Exception:return 99
    if not np.isfinite(d['mass']) or d['J']<=0: return 99
    return d['mass']+.1e-3*(d['Lcu']+d['Leddy']+d['Lair'])+40*max(0,d['J']/91.4-1)+20*max(0,d['vtip']/250-1)+2000*max(0,.073-d['rbore'])
def job(a):
    r=DE(f,[(.095,.13),(.018,.055),(.003,.014),(.003,.012)],args=a,popsize=7,maxiter=16,seed=1,polish=False); return a,r.x,des(r.x,*a,h=.6e-3)
if __name__=='__main__':
    with mup.get_context('fork').Pool(3) as P:
        for a,x,d in P.imap(job,[(16,36),(12,27),(16,24),(20,48),(20,45),(10,24)]): print(a,np.round(x,4),'mass %.2f J%.0f Lcu%.1f v%.0f bore%.4f'%(d['mass'],d['J'],d['Lcu']/1e3,d['vtip'],d['rbore']),flush=True)
