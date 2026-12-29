"""Third body: one wide hull, two seats side by side. Smooth surfaces drawn section by section, cut and joined exactly with manifold3d.
Metres; x backwards from the nose, y to the side, z up from the road."""
import numpy as np,trimesh,manifold3d as mf
from scipy.interpolate import PchipInterpolator as PI
XF,XR,YF,YR=.95,3.65,.815,.800                      # axles, middle of the tyres
RF,RR,HF,HR=.330,.350,.1175,.1475                   # tyres: radius and half width
KP=.765; LOCK=(39.,29.03)
M=mf.Manifold
def man(v,f):
    m=trimesh.Trimesh(v,f,process=True); m.fix_normals(); q=M(mf.Mesh(m.vertices.astype(np.float32),m.faces.astype(np.uint32))); assert q.status()==mf.Error.NoError,q.status(); return q
def ccw(p): p=np.array(p,float); return p if np.sum(p[:,0]*np.roll(p[:,1],-1)-np.roll(p[:,0],-1)*p[:,1])>0 else p[::-1]
def prism(poly,y0,y1): return M.extrude(mf.CrossSection([ccw(poly)]),y1-y0).transform(np.array([[1,0,0,0],[0,0,1,y0],[0,1,0,0]],float))
def plan(poly,z0,z1): return M.extrude(mf.CrossSection([ccw(poly)]),z1-z0).translate((0,0,z0))
def alongx(poly,x0,x1): return M.extrude(mf.CrossSection([ccw(poly)]),x1-x0).transform(np.array([[0,0,1,x0],[1,0,0,0],[0,1,0,0]],float))
def flip(m): return m.mirror((0,1,0))
def both(m): return m+flip(m)
def cyl(r,y0,y1,x,z,n=96): return M.cylinder(y1-y0,r,r,n).rotate((-90,0,0)).translate((x,y0,z))
def add(l): return M.batch_boolean(l,mf.OpType.Add)
def tm(m,s=1.): o=m.to_mesh(); return trimesh.Trimesh(np.asarray(o.vert_properties)[:,:3]*s,np.asarray(o.tri_verts),process=False)
def curve(P,sharp,sub):
    """open line through points: smooth (centripetal Catmull-Rom) and with a corner at the points in sharp"""
    n=len(P); o=[]
    def tan(i,side):
        if i==0 : return P[1]-P[0]
        if i==n-1: return P[-1]-P[-2]
        if i in sharp: return (P[i+1]-P[i]) if side>0 else (P[i]-P[i-1])
        a,b=np.linalg.norm(P[i]-P[i-1])+1e-9,np.linalg.norm(P[i+1]-P[i])+1e-9; return ((P[i]-P[i-1])/a*b+(P[i+1]-P[i])/b*a)/(a+b)     # direction x unit chord
    for i in range(n-1):
        L=np.linalg.norm(P[i+1]-P[i])+1e-9
        def d(i,side):
            t=tan(i,side); return t/L if (i in(0,n-1) or i in sharp) else t
        # tangents scaled to this chord
        a=d(i,1)*L; b=d(i+1,-1)*L; u=np.arange(sub)[:,None]/sub
        o.append((2*u**3-3*u**2+1)*P[i]+(u**3-2*u**2+u)*a+(-2*u**3+3*u**2)*P[i+1]+(u**3-u**2)*b)
    return np.vstack(o+[P[-1:]])
def hull(st,sharp=(),dx=.02,sub=6,t=0.):
    """st: rows x,(y,z)... of half a section, from the middle of the top round to the middle of the floor. t<0 shrinks it"""
    st=np.array(st,float); s=PI(st[:,0],st[:,1:]); xs=np.unique(np.round(np.r_[np.arange(st[0,0],st[-1,0],dx),st[:,0]],6)); R=[]
    for x in xs:
        p=curve(s(x).reshape(-1,2),sharp,sub); p[:,0]=np.maximum(p[:,0],0); p=np.vstack([p,(p*[-1,1])[-2:0:-1]])
        if t:
            e=np.roll(p,-1,0)-np.roll(p,1,0); m=np.c_[e[:,1],-e[:,0]]; m/=np.linalg.norm(m,axis=1)[:,None]+1e-12
            a=np.sum(p[:,0]*np.roll(p[:,1],-1)-np.roll(p[:,0],-1)*p[:,1]); p=p+np.sign(a)*m*t
        R.append(p)
    n=len(R[0]); xs=xs.copy(); xs[0]-=t; xs[-1]+=t; V=np.vstack([np.c_[np.full(n,x),r] for x,r in zip(xs,R)]); F=[]
    for i in range(len(xs)-1):
        j=np.arange(n); k=(j+1)%n; a,b,c,d=i*n+j,i*n+k,(i+1)*n+j,(i+1)*n+k; F+=[np.c_[a,b,c],np.c_[b,d,c]]
    for i in(0,len(xs)-1):
        w=np.asarray(mf.triangulate([ccw(R[i])],1e-9)); a=np.sum(R[i][:,0]*np.roll(R[i][:,1],-1)-np.roll(R[i][:,0],-1)*R[i][:,1])
        w=w if a>0 else n-1-w; w=w if (i==0)^(a>0) else w[:,::-1]; F.append(i*n+w)
    F=np.vstack(F); q=man(V,F); return q if q.volume()>0 else M(mf.Mesh(V.astype(np.float32),F.astype(np.uint32))) if M(mf.Mesh(V.astype(np.float32),F.astype(np.uint32))).volume()>0 else M(mf.Mesh(V.astype(np.float32),F[:,::-1].astype(np.uint32)))
