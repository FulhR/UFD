"""Crash of the battery, seen from above: a cut through the windings, one metre tall, that moves in time (explicit finite elements, large deformation).
Every winding is a mesh of triangles of crushable foam, stress = -A |strain|^n in each main direction (Sahraei and Wierzbicki form), with a skin that yields.
Between windings there is the water wall, which closes at a set pressure. Around the pack there is a frame with plastic hinges. SI units."""
import numpy as np
from numba import njit
@njit(cache=True,fastmath=True)
def _law(e,A,n,E0,Et,cap):
    if e<0: return -(A*(-e)**n+E0*(-e))
    return min(Et*e,cap)
@njit(cache=True,fastmath=True)
def march(x,v,m,tri,B,V0,mat,bar,L0,EA,Ny,comp,slave,face,g0,trib,wl,fr,fL,EI,Mp,con,cg,ck,obst,okind,ov,back,bdir,acc,fix,dt,steps,every,ctrl,cstop,pn,kn,kb,cb):
    """x,v,m: nodes. tri,B,V0: foam. bar: skins and frame (yield Ny, share of Ny carried in compression comp). slave/face: pairs of facing nodes with the unit normal, gap g0, area trib.
    wl=(p0, elastic closing, channel, stiffness after, lock closing, lock stiffness, glue, friction). fr: triples of frame nodes with bending EI,Mp. con: (pack node, frame bar) candidates.
    obst: obstacles (x,y,R) that move at ov; back: planes (point, normal) that hold the frame. ctrl: 1 stops the obstacles when the force passes cstop.
    pn: node of the floor plates over each winding, joined to its kn nodes by glue of stiffness kb that slips at cb"""
    n=len(x);f=np.zeros((n,2));ep=np.zeros(len(bar));th=np.zeros(len(fr));dead=np.zeros(len(slave));emin=np.zeros(len(tri));emax=np.zeros(len(tri));clos=np.zeros(len(slave));smax=np.zeros(len(tri));peak=np.zeros(len(bar));slip=np.zeros(len(pn))
    A,nn,E0,Et,cap,visc=mat;O=obst.copy();moving=1.;W=0.;th0=np.zeros(len(fr))
    for i in range(len(fr)):
        a,b,c=fr[i];th0[i]=np.arctan2((x[b,0]-x[a,0])*(x[c,1]-x[b,1])-(x[b,1]-x[a,1])*(x[c,0]-x[b,0]),(x[b,0]-x[a,0])*(x[c,0]-x[b,0])+(x[b,1]-x[a,1])*(x[c,1]-x[b,1]))
    out=np.zeros((steps//every+1,6));io=0;Fs=0.;Fb=0.
    for s in range(steps):
        t=s*dt;f[:]=0.
        for k in range(len(tri)):
            a,b,c=tri[k];F00=F01=F10=F11=0.;D00=D01=D10=D11=0.
            for q in range(3):
                i=tri[k,q];F00+=x[i,0]*B[k,q,0];F01+=x[i,0]*B[k,q,1];F10+=x[i,1]*B[k,q,0];F11+=x[i,1]*B[k,q,1]
            C0=F00*F00+F10*F10;C1=F01*F01+F11*F11;C2=F00*F01+F10*F11
            mid=.5*(C0+C1);rad=np.sqrt((.5*(C0-C1))**2+C2*C2);l1=mid+rad;l2=max(mid-rad,1e-6);an=.5*np.arctan2(2*C2,C0-C1);cs=np.cos(an);sn=np.sin(an)
            e1=.5*np.log(l1);e2=.5*np.log(l2);J=F00*F11-F01*F10
            t1=_law(e1,A,nn,E0,Et,cap);t2=_law(e2,A,nn,E0,Et,cap)
            if e2<emin[k]: emin[k]=e2
            if e1>emax[k]: emax[k]=e1
            if -t2>smax[k]: smax[k]=-t2
            s1=t1/l1;s2=t2/l2;S0=s1*cs*cs+s2*sn*sn;S1=s1*sn*sn+s2*cs*cs;S2=(s1-s2)*cs*sn
            # viscous part
            for q in range(3):
                i=tri[k,q];D00+=v[i,0]*B[k,q,0];D01+=v[i,0]*B[k,q,1];D10+=v[i,1]*B[k,q,0];D11+=v[i,1]*B[k,q,1]
            P00=F00*S0+F01*S2+visc*D00;P01=F00*S2+F01*S1+visc*D01;P10=F10*S0+F11*S2+visc*D10;P11=F10*S2+F11*S1+visc*D11
            for q in range(3):
                i=tri[k,q];f[i,0]-=V0[k]*(P00*B[k,q,0]+P01*B[k,q,1]);f[i,1]-=V0[k]*(P10*B[k,q,0]+P11*B[k,q,1])
        for k in range(len(bar)):
            a=bar[k,0];b=bar[k,1];dx=x[b,0]-x[a,0];dy=x[b,1]-x[a,1];L=np.sqrt(dx*dx+dy*dy);e=(L-L0[k])/L0[k];N=EA[k]*(e-ep[k])
            if N>Ny[k]: ep[k]=e-Ny[k]/EA[k];N=Ny[k]
            elif N<-Ny[k]*comp[k]: ep[k]=e+Ny[k]*comp[k]/EA[k];N=-Ny[k]*comp[k]
            if e>peak[k]: peak[k]=e
            f[a,0]+=N*dx/L;f[a,1]+=N*dy/L;f[b,0]-=N*dx/L;f[b,1]-=N*dy/L
        for k in range(len(slave)):
            a=slave[k,0];b=slave[k,1];nx=face[k,0];ny=face[k,1];dx=x[b,0]-x[a,0];dy=x[b,1]-x[a,1];g=dx*nx+dy*ny;d=g0[k]-g;tx=-ny;ty=nx;sl=dx*tx+dy*ty
            if d>=0:
                if d<wl[1]: p=wl[0]*d/wl[1]
                elif d<wl[2]: p=wl[0]
                elif d<wl[4]: p=wl[0]+wl[3]*(d-wl[2])
                else: p=wl[0]+wl[3]*(wl[4]-wl[2])+wl[5]*(d-wl[4])
                if d<clos[k]-wl[1]: p=0.      # what has closed does not spring back
                if d>clos[k]: clos[k]=d
                lim=(0. if dead[k] else wl[6])+wl[7]*p
            else:
                p=0. if dead[k] else wl[0]*d/wl[1]
                if p<-wl[6]: dead[k]=1.;p=0.
                lim=0. if dead[k] else wl[6]
            q=2e10*sl
            if q>lim: q=lim
            elif q<-lim: q=-lim
            rv=(v[b,0]-v[a,0])*nx+(v[b,1]-v[a,1])*ny
            if d>0: p-=min(2e3,.05*wl[0])*rv
            fx=(-p*nx+q*tx)*trib[k];fy=(-p*ny+q*ty)*trib[k]
            f[a,0]+=fx;f[a,1]+=fy;f[b,0]-=fx;f[b,1]-=fy
        for k in range(len(pn)):
            sx=sy=M=0.
            for i in range(k*kn,k*kn+kn): sx+=m[i]*x[i,0];sy+=m[i]*x[i,1];M+=m[i]
            a=pn[k];dx=x[a,0]-sx/M;dy=x[a,1]-sy/M;d=np.sqrt(dx*dx+dy*dy)
            if d<1e-12: continue
            q=min(kb*d,cb)/d
            if q*d>=cb and kb*d>cb: slip[k]=max(slip[k],d)
            f[a,0]-=q*dx;f[a,1]-=q*dy
            for i in range(k*kn,k*kn+kn): f[i,0]+=q*dx*m[i]/M;f[i,1]+=q*dy*m[i]/M
        for k in range(len(fr)):
            a,b,c=fr[k];ax=x[b,0]-x[a,0];ay=x[b,1]-x[a,1];bx=x[c,0]-x[b,0];by=x[c,1]-x[b,1];la=np.sqrt(ax*ax+ay*ay);lb=np.sqrt(bx*bx+by*by)
            q=np.arctan2(ax*by-ay*bx,ax*bx+ay*by)-th0[k];K=EI[k]/(.5*(la+lb));M=K*(q-th[k])
            if M>Mp[k]: th[k]=q-Mp[k]/K;M=Mp[k]
            elif M<-Mp[k]: th[k]=q+Mp[k]/K;M=-Mp[k]
            fa0=M*ay/la/la;fa1=-M*ax/la/la;fc0=M*by/lb/lb;fc1=-M*bx/lb/lb
            f[a,0]+=fa0;f[a,1]+=fa1;f[c,0]+=fc0;f[c,1]+=fc1;f[b,0]-=fa0+fc0;f[b,1]-=fa1+fc1
        for k in range(len(con)):
            i=con[k,0];a=con[k,1];b=con[k,2];dx=x[b,0]-x[a,0];dy=x[b,1]-x[a,1];L=np.sqrt(dx*dx+dy*dy);r=((x[i,0]-x[a,0])*dx+(x[i,1]-x[a,1])*dy)/L/L
            if r<0. or r>1.: continue
            nx=-dy/L;ny=dx/L;h=(x[i,0]-x[a,0])*nx+(x[i,1]-x[a,1])*ny;d=cg[k]-h       # frame runs counter-clockwise, inside is on the left
            if d<=0: continue
            q=ck[k]*d;f[i,0]+=q*nx;f[i,1]+=q*ny;f[a,0]-=q*nx*(1-r);f[a,1]-=q*ny*(1-r);f[b,0]-=q*nx*r;f[b,1]-=q*ny*r
        Fo=0.;Fk=0.;u=np.sqrt(ov[0]**2+ov[1]**2)
        for o in range(len(O)):
            for i in range(okind[0],okind[1]):
                dx=x[i,0]-O[o,0];dy=x[i,1]-O[o,1];r=np.sqrt(dx*dx+dy*dy);d=O[o,2]-r
                if d>0:
                    q=2e8*d;f[i,0]+=q*dx/r;f[i,1]+=q*dy/r
                    if u>0: Fo+=q*(dx*ov[0]+dy*ov[1])/r/u
        for o in range(len(back)):
            for i in range(okind[0],okind[1]):
                d=back[o,2]-(x[i,0]*back[o,0]+x[i,1]*back[o,1])
                if d>0: f[i,0]+=2e8*d*back[o,0];f[i,1]+=2e8*d*back[o,1];Fk+=2e8*d
        Fs+=(Fo-Fs)*min(1.,dt/3e-4);Fb+=(Fk-Fb)*min(1.,dt/3e-4)
        if ctrl>0 and moving>0 and Fs>cstop: moving=0.
        gx=gy=0.
        if len(acc)>0:
            j=min(int(t/acc[0,0]),len(acc)-2);gx=acc[j+1,0];gy=acc[j+1,1]
        c=np.exp(-dt*bdir[0])
        for i in range(n):
            if fix[i]: v[i,0]=0.;v[i,1]=0.;continue
            v[i,0]=(v[i,0]+dt*(f[i,0]/m[i]+gx))*c;v[i,1]=(v[i,1]+dt*(f[i,1]/m[i]+gy))*c
            x[i,0]+=dt*v[i,0];x[i,1]+=dt*v[i,1]
        for o in range(len(O)): O[o,0]+=moving*ov[0]*dt;O[o,1]+=moving*ov[1]*dt
        W+=Fo*u*moving*dt
        if s%every==0:
            out[io,0]=t;out[io,1]=np.sqrt((O[0,0]-obst[0,0])**2+(O[0,1]-obst[0,1])**2) if len(O) else 0.;out[io,2]=Fs;out[io,3]=Fb;out[io,4]=W
            w=0.
            for k in range(len(tri)): w=min(w,emin[k])
            out[io,5]=w;io+=1
            if ctrl==0 and Fs>cstop: break
            if moving==0. and t>1e9: break
    return out[:io],emin,emax,clos,ep,th,smax,dead,peak,slip
def disc(nr,nt,r0,shape):
    """rings of nodes from the hole r0 (share of the radius) out; shape(angle)= outer radius"""
    a=np.arange(nt)*2*np.pi/nt;R=shape(a);rr=np.linspace(r0,1,nr+1);X=np.concatenate([np.c_[np.cos(a),np.sin(a)]*(R*r)[:,None] for r in rr]);T=[]
    for i in range(nr):
        for j in range(nt):
            p,q,r,s=i*nt+j,i*nt+(j+1)%nt,(i+1)*nt+j,(i+1)*nt+(j+1)%nt
            T+=[(p,r,s),(p,s,q)] if (i+j)%2 else [(p,r,q),(q,r,s)]
    k=len(X);X=np.r_[X,[[0.,0.]]];T+=[(k,j,(j+1)%nt) for j in range(nt)]      # the hole is filled, as in the published models
    return X,np.array(T)
def shapes(X,T):
    a,b,c=X[T[:,0]],X[T[:,1]],X[T[:,2]];D=(b-a)[:,0]*(c-a)[:,1]-(b-a)[:,1]*(c-a)[:,0]
    G=np.stack([np.c_[b[:,1]-c[:,1],c[:,0]-b[:,0]],np.c_[c[:,1]-a[:,1],a[:,0]-c[:,0]],np.c_[a[:,1]-b[:,1],b[:,0]-a[:,0]]],1)/D[:,None,None];assert D.min()>0;return G,D/2
E1=np.zeros((0,2),int)
def cylinder(D=.018,can=.26e-3,A=500e6,n=2.,L=.0585,H=.065,fy=450e6,rho=2500.,nr=5,nt=32,push=.0062,speed=3.,cap=10e6,squash=1.):
    """a round cell between two flat plates: the published test"""
    X,T=disc(nr,nt,.25,lambda a:np.full(len(a),D/2-can/2));B,V=shapes(X,T);m=np.zeros(len(X));np.add.at(m,T,(V*rho/3)[:,None]);o=np.arange(nt)+nr*nt;bar=np.c_[o,np.roll(o,-1)];L0=np.linalg.norm(X[bar[:,0]]-X[bar[:,1]],axis=1)
    np.add.at(m,bar,(L0*can*7850/2)[:,None]);k=len(bar);z=np.zeros(0);h=X[:,0].max()
    # plates: huge circles
    R=50.;ob=np.array([[-h-R,0,R]]);bk=np.array([[-1.,0.,-h]]);dt=1.2e-7*48/nt;st=int(push/speed/dt)
    r=march(X.copy(),np.zeros_like(X),m,T,B,V,np.array([A,n,5e6,2e8,cap,20.]),bar,L0,np.full(k,20e9*can),np.full(k,fy*can),np.full(k,1.),E1,np.zeros((0,2)),z,z,np.ones(8),np.zeros((0,3),int),z,z,z,np.zeros((0,3),int),z,z,ob,np.array([nr*nt,nr*nt+nt]),np.array([speed,0.]),bk,np.array([300.]),np.zeros((0,2)),np.zeros(len(X),np.bool_),dt,st,max(st//12,1),0,1e12,np.zeros(0,np.int64),0,0.,0.)
    o=r[0];return o[:,1],o[:,2]*L/1e3,r[1],r[2],o[:,3]*L/1e3
if __name__=='__main__':
    import time
    for nm,k,F,u in(('18650 LCO',dict(A=500e6),30,6.),('18650 LFP',dict(A=1000e6),45,6.8),('21700-30T',dict(D=.021,can=.22e-3,A=500e6,L=.0635,push=.011,fy=300e6),100,11.)):
        for mesh in((5,32),(7,48)):
            t=time.time();k2={**k,'push':k.get('push',u/1e3+2e-4)};d,f,e,E,b=cylinder(nr=mesh[0],nt=mesh[1],**k2);print(nm,mesh,'test',F,'kN at',u,'mm | model',np.interp(u/1e3,d,f).round(1),'curve',np.c_[d*1e3,f].round(1)[1::2].tolist(),'back',b[-1].round(1),'strain pct 0 1 5 50',np.exp(np.percentile(e,(0,1,5,50))).round(2)-1,round(time.time()-t,1),'s',flush=True)
