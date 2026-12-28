#!/usr/bin/env python3
"""Problem 5: grid energy to dry 5 kg of cotton in an airless pack at room temperature with compression of its own vapour.
python3 p5_dry.py [key=value ...]   prints every item in Wh and the figure in kWh per kg of water."""
import sys,math,random,json
P=dict(A=12.96,      # m2 of heated plate face that touches cloth (18 plates, 2 faces, 0.50 x 0.72 m)
 mc=5.0,wstart=0.60,w0=0.33,wend=0.069, # kg cotton, kg/kg
 thick=0.7e-3,       # m, two plies under 1 atm
 gv=1.6e-3,gc=2.5e-3,eps=0.85, # m vapour mesh gap (shared by two cloth faces), condenser gap inside a plate, open fraction
 Lch=0.25,W=0.72,    # m half length of the vapour path (open on two long sides), width of a plate
 mesh=4.0,           # pressure loss of a mesh-filled gap relative to an open one
 hc=400.0,hp=400.0,hf=2500.0, # W/m2K contact plate-cloth, contact between plies, condensate film + foil
 dpv=35.0,           # Pa: valves and ducts 20, dry 0.45 um membrane 15
 etac=0.55,etam=0.85,# compressor of the ideal, motor
 Vext=3.0,           # L inlet header and cover gaps that see room air at each loading
 open_cond=0,        # 0: condenser passages, compressor and tank header stay airless between loads behind a valve
 Eidle=0.3,          # Wh, air that leaked into that closed side in 24 h (0.3 Pa L/s), pumped out at the start
 etav=0.15,          # vacuum pump: ideal isothermal work / grid
 pctl=2.0,           # W controls, sensors, drive electronics
 tpump=720.0,tvent=240.0,ttot=5400.0,
 leak=1.0,           # Pa L/s of air
 Cpack=20.0,         # kJ/K plates, meshes, foil
 UA=4.0,             # W/K to the room
 T0=20.0,b1=1.0,b2=0.80,b3=0.72,b4=0.62, free=0.0, nl=8,dt=0.2,verb=0)
R=461.5
def psat(T): return 611.2*math.exp(17.62*T/(243.12+T))
def tsat(p): x=math.log(p/611.2); return 243.12*x/(17.62-x)
def Lat(T): return 2.501e6-2370*T
PT=[(0.03,1.7),(0.05,0.9163),(0.07,0.5108),(0.10,0.2231),(0.20,0.0202),(0.25,0.003),(0.30,0.0007),(0.7,0.0003)]
def mla(w): # -ln(activity)
    if w<=PT[0][0]: return PT[0][1]*(PT[0][0]/max(w,1e-3))**1.2
    for (a,x),(b,y) in zip(PT,PT[1:]):
        if w<=b: return math.exp(math.log(x)+(math.log(y)-math.log(x))*(w-a)/(b-a))
    return PT[-1][1]
