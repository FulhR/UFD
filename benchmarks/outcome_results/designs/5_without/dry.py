#!/usr/bin/env python3
"""Problem 5: energy balance of the capillary-drain + room-temperature vapour-recompression plate stack.
Run: python3 dry.py  (design case + sensitivities)."""
import math
R=461.5; L0=0.68*3.6e6          # J/(kg K) of steam, latent heat J/kg at 20 C
BASE=dict(
 dry=5.0, w0=0.60, wend=0.070, wmax=0.12,
 T=293.15+2.0,                  # mean temperature of the stack, K (self-heated by fan losses)
 plate_w=0.50, plate_h=0.70, N=28,       # hollow plates; two faces each
 gsm=0.200, tcl=0.45e-3,        # reference cloth, kg/m2 and m
 f2=0.5,                        # share of the cloth mass that lies in two plies (folds), rest one ply
 hc=300., kdry=0.04, kw=0.30, hfilm=5000.,  # W/m2K, W/mK, W/mK per unit of w, W/m2K
 sp=1.5e-3, ch=1.6e-3, fsp=4., fch=2.,      # gaps (m) of vapour side and condensing side, mesh factors on smooth-gap pressure loss
 dp_duct=5., p_air=20.,         # Pa, header+duct loss; residual air on the condensing side
 eta_fan=0.50, eta_mot=0.82,    # low end of "small compressors"; motor 0.85 with inverter 0.965
 P_fix=5.0,                     # W, three pairs of bearings 3 W + control, sensors, valves 2 W, during all the cycle
 wdrain=0.40, m_strip=0.090,    # moisture after the capillary drain; water left in strips and grooves that must also evaporate, kg
 t_drain=540., t_evac=600., t_dry=4080., t_vent=120.,
 V_head=0.010, eta_vac=0.25, E_purge=3600., E_drainpump=2500.)   # J
def lnia(w):                    # ln(1/a) of cotton, log-linear through the data of the task (20 % and more: near 1)
    P=[(.03,.18),(.05,.40),(.07,.60),(.10,.80),(.20,.97),(.25,.99),(.35,.999),(.60,.9999)]
    q=[(x,math.log(math.log(1/a))) for x,a in P]
    if w<=q[0][0]: w=q[0][0]
    if w>=q[-1][0]: return math.exp(q[-1][1])
    for (x1,y1),(x2,y2) in zip(q,q[1:]):
        if w<=x2: return math.exp(y1+(y2-y1)*(w-x1)/(x2-x1))
