"""Second and final search: every family under the same limits, with the wall film no longer (in chamber diameters) than in Raptor."""
from . import system as S
from pathlib import Path
import itertools, csv, numpy as np
from concurrent.futures import ProcessPoolExecutor
B=S.calibrate(); FILM=(B['Lcyl']+B['conv'])/B['Dc']
def add(o):
    if o['kind']=='bell':
        z=o['Lcyl']+o['conv']+.1; o['L']=min(3.1,o['tca']+max(.22,.9-z+.1)); o['L_up']=min(3.1,o['tca']+max(.22,1.1-z+.1))
        if o['Dc']/2+.45+.01>.65: o['L']=o['L_up']=o['tca']+S.RAPTOR['head']
    o['film']=(o['Lcyl']+o['conv'])/o['Dc']; o['dpay']=S.dpay(o,B); o['ok']=int(o['Tw']<=900.5 and o['film']<=FILM*1.03); return o
def job(a):
    kind,N,Lf,cr,ft=a
    try: o=add(S.engine(kind,N,344e5,Lf,cr,ft))
    except Exception as x: return dict(kind=kind,N=N,Lf=Lf,cr=cr,fail=type(x).__name__,ok=0,t=ft[0],w=ft[1])
    o['t'],o['w']=ft; return o
def plug(Lt,feat,pc=344e5):
    """annular plug: throat at the rim, truncated to Lt of its full length; efficiencies published for truncated plugs without friction"""
    e=S.gas(pc); R=.65; div=np.interp(Lt,(.1,.2,1.),(.95,.97,.985)); At=.041; t,w=feat
    for _ in range(20):
        eps=np.pi*R*R/At; gap=At/(2*np.pi*R)*1.0; Lfull=R*np.sqrt(3.9**2-1); Lp=Lt*Lfull
        area=np.pi*R*(2-Lt)*np.hypot(Lp,R*Lt); fr=.0135*(area/4.7)
        Fv=e.isp(eps)*S.G0*e.Gt*At*(div-fr)*S.RAPTOR['shared']; Fs=Fv-S.PA*np.pi*R*R; At*=S.F_SL/Fs
    md=e.Gt*At; mc=md/4.6; N=2*2*np.pi*R/(np.pi*2*gap)     # cells of diameter 2 gap with the same wall length
    X=np.linspace(0,.3,50)
    Tc=170+.35*190e6/mc/3150; th=S.throat(e,2*gap,N,mc,S.TAW,feat,10e6,Tc)
    Lc=S.LSTAR/5; L=max(.1+1.1,.1+Lc+.1+Lp)
    # annular chamber: two rings that hold the pressure
    m=2*2*np.pi*.6*(Lc+.1)*max(.002,1.5*pc*.6/S.SIG)*S.RHO_NI*.5
    mass=S.RAPTOR['other']+m+area*3.3e-3*S.RHO_NI+190
    return dict(kind='plug',N=1,Lf=Lt,cr=5,t=t,w=w,L=L,L_up=L,eps=eps,isp=Fv/md/S.G0,ispsl=Fs/md/S.G0,mass=mass,Tw=th['Tw'],q=th['q'],Dt=gap,Fsl=Fs,Fvac=Fv,mdot=md,dpay=.7228*(Fv/md/S.G0-B['isp'])-.1033*33*(mass-1525)/1e3,film=0,ok=int(th['Tw']<=900.5))
if __name__=='__main__':
    F=[(.001,.001),(.0008,.0008),(.0006,.0006),(.0005,.0005)]
    LF=(.6,.7,.8,.9,1.,1.1,1.2); CR=(2.5,3,4,5,6,7,8)
    A=[('bell',1,l,c,f) for l,c,f in itertools.product((.5,.55)+LF,(2,2.2,2.5,3),F)]
    A+=[(k,n,l,c,f) for k in ('tile','round') for n,l,c,f in itertools.product((4,7,13,19,27,37,48,61),LF,CR,F) if not(k=='round' and n in(27,48))]
    with ProcessPoolExecutor(4) as ex: R=list(ex.map(job,A,chunksize=8))
    R+=[plug(l,f) for l in (.1,.2,.3,.5,1.) for f in F]
    keys=['kind','N','Lf','cr','t','w','ok','film','L','L_up','dpay','isp','ispsl','mass','Tw','q','Q','eps','Dt','Dc','Lcyl','conv','Lnoz','chan','fail']
    with open(Path(__file__).with_name('designs.csv'),'w',newline='') as f:
        w=csv.DictWriter(f,keys,lineterminator='\n',extrasaction='ignore'); w.writeheader()
        for r in R: w.writerow({k:(f'{v:.5g}' if isinstance(v,(float,np.floating)) else v) for k,v in r.items()})
    ok=[r for r in R if r['ok']]
    print(len(R),'tested',len(ok),'inside the limits',sum('fail' in r for r in R),'failed; film limit',FILM)
    def show(o): print('%-5s N%2d Lf%.2f cr%.1f t%.1f | L %.2f up %.2f pay %+.2f isp %.1f/%.1f m %.0f Tw %.0f q %.0f'%(o['kind'],o['N'],o['Lf'],o['cr'],o['t']*1e3,o['L'],o['L_up'],o['dpay'],o['ispsl'],o['isp'],o['mass'],o['Tw'],o['q']/1e6))
    for k,N in sorted({(r['kind'],r['N']) for r in ok}):
        s=[r for r in ok if (r['kind'],r['N'])==(k,N)]; show(max(s,key=lambda r:r['dpay'])); show(min(s,key=lambda r:r['L_up']))
    print('plugs'); [show(r) for r in R if r['kind']=='plug' and r['t']==.0006]
    print('shortest with payload >= -1.5'); 
    for k in ('bell','round','tile'):
        s=[r for r in ok if r['kind']==k and r['dpay']>=-1.5]
        if s: show(min(s,key=lambda r:r['L_up'])); show(min(s,key=lambda r:r['L']))
