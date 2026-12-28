"""Final design, problem 2. Run: python3 p2_final.py (needs p2lib.py and p2cal.py beside it)"""
import json
from p2cal import *
x=np.array(json.load(open('o2c_1.json'))['x'])
Om=round(x[0]*.25,3); CLd,a,eat,ear,k1,cmax,k2,k3=[round(v,3) for v in (x[1],x[2],x[3],x[4],x[5],x[7],x[8],x[9])]
c,tw=geometry(Om,CLd,3,cmax=cmax,a=a); q=(r-r0)/(R-r0); ea=eat*q+ear*(1-q)
base=dict(N=3,Om=Om,c=c[None],tw=tw[None],ea=ea[None],I0=300.,hyst=.01,Vn=17.,CDn=.57,cd0=.010,eta=.912)
CTL=dict(Kp=1.0,Ki=1.5,Kf=.051*.85,Kf2=.115*.85,Tref=814e3)      # 15 % error left on purpose in the feed-forward
V0=calib(base,np.array([814e3]),1); M0=float(V0['M0'][0]); 
def S(**kw):
    V=dict(V0,kres=k1*M0,k2=k2*M0,k3=k3*M0); V.update(CTL); V.update(kw); return run(V,dt=.02,full=True)
def shadow(dp,xc,u=2.5):
    """rms of the force pulse when a blade passes in front of the pile (potential flow, no help from the hinge)"""
    psi=np.linspace(0,2*np.pi,2881)[:-1]; w=a*u; f=np.zeros_like(psi)
    for j in range(3):
        p=psi+j*2*np.pi/3; y=r[None]*np.sin(p)[:,None]; low=(np.cos(p)>0)[:,None]
        du=-u*(dp/2)**2*(xc**2-y**2)/(xc**2+y**2)**2*low
        f+=(.5*rho*Om*r*c*SL*du*dr).sum(1)
    return 100*f.std()/812e3
if __name__=='__main__':
    print('Omega',Om,'CLd',CLd,'a',a,'k1,k2,k3',k1,k2,k3,'M0 %.0f N m'%M0)
    print('r   ',np.round(r,2).tolist());print('chord',np.round(c,3).tolist());print('twist deg',np.round(np.degrees(tw),2).tolist());print('ea/c ',np.round(ea,3).tolist())
    def P(n,o,sh=None):
        print('%-44s'%n,'num %.3f %%  F %.1f kN  P %.1f kW  pitch range %.1f deg  CLmax %.2f trim sd %.2f %%'%(o['num'][0],o['F'][0],o['P'][0],o['thr'][0],o['clmax'][0],o['dlsd'][0]),flush=True)
    o=S(); P('nominal, before pile wake',o); sh=shadow(1.6,7.); print('pile shadow rms %.3f %%'%sh, 'at 4 m',round(shadow(1.6,4.),3)); print('RESULT number %.3f %%'%np.hypot(o['num'][0],sh))
    f=o['f'][:,0]; print('min max force kN',f.min()/1e3,f.max()/1e3)
    thd=np.gradient(o['th'][:,0],o['t']); print('hydraulic work rate rms kW, 3 blades',3*M0*thd.std()/1e3)
    z=dict(Kp=0.,Ki=0.,Kf=0.,Kf2=0.)
    P('no trim (pressure constant)',S(**z)); P('fixed blade (hinge locked)',S(fixed=1.,**z))
    P('no hinge friction',S(hyst=0.)); P('hinge friction x2',S(hyst=.02)); P('no nacelle inertia',S(Vn=0.)); P('no sensor noise',S(sN=0.,sU=0.)); P('noise x3',S(sN=.006,sU=.03)); P('actuator + delay 50 % slower',S(tact=.15,delay=.06,tm=.075)); P('fouled blades cd0 .013',S(cd0=.013)); P('no feed-forward',S(Kf=0.,Kf2=0.))
    P('pile Ø1.6 m drag+inertia included, cell at its foot',S(pile=1.6,Tref=812e3+4.2e4))
