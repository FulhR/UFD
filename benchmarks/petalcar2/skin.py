"""Surfaces of the second body as closed STL files in mm for the drawing: x to the right, y backwards from X=2.4 m, z up."""
import sys; from .body import *
Y0=2.4
def put(m,name,at=(0,0,0)):
    q=m.simplify(.00015) if hasattr(m,'simplify') else m; t=tm(q); v=t.vertices-np.array(at); t=trimesh.Trimesh(np.c_[v[:,1],v[:,0]-(0 if any(at) else Y0),v[:,2]]*1000,t.faces[:,::-1],process=False)
    t.export(name); print(name.split('/')[-1],len(t.faces),t.is_watertight,t.bounds.round(0).tolist(),'%.1f dm3'%(abs(t.volume)/1e6),len(q.decompose()))
CUT=prism([(.92,.60),(1.08,.80),(1.9,1.2),(3.2,1.2),(3.52,.70),(3.46,.665),(2.3,.672),(1.7,.650),(1.10,.53),(.97,.49)],-1,1)
CUTG=prism([(.926,.604),(1.084,.804),(1.9,1.2),(3.194,1.2),(3.512,.704),(3.455,.670),(2.3,.677),(1.7,.655),(1.10,.535),(.977,.496)],-1,1)
def skins(out,t=.016):
    f,s=solid(); fi,si=solid(-t); a=arches(); q=fins(); br=bridges(); sw=sweep()+turret(.006)
    hol=aero(.625,.79,.292,.100,.0,.70)+aero(3.385,.83,.292,.100,.0,.70)
    wells=a+both(M()) if 0 else a
    flapgap=M.cube((.29,.262,.2)).translate((1.180,.326,.19))+M.cube((.30,.314,.2)).translate((3.957,.233,.19))
    sideshell=(s-si)-arches(False)-sw-cuts(); bridge=(br-hol)-flapgap-arches(False)-sweep()
    room=both(cyl(.075,.15,.70,XF,ZC)+cyl(.075,.15,.70,XR,ZC))            # arms and shafts pass here
    painted=(f-fi-CUT)+both(sideshell+(bridge-si-fi-M.cube((1.2,.6,.5)).translate((.45,.57,.1)))); painted=painted-both(hol^M.cube((9,.45,2)).translate((-1,.12,0)))-both(M.cube((.27,.2,.095)).translate((XF-.135,.12,.2445))+M.cube((.27,.2,.095)).translate((XR-.135,.12,.2445))+M.cube((.27,.14,.095)).translate((XR-.135,.52,.2445))+cyl(.024,0,.05,0,0).rotate((0,0,0)).translate((.936,.25,.408))+cyl(.024,.18,.36,.945,.408))
    tail=M.cube((.1,3,2)).translate((4.925,-1.5,0))
    trim=both(q['splitter']+q['canard']+(q['sill']-a)+q['end']+q['floor']+q['side']+q['lip'])-f-both(s-a)+(q['dorsal']-f)+(painted^tail)+both((s-a-sw)^M.cube((.035,3,2)).translate((4.905,0,0)))+(f^M.cube((.035,3,2)).translate((4.905,-1.5,0)))
    lin=(loft(SID,False,SCROWN,-.0105)-loft(SID,False,SCROWN,-.020))^(prism([(1.28,.54),(1.40,.34),(1.70,.185),(3.12,.07),(3.31,.12),(3.25,.35),(2.6,.38),(1.75,.42)],.80,1.0))
    slot=M.cube((.42,.19,.010)).translate((.68,.66,.0)); mouth=prism([(2.64,.508),(3.29,.588),(3.33,.665),(3.315,.668),(3.27,.600),(2.64,.520)],.637,.763)
    trim=trim+both(((lin+mouth)-a)-br)
    bulk=(s-si if 0 else s)^(M.cube((.008,1,1)).translate((1.236,.4,0))+M.cube((.008,1,1)).translate((3.262,.4,0)))
    trim=trim+both(bulk-a)
    painted=painted-tail-trim
    trim=trim-both(arches(False)+sw)
    put(max(cover().decompose(),key=lambda p:p.volume()),out+'/front_cover.stl',(XF,KP,0))
    big=lambda m,v:M.batch_boolean([p for p in m.decompose() if p.volume()>v],mf.OpType.Add)
    print('loose bits',[round(p.volume()*1e6) for p in painted.decompose()][:8]); painted=big(painted,2e-4); trim=big(trim,4e-6)
    put(painted,out+'/skin_upper.stl'); put(trim,out+'/skin_lower.stl'); put(big((f-solid(-.008)[0])^CUTG,1e-5),out+'/skin_glass.stl')
    l,b=lights(); out_=lambda m:m-f-both(s-a)-trim
    put(big(both(l-loft(SID,False,SCROWN,.0004)),1e-7),out+'/light_front.stl'); put(big(both(b-(trim)),1e-7),out+'/light_tail.stl')
    # tie rod from (.183,.082) to (.645,.128) behind the axle, in the frame of the rack
    a=aero(-.018,.055,0,.36,.215,.435).rotate((0,0,-np.degrees(np.arctan2(.046,.462)))).translate((.082,.183,0)); put(both(a),out+'/tie_fairing.stl',(1e-9,0,0))
    put(both(boot()),out+'/boot.stl')
    put(max(web().decompose(),key=lambda p:p.volume()) if 0 else web(),out+'/web.stl',(XF,KP,0))
    w=wing(CRUISE); put(w,out+'/wing.stl',(PIV[0],0,PIV[1]))
    return painted,trim
if __name__=='__main__': skins(sys.argv[1])
