"""The second body: creased surfaces drawn as lofts, front wheels in the open so that they can turn, and a rear wing in two halves.
Metres; x backwards from the nose, y to the right, z up from the road. Solids are joined and cut exactly with manifold3d."""
import numpy as np,trimesh,manifold3d as mf
from scipy.interpolate import PchipInterpolator as PI
XF,XR,YT,RT,HF,HR=.85,3.65,.73,.30,.0975,.1225
ZC=RT-.008;KP=.70                       # wheel centre; the axis that the front wheel turns about
LOCK=(40.,30.3)                         # degrees, inner and outer front wheel
M=mf.Manifold
def man(v,f):
    m=trimesh.Trimesh(v,f,process=True); m.fix_normals()
    q=M(mf.Mesh(m.vertices.astype(np.float32),m.faces.astype(np.uint32))); assert q.status()==mf.Error.NoError,q.status(); return q
def offset(p,t):
    """move every side of a closed polygon out by t"""
    if not t: return p
    e=np.roll(p,-1,0)-p; n=np.c_[e[:,1],-e[:,0]]; n/=np.linalg.norm(n,axis=1)[:,None]+1e-12
    a=np.sum(p[:,0]*np.roll(p[:,1],-1)-np.roll(p[:,0],-1)*p[:,1]); n*=np.sign(a)
    q=np.roll(n,1,0); k=1+np.sum(n*q,1); return p+t*(n+q)/np.maximum(k,.35)[:,None]
def loft(st,mirror=False,crown=(),t=0.,dx=.025,sub=4,ends=0.):
    """st: rows x,(y,z)...; every column is one crease line along the car. crown: bulge of each side in m"""
    st=np.array(st,float); s=PI(st[:,0],st[:,1:]); xs=np.unique(np.r_[np.arange(st[0,0],st[-1,0],dx),st[:,0]]); rings=[]
    for x in xs:
        p=s(x).reshape(-1,2)
        if mirror: p=np.r_[p,(p*[-1,1])[::-1]]; p=p[[i for i in range(len(p)) if i==0 or np.hypot(*(p[i]-p[i-1]))>1e-9]]; p=p[:-1] if np.hypot(*(p[0]-p[-1]))<1e-9 else p
        n=len(p); c=list(crown)+[0]*n; k0=(n+1)//2
        o=[]
        for i in range(n):
            a,b=p[i],p[(i+1)%n]; e=b-a; L=np.hypot(*e); w=np.array([e[1],-e[0]])/(L+1e-12); j=i if (not mirror or i<k0-0) else n-1-i
            h=c[j]*min(1,L/.2)
            for u in np.arange(sub)/sub: o.append(a+u*e+w*h*4*u*(1-u))
        o=np.array(o); area=np.sum(o[:,0]*np.roll(o[:,1],-1)-np.roll(o[:,0],-1)*o[:,1]); o=o if area>0 else o[::-1]
        rings.append(offset(o,t))
    xs=xs.copy(); xs[0]-=t if t<0 and 0 else t*(1 if t>0 else 1); xs[-1]+=t
    n=len(rings[0]); V=[];F=[]
    for x,r in zip(xs,rings): V+=[(x,a,b) for a,b in r]
    for i in range(len(xs)-1):
        for j in range(n):
            a,b,c,d=i*n+j,i*n+(j+1)%n,(i+1)*n+j,(i+1)*n+(j+1)%n; F+=[(a,b,c),(b,d,c)]
    for i,rev in((0,1),(len(xs)-1,0)):
        t_=mf.triangulate([rings[i].astype(np.float64)],1e-9); F+=[tuple(i*n+q for q in(w[::-1] if rev else w)) for w in np.asarray(t_)]
    return man(np.array(V),np.array(F))
def prism(poly,y0,y1,axis='y'):
    """polygon in x,z pushed along y"""
    p=np.array(poly,float); p=p if np.sum(p[:,0]*np.roll(p[:,1],-1)-np.roll(p[:,0],-1)*p[:,1])>0 else p[::-1]; c=mf.CrossSection([p]); q=M.extrude(c,y1-y0)      # x,z,push
    return q.transform(np.array([[1,0,0,0],[0,0,-1 if 0 else 1,y0],[0,1,0,0]],float)) if axis=='y' else q.translate((0,0,y0))
