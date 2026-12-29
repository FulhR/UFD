"""python -m benchmarks.petalcar3.sim FOLDER NAME ANGLE FLAP [open] [bare]: writes the case of half a car for OpenFOAM v2412 in FOLDER/NAME.
open: shutters open. bare: without wing and trims"""
import sys,os
from .body import *
from ..petalcar import cfd
import shapely.ops,shapely.geometry as G
def write(name,b,iters=300,lev=(4,5)):
    b=b^M.cube((8,3,3)).translate((-1,-.05,.0)); b=add([q for q in b.decompose() if q.volume()>1e-4]); m=tm(b); m.export(f'{name}.stl'); W=[]
    for i,(x,y,r,h) in enumerate(((XF,YF,RF,HF),(XR,YR,RR,HR))):
        z=r-.008; c=cyl(r,y-h,y+h,x,z)-cyl(r-.095,y+h-.02,y+h+1,x,z); n=f'{name}_{"wf" if i==0 else "wr"}.stl'; tm(c).export(n); W.append((n,x,z,r))
    q=np.asarray(m.triangles)[:,:,1:]; P=[G.Polygon(t) for t in q]; P=[t for t in P if t.is_valid and t.area>1e-9]+[G.box(YF-HF,0,YF+HF,.65)]
    A=2*shapely.ops.unary_union(P).intersection(G.box(0,0,2,2)).area
    cfd.case(name,[f'{name}.stl'],W,iters=iters,np_=4,lev=lev,x0=-.06,x1=4.76,Href=1.32,yw=1.); open(name+'/A','w').write(str(A)); print(name,'A',A,m.is_watertight,len(m.faces),len(b.decompose()))
if __name__=='__main__':
    os.chdir(sys.argv.pop(1)); write(sys.argv[1],outer(float(sys.argv[2]),float(sys.argv[3]),'bare' not in sys.argv,'open' in sys.argv))
