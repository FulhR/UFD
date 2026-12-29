"""voxel map of what a bar may not touch; y>=0 half; 10 mm"""
from skin import *
import shapely, shapely.geometry as G, scipy.ndimage as nd
H=.010; X0,X1,Y1,Z0,Z1=.60,4.30,.96,.08,1.22
xs=np.arange(X0,X1+1e-9,H); ys=np.arange(-.10,Y1+1e-9,H); zs=np.arange(Z0,Z1+1e-9,H)
def vox(m):
    out=np.zeros((len(xs),len(ys),len(zs)),bool); b=m.bounding_box(); XX,YY=np.meshgrid(xs,ys,indexing='ij')
    for k,z in enumerate(zs):
        if not b[2]<=z<=b[5]: continue
        P=[p for p in m.slice(float(z)).to_polygons()]
        if not P: continue
        a=np.zeros(XX.shape,bool)
        for p in P:                                   # even-odd
            q=G.Polygon(p); a^=shapely.contains_xy(q if q.is_valid else q.buffer(0),XX,YY)
        out[:,:,k]=a
    return out
def rail(x): return np.interp(x,[1.22,1.55,1.88,2.39,2.68],[.585,.775,.955,.978,.985])
def build():
    w=wells(); o={}
    o['person']=vox(both(person())); o['seat']=vox(both(seat())); o['battery']=vox(BAT); o['tyres']=vox(both(w)); o['duct']=vox(both(duct())); m=mouths(); o['tunnels']=vox(both(m['d']))
    o['front motors']=vox(cyl(.125,-.20,.20,XF,.322)); o['rear motor']=vox(cyl(.200,-.115,.115,XR,.342)); o['shafts']=vox(cyl(.045,-.8,.8,XF,.322)+cyl(.045,-.8,.8,XR,.342))
    o['steering']=vox(both(cap((1.14,.33,.45),(1.80,.33,.655),.03)+cyl(.18,-.02,.02,0,0).rotate((0,0,-90)).translate((1.80,.325,.655)))+box(1.0,1.14,-.40,.40,.395,.485)); o['inverter']=vox(box(3.04,3.26,-.2,.2,.205,.287))
    o['gas pipes']=vox(both(cap((2.923,.395,.268),(3.04,.395,.25),.035)+cap((3.04,.395,.25),(3.30,.33,.215),.035)+cap((3.30,.33,.215),(3.96,.33,.245),.035)+cap((3.96,.33,.245),(4.05,.33,.12),.035)))
    XX,YY,ZZ=np.meshgrid(xs,ys,zs,indexing='ij'); top=rail(XX)-.026
    # cabin: nobody wants a bar in front of the eyes or across the door
    o['cabin']=(XX>1.44)&(XX<2.41)&(ZZ>.155)&(ZZ<top)&(YY<.53)&(YY>.03); o['cabin']|=(XX>1.60)&(XX<2.41)&(ZZ>.40)&(ZZ<top)
    o['door']=(XX>1.50)&(XX<2.60)&(ZZ>.455)&(ZZ<top)&(YY>.42)
    o['glass']=(XX>1.24)&(XX<1.90)&(ZZ>rail(XX)-.02)&(YY<.33)
    o['legs']=(XX>1.10)&(XX<1.62)&(ZZ>.155)&(ZZ<.56)&(YY>.17)&(YY<.47)
    o['core']=(XX>1.37)&(XX<2.96)&(YY>.655)&(ZZ>.10)&(ZZ<.45); o['openings']=vox(both(add([m[k] for k in 'os'])))
    ins=vox(hull(B,BS,t=-.014)+hull(C,CS,t=-.014)); o['outside']=~ins
    return o
if __name__=='__main__':
    o=build(); a=np.zeros_like(o['cabin'])
    for k,v in o.items(): print(k,int(v.sum())); a|=v
    # edt from the mirrored half too
    d=nd.distance_transform_edt(~a)*H; np.savez_compressed('/tmp/car/free.npz',d=d.astype(np.float32),xs=xs,ys=ys,zs=zs,**{k.replace(' ','_'):v for k,v in o.items()}); print(d.max())