# --- half sections of the body ------------------------------------------------------------------------------------------------
# 0 middle of the bonnet, 1 edge of the nose, 2 bottom of the channel, 3 inner foot of the fender, 4 ridge of the fender, 5 outer shoulder, 6 side, 7 waist, 8 sill, 9 floor edge, 10 middle of the floor
B=[ # x     0          1          2          3          4          5          6          7          8          9         10
 (.000, 0,.385,  .08,.383,  .18,.379,  .26,.374,  .34,.366,  .38,.355,  .390,.345, .385,.330, .33,.306,  .25,.296,  0,.294),
 (.012, 0,.415,  .09,.413,  .21,.406,  .31,.400,  .405,.392, .460,.378, .475,.352, .465,.318, .41,.268,  .32,.254,  0,.250),
 (.045, 0,.447,  .11,.444,  .25,.432,  .37,.428,  .485,.428, .555,.408, .572,.367, .562,.310, .505,.222, .405,.202, 0,.196),
 (.11,  0,.476,  .14,.470,  .30,.443,  .435,.458, .575,.478, .665,.446, .688,.390, .680,.315, .625,.185, .515,.158, 0,.152),
 (.22,  0,.510,  .17,.498,  .36,.448,  .50,.505,  .655,.550, .770,.505, .805,.425, .800,.320, .755,.160, .64,.126,  0,.120),
 (.38,  0,.552,  .20,.535,  .41,.460,  .545,.575, .715,.650, .860,.590, .905,.480, .905,.325, .875,.145, .76,.105,  0,.105),
 (.62,  0,.602,  .24,.580,  .435,.480, .555,.650, .735,.740, .915,.675, .962,.545, .965,.340, .940,.135, .84,.100,  0,.100),
 (.92,  0,.655,  .29,.630,  .455,.525, .560,.698, .745,.790, .935,.735, .985,.580, .988,.370, .960,.130, .86,.095,  0,.095),
 (1.22, 0,.700,  .34,.678,  .500,.580, .600,.690, .755,.752, .925,.690, .970,.560, .960,.350, .960,.130, .87,.090,  0,.090),
 (1.60, 0,.735,  .38,.715,  .600,.655, .680,.680, .780,.692, .890,.655, .925,.560, .870,.330, .960,.125, .88,.090,  0,.090),
 (2.20, 0,.755,  .40,.740,  .640,.695, .720,.695, .800,.695, .880,.665, .910,.575, .825,.340, .960,.125, .88,.090,  0,.090),
 (2.66, 0,.770,  .40,.760,  .630,.720, .715,.735, .815,.745, .900,.710, .935,.610, .830,.350, .960,.128, .88,.090,  0,.090),
 (2.98, 0,.775,  .38,.765,  .590,.730, .695,.785, .815,.815, .945,.765, .990,.650, .955,.420, .965,.135, .88,.090,  0,.090),
 (3.30, 0,.775,  .36,.765,  .550,.730, .670,.805, .805,.845, .950,.790, 1.000,.670, .990,.430, .970,.145, .88,.092,  0,.092),
 (3.65, 0,.765,  .33,.755,  .510,.722, .640,.810, .795,.860, .945,.800, 1.000,.680, .995,.450, .975,.170, .86,.112,  0,.112),
 (4.05, 0,.738,  .29,.728,  .470,.703, .605,.795, .760,.846, .905,.785, .955,.675, .945,.480, .915,.230, .80,.160,  0,.160),
 (4.42, 0,.708,  .27,.700,  .450,.686, .570,.768, .710,.815, .840,.755, .880,.655, .868,.500, .835,.300, .73,.222,  0,.222),
 (4.74, 0,.680,  .27,.676,  .440,.668, .545,.742, .665,.785, .775,.730, .805,.645, .795,.530, .765,.370, .67,.285,  0,.285)]