def run(**kw):
    q=dict(P);q.update(kw);n=int(q['nl']);A=q['A'];sig=q['mc']/A;dx=q['thick']/n
    w=[q['w0']]*n;Tp=q['T0'];t=q['tpump'];tend=q['ttot']-q['tvent'];dt=q['dt']
    mw0=q['mc']*q['w0'];mend=q['mc']*q['wend'];trun=tend-t
    # vapour rate: shape b1..b4 against the water removed; scaled so that the time is just used
    b=[q['b1'],q['b2'],q['b3'],q['b4']]
    def shape(x): y=min(max(x,0),0.9999)*3;i=int(y);return b[i]+(b[i+1]-b[i])*(y-i)
    N=400;I=sum(1/shape((i+.5)/N) for i in range(N))/N;scale=(mw0-mend)/trun*I
    E=0;Wid=0;Econd=Edp=0;rec=[];mrem=mw0;mvap=0;maxr=0;Vmax=0
    nsub=1
    while mrem>mend and t<tend+900:
        x=(mw0-mrem)/(mw0-mend);md=scale*shape(x);qf=md*Lat(Tp)/A
        a=[mla(v) for v in w]
        c=R*(Tp+273.15)**2/Lat(Tp)
        T1=Tp-qf/q['hc'];T0=T1-c*a[0]
        # layer temperatures if local equilibrium at one pore pressure
        Tl=[T0+c*v for v in a]
        cond=[]
        for i in range(n-1):
            wm=(w[i]+w[i+1])/2;k=0.06+0.4*wm;res=dx/k+(1/q['hp'] if i==n//2-1 else 0);cond.append((Tl[i]-Tl[i+1])/res)
        fl=[qf]+cond+[0]
        for i in range(n):
            ev=(fl[i]-fl[i+1])/Lat(Tp); w[i]-=ev*dt/(sig/n)
        for i in range(n-1): # liquid moves through the gaps above 25 %
            wm=(w[i]+w[i+1])/2;D=3e-9 if wm>0.25 else 2e-11
            f=D*(w[i]-w[i+1])/dx**2*dt; f=max(-.2*abs(w[i]-w[i+1]),min(.2*abs(w[i]-w[i+1]),f)); w[i]-=f;w[i+1]+=f
        pe=psat(T0);pc=psat(Tp+qf/q['hf'])
        rho=pe/(R*(Tp+273.15)); mper=md/(A/(q['Lch']*2*q['W'])*2) # kg/s in each half gap side
        mu=9.7e-6
        # one mesh gap serves two faces of cloth, vapour leaves by both long sides
        ngap=A/(2*2*q['Lch']*q['W']); u=md/ngap/2/(rho*q['W']*q['gv']); dp1=q['mesh']*12*mu*u*q['Lch']/q['gv']**2/2
        rhoc=pc/(R*(Tp+273.15)); uc=md/ngap/2/(rhoc*q['W']*q['gc']); dp2=q['mesh']*12*mu*uc*q['Lch']/q['gc']**2/2
        p1=pe-dp1-q['dpv']/2;p2=pc+dp2+q['dpv']/2
        g=0.2481;wid=R*(Tp+273.15)/g*((p2/p1)**g-1)
        el=md*wid/q['etac']/q['etam'];E+=el*dt;Wid+=md*wid*dt
        Edp+=md*R*(Tp+273.15)*(math.log(p2/p1)-math.log(pc/pe))/q['etac']/q['etam']*dt
        Econd+=md*R*(Tp+273.15)*(math.log(pc/pe)-sum(a)/n)/q['etac']/q['etam']*dt
        C=(q['Cpack']+q['mc']*1.3+mw0*4.18)*1000
        Tp+=(el-q['UA']*(Tp-q['T0']))*dt/C
        mrem=q['mc']*sum(w)/n;t+=dt;maxr=max(maxr,p2/p1);Vmax=max(Vmax,md*R*(Tp+273.15)/p1*1000)
        if len(rec)<=int((t-q['tpump'])/600): rec.append((round(t/60),round(md*1e6),round(T0,2),round(Tp,2),round(pe),round(pc),round(p2/p1,3),round(el,1),round(sum(w)/n,3),round(w[0],3),round(w[-1],3)))
    out=q['mc']*q['wstart']-mrem
    Vf=A*(q['gv']/2+(q['gc']/2 if q['open_cond'] else 0))*q['eps']*1000 + max(0,A*q['thick']*1000-q['mc']/1.54-mw0) + q['Vext']
    r=psat(q['T0'])/101325;Eev=101325*Vf/1000*(1-r+r*math.log(r))/q['etav']
    # purge: air leaked in and set free, taken out as 25 % air in vapour at about 2.5 kPa
    air=q['leak']*trun+3.0*20e-6/0.029*8.314*293*1000; vol=air/600.0 # L at 2.5 kPa
    Epu=2500*vol/1000*(math.log(101325/2500))/q['etav']*1.5; vapout=vol*1e-3*1900/(R*293)+Vf*1e-3*math.log(1/r)*psat(20)/(R*293)
    if not q['open_cond']: Epu+=q['Eidle']*3600
    Ecw=out/1000*1.2e5/0.2
    Ect=q['pctl']*q['ttot']
    tot=E+Eev+Epu+Ecw+Ect
    res=dict(figure=tot/3.6e6/out,Wh_total=tot/3600,compress=E/3600,compress_ideal=Wid/3600,from_channels_valves=Edp/3600,from_heat_transfer=Econd/3600,evacuate=Eev/3600,purge=Epu/3600,water_pump=Ecw/3600,controls=Ect/3600,water=out,end_min=(t+q['tvent'])/60,wmax=max(w),wmin=min(w),Vfree_L=Vf,T_end=Tp,ratio_max=maxr,flow_max_Ls=Vmax,vapour_lost_g=vapout*1000)
    if q['verb']:
        print('min  mg/s  Tevap Tplate p_evap p_cond ratio  W   w_mean w_plate w_open');[print(*r) for r in rec]
    return res
if __name__=='__main__':
    kw={}
    for a in sys.argv[1:]: k,v=a.split('=');kw[k]=float(v)
    r=run(**kw)
    for k,v in r.items(): print(f'{k:22s} {v:.5g}')
