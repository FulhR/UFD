"""Two published bodies, to see how far the air simulation can be trusted. python -m benchmarks.petalcar.known_bodies FOLDER ahmed ANGLE | revolved"""
import os,sys
import numpy as np,trimesh
from .cfd import *
def ahmed(ang):
    L,W,Hh,R=1.044,.389,.288,.1;g=.05;S=4.   # four times the size, with the published Reynolds number
    P=[]
    t=np.linspace(0,np.pi/2,14)
    for a in t:
      for b in t:
        # rounded front edges: superposed fillets in y and z
        for sy in(1,-1):
          for sz in(1,-1):
            n=np.array([-np.cos(a)*np.cos(b),sy*np.sin(b)*np.cos(a),sz*np.sin(a)])
            P.append([R+R*n[0],sy*(W/2-R)+R*n[1],Hh/2+sz*(Hh/2-R)+R*n[2]])
    sl=.222;c=np.cos(np.radians(ang));s=np.sin(np.radians(ang))
    for y in(W/2,-W/2): P+=[[L-sl*c,y,Hh],[L,y,Hh-sl*s],[L,y,0],[R,y,Hh] if 0 else [L-sl*c,y,0]]
    P=np.array(P);P[:,2]+=g;m=trimesh.convex.convex_hull(P*S);print(m.is_watertight,m.bounds)
    m.export('ahmed.stl');U=30;nu=U*L*S/2.78e6
    case(f'ah{int(ang)}',['ahmed.stl'],U=U,nu=nu,x0=0,x1=L*S,Href=1.4,yw=W/2*S,iters=400)
    print('A',W*Hh*S*S)

def revolved():
    # NACA 0020 section revolved, l=4.2, d=.84, half body in free stream, centre at z=3
    l=4.2;d=.84;x=(1-np.cos(np.linspace(0,np.pi,90)))/2
    r=d/l*5*(.2969*np.sqrt(x)-.126*x-.3516*x**2+.2843*x**3-.1036*x**4);r[0]=r[-1]=0;r=np.maximum(r,0)*l
    m=trimesh.creation.revolve(np.c_[r,x*l],sections=160); m.apply_transform([[0,0,1,0],[0,1,0,0],[-1,0,0,3],[0,0,0,1]]);m.fix_normals();print(m.bounds,m.is_watertight,m.volume,m.area)
    m.export('hoer.stl');case('hoer',['hoer.stl'],U=30,x0=0,x1=l,Href=3.5,yw=.5,road=False,iters=300)
    Re=30*l/1.5e-5;cf=.455/np.log10(Re)**2.58;k=d/l;print('Hoerner CdA',m.area*cf*(1+1.5*k**1.5+7*k**3),'Cd',m.area*cf*(1+1.5*k**1.5+7*k**3)/(np.pi*d*d/4))

if __name__=='__main__':
    os.chdir(sys.argv[1]); ahmed(float(sys.argv[3])) if sys.argv[2]=='ahmed' else revolved()