BS=(2,4,6,8,9)
# cabin: 0 middle of the roof, 1 roof, 2 roof edge, 3 side window, 4 foot, 5 inside, 6 middle low
C=[(1.02, 0, 0.655, 0.1, 0.65, 0.2, 0.635, 0.3, 0.61, 0.36, 0.57, 0.2, 0.45, 0, 0.45),
   (1.25, 0, 0.7768, 0.16, 0.7698, 0.3, 0.7418, 0.42, 0.6777, 0.49, 0.6, 0.3, 0.45, 0, 0.45),
   (1.55, 0, 0.9407, 0.2, 0.9307, 0.37, 0.8857, 0.52, 0.7613, 0.6, 0.62, 0.4, 0.45, 0, 0.45),
   (1.9, 0, 1.086, 0.23, 1.074, 0.42, 1.016, 0.575, 0.8354, 0.665, 0.64, 0.45, 0.45, 0, 0.45),
   (2.25, 0, 1.153, 0.25, 1.141, 0.445, 1.083, 0.6, 0.8725, 0.69, 0.66, 0.45, 0.45, 0, 0.45),
   (2.6, 0, 1.15, 0.24, 1.136, 0.425, 1.075, 0.575, 0.8728, 0.67, 0.68, 0.45, 0.45, 0, 0.45),
   (3, 0, 1.089, 0.2, 1.07, 0.345, 1.007, 0.47, 0.8509, 0.56, 0.7, 0.4, 0.45, 0, 0.45),
   (3.5, 0, 0.9896, 0.13, 0.9646, 0.225, 0.9096, 0.32, 0.8078, 0.4, 0.7, 0.3, 0.45, 0, 0.45),
   (4, 0, 0.8795, 0.07, 0.8595, 0.13, 0.8195, 0.19, 0.7588, 0.25, 0.68, 0.18, 0.45, 0, 0.45),
   (4.45, 0, 0.775, 0.025, 0.765, 0.045, 0.745, 0.07, 0.715, 0.1, 0.66, 0.08, 0.45, 0, 0.45)]
CS=(2,4)
def tyre(front=True,grow=0.,dz=0.,turn=0.):
    x,r,h,y=(XF,RF,HF,YF) if front else (XR,RR,HR,YR); return cyl(r+grow,y-h-grow,y+h+grow,x,r-.008+dz).translate((-x,-KP,0)).rotate((0,0,turn)).translate((x,KP,0))
def wells(g=0.):
    """room for the tyres: full lock, 5 cm up, 15 mm of air; and a clean round edge on the side"""
    f=[tyre(True,.015+g,dz,t) for t in(-39,-29.03,-19,-9,0,9,19,29.03,39) for dz in(-.032,0,.045)]
    r=[tyre(False,.018+g,dz) for dz in(-.032,0,.045)]
    return add(f+r+[cyl(RF+.045+g,.74,1.2,XF,RF+.01),cyl(RR+.045+g,.78,1.2,XR,RR+.01)])
def box(x0,x1,y0,y1,z0,z1): return M.cube((x1-x0,y1-y0,z1-z0)).translate((x0,y0,z0))
def tilt(m,x,z,a): return m.translate((-x,0,-z)).rotate((0,a,0)).translate((x,0,z))
def yz(p,x0,x1): return alongx(p,x0,x1)
def mouths():
    """openings of the nose, exits on the bonnet, inlets ahead of the rear wheels, openings of the tail"""
    n=yz([(.0,.195),(.30,.215),(.36,.335),(.30,.385),(.0,.395)],-.1,.34)
    o=yz([(.42,.20),(.66,.20),(.735,.30),(.745,.395),(.60,.385),(.47,.345)],-.1,.42)
    v=add([plan([(x,.31),(x+.05,.30),(x+.20,.455),(x+.15,.475)],.40,.9) for x in(.60,.70,.80)])
    s=prism([(2.60,.395),(2.72,.625),(2.99,.665),(3.10,.60),(3.06,.36),(2.92,.33)],.80,1.2)
    t=yz([(0,.36),(.58,.40),(.72,.55),(.72,.635),(0,.640)],4.69,4.9)
    return dict(n=n,o=o,v=v,s=s,t=t)
