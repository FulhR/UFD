"""The car with the second body: mass part by part, balance, launch, steady use of energy and the WLTC cycle."""
import numpy as np
G=9.81;RHO=1.2;CLA=(0.56,1.75)
# name: (kg, x m from the nose, z m above the road, relative uncertainty, origin)
MASS={
 'central cell, sandwich of carbon':(62,2.2,.45,.25,'area'),
 'two battery hulls with crush foam':(34,2.3,.35,.25,'area'),
 'front and rear beams, arches of the wheels, flaps':(33.5,2.3,.35,.25,'area'),
 'splitter, side blades, fins, diffuser':(13,2.9,.35,.25,'area'),
 'rear wing in two halves, with its two motors':(15,4.70,1.0,.25,'area'),
 'canopy, doors, hinges':(26,2.4,.85,.2,'estimate'),
 'crash structures front and rear':(14,2.2,.35,.25,'estimate'),
 'wheels and tyres':(62,2.25,.30,.1,'catalogue'),
 'hubs, bearings, arms, springs, dampers':(42,2.25,.30,.15,'estimate'),
 'brakes':(26,2.25,.30,.15,'catalogue'),
 'drive shafts':(13,2.25,.30,.15,'estimate'),
 'steering, with its electric motor':(12,.95,.38,.15,'estimate'),
 'rear motor (1,200 hp)':(11.5,3.65,.32,.12,'model'),
 'rear reduction gears and clutches':(9.0,3.65,.32,.15,'drawing'),
 'front motors':(10.7,.85,.32,.12,'model'),
 'front reduction gears':(4.5,.85,.32,.2,'scaled'),
 'inverters':(19,3.25,.40,.25,'published x scale'),
 'oil, pumps, radiators':(22,3.2,.35,.2,'estimate'),
 'shield ahead of the rear motor':(2.3,3.52,.30,.3,'drawing'),
 'battery':(388,2.25,.33,.08,'datasheet x 1.35'),
 'cables, charger, 12 V':(20,2.6,.40,.2,'estimate'),
 'seats, belts, airbags, pedals':(34,2.33,.35,.15,'estimate'),
 'heating, cooling of the cabin, linings, screens':(28,1.9,.45,.2,'estimate'),
 'lights, harness, computers, cameras':(24,2.2,.45,.2,'estimate'),
 'paint, glue, screws, fluids':(16,2.3,.40,.2,'estimate')}
PEOPLE={'driver':(80,1.88,.42),'passenger':(80,2.73,.46)}
def total(people=2,scale=None):
    k=np.ones(len(MASS)) if scale is None else scale
    a=np.array([(v[0]*s,v[1],v[2]) for v,s in zip(MASS.values(),k)]+[v for v in list(PEOPLE.values())[:people]])
    m=a[:,0].sum();return m,(a[:,0]*a[:,1]).sum()/m,(a[:,0]*a[:,2]).sum()/m
CDA,CDA_OPEN,CRR=0.336,0.744,.010   # simulated area plus 0.017 for cooling, mirrors, gaps, tie rods and sleeves; wing and flaps up; tyres that grip a lot also roll worse
XF,XR,TRACK,R=.85,3.65,1.46,.30
RATIO=8.2;TR,PR=458.27,895e3;TF,PF=229.,340e3;WMAX=1953.
def launch(mu=1.2,cda=CDA,cla=(0.,0.),cda_fast=CDA_OPEN,m=None,xg=None,h=None,crr=.009,eta=.97,rot=1.05,people=1,dt=.001,front=True,tmax=40):
    """cla: (front, rear) down force area with the flaps out; they stay out while the tyres are the limit"""
    M,x,z=total(people); m=m or M;xg=xg or x;h=h or z;L=XR-XF; v=1e-3;t=s=a=0;marks=[27.78,55.56,69.44];out={};full=None
    while t<tmax and marks and v<WMAX/RATIO*R:
        q=.5*RHO*v*v; Nf=m*G*(XR-xg)/L-m*a*h/L+q*cla[0]; Nr=m*G*(xg-XF)/L+m*a*h/L+q*cla[1]
        Fr=min(mu*Nr,TR*RATIO*eta/R); Ff=min(mu*max(Nf,0),TF*RATIO*eta/R,PF*eta/v) if front else 0
        P=PR*eta/v; lim=Fr+Ff>=P
        if lim and full is None: full=v*3.6
        F=min(Fr+Ff,P); c=cda_fast if (cla[0]+cla[1]>0) else cda
        a=(F-q*c-crr*(Nf+Nr))/(m*rot); v+=a*dt;s+=v*dt;t+=dt
        for k in list(marks):
            if v>=k: out['0-%d'%round(k*3.6)]=round(t,2);marks.remove(k)
        if s>402.3 and '400 m' not in out: out['400 m']=round(t,2)
    out['all the power from km/h']=full and round(full); return out
