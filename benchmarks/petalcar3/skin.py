"""Surfaces of the third body as closed STL files in mm for the drawing: x to the right, y backwards from X=2.4 m, z up."""
import sys; from .body import *
Y0=2.4; T=.012
def put(m,name,at=(0,0,0),tol=.00025):
    m=big(m,1e-7); q=m.simplify(tol); t=tm(q); v=t.vertices-np.array(at); t=trimesh.Trimesh(np.c_[v[:,1],v[:,0]-(0 if any(at) else Y0),v[:,2]]*1000,t.faces[:,::-1],process=False)
    t.export(name); print(name.split('/')[-1],len(t.faces),t.is_watertight,t.bounds.round(0).tolist(),'%.2f dm3'%(abs(t.volume)/1e6),len(q.decompose()))
def big(m,v): return add([p for p in m.decompose() if p.volume()>v])
from .crash import NODES,TUBES
def hoops(r=.025):
    P=NODES; f=lambda q:(q[0],-q[1],q[2]); return add([both(cap(P[a],P[b],r)) for a,b in TUBES]+[cap(P[n],f(P[n]),r) for n in 'hk'])
BAT=box(2.461,2.923,-.465,.465,.132,.439)          # box of the wound battery: 0.462 x 0.93 x 0.307 m
def cells():
    """460 six-sided cells in two floors, 37.6 mm across flats, 23 columns and 10 rows, with the gas way between the floors"""
    h=M.cylinder(.136,.0188/np.cos(np.pi/6),quality=6).rotate((0,0,30)); o=[]
    for z in(.140,.291):
        for i in range(23):
            for j in range(10): o.append(h.translate((2.692+(j-4.75+.5*(i%2))*.040,-.0+(i-11)*.0346-.03,z)))
    return add(o)
def cell(w):
    """rigid cell of the people and of the battery: floor, box sills, bulkheads, fire wall, tunnel, beams to the rear axle"""
    f=plan([(1.07,-.46),(1.07,.46),(1.42,.50),(1.55,.64),(2.96,.64),(2.96,-.64),(1.55,-.64),(1.42,-.50)],.103,.128)
    s=box(1.42,2.96,.56,.64,.128,.42)-box(1.424,2.93,.564,.636,.132,.416); s+=box(1.07,1.36,.470,.484,.128,.50)
    b=box(1.07,1.085,-.482,.482,.128,.52)+box(2.93,2.96,-.60,.60,.128,.56)+box(1.95,1.965,-.12,.12,.128,.20)
    fw=prism([(2.425,.128),(2.455,.128),(2.455,.585),(2.655,.985),(2.628,.985),(2.425,.60)],-.56,.56)
    rail=both(box(2.96,3.98,.42,.47,.40,.455)+box(2.96,3.45,.42,.47,.128,.17))
    m=f+both(s)+b+fw+rail; m=m-both(cyl(.034,.10,.56,0,0).rotate((0,0,-90)).translate((.9,.33,.450))+box(1.0,1.14,.40,.56,.395,.485)+cyl(.050,.0,.3,0,0).rotate((0,0,-90)).translate((2.8,.395,.268)))
    return big((m-both(w)-hoops(.0252))^(hull(B,BS,t=-.016)+hull(C,CS,t=-.016)),2e-5)
def core(w): return big((box(1.38,2.95,.642,.98,.13,.42)-w)^hull(B,BS,t=-.018),1e-4)
def doors():
    """solid column of the right door, a little wider than its opening line"""
    p=[(1.38,.66),(1.40,.42),(1.52,.19),(2.52,.19),(2.60,.36),(2.66,.70),(2.90,.83),(2.84,.99),(2.25,1.035),(1.88,.975),(1.58,.855)]
    f=lambda g:M.extrude(mf.CrossSection([ccw(p)]).offset(g,mf.JoinType.Miter),.9).transform(np.array([[1,0,0,0],[0,0,1,.30],[0,1,0,0]],float)); return f(-.002),f(.002)