def alongx(poly,x0,x1):
    p=np.array(poly,float); p=p if np.sum(p[:,0]*np.roll(p[:,1],-1)-np.roll(p[:,0],-1)*p[:,1])>0 else p[::-1]
    return M.extrude(mf.CrossSection([p]),x1-x0).transform(np.array([[0,0,1,x0],[1,0,0,0],[0,1,0,0]],float))
def flip(m): return m.mirror((0,1,0))
def both(m): return m+flip(m)
def cyl(r,y0,y1,x,z,n=96): return M.cylinder(y1-y0,r,r,n).rotate((-90,0,0)).translate((x,y0,z))
# --- the lines of the body ---------------------------------------------------------------------------------------------------
# fuselage, half: floor centre, floor edge, lower crease, belt, roof edge, roof centre
FUS=[(-.10,0,.170,.035,.172,.055,.184,.062,.200,.03,.212,0,.216),
 (.05,0,.116,.095,.116,.137,.170,.148,.226,.075,.268,0,.277),
 (.25,0,.112,.13,.112,.18,.18,.195,.27,.10,.35,0,.362),
 (.65,0,.120,.175,.120,.225,.22,.245,.37,.15,.475,0,.49),
 (1.10,0,.13,.21,.13,.275,.25,.295,.52,.165,.665,0,.685),
 (1.70,0,.13,.24,.13,.345,.30,.36,.64,.19,.945,0,.97),
 (2.30,0,.13,.25,.13,.352,.30,.378,.66,.20,1.078,0,1.108),
 (3.05,0,.13,.25,.13,.348,.30,.368,.67,.185,1.075,0,1.105),
 (3.50,0,.13,.215,.13,.285,.30,.292,.64,.128,.985,0,1.013),
 (3.90,0,.136,.165,.136,.210,.31,.215,.58,.080,.830,0,.855),
 (4.45,0,.175,.080,.175,.108,.335,.110,.50,.032,.635,0,.655),
 (5.00,0,.262,.004,.262,.006,.36,.006,.42,.004,.462,0,.468)]
FCROWN=(0,.004,.012,.018,.006)
# side body: inner floor, outer floor, sill edge, shoulder, ridge, inner shoulder
SID=[(.06,.655,.160,.700,.160,.712,.180,.705,.205,.675,.218,.65,.205),
 (.24,.600,.090,.775,.090,.800,.185,.780,.320,.710,.366,.603,.320),
 (.46,.572,.062,.832,.062,.852,.20,.834,.445,.742,.522,.578,.44),
 (.85,.567,.050,.836,.050,.852,.22,.843,.655,.752,.735,.578,.65),
 (1.25,.562,.052,.840,.050,.858,.19,.836,.575,.745,.635,.575,.52),
 (1.90,.57,.055,.862,.05,.892,.165,.825,.42,.735,.475,.585,.40),
 (2.60,.57,.055,.864,.05,.894,.18,.830,.455,.75,.525,.585,.43),
 (3.20,.56,.055,.862,.055,.880,.22,.868,.59,.775,.68,.58,.55),
 (3.65,.55,.055,.858,.055,.874,.24,.866,.675,.780,.765,.565,.63),
 (4.20,.54,.085,.800,.085,.822,.27,.806,.610,.725,.700,.556,.59),
 (4.70,.575,.165,.690,.165,.714,.33,.702,.505,.655,.580,.585,.51),
 (4.98,.618,.225,.640,.225,.650,.33,.646,.420,.634,.455,.618,.425)]
SCROWN=(0,0,.006,.012,.010,0)
def aero(x0,ch,z,th,y0,y1,camber=0.,n=24):
    u=(1-np.cos(np.linspace(0,np.pi,n)))/2; h=th*ch*5*(.2969*np.sqrt(u)-.126*u-.3516*u**2+.2843*u**3-.1036*u**4); c=camber*ch*4*u*(1-u)
    return prism(np.r_[np.c_[x0+ch*u,z+c+h],np.c_[x0+ch*u,z+c-h][-2:0:-1]],y0,y1)
WX,WZ,WC,WY0,WY1=4.50,1.03,.46,.020,.720          # leading edge, height, chord and ends of each half of the wing
CRUISE=-5.
PUSH=11.
PIV=(WX+.10,WZ)
def wing(angle=0.,y0=WY0,y1=WY1):
    """one half; low side curved more, so that it pushes down. angle raises the trailing edge"""
    return aero(WX,WC,WZ,.12,y0,y1,-.045).translate((-PIV[0],0,-PIV[1])).rotate((0,-angle,0)).translate((PIV[0],0,PIV[1]))