def drive_loss(P,v):
    """W lost between battery and wheels in the front pair, with the rear motor stopped and disconnected. P at the wheels"""
    w=v/WMAX/R*RATIO; T=abs(P)/max(v,.5)*R/RATIO/.985
    cu=21.6e3*(T/TF)**2; air=2900*w**3; strand=300*w**2   # copper loss at full torque kept while the motor grows, on the bad side
    gear=.012*abs(P)+90*w+25; inv=60*(v>.1)+.010*abs(P)+1800*(T/TF)**2*.6
    return cu+air+strand+gear+inv
def steady(v,cda=CDA,crr=CRR,people=2,aux=250.,m=None,cells=.004):
    m=m or total(people)[0]; F=.5*RHO*cda*v*v+crr*m*G; P=F*v
    B=P+drive_loss(P,v)+aux; B*=1+cells
    return B,B/v/3.6e6*1e5,F      # W, kWh per 100 km
def wltc():
    import wltp.cycles.class3 as c; return np.array(c.class_data_b()['cycle'])/3.6
def cycle(cda=CDA,crr=CRR,people=1,aux=250.,m=None,rot=1.04,regen=.92,v=None):
    v=wltc() if v is None else v; m=m or total(people)[0]+15; a=np.diff(v);u=(v[1:]+v[:-1])/2
    P=(.5*RHO*cda*u**2+crr*m*G*(u>.05)+m*rot*a)*u; B=np.where(P>0,P,P*regen)+np.array([drive_loss(p,q) for p,q in zip(P,u)])+aux
    return B.sum()/3.6e6/(u.sum()/1e5),u.sum()
def uncertain(n=400,seed=1,cda0=None,cla=CLA):
    """most inputs can only make it worse"""
    cda0=cda0 or CDA; r=np.random.default_rng(seed); u=np.array([v[3] for v in MASS.values()]); out=[]
    for _ in range(n):
        k=1+u*r.triangular(-.6,.1,1.6,len(u)); m,x,h=total(2,k); m1,x1,h1=total(1,k)
        c=cda0*r.uniform(.93,1.35); q=steady(110/3.6,c,r.uniform(.008,.013),2,r.uniform(200,600),m)[1]
        g=r.uniform(1.,1.3); l=r.uniform(.5,1.1); f=(cla[0]*l,cla[1]*l); t=launch(g,c,f,CDA_OPEN*r.uniform(.8,1.3),m1,x1,h1,dt=.004,tmax=9)
        out.append((m,q,t.get('0-100',99),t.get('all the power from km/h') or 999))
    a=np.array(out); ok=np.c_[a[:,0]<=1200,a[:,1]<=8,a[:,2]<=3.,a[:,3]<=200]
    return a,ok
def bend(kmh,mu=1.2,cla=None,people=1):
    """side acceleration in g that the tyres can hold, with the wing pressing down; the same friction on every tyre"""
    m=total(people)[0]; v=kmh/3.6; return mu*(1+.5*RHO*v*v*sum(cla or CLA)/(m*G))
def wing(kmh=250,angle=58,area=.70*.46,centre=.45,pivot=.10,chord=.46):
    """half of the wing used as a brake, as a stalled plate: force and moment on its hinge"""
    F=.5*RHO*(kmh/3.6)**2*area*1.2*np.sin(np.radians(angle))*1.1; return dict(force_N=F,moment_Nm=F*(centre*chord-pivot))
if __name__=='__main__':
    print('wing half as a brake at 250 km/h',{k:round(float(q)) for k,q in wing().items()},'side g at 60, 100, 200 km/h',[round(bend(q),2) for q in(60,100,200)])
    for n in(0,1,2): print('people',n,'mass %.0f kg, centre %.2f m from the nose, %.3f m high'%total(n),'rear share %.3f'%((total(n)[1]-XF)/(XR-XF)))
    F=dict(cla=CLA)
    for k in(dict(front=False),dict(),F,dict(F,people=2),dict(mu=.7)): print(k,launch(**k))
    print('kWh/100 km at 50, 90, 110, 130 km/h',[round(steady(q/3.6)[1],2) for q in(50,90,110,130)],'WLTC %.2f'%cycle()[0],'range at 110 km/h with 90%% of 59 kWh: %.0f km'%(.9*59/steady(110/3.6)[1]*100))
    a,ok=uncertain(cla=CLA)
    for i,nm in enumerate(('mass kg','kWh/100 km at 110','0-100 s','all power from km/h')): print(nm,'5%%, middle, 95%%: %.4g %.4g %.4g'%tuple(np.percentile(a[:,i],(5,50,95))),'meets the goal in %.0f%%'%(100*ok[:,i].mean()))
    print('all four in %.0f%%'%(100*ok.all(1).mean()))
