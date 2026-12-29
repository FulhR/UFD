"""python -m benchmarks.petalcar2.sim FOLDER NAME closed|open|fast|fastopen... writes the cases for OpenFOAM v2412. "fast" is a coarser mesh. With --read after the names it reads the results."""
import os,sys
from .body import *
from ..petalcar import cfd
def write(name,b,iters=260,lev=(4,5)):
    b=b^M.cube((8,3,3)).translate((-1,-.05,-.5)); p=b.decompose(); b=M.batch_boolean([q for q in p if q.volume()>1e-4],mf.OpType.Add); m=tm(b); m.export(f'{name}.stl'); W=[]
    from ..petalcar.cars import wheels
    ws=wheels(name)
    for w_,h,o in((ws[0],HF,.846),(ws[1],HR,.862)):      # dish: the rim is flush with the body
        c=cyl(.30,YT-h,YT+h,w_[1],w_[2])+cyl(.288,YT,o,w_[1],w_[2]); tm(c).export(w_[0])
    import shapely.ops,shapely.geometry as G
    q=np.vstack([np.asarray(m.triangles)[:,:,1:]]); P=[G.Polygon(t) for t in q]; P=[t for t in P if t.is_valid and t.area>1e-9]; W=[G.box(YT-h,0,YT+h,.592) for h in(HF,HR)]
    A=2*shapely.ops.unary_union(P+W).intersection(G.box(0,0,2,2)).area
    cfd.case(name,[f'{name}.stl'],ws,iters=iters,np_=4,lev=lev,x0=0.,x1=5.,Href=1.15); open(name+'/A','w').write(str(A)); print(name,'A',A,m.is_watertight)
if __name__=='__main__':
    os.chdir(sys.argv[1]); a=sys.argv[2:]
    if '--read' in a:
        from ..petalcar.axle import axles
        for n in a[:-1]: print(n,'steps %d, drag area %.4f, down front %.3f rear %.3f, spread %.3f %.3f'%axles(n,40))
        sys.exit()
    for n,k in zip(a[::2],a[1::2]): write(n,outer('open' in k),*((130,(3,4)) if 'fast' in k else ()))
