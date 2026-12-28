"""The shapes tried, and their simulation. python -m benchmarks.petalcar.cars FOLDER NAME... writes the cases; run each with the run.sh inside it, in a place with OpenFOAM v2412; then python -m benchmarks.petalcar.cars FOLDER NAME... --read"""
import os,sys
import numpy as np,trimesh
from .shape import *
from .cfd import *
XF,XR,RF,RR,WF,WR,YT=.85,3.65,.30,.30,.0975,.1225,.73
CAB=[(.05,.02,.30,.34),(.4,.17,.17,.52),(.95,.29,.14,.76),(1.7,.36,.13,1.0),(2.3,.37,.13,1.10),(2.95,.365,.13,1.12),(3.65,.26,.14,1.03),(4.3,.10,.17,.90),(4.8,.008,.23,.78)]
HUL=[(.25,.008,.16,.28),(.5,.09,.07,.50),(.85,.128,.045,.66),(2.2,.15,.045,.62),(3.65,.152,.045,.67),(4.25,.085,.07,.62),(4.8,.006,.16,.52)]
def tri(cab=CAB,hul=HUL,k=.06,yt=YT,fw=(.62,.5,.30,.07),rw=(3.2,.85,.40,.12)):
    h=[q if len(q)==5 else q+(yt,) for q in hul]
    def f(x,y,z):
        d=slender(x,y,z,cab); d=smin(d,slender(x,y,z,h,3.),k)
        for q in(fw,rw):
            if q: d=smin(d,wing(x,y,z,q[0],q[1],q[2],q[3],0.,yt),k*.7)
        return d
    return f
FULL=[(.05,.35,.26,.32),(.35,.68,.13,.50),(.85,.86,.12,.67),(2.2,.88,.12,.63),(3.65,.88,.12,.68),(4.25,.74,.21,.64),(4.8,.60,.33,.50)]
def mono(cab=CAB,low=FULL,k=.12,hul=HUL,yt=YT):
    h=[(a,b,c,d,yt) for a,b,c,d in hul]
    return lambda x,y,z: smin(smin(slender(x,y,z,cab),slender(x,y,z,low,3.5),k),slender(x,y,z,h,3.),.04)
# D: longer tail, thinner beams. E: same, cabin lifted into a rounder nose and narrower tail
CAB2=[(.05,.02,.30,.34),(.4,.17,.17,.52),(.95,.29,.14,.78),(1.7,.36,.13,1.03),(2.3,.37,.13,1.11),(2.95,.355,.13,1.11),(3.65,.235,.14,.97),(4.3,.115,.19,.80),(5.1,.008,.30,.60)]
CAB3=[(.0,.02,.28,.36),(.35,.19,.17,.58),(.9,.31,.14,.84),(1.6,.365,.13,1.06),(2.2,.37,.13,1.12),(2.95,.34,.13,1.09),(3.65,.215,.15,.92),(4.3,.10,.22,.74),(5.1,.008,.32,.52)]
HUL2=[(.22,.008,.16,.30),(.5,.095,.06,.52),(.85,.13,.045,.655),(2.2,.145,.045,.60),(3.65,.152,.045,.66),(4.25,.095,.07,.60),(4.95,.006,.18,.46)]
WIDE=[(.3,.30,.30,.45),(.95,.50,.14,.78),(1.6,.60,.13,1.04),(2.1,.62,.13,1.10),(2.6,.60,.13,1.09),(3.65,.42,.14,.94),(4.3,.22,.18,.80),(4.8,.05,.25,.68)]
def side(): return mono(WIDE)
def wheels(d,yt=YT):
    out=[]
    for n,xc,r,w in(('wf',XF,RF,WF),('wr',XR,RR,WR)):
        c=trimesh.creation.cylinder(r,2*w,sections=72);c.apply_transform(trimesh.transformations.rotation_matrix(np.pi/2,[1,0,0]));c.apply_translation([xc,yt,r-.008]);c.export(f'{d}_{n}.stl');out.append((f'{d}_{n}.stl',xc,r-.008,r))
    return out
def area(m,ws):
    """frontal area of the whole car by rays"""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    P=[]
    for q in [m]+[trimesh.load(w[0]) for w in ws]:
        t=q.triangles[:,:,1:]; n=q.face_normals[:,0]; P+= [Polygon(a) for a in t[n<-1e-6]]
    u=unary_union([p.buffer(1e-5) for p in P if p.area>1e-9]).intersection(Polygon([(0,0),(3,0),(3,3),(0,3)])); return 2*u.area
