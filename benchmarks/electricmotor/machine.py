"""One or two flat rotors with a thin wound sheet between two magnet rings: field, losses, heat, stresses, mass."""
import os
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
import numpy as np
from . import petal
from .field import Section,MU0,best_m
BR=1.36*(1-.0012*70)*.974*.975     # GB46EH, nominal, at 90 C; 8 blocks per pole pair; recoil permeability 1.05
RHO_E=1.72e-8*(1+.00393*(155-20))
C=dict(mag=7600.,cu=8960.,cf=1600.,al=2700.,ti=4430.,fill=1350.)
def ov(c,h,a,b): return np.clip((np.minimum(c+h/2,b)-np.maximum(c-h/2,a))/h,0,1)
def section(rm,p,w,tm,tc,oi,oo,gap,h=.8e-3,beta=0.):
    s=Section(max(.02,rm-w/2-.022),rm+w/2+.022,-.03,.03,h,p)
    fr=lambda a,b:ov(s.rc,h,a,b)[:,None]; z=s.zc[None]
    ht=(tc/2*(rm/np.clip(s.rc,rm-w/2,rm+w/2))**beta)[:,None]     # half thickness of the winding: follows the radius
    back=tc/2+gap+tm
    zz=ov(z,h,ht+gap,back)+ov(z,h,-back,-ht-gap); s.ht=ht[:,0]
    mg=(fr(rm-w/2,rm+w/2)*zz).ravel(); cu=(fr(rm-w/2-oi,rm+w/2+oo)*ov(z,h,-ht,ht)).ravel()
    return s,mg,cu
def em(rm,p,w,tm,tc,gap,h=1e-3,br=BR,beta=0.):
    s,mg,cu=section(rm,p,w,tm,tc,.006,.006,gap,h,beta)
    sg=np.sign(np.repeat(s.zc[None],s.nr,0)).ravel(); m=np.array([0*sg,sg,1+0*sg])*br/MU0
    B=s.field(m*mg); q=ov(s.zc[None],h,-s.ht[:,None],s.ht[:,None]); q=q/q.sum(1)[:,None]
    c=[s.cell(b).reshape(s.nr,s.nz) for b in B]
    im=np.argmin(abs(s.zc)); press=(c[2][:,im]**2-c[1][:,im]**2)/(4*MU0)
    return dict(rc=s.rc,Bz=(c[2]*q).sum(1),B2=((c[0]**2+c[2]**2)*q).sum(1),Bt2=(c[1]**2*q).sum(1),Vm=(2*np.pi*s.area*mg).sum(),Fax=2*np.pi*np.sum(press*s.rc*h),s=s,B=B)
def design(x,p,n,P=895e3,vt=250.,gap=1.6e-3,ff=.43,tend=2.2,v0=(.008,.007,.2,.2,.6,.2),Jmax=70e6,over=1.2,strand=.1e-3,om=None,full=False,h=1e-3,br=BR):
    rm,w,tm,tc,beta=x[:5]
    e=em(rm,p,w,tm,tc,gap,h,br,beta); ro=rm+w/2; ri=rm-w/2; om=om or vt/ro; Bz=lambda r:np.interp(r,e['rc'],e['Bz'])
    v=x[5:] if len(x)>5 else petal.best(Bz,ri,ro,tc,p,ff,RHO_E,v0,beta=beta,rm=rm); g=petal.perf(v,Bz,ri,ro,tc,p,ff,RHO_E,tend=tend,full=True,beta=beta,rmid=rm); oi=v[0]; Vcu=g['Vcu']; T=P/n/om
    # drag of the strands (Lorentz loss) and of the air
    we=p*om; act=(e['rc']>ri-oi)&(e['rc']<ro+v[1]); pe=we**2*np.average(e['B2'][act],weights=e['rc'][act])*strand**2/(32*RHO_E)*Vcu
    rh=ro+.011; Re=1.2*om*rh**2/1.9e-5; Cm=.146/Re**.2; pw=.5*Cm*1.2*om**3*rh**5*2     # 4 wetted faces
    T_=T+(pe+pw)/om; Lcu=T_**2/g['G']
    J=np.sqrt(Lcu/(RHO_E*Vcu))
    m={}
    m['magnets']=e['Vm']*C['mag']; m['copper']=Vcu*C['cu']; m['resin and oil in the winding']=Vcu*(1/ff-1)*C['fill']
    # carbon back plates: bending as a ring held at its inner edge, 60 MPa, deflection < 0.15 mm
    pr=e['Fax']/(np.pi*(ro**2-ri**2)); M=pr*w**2/2*rm/ri
    tp=max(np.sqrt(6*M/60e6),(pr*w**4*12/(8*70e9*.12e-3))**(1/3),.0025)
    m['carbon plates']=2*np.pi*(ro**2-ri**2)*tp*C['cf']
    ax=tm+tp; Fh=(C['mag']*w*tm+C['cf']*w*tp*.5)*(om*over*rm)**2; sig=1400e6
    th=Fh/ax/sig
    for _ in range(20): rr=ro+th/2; th=(Fh/ax+C['cf']*th*(om*over*rr)**2)/sig
    m['carbon hoops']=2*2*np.pi*rr*th*ax*C['cf']; rh=ro+th
    gapz=tc+2*gap; rhub=ri-oi-.0025                          # the winding needs room inside
    tl=max(.003,.0)                                         # titanium-aluminium hub: barrel plus flanges
    m['hub and shaft']=2*np.pi*rhub*(gapz+2*tp)*.004*C['ti']+2*np.pi*(ri**2-(rhub-.004)**2)*.003*C['al']+ np.pi*((rhub-.004)**2-.022**2)*.004*C['al']+.25
    m['bearings']=2*.19*(1. if n==1 else .75)
    rc=rh+.003; L=gapz+2*tm+2*tp
    m['stator ring']=2*np.pi*(rc+.003)*.006*(L+.006)*C['al']*.55     # with oil passages
    m['covers']=np.pi*rc**2*.0025*C['cf']*(2 if n==1 else 1.5)*1.25
    m['terminals, sensor, bolts, seals']=.9 if n==1 else .6
    tot=n*sum(m.values())
    out=dict(mass=tot,vtip=om*ro,rbore=rhub-.004,active=n*sum(list(m.values())[:3]),J=J/1e6,om=om,rpm=om*30/np.pi,T=n*T,Lcu=n*Lcu,Leddy=n*pe,Lair=n*pw,tp=tp,th=th,rh=rh,L=L,parts={k:n*v for k,v in m.items()},Fax=e['Fax'],v=[float(q) for q in v],Bmax=e['Bz'].max(),g=g,G=g['G'],x=list(map(float,x)),p=p,n=n)
    out['eff']=P/(P+out['Lcu']+out['Leddy']+out['Lair'])
    if full: out['e']=e
    return out
