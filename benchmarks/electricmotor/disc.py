"""Best flat pair of rings for an ideal current sheet, the rival of the free search."""
from .search import *
h_=1e-3
from scipy.optimize import differential_evolution as DE
import multiprocessing as mup
def f(x,p,full=0):
    rm,w,tm,tc,oi,oo=x
    try: e=disc(rm,p,w,tm,tc,oi,oo,h=1e-3)
    except Exception: return 9
    if full: return e
    return -np.log(e['P']/e['mass'])+2*abs(np.log(PT/e['P']))+2*max(0,np.log(e['Jrms']/JC))
def job(a):
    global PT
    p,PT=a
    r=DE(f,[(.07,.13),(.02,.06),(.003,.02),(.003,.02),(.001,.015),(.001,.015)],args=(p,),popsize=5,maxiter=11,seed=1,polish=False)
    e=f(r.x,p,1); return p,r.x.round(4),e['P'],e['mass'],e['mm'],e['mc'],e['kwkg'],e['Jrms'],e['w']
if __name__=='__main__':
    with mup.get_context('fork').Pool(4) as P:
        for r in P.imap(job,eval(sys.argv[1])): print(r[0],list(map(float,r[1])),*['%.4g'%v for v in r[2:]],flush=True)
