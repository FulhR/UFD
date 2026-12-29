"""What a stack of electrodes weighs and occupies, from its layers, checked against real cells."""
import numpy as np
NICKEL=dict(cap=205*.96,rs=4.597)              # mAh/g of coating, density of the solid part g/cm3: measured P45B
GRAPH=dict(cap=421*.908,rs=2.139,V=3.60,np=1.08,grow=1.04)
SIL=dict(cap=915.,rs=1.6,V=3.45,np=1.10,grow=1.05)   # the first two are fitted below
EL,SEP=1.25,.75/1e3                             # electrolyte g/cm3; 12 um coated separator g/cm2
def layers(q,ep,en,an,al=12.,cu=6.,sep=12.):
    """one double unit (both sides of both foils): thickness um when charged, mass mg/cm2, mAh/cm2"""
    mp,mn=q/NICKEL['cap']*1e3,q*an['np']/an['cap']*1e3              # mg/cm2 per side
    Lp,Ln=mp/NICKEL['rs']/(1-ep)*10,mn/an['rs']/(1-en)*10           # um
    t=2*Lp+2*Ln+al+cu+2*sep
    m=2*mp+2*mn+al*.27+cu*.896+2*SEP*1e3*sep/12+EL*(2*Lp*ep+2*Ln*en+2*sep*.45)*.1*1.05
    return t*an['grow'],m,2*q,Lp,Ln
def dens(q,ep,en,an,**k):
    """Wh/L and Wh/kg of the bare stack, kg/m3"""
    t,m,c,_,_=layers(q,ep,en,an,**k);return c*an['V']/(t*1e-4)*1.,c*an['V']/m*1e3,m/t*1e4
def round_cell(Ah,d,h,wall=.22,lid=2.4,al=14.6,cu=7.8,ep=.206,en=.273,core=2.0,qref=None,an=GRAPH,dead=5.5,rho=7.9,fill=.97):
    """fills a can with a winding: returns capacity for its q"""
    D=d-2*wall;A=np.pi/4*(D**2-core**2)*fill/100  # cm2 of cross section
    H=h-dead                                          # mm coated height
    best=None
    for q in np.linspace(1.5,6,400):
        t,m,c,_,_=layers(q,ep,en,an,al,cu); a=A/(t*1e-4)*H/10      # cm2 of double unit
        if best is None or abs(a*c/1e3-Ah)<best[0]: best=(abs(a*c/1e3-Ah),q,a,a*m/1e3)
    can=(np.pi*d*h*wall+np.pi/4*d*d*wall)/1e3*rho+lid
    return dict(q=best[1],area_m2=2*best[2]/1e4,mass=best[3]+can,can=can,miss=best[0])
if __name__=='__main__':
    print('P45B, real 66.7 g, 0.161 m2, q 2.80:',round_cell(4.5,21.55,70.15,dead=7.15,fill=.87))
    print('P50B, real about 70 g:',round_cell(5.,21.55,70.15,al=12,cu=6,fill=.93))
    print('4680, real 355.9 g:',round_cell(22.08,46,80,wall=.5,lid=20,al=15,cu=10,ep=.25,en=.30,dead=11,core=4,fill=.92))
    from scipy.optimize import least_squares
    P=dict(SA88=(10.2,125,60.3,5.2,96.5),SA504=(11.05,119,42.2,8.25,97.3),SA08=(11.05,134.3,52,6.25,106.5),SA134=(35.4,180,87,9.8,378.))
    def pred(c,rs,q,n):
        Ah,H,W,T,M=P[n];an=dict(SIL,cap=c,rs=rs);t,m,cc,_,_=layers(q,.22,.35,an);a=(H-6)*(W-3.5)/100
        N=(T-.3)*1e3/t;foil=2*(H+20)*(W+4)*.113e-3*1.6+4;return N*a*cc/1e3,N*a*m/1e3+foil
    def f(x):
        o=[]
        for i,n in enumerate(P): A,M=pred(x[0]*1e3,x[1],x[2+i],n);o+=[A/P[n][0]-1,M/P[n][4]-1]
        return np.r_[o,(x[1]-1.6)*.03]
    r=least_squares(f,[1,1.6]+[3]*4,bounds=([.4,.6]+[1.5]*4,[2.5,2.6]+[8]*4));print('silicon coating: mAh/g, solid density',r.x[0]*1e3,r.x[1],'q',r.x[2:],'relative errors',f(r.x)[:8].round(3))
