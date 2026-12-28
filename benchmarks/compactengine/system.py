"""Engine model: performance, wall temperature, length, mass and payload for bells, clusters of bells, tiled cells and annular plugs.
SI units. The same functions evaluate Raptor 3 and every candidate."""
import json, numpy as np
from pathlib import Path
from functools import lru_cache
from scipy.interpolate import RegularGridInterpolator, RectBivariateSpline
from scipy.optimize import brentq
from .gas import Exp
from .shapes import bell
from CoolProp.CoolProp import PropsSI
G0,PA=9.80665,101325.
F_SL=2452e3; DE=1.30; LEN=3.10; MASS=1525.; MR=3.6
T_=np.array(json.load(open(Path(__file__).with_name('efficiency.json'))))
E_=sorted(set(T_[:,0]));L_=sorted(set(T_[:,1]))
_i=[RegularGridInterpolator((np.log(E_),L_),T_[:,c].reshape(len(E_),len(L_)),method='linear',bounds_error=False,fill_value=None) for c in (2,3,4)]
def table(eps,Lf): return [float(f((np.log(eps),Lf))) for f in _i]
@lru_cache(None)
def gas(pc,mr=MR): return Exp(pc,mr)
MU,PR,CPF=1.078e-4,.638,2310.       # gri30 transport at the chamber state
KW,SIG,RHO_CU,RHO_NI=320.,500e6,8800.,8200.   # GRCop-42 conductivity, allowable of Inconel 718 (yield about 1,000 MPa / 2), densities
P_COOL=600e5
def cp_ch4(T): return PropsSI('C','T',T,'P',P_COOL,'Methane')

def wall(e,Dt,eps,Lf,cr,Lcyl):
    """one-dimensional expansion along the contour of one cell: friction force and heat, for Dt in m"""
    ee,tn,te=table(eps,Lf); x,r=bell(eps,Lf,tn,te,n=160); Rt=Dt/2
    # M-free: use area ratio -> pressure
    lp=np.linspace(-np.log(e.pt)+1e-5,-np.log(e.P[-1]),1500); ar=e.Gt/e.lG(lp)
    p=np.interp(r**2,ar,lp); u=e.iu(p);rho=np.exp(e.ir(p));T=e.iT(p);pp=np.exp(-p)
    X=x*Rt;R=r*Rt; ds=np.hypot(np.diff(X),np.diff(R)); m=lambda a:(a[1:]+a[:-1])/2
    s=np.cumsum(ds)+Lcyl*.5
    # friction, Eckert reference temperature with a wall at 900 K
    Tr=T*.5+.5*900+.22*(.9*(e.T0-T)); mu=MU*(Tr/e.T0)**.7; rr=rho*T/Tr
    Re=m(rr*u/mu)*s; cf=.0592*Re**-.2*m(rr/rho)
    q=.5*m(rho*u*u); drag=(cf*q*2*np.pi*m(R)*np.diff(X)).sum(); area=(2*np.pi*m(R)*ds).sum()
    return drag,area,X,R,ds

def bartz(e,Dt,AR,Taw,Twg=900.,T=None,M2=1.):
    g=1.15; s=1/((.5*Twg/e.T0*(1+(g-1)/2*M2)+.5)**.68*(1+(g-1)/2*M2)**.12)
    return .026/Dt**.2*MU**.2*CPF/PR**.6*(e.pc/e.cstar)**.8*(Dt/(1.0*Dt*.94/2))**.1*AR**-.9*s

MACH={}
def mach2(AR):
    g=1.15
    f=lambda M:1/M*((2/(g+1))*(1+(g-1)/2*M*M))**((g+1)/2/(g-1))-AR
    return brentq(f,1.0000001,30)**2 if AR>1.0001 else 1.

def throat(e,Dt,N,mc,Taw,feat,dp,Tc):
    """coolant velocity from the pressure drop, then the wall balance.  feat=(liner thickness, channel width)"""
    t,w=feat; rib=w*.8; per=N*np.pi*(Dt+2*t); share=w/(w+rib)
    D,mu,k,cp=[PropsSI(q,'T',Tc,'P',P_COOL,'Methane') for q in 'DVLC']; Pr=mu*cp/k
    L=3*Dt
    def h_of(G): return mc/(per*share*G)
    def dpf(G):
        h=h_of(G); Dh=2*w*h/(w+h); Re=G*Dh/mu; f=(.79*np.log(Re)-1.64)**-2*1.3   # +30 % roughness
        return f*L/Dh*G*G/2/D-dp
    G=brentq(dpf,1e3,4e5); h=h_of(G); hmax=8*w
    if h>hmax: h=hmax     # deeper channels do not help: the rest of the methane goes around
    Dh=2*w*h/(w+h); Re=G*Dh/mu; hc=.023*Re**.8*Pr**.4*k/Dh*1.15
    m=np.sqrt(2*hc/(KW*rib)); eta=np.tanh(m*h)/(m*h); he=hc*(w+2*eta*h)/(w+rib)
    Tw=900.
    for _ in range(30):
        hg=bartz(e,Dt,1.,Taw,Tw); U=1/(1/hg+t/KW+1/he); q=U*(Taw-Tc); Tw=.5*Tw+.5*(Taw-q/hg)
    return dict(q=q,Tw=Tw,h=h,G=G,v=G/D,he=he,hg=hg,Dh=Dh)

