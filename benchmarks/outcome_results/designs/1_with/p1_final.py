"""Final design, problem 1. Run: python3 p1_final.py  (needs p1sim.py beside it)"""
from p1sim import *
D=dict(ms=1.60e-3,x=.75,Rf=3.3e-3,Dj=.35e-3,nj=19,Hj=.6e-3,V=3.6,Rfoot_wall=.9e-3,Rg=9e-3,Vg=1.45,Dg=.6e-3,fg=.05,Hg=1.5e-3,t_on=8.8,t_diss=1.5,
  off=1.5e-3,leak=.03e-6,Uw=40.,Aw=4.5e-4,eta_p=.30,eta_m=.50,der=.75,mix=.5)
if __name__=='__main__':
    o=run(D,dx=.5e-3,trace=True)
    for l in o.pop('log')[14:]: print([float(v) for v in l])
    print('RESULT, centre of patch, mean 10-20 s, thickness mean: %.2f C'%o['T']); print({a:round(float(b),3) for a,b in o.items()})
    print('1 mm mesh: %.2f'%run(D)['T'])
    print('statement reference (still water): %.1f'%run(dict(t_on=99))['T_mean2D'])
    def s(n,**k): 
        q=run(dict(D,**k)); print('%-46s %.2f'%(n,q['T']),flush=True)
    s('exact position',off=0.); s('position error 2.5 mm',off=2.5e-3); s('leak 0',leak=0.); s('leak x3',leak=.09e-6); s('jet correlation x0.5',der=.5)
    s('salt 1.4 g (or 13 % less heat of solution)',ms=1.4e-3); s('dissolution twice slower',t_diss=3.); s('no guard ring',Rg=0.)
    s('start of the pump at 8.0 s',t_on=8.); s('same head, no salt, 2.1 g water',ms=1e-6,x=1e-6/2.13e-3); s('guard film perfect',Vg=6.); s('pot film perfect (h x4)',der=3.); s('no pump heat',eta_p=1.)
    # water temperature over 10 bursts: 5.16 kJ per burst, 540 s of pause, evaporation + convection from 0.01 m2
    for hc,nm in ((6.,'still air'),(18.,'air moved in the pause at < 1 W')):
        T=25.
        for b in range(10):
            Ts=T; T+=5160/430.
            for j in range(540):
                pv=lambda T:610.8*np.exp(17.27*T/(T+237.3))
                q=hc*(T-25)+hc/1.2e3*.93*2.43e6*(pv(T)-.5*pv(25))/(461*300)+5.5*(T-25); T-=q*.01/430.
        print('start of 10th burst,',nm,round(Ts,1),'-> number',round(run(dict(D,T0=Ts))['T'],1),flush=True)
