"""Best pair of nested cylinders for an ideal current sheet."""
from .search import *
from scipy.optimize import differential_evolution as DE
import multiprocessing as mup
def cup(rm,p,w,to,ti,tc,o,band,h=1e-3,gap=1.6e-3):
    s=Section(rm-.045,rm+.045,-.055,.055,h,p); R=s.R; Z=np.repeat(s.zc[None],s.nr,0)
    cu=(abs(R-rm)<tc/2)&(abs(Z)<w/2+o)
    mo=(R>rm+tc/2+gap)&(R<rm+tc/2+gap+to)&(abs(Z)<w/2); mi=(R<rm-tc/2-gap-band)&(R>rm-tc/2-gap-band-ti)&(abs(Z)<w/2)
    m0=np.array([np.ones(s.ne),np.sign(R-rm).reshape(-1)*1.,np.zeros(s.ne)])*Ms
    return evaluate(s,(mo|mi).reshape(-1),cu.reshape(-1),m0)
def f(x,p,full=0):
    e=cup(x[0],p,x[1],x[2],x[3],x[4],x[5],.0015)
    return e if full else -np.log(e['P']/e['mass'])+2*abs(np.log(PT/e['P']))+2*max(0,np.log(e['Jrms']/JC))
def job(p):
    r=DE(f,[(.07,.13),(.02,.06),(.003,.012),(.003,.012),(.003,.012),(.003,.012)],args=(p,),popsize=5,maxiter=11,seed=1,polish=False)
    e=f(r.x,p,1); return p,r.x.round(4),e['P'],e['mass'],e['mm'],e['mc'],e['kwkg'],e['Jrms'],e['w']
if __name__=='__main__':
    with mup.get_context('fork').Pool(3) as P:
        for r in P.imap(job,[12,16,20]): print(r[0],list(map(float,r[1])),*['%.4g'%v for v in r[2:]],flush=True)