def heat(e,Dt,X,R,ds,cr,Lcyl,Taw):
    m=(R[1:]+R[:-1])/2; AR=(m/(Dt/2))**2; Q=0
    for a,r,d in list(zip(AR,m,ds))[::4]: 
        Q+=4*bartz(e,Dt,a,Taw,T=None,M2=mach2(a))*(Taw-900)*2*np.pi*r*d
    Dc=Dt*np.sqrt(cr); Q+=bartz(e,Dt,cr,Taw,M2=.05)*(Taw-900)*np.pi*Dc*Lcyl
    Q+=bartz(e,Dt,(1+cr)/2,Taw,M2=.3)*(Taw-900)*np.pi*(Dc+Dt)/2*(Dc-Dt)*.9
    return Q

LSTAR=1.0
TILE_LOSS=.0014   # three-dimensional solution of the exits of a disc of 19 cells, against a round exit
def geometry(Dt,cr):
    Dc=Dt*np.sqrt(cr); conv=(Dc-Dt)/2/np.tan(np.radians(35))+.2*Dt
    Vc=LSTAR*np.pi/4*Dt**2; Vconv=np.pi/12*conv*(Dc**2+Dc*Dt+Dt**2)
    return Dc,max((Vc-Vconv)/(np.pi/4*Dc**2),.06),conv
def cells_mass(N,Dt,Dc,Lcyl,conv,area,pc,feat):
    t,w=feat; tw=max(.0008,pc*1.5*Dc/2/SIG)      # jacket; 1.5 = start and stop transients
    liner=(t+.5*4*w*.45)*RHO_CU
    ch=np.pi*Dc*(Lcyl+conv)*1.05*(tw*RHO_NI+liner)
    inj=np.pi/4*Dc**2*max(.012,Dc*np.sqrt(.19*60e5/SIG))*2*RHO_NI
    noz=area*(max(.0012,3.3e-3*(Dt/.23)**.5))*RHO_NI
    return N*ch,N*inj,N*noz
RAPTOR=None    # set by calibrate()
def engine(kind,N,pc,Lf,cr,feat,mr=MR,lip=.0025,film=1.0,dp=10e6,Tcin=170.,de=DE,verbose=False):
    """kind: bell, round (separate circular exits), tile (exits that fill the disc)"""
    e=gas(pc,mr)
    fill=1.-2*lip*_edges(N)/de if kind=="tile" else (1. if kind=="bell" else PACK[N])
    Ae=np.pi/4*de**2*fill
    shared=RAPTOR['shared'] if RAPTOR else 1.
    # throat area for the thrust: iterate
    At=.041
    for _ in range(12):
        eps=Ae/At; Dt=np.sqrt(4*At/np.pi/N); Dc,Lcyl,conv=geometry(Dt,cr)
        drag,area,X,R,ds=wall(e,Dt,eps,Lf,cr,Lcyl)
        div=table(eps,Lf)[0]-(TILE_LOSS if kind=='tile' else 0)
        Fv=(e.isp(eps)*G0*e.Gt*At*div-N*drag)*shared
        Fs=Fv-PA*Ae
        if RAPTOR is None: break
        At*=F_SL/Fs
    md=e.Gt*At
    Taw=(TAW-900)/film+900; mc=md/(1+mr)
    Q=N*heat(e,Dt,X,R,ds,cr,Lcyl,Taw)
    Tc=Tcin+.35*Q/mc/3150    # bulk temperature at the throat: about a third of the heat is taken before it
    th=throat(e,Dt,N,mc,Taw,feat,dp,Tc)
    ch,inj,noz=cells_mass(N,Dt,Dc,Lcyl,conv,area,pc,feat)
    out=dict(kind=kind,N=N,pc=pc,Lf=Lf,cr=cr,eps=eps,Dt=Dt,Dc=Dc,Lcyl=Lcyl,conv=conv,Lnoz=X[-1],Fsl=Fs,Fvac=Fv,mdot=md,isp=Fv/md/G0,ispsl=Fs/md/G0,div=div,
      fric=N*drag/Fv,Q=Q,dTcool=Q/mc/3300,Tw=th['Tw'],q=th['q'],chan=th['h'],v=th['v'],m_ch=ch,m_inj=inj,m_noz=noz,area=N*area,At=At)
    tca=X[-1]+conv+Lcyl
    extra=0.
    if N>1:
        # hot-gas ducts to every cell: mass of a pressure vessel, twice the ideal for bends and flanges
        V=md*mr/(1+mr)*.55/(pc*1.4/(260*750)*100)*1.0+mc*.55/(pc*1.4/(518*800)*150)
        duct=2*2*pc*1.4*V*RHO_NI/350e6
        frame=1.5*RHO_NI*Fs*.5/(400e6*.35)
        extra=duct+frame; out.update(duct=duct,frame=frame)
    out['tca']=tca;out['m_tca']=ch+inj+noz+extra
    if RAPTOR:
        out['mass']=out['m_tca']+RAPTOR['other']
        head_up=RAPTOR['head']; 
        if N==1: L=[tca+head_up]*2
        else: L=[tca+.12+HEAD_FLAT+.10, tca+.12+HEAD_UP+.10]
        out['L'],out['L_up']=L
    return out