def tyre(xc,h,grow=0.,dz=0.,turn=0.,y=YT,kp=KP):
    return cyl(RT+grow,y-h-grow,y+h+grow,xc,ZC+dz).translate((-xc,-kp,0)).rotate((0,0,turn)).translate((xc,kp,0))
def sweep(grow=.014,bump=.055):
    """everything that a front tyre reaches between both locks, moving up and down"""
    q=[]
    for dz in(-.03,0,bump): q+=[tyre(XF,HF,grow,dz,a) for a in np.linspace(-LOCK[0],LOCK[0],17)]
    return M.batch_boolean(q,mf.OpType.Add).hull()
def bridges(flap=False):
    f=aero(.60,.84 if not flap else .60,.292,.125,.10,.62); r=aero(3.36,.88,.292,.125,.10,.62); r=(r-M.cube((.4,.312,.3)).translate((3.957,.234,.14))) if flap else r; return f+r
def flapopen(a=38.,front=True):
    q=lambda c,y0,y1:prism([(0,0),(c,.004),(c,-.002),(.45*c,-.018),(0,-.014)],y0,y1).rotate((0,-a,0))
    return q(.27,.330,.584).translate((1.185,0,.292)) if front else q(.28,.236,.544).translate((3.962,0,.292))
TR=.368                                 # the front cover is cut round the axis of the steering and turns with the wheel
def rim_open(xc,y,dz=(0,)): return M.batch_boolean([cyl(.317,y,1.2,xc,ZC+d) for d in dz],mf.OpType.Add)
def arches(front=True):
    """room of the tyres. The cover over the front wheel turns and moves with it, so its room is tight"""
    a=(tyre(XF,HF,.014)+tyre(XF,HF,.014,.055)).hull()+rim_open(XF,.79,(0,.055)).hull(); b=(tyre(XR,HR,.016)+tyre(XR,HR,.016,.055)).hull()+rim_open(XR,.80,(0,.055)).hull()
    return a+b if front else b
def turret(t=0.): return M.cylinder(1.2,TR+t,TR+t,120).translate((XF,KP,-.1))
def slot(t=0.): return M.cube((.90,.32,.235)).translate((XF-.45,.36,.187))+M.cube((.45,.40,.130)).translate((XF,.36,.227))          # the arms, the bridge and the tie rod pass here when the cover turns
def cover(t=.016):
    """front wheel cover: turns with the wheel on a ring over the bridge, and does not move up and down"""
    s=loft(SID,False,SCROWN); shell=(s-loft(SID,False,SCROWN,-t))^turret(-.004)
    inner=M.cylinder(.55,.32,.32,96).translate((XF,KP,.06)) 
    lid=(s^turret(-.004)^M.cube((1,.012,.30)).translate((XF-.5,KP-.115-.0,.356)))
    return (shell-slot())-arches()
def boot(t=.003):
    """stretch sleeve between the bridge and the turning cover; drawn with the wheels straight"""
    f=lambda g:aero(.60+g,.84-2.4*g,.292,.125-1.6*g,.395,.585); return f(0)-f(t)
def web(t=.003):
    """stretch sheet that closes the opening of the cover around the bridge and the tie rod; it turns with the cover"""
    s=loft(SID,False,SCROWN); return ((s-loft(SID,False,SCROWN,-t))^turret(-.006)^slot()^M.cube((2,.33,2)).translate((0,.33,0)))-bridges()-cyl(.030,.4,.66,.975,.408)-arches()