def psat(T): return 2340*math.exp(L0/R*(1/293.15-1/T))
MU=9.8e-6
def run(prn=False,**kw):
    d=dict(BASE);d.update(kw);g=type('g',(),d)
    A1=2*g.plate_w*g.plate_h*g.N
    cls=[]                       # classes: [mass, area on plate, thickness, w]
    for f,n in ((1-g.f2,1),(g.f2,2)):
        if f>0: cls.append([g.dry*f, g.dry*f/g.gsm/n, g.tcl*n, g.wdrain])
    occ=sum(c[1] for c in cls)
    if occ>A1:                   # not enough plate: everything is stacked in proportion
        for c in cls: c[1]*=A1/occ; c[2]*=occ/A1
    used=min(occ,A1)
    ps=psat(g.T); rho=ps/(R*g.T)
    Rth=lambda c: 1/g.hc+1/g.hfilm+0.5*c[2]/(g.kdry+g.kw*max(c[3],0))
    L=L0*1.03                    # includes mean extra heat of desorption
    todo=lambda: sum(c[0]*c[3] for c in cls)
    strip=g.m_strip
    M=todo()+strip-g.dry*g.wend
    def sim(lam,rec=None):
        for c in cls: c[3]=g.wdrain
        st=strip;t=0;E=0;dt=5.;mx=0;Eid=0;mev=0
        while True:
            if todo()<=g.dry*g.wend and st<=0 and max(c[3] for c in cls)<=g.wmax: break
            G=[c[1]/Rth(c) for c in cls]
            m=lam*math.sqrt(sum(G))      # optimal-control law: rate ~ 1/sqrt(resistance)
            # find dT between condensing side and free-water saturation of the vapour space that gives the rate
            B=[R*g.T**2/L*lnia(c[3]) for c in cls]
            lo,hi=0,60
            for _ in range(45):
                x=(lo+hi)/2; q=sum(Gi*max(0,x-b) for Gi,b in zip(G,B))/L
                if q<m: lo=x
                else: hi=x
            x=hi; r=[Gi*max(0,x-b)/L for Gi,b in zip(G,B)]
            pe=ps; pc=ps*math.exp(L*x/(R*g.T*(g.T+x))) if 0 else ps*math.exp(L*x/(R*g.T**2))
            Q=m/rho
            dp1=g.fsp*12*MU*(Q/g.N/2)*(g.plate_w/2)/(2*g.plate_h*g.sp**3)
            dp2=g.fch*12*MU*(Q/g.N)*g.plate_w/(2*g.plate_h*g.ch**3)
            pin=pe-dp1-g.dp_duct/2; pout=pc+dp2+g.dp_duct/2+g.p_air
            h=1900*g.T*((pout/pin)**(R/1900)-1)
            P=m*h/(g.eta_fan*g.eta_mot)
            E+=P*dt; Eid+=dt*sum(ri*R*g.T*lnia(c[3]) for ri,c in zip(r,cls)); mev+=m*dt
            if rec is not None: rec.append((t,m,[c[3] for c in cls],x,pin,pout,h,P,Q,dp1,dp2))
            for c,ri in zip(cls,r):
                take=ri*dt
                if st>0 : s=min(st,take*.5); st-=s; take-=s
                c[3]-=take/c[0]
            t+=dt
            if t>40000: break
        return t,E,Eid,mev
    a,b=1e-9,1e-3
    for _ in range(40):
        c=math.sqrt(a*b); t=sim(c)[0]
        if t>g.t_dry: a=c
        else: b=c
    rec=[]; t,E,Eid,mev=sim(b,rec); wf=[c[3] for c in cls]
    # evacuation of the stack
    ap=g.plate_w*g.plate_h
    V=g.N*ap*(g.sp*.9+g.ch*.85)+g.V_head+(g.dry/g.gsm*g.tcl-g.dry/1540-g.dry*g.wdrain/1000)
    p0=101325.;pa=p0-ps;W=0;mv=0;n=4000;k=math.log(pa/g.p_air)/n
    for i in range(n):
        p=pa*math.exp(-k*(i+.5))+ps; dV=V*k; W+=dV*p*math.log(p0/p); mv+=dV*rho
    Evac=W/g.eta_vac+g.E_purge
    tt=g.t_drain+g.t_evac+t+g.t_vent
    Efix=g.P_fix*tt
    Edr=g.E_drainpump if g.wdrain<g.w0 else 0
    Et=E+Evac+Efix+Edr; mw=g.dry*(g.w0-sum(c[0]*c[3] for c in cls)/g.dry)
    if prn:
        print(f"plate area {A1:.1f} m2, covered {used:.1f} m2; free gas volume {V*1e3:.0f} L; vapour at {ps:.0f} Pa, {rho*1e3:.1f} g/m3")
        print(f"drained as liquid {g.dry*(g.w0-g.wdrain):.2f} kg, evaporated and condensed {mev:.2f} kg in {t/60:.0f} min; whole cycle {tt/60:.0f} min; final moisture by class {[round(x,3) for x in wf]}")
        for i in range(0,len(rec),max(1,len(rec)//8)):
            q=rec[i];print("  t %4.0f s rate %.2f g/s w %s dT %.2f K p %.0f->%.0f Pa work %.1f kJ/kg fan electric %.1f W flow %.1f L/s"%(q[0],q[1]*1e3,[round(x,3) for x in q[2]],q[3],q[4],q[5],q[6]/1e3,q[7],q[8]*1e3))
        q=rec[-1];print("  t %4.0f s rate %.2f g/s w %s dT %.2f K p %.0f->%.0f Pa work %.1f kJ/kg fan electric %.1f W flow %.1f L/s; gap losses %.1f, %.1f Pa"%(q[0],q[1]*1e3,[round(x,3) for x in q[2]],q[3],q[4],q[5],q[6]/1e3,q[7],q[8]*1e3,q[9],q[10]))
        print(f"  vapour lost through the vacuum pump about {mv*1e3+10:.0f} g (limit {50*mw:.0f} g)")
        for nme,e in (("fan",E),("  of which reversible sorption work/efficiency",Eid/g.eta_fan/g.eta_mot),("vacuum pump",Evac),("bearings+control",Efix),("drain pump",Edr)): print(f"  {nme:46s}{e/3600:6.2f} Wh {e/3.6e6/mw:.5f} kWh/kg")
        print(f"  TOTAL {Et/3600:.1f} Wh for {mw:.3f} kg = {Et/3.6e6/mw:.4f} kWh/kg")
    return Et/3.6e6/mw
if __name__=="__main__":
    run(True)
    print("Sensitivity, kWh/kg:")
    td=BASE['t_dry']
    S={"no capillary drain at all (all 2.65 kg evaporated)":dict(wdrain=.60,m_strip=0,t_dry=td+600,t_drain=0),
     "drain to 35 % (the gap data of the task, log-uniform)":dict(wdrain=.353),"drain only to 50 %":dict(wdrain=.5),
     "fan 0.25":dict(eta_fan=.25),"fan 0.40":dict(eta_fan=.40),"fan 0.60":dict(eta_fan=.60),"contact 100 W/m2K":dict(hc=100.),"contact 50 W/m2K":dict(hc=50.),"kdry 0.025":dict(kdry=.025),
     "all cloth in 2 plies":dict(f2=1.),"cloth 1 mm, 450 g/m2":dict(gsm=.45,tcl=1e-3),"cloth 0.2 mm, 90 g/m2":dict(gsm=.09,tcl=.2e-3),
     "vacuum pump efficiency 0.12":dict(eta_vac=.12),"fixed load 10 W":dict(P_fix=10.),"residual air 100 Pa":dict(p_air=100.),
     "all bad together (fan .25, contact 50, pump .12, fixed 10 W, drain 50 %)":dict(eta_fan=.25,hc=50.,eta_vac=.12,P_fix=10.,wdrain=.5)}
    for k,v in S.items(): print(f"  {k:75s}{run(**v):.4f}")
    print("plates:",[(n,round(run(N=n),5)) for n in (20,24,28,32,36,42)])
    print("drying time:",[(x,round(run(t_dry=x),5)) for x in (2400,3000,3600,3960)])