def _edges(N):  # total length of inner walls over pi/4 De^2, times De: rings of radius and radial walls
    r={1:0,2:1,3:2,4:3}
    k=RINGS[N]; c=np.cumsum(k)/N; rad=np.sqrt(c); tot=0
    for i in range(len(k)):
        if i<len(k)-1: tot+=2*np.pi*rad[i]*.5
        if i>0: tot+=k[i]*(rad[i]-rad[i-1])*.5
    return tot/(np.pi/4)/2      # lip is counted on both sides through 2*lip
RINGS={20:[1,7,12],4:[4],1:[1],7:[1,6],13:[1,4,8],19:[1,6,12],27:[1,9,17],37:[1,6,12,18],48:[1,8,15,24],61:[1,6,12,18,24]}
PACK={4:.686,7:.778,13:.720,19:.803,37:.812,61:.832}   # best packing of equal circles in a circle
HEAD_FLAT,HEAD_UP=.50,1.10   # pumps lying (own sizing) and upright (length of the RS-25 fuel pump)
TAW=3000.
def calibrate(pc=344e5):
    global RAPTOR,TAW
    RAPTOR=None
    r=engine('bell',1,pc,.8,2.5,(.001,.0010))
    # DLR gives 347.4 s where the ideal is 366.6 s: a factor of 0.9476 for all the losses
    RAPTOR=dict(shared=.9476/((table(32,.8)[0])*(1-r['fric'])),other=0,head=0)
    lo,hi=1500.,3700.
    f=lambda t:(globals().__setitem__('TAW',t),engine('bell',1,pc,.8,2.5,(.001,.0010))['Tw']-900)[1]
    TAW=brentq(f,lo,hi); r=engine('bell',1,pc,.8,2.5,(.001,.0010))
    RAPTOR.update(other=MASS-r['m_tca'],head=LEN-r['tca'],Tw=r['Tw'])
    return engine('bell',1,pc,.8,2.5,(.001,.0010))
def dpay(o,b):
    "payload change in tonnes against b, with the slopes of trajectory.py"
    return .7228*(o['isp']-b['isp'])-.1033*33*(o['mass']-b['mass'])/1e3
FEATURES=(.0006,.0006)     # copper wall and channel width of the final design
R0=.65/np.sin(np.pi/20)     # smallest ring in which 20 round nozzles of 1.3 m fit
DE_OUTER=np.sqrt((np.pi*((R0+.65)**2-(R0-.65)**2)/20-.03*1.3)*4/np.pi)   # diameter with the area of one sector of it
def disc(): return engine('tile',19,344e5,1.,8.,FEATURES)
def outer():
    """20 cells whose outline fills one sector of the outer ring"""
    global TILE_LOSS
    keep=TILE_LOSS; TILE_LOSS=.0020; o=engine('tile',20,344e5,1.,8.,FEATURES,de=DE_OUTER); TILE_LOSS=keep; return o
if __name__=='__main__':
    b=calibrate(); print('Raptor 3 in the model:',{k:(v if isinstance(v,str) else round(float(v),4)) for k,v in b.items()})
    for n,o in (('disc',disc()),('outer engine',outer())):
        print(n,{k:(v if isinstance(v,str) else round(float(v),4)) for k,v in o.items()},'payload %+.2f t'%dpay(o,b))