def tl(m): return m
def fins():
    dorsal=prism([(3.30,1.0),(4.45,1.050),(4.93,1.095),(4.97,1.095),(4.92,.55),(4.2,.70)],-.007,.007)
    end=prism([(4.28,.58),(4.49,1.10),(4.98,1.12),(4.94,.92),(4.80,.50)],.722,.732)
    blade=prism([(.10,.0935),(.13,.098),(.34,.101),(.56,.100),(.60,.097),(.34,.089),(.13,.0905)],0,.84)^loft([(.09,0,.0,.62,.0,.62,.3,0,.3),(.13,0,0,.735,0,.735,.3,0,.3),(.26,0,0,.800,0,.800,.3,0,.3),(.62,0,0,.845,0,.86,.3,0,.3)],True)
    canard=prism([(.24,.262),(.47,.300),(.47,.294),(.24,.256)],.75,.868)
    sill=prism([(1.30,.045),(3.20,.045),(3.20,.055),(1.30,.055)],.60,.905)
    canard=canard+prism([(.31,.372),(.475,.410),(.475,.404),(.31,.366)],.74,.862)
    end=(end-prism([(4.72,.99),(4.80,.80),(4.88,.80),(4.90,.99)],.7,.9))+prism([(4.51,1.095),(4.98,1.12),(4.98,1.112),(4.51,1.087)],.712,.752)
    floor=M(); keel=M()
    for y in(.60,.66): keel+=prism([(4.25,.150),(4.60,.26),(4.95,.30),(5.0,.175),(4.88,.120),(4.50,.090)],y-.004,y+.004)
    q=np.array([(1.40,.375),(1.62,.225),(2.85,.112),(3.18,.105),(3.10,.135),(1.95,.262)])
    side=prism(q,.80,.945)^loft(SID,False,SCROWN,.022)
    lip=prism([(2.74,.612),(3.32,.728),(3.32,.718),(2.80,.606)],.625,.765)
    return dict(dorsal=dorsal,end=end,splitter=blade,canard=canard,sill=sill,floor=floor+keel,side=side,lip=lip)
def cuts():
    """hollows of the skin: a long wedge in the side, the mouth in front of the rear wheel, slots over the front wheel"""
    a=prism([(1.30,.52),(1.42,.36),(1.70,.205),(3.10,.09),(3.28,.13),(3.22,.33),(2.6,.36),(1.75,.40)],.78,1.0)-loft(SID,False,SCROWN,-.011)
    b=prism([(2.66,.520),(3.27,.600),(3.31,.660),(2.66,.600)],.645,.755); c=M()
    return a+b+c
def slash(x,z,dx,dz,w,y0,y1): return prism([(x,z),(x+dx,z+dz),(x+dx+.5*w,z+dz-.2*w),(x+w,z-w*.7)],y0,y1)
def lights():
    """claws: three slanted strips on each front fender, and three on each tail"""
    s=loft(SID,False,SCROWN,.004)-loft(SID,False,SCROWN,-.004); q=M()
    for i in range(3):
        z=.232+.062*i; c=np.array([(.615,z-.012),(.70,z-.006),(.90,z+.075),(.90,z+.063),(.71,z-.030),(.625,z-.030)]); q+=alongx(c,.1,.66-.05*i)
    back=M()
    for i in range(3): back+=prism([(4.60+.05*i,.300+.062*i),(4.97,.335+.050*i),(4.97,.321+.050*i),(4.62+.05*i,.280+.062*i)],.62,.80)
    side=loft(SID,False,SCROWN,.004)-loft(SID,False,SCROWN,-.004)
    edge=prism([(4.978,1.11),(4.940,.92),(4.803,.51),(4.811,.51),(4.952,.92),(4.990,1.11)],.722,.732)
    return (s^q)-arches(),((side^back)-prism([(4.7,0),(5.1,0),(5.1,2),(4.7,2)],.0,.625))+edge
def solid(t=0.):
    return loft(FUS,True,FCROWN,t),loft(SID,False,SCROWN,t)
def outer(open_=False,angle=None):
    """closed body for the air simulation, both sides"""
    f,s=solid(); q=fins(); side=(s-arches()-cuts())+q['end']+q['canard']+q['floor']+q['side']+q['lip']-arches(); b=f+both((side+bridges(open_))-arches())+q['dorsal']+both(q['splitter'])+both(q['sill']-arches())
    a=(PUSH if open_ else CRUISE) if angle is None else angle
    b=b+both(wing(a,-.001 if 0 else .0,WY1+.003))
    if open_: b=b+both(flapopen()+flapopen(front=False))
    return b
def tm(m,scale=1.):
    o=m.to_mesh(); return trimesh.Trimesh(np.asarray(o.vert_properties)[:,:3]*scale,np.asarray(o.tri_verts),process=False)
if __name__=='__main__':
    import time
    t=time.time(); b=outer(); m=tm(b); print(b.status(),b.num_tri(),'watertight',m.is_watertight,m.bounds.round(3).tolist(),'pieces',len(b.decompose()),[round(q.volume(),4) for q in b.decompose()][:6],'%.1f s'%(time.time()-t)); m.export('out/closed.stl')
