"""Doubtful data for the crash, the force that breaks the pack, and 50 g. python -m benchmarks.carbattery.crash_draws draws SEED SECONDS | limit | brake"""
import sys,time,json,numpy as np
from . import crash as c
BOX=dict(rail=.018,skin=.003,plate=.007)
def line(nm,r,**k): return json.dumps(dict(case=nm,push_mm=round(float(r['u'][-1])*1e3,1),kN=round(float(r['F'][-1])),kJ=round(float(r['W'][-1]),2),worst=round(float(r['strain'].max()),3),over10=int((r['strain']>.1).sum()),over15=int((r['strain']>.15).sum()),over30=int((r['strain']>.3).sum()),closed=int((r['clos']>5e-4).sum()),wall=round(float(r['wall'].max()),4),plate=round(float(r['plate_ep'].max()),3),slip_mm=round(float(r['slip'].max())*1e3,2),ok=bool(r['ok']),**k))
def draw(r):
    u=r.uniform;return dict(A=500e6*2**u(-1,1),n=u(1.8,2.2),p0=u(.7e6,3e6),glue=u(.05e6,.5e6),bond=u(.3e6,1.5e6),fyp=u(120e6,220e6),fyr=u(160e6,260e6),plate=BOX['plate']*u(.7,1.),rail=BOX['rail'],skin=BOX['skin'],kfill=2e10*2**u(-2,1))
if __name__=='__main__':
    k=sys.argv[1]
    if k=='draws':
        r=np.random.default_rng(int(sys.argv[2]));t=time.time()
        while time.time()-t<float(sys.argv[3]):
            d=draw(r);s=['+x','+y'][r.integers(2)];at=r.uniform(-.25,.25) if s=='+x' else r.uniform(-.12,.12);print(line(s,c.squeeze(c.pack(**d),s,'pole',250,umax=.045,at=at),at=round(at,3),data={a:float('%.3g'%b) for a,b in d.items()}),flush=True)
    if k=='limit':
        s=sys.argv[2]
        for kind,F in(('plate',105),('pole',250)): print(line(s+' '+kind,c.squeeze(c.pack(**BOX),s,kind,F)),flush=True)
        for u in map(float,sys.argv[3:]): print(line(s,c.squeeze(c.pack(**BOX),s,'pole',1e9,umax=u,speed=3.)),flush=True)
    if k=='brake':
        for a in map(int,sys.argv[2:]):
            for free in(False,True):
                for nm,b in(('nominal',{}),('no glue',dict(glue=1e3,bond=1e4))): print(line('50 g axis %d %s %s'%(a,'ends only' if free else 'whole face',nm),c.brake(c.pack(**{**BOX,**b}),a,free=free,T=.012)),flush=True)
