"""Planar ascent of the whole vehicle: how much payload one second of booster impulse or one tonne of booster is worth."""
import numpy as np
from scipy.optimize import brentq
G0,RE,MU=9.80665,6.371e6,3.986004e14
def booster(Fsl,Fvac,mdot,mb,pl,prop=3650e3,res=400e3,ship=(126e3,1600e3),kick=None,dt=.1):
    m=mb+prop+sum(ship)+pl; x=np.array([0.,RE]);v=np.array([0.,0.]); used=0;t=0
    Ae=(Fvac-Fsl)/101325
    while used<prop-res:
        r=np.hypot(*x);h=r-RE;up=x/r;p=101325*np.exp(-h/7200);rho=1.225*np.exp(-h/7600)
        g=-MU/r**2*up;F=Fvac-Ae*p; V=np.hypot(*v); q=.5*rho*V*V
        thr=1.0
        acc=F/m
        if acc>3.2*G0: thr=3.2*G0/acc
        east=np.array([up[1],-up[0]])
        if h<300: d=up
        elif V<110: d=np.cos(kick)*up+np.sin(kick)*east
        else: d=v/V
        D=q*63.6*.35
        a=thr*F/m*d+g-(D/m*v/V if V>1 else 0)
        x=x+v*dt+.5*a*dt*dt;v=v+a*dt;m-=thr*mdot*dt;used+=thr*mdot*dt;t+=dt
    r=np.hypot(*x);up=x/r;e=np.array([up[1],-up[0]]);return r-RE,v@up,v@e,t,m
def shipdv(h,vr,vh,mpl,ship=(126e3,1600e3),isp=366,res=35e3,T=1600e3*9.80665):
    """speed still needed to a 200 km orbit; the climb is charged as energy and a gravity loss that depends on thrust to weight"""
    rt=RE+200e3; vo=np.sqrt(MU/rt); r=RE+h
    need=np.sqrt(max(0,(2*MU/r-2*MU/rt)+vo**2)) ; dv=need-408
    lack=np.sqrt((dv-vh)**2)+max(0,0)   # horizontal
    m0=sum(ship)+mpl; tb=1600e3*isp*G0/T
    # vertical: speed vr decays under reduced gravity; steering loss
    geff=G0*.96*(1-((vh+408)/vo)**2)
    steer=max(0,geff*tb*.5-vr)
    loss=steer**2/(2*lack)+.25*max(0,steer)
    return isp*G0*np.log(m0/(ship[0]+mpl+res))-lack-loss
def payload(Fsl,Fvac,mdot,mb):
    best=0
    for k in np.radians(np.arange(1,14,.5)):
        def f(pl):
            h,vr,vh,t,m=booster(Fsl,Fvac,mdot,mb,pl,kick=k); return shipdv(h,vr,vh,pl)
        try: best=max(best,brentq(f,-50e3,400e3,xtol=20))
        except ValueError: pass
    return best
def pay(a):
    t,prop=a; f=booster.__defaults__; booster.__defaults__=(prop,)+f[1:]; r=payload(*t); booster.__defaults__=f; return r
def fleet(o,n=33): return (n*o['Fsl'],n*o['Fvac'],n*o['mdot'],319e3+n*(o['mass']-1525))
if __name__=='__main__':
    from concurrent.futures import ProcessPoolExecutor
    from . import system as S
    B=S.calibrate(); d=S.disc(); w=S.outer(); P0=3650e3; b=fleet(B); bulk=4.6/(3.6/1141+1/423)   # densities at the boiling points
    v=lambda ds: (b[0],b[1],b[1]/(b[1]/b[2]/G0+ds)/G0,b[3]); m=lambda t:(*b[:3],b[3]+t)
    mix=tuple((13*p+20*q)/33 for p,q in zip(fleet(d),fleet(w)))
    A=[('Raptor 3',b,P0),('+3 s',v(3),P0),('-3 s',v(-3),P0),('+10 t of booster',m(10e3),P0),('-10 t of booster',m(-10e3),P0),('disc, same tank',fleet(d),P0),('13 discs and 20 outer engines, same tank',mix,P0)]
    for n,L in (('upright',d['L_up']),('lying',d['L'])):
        dp=(3.1-L)*np.pi*4.5**2*bulk; k=list(fleet(d)); k[3]+=dp*.006; A.append((f'disc, pumps {n}, tank {3.1-L:.2f} m longer, {dp/1e3:.0f} t more',tuple(k),P0+dp))
    with ProcessPoolExecutor(4) as ex: R=list(ex.map(pay,[a[1:] for a in A]))
    for a,r in zip(A,R): print(f'{a[0]:58s}{r/1e3:8.2f}{(r-R[0])/1e3:+7.2f}')
