"""python -m benchmarks.petalcar2.clear FOLDER, with the files that skin.py wrote. Do the front tyres touch the skin between both locks, moving up 55 mm and down 30 mm?"""
import sys
import trimesh,numpy as np,manifold3d as mf
from .body import *
def rd(n,folder): m=trimesh.load(f'{folder}/{n}.stl'); m.merge_vertices(); return mf.Manifold(mf.Mesh((np.c_[m.vertices[:,1]+2400,m.vertices[:,0],m.vertices[:,2]]/1000).astype(np.float32),m.faces[:,::-1].astype(np.uint32)))
if __name__=='__main__':
    P={n:rd(n,sys.argv[1]) for n in('skin_upper','skin_lower','light_front')}
    for n,m in P.items():
        print(n,m.status(),round(m.volume(),4)); w=0
        for a in np.arange(-40,41,10.):
            for dz in(-.03,0,.055): w=max(w,(m^tyre(XF,HF,0,dz,a)).volume()*1e6)
        g=0
        for gr in(.005,.010): 
            if (m^tyre(XF,HF,gr,0,40.)).volume()>1e-9 or (m^tyre(XF,HF,gr,0,-40.)).volume()>1e-9: break
            g=gr
        r=(m^tyre(XR,HR,0,.055)).volume()*1e6; print('  worst overlap front %.2f cm3, rear with bump %.2f cm3, clear gap at lock at least %.0f mm'%(w,r,g*1000))
    c=cover()
    for a in np.arange(-40,41,10.):
        q=c.translate((-XF,-KP,0)).rotate((0,0,a)).translate((XF,KP,0)); print('cover turned %d: overlap with body %.2f, trim %.2f, cabin %.2f cm3'%(a,(q^P['skin_upper']).volume()*1e6,(q^P['skin_lower']).volume()*1e6,(q^solid()[0]).volume()*1e6))
    # circles at full lock: outer tyre and body
    Rc=2.8/np.tan(np.radians(LOCK[0]))+KP; turn=lambda m,a:m.translate((-XF,-KP,0)).rotate((0,0,a)).translate((XF,KP,0))
    far=lambda m:np.hypot(tm(m).vertices[:,0]-XR,tm(m).vertices[:,1]+Rc).max()*2; o=np.degrees(np.arctan(2.8/(Rc+KP)))
    b=both(solid()[1]-turret(.006))+solid()[0]+both(fins()['splitter'])+both(fins()['end']+fins()['sill'])
    print('circle of the outer tyre %.2f m, of the turned cover %.2f, of the body %.2f'%(far(turn(tyre(XF,HF),o)),far(turn(cover(),o)),far(b)))
