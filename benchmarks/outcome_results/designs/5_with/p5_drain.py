"""Suction drainage of cotton cloth through a wet fine-pore membrane. Water between 25 % and 60 % sits in slits of width 1-50 um,
equal volume per octave of width (assumed). Richards equation through the thickness, suction psi = 2 gamma/d."""
import math,sys
def drain(ps=9.0e4,thick=0.7e-3,A=12.96,mc=5.0,tmax=900,n=6,tau=3.0,out=None):
    dx=thick/n;rho=mc/A/thick;S=0.35*rho/1000/math.log(50.) # volume fraction per e-fold
    d=[50e-6]*n;t=0;g=0.072;mu=1e-3;res=[]
    K=lambda x:S*(x*x-1e-12)/2/(12*tau)/mu
    nx=0
    while t<tmax:
        psi=[2*g/x for x in d];f=[0]*(n+1)
        for i in range(1,n):
            up=i-1 if psi[i-1]<psi[i] else i;f[i]=K(d[up])*(psi[i]-psi[i-1])/dx
        f[n]=K(d[n-1])*max(0,ps-psi[-1])/(dx/2)
        dt=min(0.5,min(0.2*dx*dx/(K(x)*(2*g/x)/S+1e-30) for x in d))
        for i in range(n): d[i]=max(1.0001e-6,d[i]*math.exp(max(-.3,min(.3,(f[i]-f[i+1])*dt/dx/S))))
        t+=dt
        if t>=nx: res.append((round(t),round(0.25+0.35/math.log(50)*sum(math.log(x/1e-6) for x in d)/n,4)));nx=nx*2 if nx else 30
    res.append((round(t),0.25+0.35/math.log(50)*sum(math.log(x/1e-6) for x in d)/n))
    return res
if __name__=='__main__':
    print('w(t) at 90 kPa',drain()); print('60 kPa',drain(6e4)[-1]); print('10x less permeable',drain(tau=30)[-3:])
