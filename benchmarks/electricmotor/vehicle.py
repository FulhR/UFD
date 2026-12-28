"""Straight-line launch of the whole vehicle, limited by tyres, torque and power."""
import numpy as np
def run(m,F_motor,P,vmax,mu=1.2,h=.42,L=2.6,rear=.60,CdA=.65,CL=0.,crr=.012,awd=False,t_react=0,dt=.001,eta=.97,rot=1.05,tmax=60):
    v=0;x=0;t=0;out={};e=0;a=0
    marks={27.78:'0-100 km/h',55.56:'0-200 km/h',69.44:'0-250 km/h'}
    pk=0
    while t<tmax and v<vmax:
        N=m*9.81; D=.5*1.2*CL*v*v; Nr=(N+D) if awd else N*rear+D*.6+m*a*h/L
        F=min(mu*Nr,F_motor*eta,P*eta/max(v,.1)); a=(F-.5*1.2*CdA*v*v-crr*N)/(m*rot)
        v+=a*dt;x+=v*dt;t+=dt;e+=F*v*dt/eta;pk=max(pk,F*v/eta)
        for k in list(marks):
            if v>=k: out[marks.pop(k)]=round(t,2)
        if x>=402.3 and '400 m' not in out: out['400 m']=(round(t,2),round(v*3.6))
    out['top km/h']=round(v*3.6); out['t end']=round(t,1);out['peak kW']=round(pk/1e3);out['energy kWh']=round(e/3.6e6,2); return out
if __name__=='__main__':
    R=.33;T=458.27
    for name,k in dict(road=dict(mu=1.2),road_wing=dict(mu=1.2,CL=2.,CdA=.9),slick_wing=dict(mu=1.6,CL=2.,CdA=.9),wet=dict(mu=.7),awd=dict(mu=1.2,awd=True)).items():
        for ratio in(8.2,):
            print(name,ratio,run(1080,T*ratio/R,895e3,1953/ratio*R,**k))
    print('half power, road',run(1080,T*8.2/R/2,447e3,1953/8.2*R,mu=1.2))
