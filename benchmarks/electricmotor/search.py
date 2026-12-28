import os
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np,sys,json
from scipy.ndimage import gaussian_filter,distance_transform_edt as edt,label
from .field import *
RHO_M,RHO_C,FF,JR=7600.,8960*.45+.55*1300,.45,50e6
ETA=.015;JC=70;PT=1.0e6;VT=250.;HOOP=1600*VT**2/1.2e9; Br=1.35*.974      # hot magnet, 8 blocks per pole pair
Ms=Br/MU0
def evaluate(s,mag,cu,m0=None):
    """mag,cu boolean cells. fixed point between magnet directions and currents. returns dict"""
    m=m0 if m0 is not None else np.array([np.zeros(s.ne),np.ones(s.ne)*0,np.ones(s.ne)])*Ms
    vol=2*np.pi*s.area; old=0
    for it in range(60):
        B=s.field(m*mag); j,f=s.current(B,cu); T1=s.torque(j,B); g=s.sensitivity(j)
        m,val=best_m(g/ (s.area+0),Ms)
        if abs(T1-old)<2e-4*T1: break
        old=T1
    V=vol[cu].sum(); rout=(s.R.reshape(-1)[mag]).max()+s.h/2; w=VT/rout
    T=ETA*w*FF*T1/2.3e-8     # copper loss is a fixed share ETA of the power
    # J_rms: loss = pi*int j^2 rho/ff = rho*Jr^2*ff*V  -> scale s^2 = Jr^2 ff^2 V/T1 ; T = s*T1
    P=w*T; mass=vol[mag].sum()*RHO_M*(1+HOOP)+V*RHO_C
    return dict(P=P,T=T,w=w,mass=mass,mm=vol[mag].sum()*RHO_M,mc=V*RHO_C,kwkg=P/mass/1e3,B=B,j=j,f=f,T1=T1,V=V,m=m,val=val,g=g,loss=ETA*P,Jrms=np.sqrt(ETA*P/(2.3e-8*FF*V))/1e6)
def values(s,e,alpha,mag,cu,pc=1.):
    # d log P / dV - alpha d log mass / dV ; values per cell volume
    vm=2*e['val']/(2*np.pi)/e['T1']                     # dT1=2*m.g ; T~sqrt(T1)
    B=s.field(e['m']*mag); allc=~mag
    # copper: local gain of |f - grad psi|^2 with psi of current region extended by nearest value -> use f with mean-free correction
    jj=sum(s.cell(x**2) for x in e['j'])/2
    f2=np.minimum(sum(s.cell(x**2) for x in e['f'])/2,1e9)
    # outside copper: an upper guess, half of |f|^2 (a loop has to come back)
    sh=(s.nr,s.nz); ii=edt(~cu.reshape(sh),return_indices=True); dist=ii[0].reshape(-1); ix=ii[1]
    jj=jj.reshape(sh)[ix[0],ix[1]].reshape(-1)*np.exp(-dist*s.h/.004)
    vc=jj/e['T1']
    return vm-alpha*RHO_M*(1+HOOP)/e['mass'], vc-pc*alpha*RHO_C/e['mass']
def biggest(x):
    l,n=label(x); 
    return x if n<2 else l==1+np.argmax([(l==i+1).sum() for i in range(n)])