WX,WZ=4.46,1.17                                    # hinge of the wing
def wing(a=0.,f=20.,span=(.012,.92)):
    """right half of the wing: main blade at a degrees, second blade at f degrees more; and the end plate and support. The hinge is at 45 % of the blade"""
    c=[(-.23,0),(-.215,.018),(-.18,.034),(-.09,.049),(.03,.044),(.13,.026),(.23,.006),(.23,-.001),(.13,.010),(.03,.017),(-.09,.013),(-.18,-.004),(-.215,-.011)]
    k=.42; g=[(x*k,z*k*.9) for x,z in c]; t=np.radians(f); g=[(.222+(x+.095)*np.cos(t)-z*np.sin(t),.030+z*np.cos(t)+(x+.095)*np.sin(t)) for x,z in g]
    w=(prism(c,*span)+prism(g,*span)).rotate((0,-a,0)).translate((WX,0,WZ))
    e=prism([(4.20,1.10),(4.40,1.05),(4.70,1.08),(4.80,1.29),(4.66,1.285),(4.24,1.215)],.92,.935).translate((-WX,0,-WZ)).rotate((0,-a,0)).translate((WX,0,WZ))
    w+=prism([(-.022,-.004),(.022,-.004),(.010,-.048),(-.010,-.048)],.40,.415).rotate((0,-a,0)).translate((WX,0,WZ))
    # why: the support stands behind the hinge, so that the blade can turn 58 degrees as a brake without touching it
    k=prism([(4.44,.66),(4.64,.66),(4.64,.72),(4.51,1.08),(4.478,1.145),(4.445,1.145)],.416,.431)
    return w+e,k
def windows(c):
    sd=both(prism([(1.42,.715),(1.60,.832),(1.90,.945),(2.25,1.006),(2.58,1.000),(2.80,.955),(2.90,.83),(2.2,.765),(1.7,.735)],.28,1))
    ws=plan([(.9,-.24),(1.10,-.255),(1.30,-.325),(1.55,-.355),(1.86,-.385),(1.92,0),(1.86,.385),(1.55,.355),(1.30,.325),(1.10,.255),(.9,.24)],.5,1.3)
    return sd,ws,plan([(2.96,-.8),(3.10,0),(2.96,.8),(4.7,.8),(4.7,-.8)],.5,1.3)
def lamps():
    """pockets of the main lamps, 0.51 m or more above the road, with three bars of light in each; and the bar across the tail"""
    p=plan([(.12,.50),(.24,.52),(.44,.655),(.74,.775),(.78,.835),(.60,.850),(.36,.760),(.12,.62)],.51,1.)
    l=[plan([(x,y),(x+.17,y+.105),(x+.185,y+.145),(x+.03,y+.05)],.51,1.) for x,y in((.21,.530),(.36,.622),(.52,.705))]
    T=yz([(0,.668),(.43,.656),(.55,.726),(.655,.762),(.772,.706),(.778,.58),(.755,.565),(.750,.688),(.655,.730),(.565,.698),(.445,.628),(0,.640)],4.67,4.9)
    return both(p),both(add(l)),both(T)
def lines():
    """gaps of the doors, of the bonnet and of the rear cover"""
    def ring(p,mk,g=.007):
        q=mf.CrossSection([ccw(p)]); return q-q.offset(-g,mf.JoinType.Miter)
    side=lambda q:M.extrude(q,.9).transform(np.array([[1,0,0,0],[0,0,1,.30],[0,1,0,0]],float))
    top=lambda q:M.extrude(q,1.).translate((0,0,.35))
    d=both(side(ring([(1.38,.66),(1.40,.42),(1.52,.19),(2.52,.19),(2.60,.36),(2.66,.70),(2.90,.83),(2.84,.99),(2.25,1.035),(1.88,.975),(1.58,.855)],0)))
    h=top(ring([(.26,-.36),(.26,.36),(.55,.42),(1.02,.46),(1.10,.30),(1.10,-.30),(1.02,-.46),(.55,-.42)],0))
    return d,h
