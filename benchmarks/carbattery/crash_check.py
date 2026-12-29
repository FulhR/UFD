"""A second program for the crash: CalculiX (implicit finite elements) bends the frame and the floors with a pole, without the windings.
python -m benchmarks.carbattery.crash_check   needs ccx (Ubuntu package calculix-ccx). Half a pack, plane stress, large displacement, perfect plasticity."""
import numpy as np,subprocess,tempfile,os,sys
HC=.272
def deck(push=.008,Lx=.2308,Ly=.850,rail=.018,skin=.003,plate=.005,web=.044,fyr=240e6,fyp=200e6,R=.127,h=.016):
    def axis(L,both):
        a=[0,skin,rail-skin,rail] if both else [0]
        mid=np.linspace(a[-1],L-rail,int(round((L-rail-a[-1])/h))+1)
        return np.r_[a[:-1],mid,L-skin,L]
    xs=axis(Lx,False);ys=axis(Ly,True);nx,ny=len(xs)-1,len(ys)-1;X2=np.empty(2*nx+1);X2[::2]=xs;X2[1::2]=(xs[1:]+xs[:-1])/2;Y2=np.empty(2*ny+1);Y2[::2]=ys;Y2[1::2]=(ys[1:]+ys[:-1])/2
    N=lambda i,j:1+i+j*(2*nx+1);L=['*NODE,NSET=PK'];L+=['%d,%.8g,%.8g,0'%(N(i,j),X2[i],Y2[j]) for j in range(2*ny+1) for i in range(2*nx+1) if not(i%2 and j%2)]
    S=dict(SK=[],CO=[],PL=[]);k=0;top=[]
    for j in range(ny):
        for i in range(nx):
            k+=1;x=(xs[i]+xs[i+1])/2;y=(ys[j]+ys[j+1])/2;d=min(Lx-x,y,Ly-y);S['SK' if d<skin else 'CO' if d<rail else 'PL'].append('%d,%s'%(k,','.join(str(N(2*i+a,2*j+b)) for a,b in((0,0),(2,0),(2,2),(0,2),(1,0),(2,1),(1,2),(0,1)))))
            if j==ny-1: top.append(k)
    for s,v in S.items(): L+=['*ELEMENT,TYPE=CPS8R,ELSET='+s]+v
    # the pole: a stiff arc
    base=900000;na=24;an=np.linspace(-np.pi/2,-np.pi/2+.9,na+1)
    L+=['*NODE,NSET=PO']+['%d,%.8g,%.8g,0'%(base+a*10+b,(R-.01*b)*np.cos(t),Ly+R+1e-5+(R-.01*b)*np.sin(t)) for a,t in enumerate(an) for b in(0,1)]
    L+=['*ELEMENT,TYPE=CPS4,ELSET=POLE']+['%d,%d,%d,%d,%d'%(500000+a,base+a*10,base+a*10+10,base+a*10+11,base+a*10+1) for a in range(na)]
    L+=['*SURFACE,NAME=TOP']+['%d,S3'%e for e in top]+['*SURFACE,NAME=PSURF']+['%d,S1'%(500000+a) for a in range(na)]
    L+=['*NSET,NSET=SYM']+[str(N(0,j)) for j in range(2*ny+1)]+['*NSET,NSET=BOT']+[str(N(i,0)) for i in range(2*nx+1)]
    for n,fy in(('AR',fyr),('AP',fyp),('ST',None)): L+=['*MATERIAL,NAME='+n,'*ELASTIC','%g,.3'%(70e9 if fy else 2e12)]+(['*PLASTIC','%g,0'%fy,'%g,1'%(fy*1.02)] if fy else [])
    for s,m,t in(('SK','AR',HC),('CO','AR',web+plate),('PL','AP',plate),('POLE','ST',HC)): L+=['*SOLID SECTION,ELSET=%s,MATERIAL=%s'%(s,m),'%g'%t]
    L+=['*SURFACE INTERACTION,NAME=I','*SURFACE BEHAVIOR,PRESSURE-OVERCLOSURE=LINEAR','2e12','*CONTACT PAIR,INTERACTION=I,TYPE=SURFACE TO SURFACE','TOP,PSURF']
    L+=['*BOUNDARY','SYM,1,1','BOT,2,2','PO,1,1','*STEP,NLGEOM,INC=400','*STATIC','.02,1,1e-6,.05','*BOUNDARY','PO,2,2,%g'%-push,'*NODE PRINT,NSET=BOT,TOTALS=ONLY,FREQUENCY=1','RF','*EL PRINT,ELSET=PL,FREQUENCY=1000','PEEQ','*END STEP'];return '\n'.join(L)
def run(limit=80,**k):
    with tempfile.TemporaryDirectory() as d:
        open(d+'/a.inp','w').write(deck(**k));r=subprocess.run(['timeout',str(limit),'ccx','a'],cwd=d,capture_output=True,text=True,env={**os.environ,'OMP_NUM_THREADS':os.environ.get('OMP_NUM_THREADS','4')})
        if not os.path.exists(d+'/a.dat'): raise RuntimeError(r.stdout[-1500:])
        o=[];t=0;D=open(d+'/a.dat').read().split('\n')
        for i,l in enumerate(D):
            if 'total force' in l: t=float(l.split()[-1]);o.append((t*k.get('push',.008)*1e3,2*abs(float(D[i+2].split()[1]))/1e3))
        return np.array(o),r.stdout[-400:]
if __name__=='__main__':
    o,s=run();print('push mm, kN in CalculiX',np.round(o[::max(1,len(o)//12)],2).tolist(),'last',o[-1].round(2) if len(o) else s)
    from . import crash as c
    q=c.pack(rail=.018,skin=.003,plate=.005,A=1e5,p0=1e3,glue=1e2,kfill=1e6);r=c.squeeze(q,'+y','pole',1e9,umax=.008,speed=.5);print('push mm, kN at the back in crash.py, soft windings',[(round(a*1e3,1),round(b)) for a,b in zip(r['u'],r['Fb'])][::3],'front',r['F'].round()[::3])