HINGE=(1.415,.915)
def skins(out):
    w=wells(); m=mouths(); O=hull(B,BS)+hull(C,CS); I=hull(B,BS,t=-T)+hull(C,CS,t=-T); I4=hull(B,BS,t=-.004); c=hull(C,CS); sd,ws,rr=windows(c)
    cut=both(add([m[k] for k in m])); LP,LB,T0=lamps(); d,dl=doors(); _,hl=lines(); B8=hull(B,BS,t=-.008)
    room=both(w)+cyl(.075,-.80,.80,XF,RF-.008)+cyl(.085,-.80,.80,XR,RR-.008)
    slot=both(box(4.425,4.655,.411,.436,.60,.80)); shell=O-I-cut-room-slot-both(box(3.98,4.13,.285,.375,.05,.30))                                    # one skin, 12 mm of sandwich
    trims_,fin=trims(w); tr=both(add([v for k,v in trims_.items() if k!='mirror']))+fin
    nb=lambda *n:both(add([m[q] for q in n])); sh=lambda c,t,u:(O^c)^(hull(B,BS,t=-t)-hull(B,BS,t=-u))
    # why: the shutters of the nose are drawn shut, as in cruise; they open to cool and to press the nose down
    ducts=sh(nb('v'),.05,.056)+sh(nb('t'),.030,.036); ducts=ducts-both(d+box(1.38,2.96,.6,1,.1,.425))+(sh(nb('n','o','s'),.012,.018)-both(d)); ducts=ducts-room
    liner=both(((wells(.004)-w)^hull(B,BS,t=-.012))-box(XF-.12,XF+.18,0,.85,.22,.49)-box(XR-.12,XR+.12,0,.85,.25,.45)-d); ducts=ducts+liner
    g,k=wing(0,0); posts=both(k)
    low=both(box(-.1,4.8,0,1.2,0,.150)+prism([(1.36,.1),(1.40,.21),(1.62,.30),(2.40,.33),(2.66,.42),(2.66,.1)],.5,1.2))
    rp=box(4.35,4.8,-1,1,0,.42)+both(yz([(0,.2),(.80,.2),(.84,.53),(.745,.56),(.738,.672),(.655,.712),(.568,.682),(.452,.612),(0,.624)],4.60,4.9)); cov=(c^rr)-hull(B,BS)
    black=low+rp+cov
    lp=(O-B8)^LP; tl=(O-B8)^T0
    door=(shell^d); glass=door^sd; body=shell-both(dl)-(LP-B8)-(T0-B8)-(hl-I4)
    beam=box(1.47,2.62,.775,.815,.46,.54)^hull(B,BS,t=-.016)
    dskin=(door-sd-low)+beam; dlow=door^low
    screen=body^ws; body=body-ws
    paint=big(body-black,1e-5); carbon=big((body^black)+(tr-O)+ducts,4e-6)-hoops(.028)-both(box(3.98,4.13,.285,.375,.05,.30))
    paint=paint-hoops(.028)
    put(paint,out+'/skin_upper.stl'); put(carbon-paint,out+'/skin_lower.stl'); put(screen,out+'/windscreen.stl')
    H=(HINGE[0],HINGE[1],0); mir=(trims_['mirror']-O)
    put(dskin,out+'/door.stl',H); put(dlow+mir,out+'/door_trim.stl',H); put(glass-dskin,out+'/door_glass.stl',H)
    put((LB^LP^O)-B8,out+'/light_front.stl'); put(((LP-LB)^O)-B8,out+'/light_dark.stl'); put(tl,out+'/light_tail.stl')
    t=trimesh.util.concatenate([tm(q) for q in cells().decompose()]); v=t.vertices; trimesh.Trimesh(np.c_[v[:,1],v[:,0]-Y0,v[:,2]]*1000,t.faces[:,::-1],process=False).export(out+'/battery_cells.stl'); put(cell(w),out+'/cell.stl'); put(hoops(),out+'/hoops.stl',tol=.0006); put(core(w),out+'/core.stl'); put(seat(),out+'/seat.stl',tol=.0006)
    main,_=wing(0,0); put(main,out+'/wing.stl',(WX,0,WZ)); put(posts,out+'/wing_post.stl',(WX,0,WZ)) 
if __name__=='__main__': skins(sys.argv[1])