def trims(w):
    """black parts outside of the skin (right half): splitter, small wings of the nose, sill blade, fins of the diffuser and of the tail, mirror; and the fin in the middle"""
    spl=plan([(.035,0),(.04,.28),(.075,.50),(.16,.70),(.34,.855),(.56,.935),(.56,0)],.100,.115)-w
    can=prism([(.24,.30),(.50,.37),(.50,.385),(.22,.312)],.80,1.0)^plan([(.20,.80),(.30,.98),(.52,1.0),(.52,.80)],0,1)
    sill=plan([(1.40,.90),(1.55,1.0),(3.10,1.0),(3.22,.93),(3.22,.8),(1.40,.8)],.095,.112)-w
    df=add([prism([(3.80,.15),(4.72,.31),(4.74,.17),(3.95,.125)],y,y+.010) for y in(.12,.34,.56,.78)])-w
    fang=add([prism([(4.50,.33),(4.79,.40),(4.80,.56),(4.76,.58),(4.66,.45)],y,y+.012) for y in(.30,.52)])
    mir=(M.sphere(1,40).scale((.075,.095,.042)).translate((1.60,.90,.845))^box(1,1.64,0,2,0,2))+M.hull_points(np.array([(1.60,.86,.83),(1.68,.86,.83),(1.62,.86,.845),(1.56,.60,.655),(1.66,.60,.655),(1.60,.66,.735)]))
    fin=prism([(3.05,1.03),(3.6,1.03),(4.36,1.07),(4.50,.66),(3.3,.75)],-.006,.006)
    return dict(splitter=spl,sill=sill,diffuser=df,fang=fang,mirror=mir),fin
def outer(a=0.,f=20.,parts=True,open_=True):
    """the whole outside as one solid, right half, for the simulation of the air"""
    m=mouths(); w=wells(); s=hull(B,BS)+hull(C,CS); s=s-w-add([m[k] for k in m if open_ or k not in('n','o','s')])
    if parts:
        t,fin=trims(w); g,k=wing(a,f); s=s+add(list(t.values()))+fin+g+k
    return s
def cap(a,b,ra,rb=None,n=28):
    s=lambda c,r:M.sphere(r,n).translate(tuple(c)); return M.batch_hull([s(a,ra),s(b,ra if rb is None else rb)])
HIP=(2.02,.33,.252)
def person(side=1,wheel=True):
    """adult of 1.90 m, seated and leaning back 28 degrees"""
    h=np.array(HIP); u=np.array([np.sin(np.radians(28)),0,np.cos(np.radians(28))]); Y=np.array([0,1,0]); sh=h+.56*u; hd=h+.80*u+[-.015,0,0]; o=[]
    o+=[cap(h+.02*u-.09*Y,h+.02*u+.09*Y,.10),M.batch_hull([M.sphere(.095,28).translate(tuple(h+.05*u+k*.08*Y)) for k in(-1,1)]+[M.sphere(.10,28).translate(tuple(h+.46*u+k*.10*Y)) for k in(-1,1)]),cap(sh-.18*Y,sh+.18*Y,.065),cap(sh,h+.70*u,.055)]
    o+=[M.sphere(1,36).scale((.095,.077,.118)).rotate((0,8,0)).translate(tuple(hd))]
    for k in(-1,1):
        hip=h+k*.09*Y; kn=np.array([1.57,h[1]+k*.10,.47]); an=np.array([1.215,h[1]+k*.085,.215]); o+=[cap(hip,kn,.075,.055),cap(kn,an,.055,.04),cap(an+[.02,0,-.04],an+[-.075,0,.13],.036,.028)]
        s=sh+k*.215*Y; el=np.array([2.03,h[1]+k*.25,.53]); w=np.array([1.80,h[1]+k*.15,.655]) if wheel else np.array([1.78,h[1]+k*.10,.50]); o+=[cap(s,el,.05,.04),cap(el,w,.038,.03),cap(w,w+[-.05,0,.02],.034,.03)]
    m=add(o); return m if side>0 else flip(m)
def seat(side=1):
    h=np.array(HIP); u=np.array([np.sin(np.radians(28)),0,np.cos(np.radians(28))]); n=np.array([u[2],0,-u[0]])
    b=lambda q,w,t:[tuple(np.array(q)+[0,k*w,0]+d) for k in(-1,1) for d in(np.zeros(3),t)]
    P=lambda l:M.hull_points(np.array(l,float))
    back=P(b(h+.0*u+.115*n,.20,n*.03)+b(h+.56*u+.115*n,.235,n*.03)); head=P(b(h+.62*u+.10*n,.10,n*.05)+b(h+.88*u+.075*n,.07,n*.05))
    base=P(b((1.62,h[1],.275),.20,np.array([0,0,-.04]))+b((2.05,h[1],.153),.20,np.array([0,0,-.02])))
    wing=add([P([tuple(np.array(q)+[0,k*(.205+dy),0]) for q in(h+.05*u+.115*n,h+.05*u-.05*n,h+.56*u+.115*n,h+.50*u-.02*n) for dy in(0,.022)]) for k in(-1,1)])
    m=back+head+base+wing; return m if side>0 else flip(m)
if __name__=='__main__':
    b=hull(B,BS); c=hull(C,CS); print(b.volume(),c.volume(),b.num_tri())