def evolve(rm,p,exitside,seed,alpha,h=1.25e-3,half=.045,gap=1.6e-3,iters=160,rlim=None,log=0,start=None):
    rng=np.random.default_rng(seed)
    r0=max(.012,rm-half); s=Section(r0,rm+half,-.04,.04,h,p); sh=(s.nr,s.nz)
    R=s.R; Z=np.repeat(s.zc[None],s.nr,0)
    U=gaussian_filter(rng.normal(size=sh),5); U/=abs(U).max()
    U+=2*(np.hypot((R-rm)/.018,Z/.018)-.35)*.3
    if start:
        w,tm,tc=start; U=np.where((abs(R-rm)<w/2+.008)&(abs(Z)<tc/2+.0008),-1.,1.)
    neck=(abs(Z)<4e-3)&((R<rm) if exitside=='in' else (R>rm))
    inside=(np.hypot(R-rm,Z)<half*.8)&(abs(Z)<.034)&(abs(R-rm)<half-.004)
    best=None;m0=None;pc=1.
    sd=lambda x:np.where(x,edt(x)-.5,-(edt(~x)-.5)) if x.any() and (~x).any() else (np.full(sh,9.) if x.any() else np.full(sh,-9.))
    U=sd(U>0); Km=np.minimum(sd(inside),12-edt(~((U<0)))) ; Kc=np.full(sh,6.); bad=0
    Km=np.where(U>0,9.-U,9.)
    if start: Km=sd((abs(R-rm)<w/2)&(abs(Z)<tc/2+gap+tm)); Kc=sd((abs(R-rm)<w/2+.007)&(abs(Z)<tc/2))
    for it in range(iters):
        c=U<0; d=np.where(c,edt(c),-edt(~c))*h
        cu=biggest((d>gap/2)&(Kc>0)&inside); 
        mag=(d<-gap/2)&(Km>0)&inside&~(neck&(edt(~cu)*h<.03))
        if cu.sum()<6 or mag.sum()<6:
            if log: print('stop',it,cu.sum(),mag.sum())
            return best
        e=evaluate(s,mag.reshape(-1),cu.reshape(-1),m0); m0=e['m']
        sc=np.log(e['P']/e['mass'])-2*abs(np.log(PT/e['P']))-2*max(0,np.log(e['Jrms']/JC)); alpha=np.clip(alpha+.06*np.log(e['P']/PT),.4,2.5); pc=np.clip(pc*(e['Jrms']/JC)**.6,.5,9)
        if best is None or sc>best['score']+1e-4:
            best=dict(score=sc,mag=mag,cu=cu,**{k:e[k] for k in('P','mass','kwkg','T','w','mm','mc','loss','Jrms','m')},p=p,rm=rm,exit=exitside,seed=seed,alpha=alpha,h=h,r0=r0,it=it); bad=0
        else: bad+=1
        if bad>45: break
        vm,vc=values(s,e,alpha,mag.reshape(-1),cu.reshape(-1),pc)
        vm=gaussian_filter(vm.reshape(sh),.8);vc=gaussian_filter(vc.reshape(sh),.8)
        st=1.2 if it<iters*.5 else .5
        near=abs(U)<4
        n=np.median(abs(vm-vc)[near])+1e-9; U=sd(U>0)*.999+st*np.tanh((vm-vc)/n) if it%4==0 else U+st*np.tanh((vm-vc)/n)
        Km=np.clip(Km+st*np.tanh(vm/(np.median(abs(vm[mag]))+1e-9)),-3,6); Kc=np.clip(Kc+st*np.tanh(vc/(np.median(abs(vc[cu]))+1e-9)),-3,6)
        if log and it%8==0: print(it,'P %.0f kW mass %.2f mag %.2f cu %.2f  %.1f kW/kg'%(e['P']/1e3,e['mass'],e['mm'],e['mc'],e['kwkg']))
    return best
def disc(rm,p,w,tm,tc,oh_i,oh_o,gap=1.6e-3,h=1.25e-3/2,half=.045,**k):
    s=Section(max(.012,rm-half),rm+half,-.04,.04,h,p); R=s.R; Z=abs(np.repeat(s.zc[None],s.nr,0))
    mag=(abs(R-rm)<w/2)&(Z>tc/2+gap)&(Z<tc/2+gap+tm); cu=(R>rm-w/2-oh_i)&(R<rm+w/2+oh_o)&(Z<tc/2)
    m0=np.array([np.zeros(s.ne),-np.sign(np.repeat(s.zc[None],s.nr,0)).reshape(-1),np.ones(s.ne)])*Ms
    return evaluate(s,mag.reshape(-1),cu.reshape(-1),m0)
def show(b):
    a=np.where(b['mag'],'M',np.where(b['cu'],'#','.'))
    return '\n'.join(''.join(r) for r in a[::-1,::1])
if __name__=='__main__':
    import multiprocessing as mup,pickle,time
    def job(a):
        rm,p,ex,seed=a
        try:
            b=evolve(rm,p,ex,seed,.9); return b
        except Exception as x: return None
    J=[(rm,p,ex,sd) for rm in(.085,.105) for p in(8,12,16) for ex in('in','out') for sd in(1,2)]
    if len(sys.argv)>1: J=eval(sys.argv[1])
    t=time.time()
    with mup.get_context('fork').Pool(4) as P: r=[b for b in P.imap_unordered(job,J) if b]
    r.sort(key=lambda b:-b['score']); pickle.dump(r,open(sys.argv[2] if len(sys.argv)>2 else 'r1.pkl','wb'))
    for b in r: print(b['rm'],b['p'],b['exit'],b['seed'],'P%.0f m%.2f (mag %.2f cu %.2f) %.0f kW/kg J%.0f w%.0f it%d'%(b['P']/1e3,b['mass'],b['mm'],b['mc'],b['kwkg'],b['Jrms'],b['w'],b['it']))
    print(time.time()-t); print(show(r[0]))
