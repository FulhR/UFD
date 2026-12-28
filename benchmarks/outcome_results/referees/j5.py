# referee's model: layered cloth, common assumptions
import math,itertools
Rv=461.5;L=2.45e6;MU=9.7e-6
A=[(.03,.18),(.05,.4),(.07,.6),(.10,.8),(.20,.98),(.25,.995),(.35,.9993),(.7,.9998)]
PL=[(w,math.log(-math.log(a))) for w,a in A]
def bl(w):
    if w<=.03:return -math.log(.18)*(.03/max(w,1e-3))
    for (a,x),(b,y) in zip(PL,PL[1:]):
        if w<=b:return math.exp(x+(y-x)*(w-a)/(b-a))
    return math.exp(PL[-1][1])
def ps(T):return 2340*math.exp(L/Rv*(1/293.15-1/T))
C=dict(w0=.36,eta=.52,mot=.85,hc=300.,hf=3000.,kd=.05,kw=.33,pair=20.,duct=20.,evac=.20,ctl=2.,purge=3600.*1.,nl=4,memb=1)
def sim(des,s,pw,**kw):
    c=dict(C);c.update(kw);T=295.15 if des=='P' else 293.65
    if des=='P':
        cl=[dict(m=2.5,A=12.5,t=.45e-3),dict(m=2.5,A=6.3,t=.9e-3)];ng=28;gv,gc,fv,fc,H=1.5e-3,1.6e-3,4,2,.70;extra=.09 if c['w0']<.6 else 0;tdry=4080 if c['w0']<.6 else 4680;pm=0;fr=3.;tfr=tdry
        # P: gap served by two faces, vapour leaves at both sides (0.25 m)
    else:
        cl=[dict(m=5.,A=12.96,t=.7e-3)];ng=18;gv,gc,fv,fc,H=1.6e-3,2.5e-3,4,4,.72;extra=.45*c['memb'];tdry=74*60.;pm=8.;fr=1.;tfr=tdry
    n=c['nl'];At=sum(x['A'] for x in cl)
    for x in cl:
        x['w']=[c['w0']]*n;x['sg']=x['m']/x['A'];x['ex']=extra/At
    tot=5*(c['w0']-.069)+extra;p0=ps(T);rho=p0/(Rv*T)
    I=sum(1/(1-s*((i+.5)/200)**pw) for i in range(200))/200;m0=tot/tdry*I
    dt=c.get('dt',.5 if des=='Q' else .12);t=0;E=0;rem=tot;Eid=0;mx=0;KB=Rv*T*T/L
    while rem>1e-4 and t<tdry*1.3:
        md=m0*(1-s*min(1,(1-rem/tot))**pw)
        G=[];Bv=[]
        for x in cl:
            dx=x['t']/n;k0=c['kd']+c['kw']*x['w'][0];x['B']=[KB*bl(w) for w in x['w']]
            G.append(x['A']/(1/c['hc']+1/c['hf']+dx/2/k0));Bv.append(x['B'][0])
        lo=0;q=md*L
        order=sorted(range(len(cl)),key=lambda i:Bv[i]);dT=None;sg=sb=0
        for j,i in enumerate(order):
            sg+=G[i];sb+=G[i]*Bv[i];dT=(q+sb)/sg
            if j+1==len(order) or dT<=Bv[order[j+1]]:break
        for x,g,b in zip(cl,G,Bv):
            f=[max(0,dT-b)*g/x['A']];dx=x['t']/n
            for i in range(n-1):f.append((x['B'][i]-x['B'][i+1])*(c['kd']+c['kw']*(x['w'][i]+x['w'][i+1])/2)/dx)
            if x['ex']>0:
                # free water on the open side (membrane) at a=1
                z=max(0,x['B'][-1]*(c['kd']+c['kw']*x['w'][-1])/(dx/2+1e-12)) if des=='Q' else 0
                if des=='P': z=.3*f[0];f[0]-=z
                x['ex']-=z*dt/L;f.append(z)
            else:f.append(0)
            if des=='P':f[-1]=0
            for i in range(n):x['w'][i]-=(f[i]-f[i+1])*dt/L/(x['sg']/n)
            for i in range(n-1):  # liquid levelling
                a=(x['w'][i]-x['w'][i+1])*(.15 if min(x['w'][i],x['w'][i+1])>.25 else .0005);x['w'][i]-=a;x['w'][i+1]+=a
        pc=ps(T+dT);Q=md/rho
        d1=fv*12*MU*(Q/ng/2)*.25/(2*H*gv**3);d2=fc*12*MU*(Q/ng/2)*.25/(2*H*gc**3) if des=='Q' else fc*12*MU*(Q/ng)*.5/(2*H*gc**3)
        pin=p0-d1-c['duct']/2-pm*md/3.5e-4;po=pc+d2+c['duct']/2+c['pair']
        h=1900*T*((po/pin)**(Rv/1900)-1);E+=md*h*dt/c['eta']/c['mot'];rem-=md*dt;t+=dt
    wm=sum(x['m']*sum(x['w'])/n for x in cl)/5
    VF={'P':43.,'Q':16.}[des]*1e-3
    pa=101325-p0;W=0;kk=math.log(pa/c['pair'])/500
    for i in range(500):
        p=pa*math.exp(-kk*(i+.5))+p0;W+=VF*kk*p*math.log(101325/p)
    ev=W/c['evac'];fx=c['ctl']*5400+fr*tfr
    pump=1600 if des=='Q' else 2500
    tt=E+ev+c['purge']+fx+pump
    return tt/3.6e6/2.655,dict(comp=E/3600,evac=ev/3600,fix=fx/3600,purge=c['purge']/3600,pump=pump/3600,wm=round(wm,4),wmax=round(max(max(x['w']) for x in cl),3),dT=round(dT,2),rat=round(po/pin,2),t=t/60,ex=[round(x['ex'],4) for x in cl])
def best(des,**kw):
    r=[(sim(des,s,p,**kw),s,p) for s in (.15,.35,.5) for p in (2,4)]
    return min(r,key=lambda z:z[0][0])
if __name__=='__main__':
    for d in 'PQ':
        b=best(d);print(d,b)
    S={'w0 .30':dict(w0=.30),'w0 .45':dict(w0=.45),'w0 .60':dict(w0=.6),'eta .4':dict(eta=.4),'eta .3':dict(eta=.3),'eta .6':dict(eta=.6),'hc 100':dict(hc=100.),'evac .12':dict(evac=.12),'ctl 5':dict(ctl=5.),'no memb water':dict(memb=0),
     'membrane half':dict(memb=.5),
 'good all':dict(w0=.31,eta=.6,hc=400.,evac=.25,memb=.5),'bad all':dict(w0=.45,eta=.35,hc=120.,evac=.12,ctl=4.,pair=60.)}
    for k,v in S.items():
        print(k,*['%s %.4f'%(d,sim(d,*best(d)[1:],**v)[0]) for d in 'PQ'],flush=True)
