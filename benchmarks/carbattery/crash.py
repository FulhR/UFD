"""The honeycomb pack in a crash: 230 windings seen from above, water walls that close, and the frame. Uses crush.py. x is the direction of travel (10 rows), y goes across (23 columns)."""
import numpy as np,time,sys
from . import crush as c
D=.0376;P=.0400;COL,ROW=23,10;HC=.272;AL=70e9
def pack(ns=2,nr=3,A=500e6,n=2.,wall=3e-4,chan=1e-3,p0=2e6,glue=.3e6,fy=120e6,rail=.030,skin=.003,fyr=240e6,rho=2667.*1.12,fill=.004,kfill=2e10,col=COL,row=ROW,Er=AL,p=P,rail2=None,skin2=None,plate=5e-3,fyp=200e6,bond=1e6):
    """rail, skin: depth of the frame and thickness of its two faces. plate: aluminium of all the floors and lids together, net of holes, that ties the windings and the frame. rail2, skin2: the same for the two ends in y. fill: hard filler between cells and frame"""
    rail2=rail2 or rail;skin2=skin2 or skin
    nt=6*ns;R=D/3**.5
    def hexa(a):
        a=np.mod(a-np.pi/6,np.pi/3)-np.pi/6;return D/2/np.cos(np.abs(a)-0) 
    # corners at 30, 90 ... degrees, so that two faces look along x
    X0,T0=c.disc(nr,nt,.25,lambda a:np.ones(len(a)));ang=np.arange(nt)*2*np.pi/nt+np.pi/6;s=ang-np.pi/6;s=np.mod(s,np.pi/3)
    cor=np.array([[np.cos(np.pi/6+i*np.pi/3),np.sin(np.pi/6+i*np.pi/3)] for i in range(7)])*R;ring=np.array([cor[j//ns]+(cor[j//ns+1]-cor[j//ns])*(j%ns)/ns for j in range(nt)])
    rr=np.linspace(.25,1,nr+1);X0=np.concatenate([ring*q for q in rr]+[np.zeros((1,2))]);k=len(X0);nt0=len(T0)
    cen=np.array([((i+.5*(j%2))*p,j*p*3**.5/2) for j in range(col) for i in range(row)]);N=len(cen);X=(cen[:,None]+X0).reshape(-1,2);T=(T0[None]+np.arange(N)[:,None,None]*k).reshape(-1,3)
    B,V=c.shapes(X,T);cell=np.repeat(np.arange(N),nt0);out=nr*nt;L=R/ns
    bar=[];pairs=[];fac=[];tr=[];free=[]
    ix={tuple(np.round(q/p*4).astype(int)):i for i,q in enumerate(cen)}
    for i in range(N):
        o=out+i*k;bar+=[(o+j,o+(j+1)%nt) for j in range(nt)]
        for f in range(6):
            th=(f+1)*np.pi/3;u=np.array([np.cos(th),np.sin(th)]);w=cen[i]+u*p;j=ix.get(tuple(np.round(w/p*4).astype(int)))
            mine=[o+(f*ns+q)%nt for q in range(ns+1)]
            if j is None: free+=mine;continue
            if j<i: continue
            g=(f+3)%6;his=[out+j*k+(g*ns+q)%nt for q in range(ns+1)][::-1]
            for q in range(ns+1): pairs.append((mine[q],his[q]));fac.append(u);tr.append(L*(.5 if q in(0,ns) else 1.))
    pairs=np.array(pairs);fac=np.array(fac);tr=np.array(tr);g0=np.einsum('ij,ij->i',X[pairs[:,1]]-X[pairs[:,0]],fac);assert abs(g0-(p-D)).max()<1e-9
    lo,hi=X.min(0),X.max(0);off=np.array([rail,rail2])/2+fill;a,b=lo-off,hi+off
    def side(p,q): m=max(int(round(np.linalg.norm(np.subtract(q,p))/.014)),2);return [np.array(p)+(np.subtract(q,p))*i/m for i in range(m)]
    F=np.array(side((a[0],a[1]),(b[0],a[1]))+side((b[0],a[1]),(b[0],b[1]))+side((b[0],b[1]),(a[0],b[1]))+side((a[0],b[1]),(a[0],a[1])));nf=len(F);n0=len(X);X=np.r_[X,F];fi=n0+np.arange(nf);fb=np.c_[fi,np.roll(fi,-1)];end=np.abs((F-np.roll(F,-1,0))[:,1])<1e-6;S=np.where(end,skin2,skin);R_=np.where(end,rail2,rail);bar=np.array(bar);nb=len(bar);allb=np.r_[bar,fb];L0=np.linalg.norm(X[allb[:,1]]-X[allb[:,0]],axis=1)
    EA=np.r_[np.full(nb,AL*wall),Er*2*S];Ny=np.r_[np.full(nb,fy*wall),fyr*2*S];comp=np.r_[np.full(nb,.3),np.ones(nf)]
    fr=np.c_[np.roll(fi,1),fi,np.roll(fi,-1)];EI=Er*2*S*((R_-S)/2)**2;Mp=fyr*S*(R_-S);EI=np.minimum(EI,np.roll(EI,1));Mp=np.minimum(Mp,np.roll(Mp,1))
    m=np.zeros(len(X));np.add.at(m,T,(V*rho/3)[:,None]);np.add.at(m,fb,(L0[nb:]*2700*2.6*S/2)[:,None])
    # floors and lids: one more layer of nodes, a lattice of bars with the stiffness of a sheet
    pn=np.zeros(0,int)
    if plate>0:
        te=plate/HC;pn=len(X)+np.arange(N);X=np.r_[X,cen];m=np.r_[m,np.full(N,te*2700*p*p*.866)];pb=[(pn[i],pn[j]) for i in range(N) for j in range(i) if np.linalg.norm(cen[i]-cen[j])<1.01*p]
        for e in range(nf):
            d=np.linalg.norm(cen-F[e],axis=1);pb+=[(pn[i],fi[e]) for i in np.argsort(d)[:2]]
        pb=np.array(pb);l=np.linalg.norm(X[pb[:,1]]-X[pb[:,0]],axis=1);sh=np.where(pb[:,1]>=pn[0],1.,.35);allb=np.r_[allb,pb];L0=np.r_[L0,l];EA=np.r_[EA,.866*AL*te*p*sh];Ny=np.r_[Ny,fyp*te*p*3**-.5*sh]      # the lattice then yields like the sheet when pushed along y, and earlier along x
        comp=np.r_[comp,np.ones(len(pb))]
    # contact with the frame: a node keeps the distance it has at the start to the side it looks at; in the notches that distance is filled
    con=[];cg=[];ck=[];free=np.unique(free);nrm=[np.array([0,1.]),np.array([-1.,0]),np.array([0,-1.]),np.array([1.,0])]
    for i in free:
        for (e0,e1) in fb:
            t=X[e1]-X[e0];l=np.linalg.norm(t);t=t/l;u=np.array([-t[1],t[0]]);h=(X[i]-X[e0])@u;r=(X[i]-X[e0])@t/l
            if h<off[int(abs(u[1])>.5)]+.024 and -2.2<r<3.2:
                ci=cen[min(i//k,N-1)];w=X[i]-ci
                if w@u<-.3*D: con.append((i,e0,e1));cg.append(h);ck.append(kfill*L*.5)
    return dict(X=X,T=T,B=B,V=V,m=m,bar=allb,L0=L0,EA=EA,Ny=Ny,comp=comp,pairs=pairs,fac=fac,g0=g0,tr=tr,fr=fr,EI=EI,Mp=Mp,con=np.array(con),cg=np.array(cg),ck=np.array(ck),cell=cell,cen=cen,N=N,nf=nf,n0=n0,k=k,nb=nb,pn=pn,kb=2e8,cb=bond*D*D*.866*4/HC,
        wl=np.array([p0,2e-5,chan,2e10,chan+3.5e-4,3e11,glue,.2]),A=A,n=n,lo=a-np.array([rail,rail2])/2,hi=b+np.array([rail,rail2])/2,rail=np.array([rail,rail2]),frame_kg=float(np.sum(L0[nb:nb+nf]*2.6*S))*2700*.295)
def hit(q,obst=np.zeros((0,3)),ov=(0.,0.),back=np.zeros((0,3)),acc=np.zeros((0,2)),fix=(),T=.03,ctrl=0,cstop=1e12,damp=60.,dt=1.5e-6,kick=None,every=200):
    x=q['X'].copy();v=np.zeros_like(x);fx=np.zeros(len(x),bool);fx[list(fix)]=True;kk=q['k']
    r=c.march(x,v,q['m'].copy(),q['T'],q['B'],q['V'],np.array([q['A'],q['n'],1e7,2e8,10e6,60.]),q['bar'],q['L0'],q['EA'],q['Ny'],q['comp'],q['pairs'],q['fac'],q['g0'],q['tr'],q['wl'],q['fr'],q['fL'] if 'fL' in q else np.zeros(1),q['EI'],q['Mp'],q['con'],q['cg'],q['ck'],np.asarray(obst,float).reshape(-1,3),np.array([q['n0'],q['n0']+q['nf']]),np.array(ov,float),np.asarray(back,float).reshape(-1,3),np.array([damp]),np.asarray(acc,float).reshape(-1,2),fx,dt,int(T/dt),every,ctrl,cstop,q['pn'],kk,q['kb'],q['cb'])
    o,emin,emax,clos,ep,th,smax,dead,peak,slip=r;s=1-np.exp(np.minimum(emin,0));w=np.zeros(q['N']);W=q['V']
    for i in range(q['N']):
        a=s[q['cell']==i];w[i]=np.sort(a)[-max(1,int(.03*len(a)))]     # strain passed by 3 % of the winding
    return dict(t=o[:,0],u=o[:,1],F=o[:,2]*HC/1e3,Fb=o[:,3]*HC/1e3,W=o[:,4]*HC/1e3,strain=w,clos=clos,wall=peak[:q['nb']],frame=peak[q['nb']:q['nb']+q['nf']],plate=peak[q['nb']+q['nf']:],plate_ep=np.abs(ep[q['nb']+q['nf']:]),slip=slip,hinge=np.abs(th),x=x,dead=dead,ok=np.isfinite(x).all())
def obstacle(q,side,kind,rad=.127,at=0.):
    """side: +x -x +y -y face that is hit. kind: pole, or plate (UN R100: half cylinders of 75 mm radius, 30 mm apart, 600 mm wide)"""
    ax=0 if side[1]=='x' else 1;sg=1 if side[0]=='+' else -1;mid=(q['lo']+q['hi'])/2;f=q['hi'][ax] if sg>0 else q['lo'][ax];half=q['rail'][ax]/2
    cs=[at] if kind=='pole' else [-.18,0,.18] if kind=='plate' else [at-.09,at+.09];r=.075 if kind=='plate' else rad;O=[]
    for w in cs:
        z=[0,0,r+half];z[ax]=f+sg*(r);z[1-ax]=mid[1-ax]+w;O.append(z)
    ob=np.array(O);nb=[0.,0.];nb[ax]=1.*sg;g=q['lo'][ax]+half if sg>0 else -(q['hi'][ax]-half);return ob,ax,sg,np.array([[nb[0],nb[1],g]])
def squeeze(q,side,kind,kN,speed=1.5,umax=.06,at=0.,**k):
    """push the pack against a flat wall until the force reaches kN"""
    ob,ax,sg,bk=obstacle(q,side,kind,at=at);ov=[0.,0.];ov[ax]=-sg*speed;return hit(q,ob,ov,bk,T=umax/speed,cstop=kN*1e3/HC,damp=250.,**k)
def brake(q,axis,g=50.,T=.03,ramp=.004,free=False):
    """the pack thrown at g against its own frame, which is held at its ends only (free) or all along the face that stops it"""
    a=np.zeros(2);a[axis]=g*9.81;tt=np.arange(0,T+2*ramp,ramp/8);acc=np.r_[[[ramp/8,0]],np.array([a*min(1,t/ramp) for t in tt])];F=q['X'][q['n0']:q['n0']+q['nf']];ax=axis
    face=F[:,ax]>F[:,ax].max()-1e-6;o=1-ax;ends=(F[:,o]<F[:,o].min()+1e-6)|(F[:,o]>F[:,o].max()-1e-6);fx=q['n0']+np.where(ends if free else face)[0];return hit(q,acc=acc,fix=fx,T=T,damp=150.)
def say(nm,r):
    print(nm,'| ok' if r['ok'] else '| BROKEN','push mm',round(r['u'][-1]*1e3,1),'force kN',round(r['F'][-1]),'back',round(r['Fb'][-1]),'kJ',round(r['W'][-1],2),'| cell strain % worst',np.sort(r['strain'])[::-1][:4].round(3)*100,'cells over 10 15 30%',[(r['strain']>a).sum() for a in(.1,.15,.3)],'| channels closed over half',int((r['clos']>5e-4).sum()),'of',len(r['clos']),'| wall stretch %',round(r['wall'].max()*100,2),'hinge',round(float(r['hinge'].max()),3),'plate yield %',round(float(r['plate_ep'].max() if len(r['plate_ep']) else 0)*100,1),'slip mm',round(float(r['slip'].max() if len(r['slip']) else 0)*1e3,2),flush=True)
if __name__=='__main__':
    import os;q=pack(**eval('dict(%s)'%os.environ.get('P','')));print('nodes',len(q['X']),'triangles',len(q['T']),'outline',(q['hi']-q['lo']).round(3),'frame kg',round(q['frame_kg'],1))
    for a in sys.argv[1:] or ['50x','50y','100x','100y','250y','250x']:
        t=time.time()
        r=brake(q,0 if a[-1]=='x' else 1) if a[0:2]=='50' else squeeze(q,'+'+a[-1],'plate' if a[:3]=='100' else 'pole',float(a[:-1]));say(a,r);print('   ',round(time.time()-t),'s')