def go(name,f,**k):
    m=grid(f,k.pop('h',.0125));
    m=m.simplify_quadric_decimation(face_count=90000) if len(m.faces)>90000 and hasattr(m,'simplify_quadric_decimation') else m
    m.export(name+'.stl'); ws=wheels(name); A=area(m,ws)
    case(name,[name+'.stl'],ws,x0=0,x1=4.75,Href=1.15,yw=.9,**k); open(name+'/A','w').write(str(A)); print(name,'A',round(A,3),'wetted',2*m.area,'vol',2*m.volume,m.is_watertight,m.bounds.round(2).tolist(),flush=True)
def res(name,last=100):
    A=float(open(name+'/A').read()); d,l,s,n=cda(name,[name,name+'_wf',name+'_wr'],30,last); print(f'{name}: it {n} CdA {d:.4f} +-{s:.4f} Cd {d/A:.4f} ClA {l:.3f}')
# F: round nose, hulls with room for the wheels to move, deeper bridges at the height of the axles that hide arms and shafts
CAB4=[(.03,.004,.312,.322),(.06,.045,.27,.365),(.15,.092,.235,.415),(.4,.17,.17,.53)]+[(a,b,.12 if a==3.65 else c,e) for a,b,c,e in CAB2[2:]]
HUL3=[(.22,.008,.16,.30),(.5,.10,.06,.54),(.85,.14,.045,.675),(2.2,.148,.045,.61),(3.65,.165,.045,.695),(4.25,.10,.07,.62),(4.95,.006,.18,.46)]
# G: the tails of the hulls close from the outside only, so that the channel beside the cabin does not widen twice
HUL4=HUL3[:5]+[(4.25,.105,.07,.625,.672),(4.95,.006,.18,.46,.592)]
# H: G with bridges twice as thick (100 mm, not 52: 'thick' in wing() is about twice the real thickness), because the arms did not fit
HUL5=HUL3[:5]+[(3.92,.162,.05,.690,.727),(4.32,.105,.07,.625,.670),(4.95,.006,.18,.46,.588)]   # H: also room behind the rear tyre
BFH,BRH=(.60,.84,.292,.193),(3.36,.88,.292,.193)
BF,BR=(.60,.84,.292,.10),(3.36,.88,.292,.11)
FLAPS=dict(rear=((3.95,.275,4.23,.415),),front=((1.18,.275,1.43,.395),))
def triF(): return tri(CAB4,HUL3,.05,fw=BF,rw=BR)
def triFopen(): return flapped(tri(CAB4,HUL3,.05,fw=(.60,.60,.292,.10),rw=(3.36,.62,.292,.11)),**FLAPS)
def flapped(base,rear=((3.92,.345,4.20,.47),(4.17,.485,4.36,.66)),front=((1.05,.285,1.30,.40),)):
    def f(x,y,z):
        d=base(x,y,z)
        for q,y1 in [(r,.06) for r in rear]+[(r,.24) for r in front]: d=np.minimum(d,plate(x,y,z,*q,.034,y1,.66,.02))
        return d
    return f
S={};S.update(triH=lambda:tri(CAB4,HUL5,.05,fw=BFH,rw=BRH),flapH=lambda:flapped(tri(CAB4,HUL5,.05,fw=(.60,.60,.292,.193),rw=(3.36,.62,.292,.193)),**FLAPS),triG=lambda:tri(CAB4,HUL4,.05,fw=BF,rw=BR),flapG=lambda:flapped(tri(CAB4,HUL4,.05,fw=(.60,.60,.292,.10),rw=(3.36,.62,.292,.11)),**FLAPS),triF=triF,flapF=triFopen,flapD=lambda:flapped(S['triD']()),triD=lambda:tri(CAB2,HUL2,.05,fw=(.66,.42,.30,.055),rw=(3.33,.62,.35,.10)),triE=lambda:tri(CAB3,HUL2,.05,fw=(.66,.42,.30,.055),rw=(3.33,.62,.35,.10)),triA=lambda:tri(),monoB=lambda:mono(),sideC=lambda:side())
if __name__=='__main__':
    os.chdir(sys.argv[1]); names=[a for a in sys.argv[2:] if a[0]!='-']
    for n in names: res(n,40) if '--read' in sys.argv else go(n,S[n](),iters=300)
