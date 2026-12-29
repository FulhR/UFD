"""Search over whole packs: electrodes, size of the cells, what goes between them, how they are housed. Usage: python -m benchmarks.carbattery.search FAMILY CHEM SEED SECONDS
HARD=1 in the environment asks for the hard fire data; WHMAX changes the largest cell; DRY=180 also asks the leaves to hold without their reserve."""
import sys,os,json,time,numpy as np
from scipy.interpolate import RegularGridInterpolator as RGI
from . import fire,cell
NEED=960e3;EMIN=59e3
rows=[json.loads(l) for l in open(os.path.join(os.path.dirname(__file__),'results','power.jsonl'))]
def surface(si):
    Q,P,N=(1.4,2.,2.6,3.2,4.),(.2,.27,.34),(.27,.36);a=np.zeros((5,3,2))
    for r in rows:
        if r['si']==si: a[Q.index(r['q']),P.index(r['ep']),N.index(r['en'])]=np.log(r['C'])
    return RGI((np.log(Q),P,N),a)
SURF={'graphite':surface(0),'silicon':surface(.57)};AN={'graphite':cell.GRAPH,'silicon':cell.SIL}
FILL={'plain':['aerogel','ceramic_paper','foam','aluminium','air'],'wet':['gel','salt_gel','aerogel','aluminium','mica','ceramic_paper','wax_graphite'],'test':['aerogel'],'fluid':['dielectric'],'dry':['aerogel','ceramic_paper','mica'],'leaf':['ceramic_paper','aerogel','mica']}
BOX_T,BOX_M=.012,6.5;PLATE_T,PLATE_M=.004,5.;PLEN_T,PLEN_M=.015,1.5;FIX_M,FIX_V=12.,.007;END_T,END_M=.010,10.
D_IN,HMAX,WMAX=.44-2*.012,.42,1.10
RHO={k:v[1] for k,v in fire.MAT.items()}
# family: housing, fillers, temperature that a neighbour may reach
FAM={'cylinder':('can','plain',180.),'cylinder_wet':('can','wet',130.),'pouch':('pouch','plain',180.),'pouch_wet':('pouch','wet',130.),'prismatic':('box','plain',180.),'prismatic_wet':('box','wet',130.),'block_dry':('block','plain',180.),'block':('block','wet',130.),'round_al':('can','wet',130.),'round_self':('can','plain',180.),'round_self_safe':('can','wet',130.),'hex':('hex','wet',130.),'hex_dry':('hex','dry',130.),'round_immersed':('can','fluid',130.),'hex_leaf':('hex','leaf',130.),'pouch_test':('pouch','test',1e9),'prismatic_test':('box','test',1e9),'pouch_leaf':('pouch','leaf',130.),'prismatic_leaf':('box','leaf',130.),'block_leaf':('block','leaf',130.)}
WHMAX=float(os.environ.get('WHMAX',200))
DRY=float(os.environ.get('DRY',0))
SELF={'round_immersed','hex_leaf','round_al','block_leaf','round_self','round_self_safe','hex','hex_dry'}   # houses that carry the crush through their own walls: thinner shell, thicker walls
LO=np.array([1.4,.20,.27,.003,.045,.05,.0004,0,0,0]);HI=np.array([4.,.34,.36,.030,.36,.36,.0015,.006,.006,.006])
def evaluate(X,M,fam,chem,al=12.,cu=6.):
    """X rows: q, ep, en, s, h, w, wall, thickness of three layers; M: material index of the three layers (within the list). Returns mass kg, volume m3, Wh, cell Wh, whl, rho, gaps"""
    kind,fl,lim=FAM[fam];names=FILL[fl];an=AN[chem];q,ep,en,s,h,w,a=X[:,:7].T;L=X[:,7:].copy();leafy=fl=='leaf'
    extra=3.*(fl in('leaf','fluid'))
    if leafy: L=L*np.array([.25,.6,.1]);L[:,0][L[:,0]<1.5e-4]=0;L[:,1]=np.maximum(L[:,1],5e-4);L[:,2]=np.maximum(L[:,2],(3e-4 if fam=='hex_leaf' else 4e-4) if fam in SELF else 1.5e-4)   # paper, water leaf, metal skin
    else: L[L<4e-4]=0
    if fl=='test': L[:]=[2.3e-3,0,0]
    rh=np.array([RHO[n] for n in names]);C=np.exp(SURF[chem](np.c_[np.log(q),ep,en]))
    E=np.maximum(EMIN,NEED*(an['V']/ (2.9 if chem=='graphite' else 2.8))/C)
    whl,whkg,rs=cell.dens(q,ep,en,an,al=al,cu=cu);whl=whl*1e3           # Wh/m3
    if fl=='fluid': L[:]=np.c_[np.maximum(L[:,0]*.5,5e-4),0*q,0*q]
    gap=L.sum(1);gm=(L*rh[M]).sum(1);wetf=np.zeros(len(q))
    if leafy: gap=2*L[:,0]+L[:,1]+2*L[:,2];gm=2*L[:,0]*rh[M[:,0]]+L[:,1]*1070+2*L[:,2]*2700+.02*2
    for i,n in enumerate(names):
        if n in('gel','salt_gel','wax_graphite'): wetf+=((M==i)&(L>0)).sum(1)
    if kind=='hex':      # a honeycomb: one metal wall between two windings, insulation with its own thin skin on one side of it
        d=np.clip(s*2.2,.018,.050);H=np.clip(h,.065,.13);aw=np.maximum(a,5e-4);act=(.8660*d*d*.985-np.pi/4*(.1*d)**2)*.93*(H-.0055);Wh=act*whl
        g=gap+aw+3e-4;p=d+g;cellA=p*p*.8660;ring=cellA-.8660*d*d;gm2=(gm+aw*2700+1e-4*2700+2e-4*1500)/g
        if leafy: g=gap+2e-4;p=d+g;cellA=p*p*.8660;ring=cellA-.8660*d*d;gm2=(gm+2e-4*1500)/g
        N=E/Wh;mass=N*(act*rs+ring*H*gm2+cellA*2.5e-3*2700+.0024*(d/.021)**2);A=N*cellA;hh=H+.004;ends=0;t=d;gapt=g;mass=mass+3.*leafy
    elif kind=='can':
        d=s*2.2;d=np.clip(d,.018,.048);H=np.clip(h,.065,.12);wall=.22e-3+(d-.021)*.011;wall=wall*1.4 if fam=='round_al' else wall;D=d-2*wall;core=.10*d
        act=np.pi/4*(D**2-core**2)*.93*(H-.0055);Wh=act*whl;mc=act*rs+(np.pi*d*H*wall+np.pi/4*d*d*2*wall+0)*(2700 if fam=='round_al' else 7900)+.0024*(d/.021)**2
        p=d+np.maximum(gap,5e-4);cellA=p*p*.8660;fillv=(cellA-np.pi/4*d*d)*H;rf=np.where(gap>0,gm/np.maximum(gap,1e-9),1.)
        N=E/Wh;mass=N*(mc+fillv*rf)+extra;A=N*cellA;hh=H+.004;ends=0
        t=d;foot=(d,H)
    else:
        if kind=='pouch': tt=s+.25e-3;skin=wetf*2*.09e-3;ww=w+.003+.012;hh=h+.003;mc=s*h*w*rs+2*(w+.02)*(h+.01)*.18+.10*0+ .06*w*h*0+s*w*0;mc=mc+.012*(s*h*8960*.06);side=0.;walls=0.;gapt=gap+skin;gmm=gm+skin*1500
        elif kind=='box': tt=s/.97+2*a;skin=wetf*2*.09e-3;ww=w+2*a+.001;hh=h+2*a+.012;mc=s*h*w*rs+2*a*(ww*hh+tt*hh+tt*ww)*2700+.012*tt*ww*600;gapt=gap+skin;gmm=gm+skin*1500
        else: # one block: the walls between pockets are shared; each wall is two sheets with the filler sealed between them
            tt=s/.98+.2e-3;gapt=gap+(0 if leafy else 2*a);gmm=gm+(0 if leafy else 2*a*2700);ww=w+.001+gapt;hh=h+.012+2e-3;mc=s*h*w*rs+gmm*tt*hh+ww*(tt+gapt)*(2e-3*2700+.012*300)
        N=E/(s*h*w*whl);Wh=s*h*w*whl;mass=N*(mc+gmm*ww*hh)+3.*leafy;A=N*(tt+gapt)*ww;t=s;ends=1
    best=None
    bt=.006 if fam in SELF else BOX_T;din=.44-2*bt;plate_t,plate_m=(.0,1.5) if leafy else (PLATE_T,PLATE_M);head=.008*leafy      # leaves are fed from a header along one side and need no plate below
    for tiers in(1,2,3,4):
        HH=tiers*(hh+plate_t)+np.ceil(tiers/2)*PLEN_T;W=A/(din-head)/tiers+ends*2*END_T;W=W+(FIX_V+.003*leafy)/(din*HH)       # two tiers back to back share one gas duct; the electronics sit at one end
        V=(din+2*bt)*(W+2*bt)*(HH+2*bt);S=2*((din*W)+(din+W)*HH)
        mm=mass+S*BOX_M+A*plate_m+A*PLEN_M*np.ceil(tiers/2)/tiers+ends*2*END_M*din*HH+FIX_M;bad=(HH+2*bt>HMAX)|(W+2*bt>WMAX)|(Wh>WHMAX)
        now=np.stack([mm,V,W,HH,bad*1.,np.full(len(q),tiers)]);z=score(mm,V)+1e6*bad
        if best is None: best,bz=now,z
        else: best=np.where(z<bz,now,best);bz=np.minimum(z,bz)
    mass,V,W,HH,bad,tiers=best;bad=bad>0
    return mass,V,E,Wh,whl,rs,bad,(W+2*bt,HH+2*bt),gapt if kind!='can' else gap,C,tiers
def gaplist(x,m,fam):
    kind,fl,_=FAM[fam];names=FILL[fl];g=[]
    if fl=='fluid': return [('dielectric',max(x[7]*.5,5e-4))]
    if fl=='test': return [('aerogel',2.3e-3)]
    if fl=='leaf':
        p,l,a=max(x[7]*.25,0),max(x[8]*.6,5e-4),max(x[9]*.1,(3e-4 if fam=='hex_leaf' else 4e-4) if fam in SELF else 1.5e-4);p=p if p>=1.5e-4 else 0;side=[('film',1.13e-4 if kind=='pouch' else 1e-4)]+([('aluminium',x[6])] if kind=='box' else [])+([(names[m[0]],p)] if p else [])+[('aluminium',a)]
        return side+[('leaf',l)]+side[::-1]
    for i,L in zip(m,x[7:]):
        if L<4e-4: continue
        n=names[i]
        if n in('gel','salt_gel','wax_graphite') and kind not in('block','hex'): g+=[('film',.9e-4),(n,L),('film',.9e-4)]
        else: g.append((n,L))
    if kind=='hex': g=[('film',1e-4),('aluminium',max(x[6],5e-4))]+g+[('aluminium',1e-4),('film',1e-4)]
    if kind=='box': g=[('aluminium',x[6])]+g+[('aluminium',x[6])]
    if kind=='block': g=[('film',1e-4),('aluminium',x[6])]+g+[('aluminium',x[6]),('film',1e-4)]
    if kind=='pouch': g=[('film',1.13e-4)]+g+[('film',1.13e-4)]
    return g
HARD=int(os.environ.get('HARD',0))
if HARD:      # the hard case: more heat, warmer start, insulation 1.6 times worse
    for n in('aerogel','ceramic_paper','foam'): fire.TAB[fire.NAMES.index(n),[0,7]]*=1.6
def burn(x,m,fam,chem,kjwh=6.5 if HARD else 5.8,body=None,T0=45. if HARD else 40.,limit=1e9,whl=None,rs=None,**k):
    """hottest point of the nearest neighbour"""
    kind=FAM[fam][0]
    if whl is None: whl,_,rs=cell.dens(x[0],x[1],x[2],AN[chem]);whl*=1e3
    if kind not in('can','hex'): return fire.slab(x[3],x[4],gaplist(x,m,fam),whl,kjwh,body or (.65 if HARD else .6),rs,T0,limit=limit,**k)[0]
    hexa=kind=='hex'
    # round cells: rings of 1, 6, 12 cells; the whole can wall carries heat around the cell
    d=float(np.clip(x[3]*2.2,.018,.048));H=float(np.clip(x[4],.065,.12));wall=(.22e-3+(d-.021)*.011)*(1.4 if fam=='round_al' else 1);act=np.pi/4*((d-2*wall)**2-(.1*d)**2)*.93*(H-.0055)
    if hexa: d=float(np.clip(x[3]*2.2,.018,.050));H=float(np.clip(x[4],.065,.13));act=(.866*d*d*.985-np.pi/4*(.1*d)**2)*.93*(H-.0055)
    g=gaplist(x,m,fam) or [('air',5e-4)];S=np.pi*d*H;p=d+max(sum(b for _,b in g),5e-4);tg=(p*p*.866-np.pi/4*d*d)/(np.pi*d);kz=tg/sum(b for _,b in g)
    if hexa: S=2*3**.5*d*H;kz=1.;wall=1e-5;p=d+sum(b for _,b in g)
    mat,dx,ar,pl,cid=[],[],[],[],[]
    def add(m,L,a,p,c): mat.append(m);dx.append(L);ar.append(a);pl.append(p);cid.append(c)
    r=d/2;n=6
    for i in range(n): a,b=r*i/n,r*(i+1)/n;add(-1,b-a,(2*3**.5 if hexa else np.pi)*(b*b-a*a)*H/(b-a),0,0)
    st=fire.NAMES.index('aluminium' if fam=='round_al' else 'steel')
    # each neighbour is a bar of the same volume, heated through the sixth of its wall that faces the fire
    for ring,cnt,face in((1,6,1),(2,12,3)):
        add(st,wall,S*face,ring-1,-1)
        for nm,b in g:
            k2=1 if nm in('aluminium','film','leaf','dielectric') else (2 if b*kz>2e-4 else 1)
            for _ in range(k2): add(fire.NAMES.index(nm),b*kz/k2,S*face,ring-1,-1)
        add(st,wall,S*face,ring,-1)
        for i in range(12): add(-1,d/12,cnt*(.866 if hexa else np.pi/4)*d*H*(1.02+.0*i if hexa else (d/2+.35*d*(1 if 2<i<9 else -.1))/(d/2+.13*d)),ring,ring)
    pit=np.sqrt(p*p*.866);Cp=2700*900*1.5e-3*p*p*.866*6;Gp=160*1.5e-3*4
    return fire.run(np.array(mat),np.array(dx),np.array(ar),np.array(pl),np.array(cid),act*whl*kjwh*1e3*(body or (.5 if HARD else .45)),10.,H,Cp,Gp,T0,1500.,fire.TAB,np.array([.9,rs,1050.,25.]),limit,max([fire.boil_limit(b,H) for nm,b in g if nm=='leaf']+[fire.boil_dielectric(b*kz,H) for nm,b in g if nm=='dielectric'] or [0.]),k.get('pooled',True),False)[0]
def score(m,V): return V/.1+m/250.+20*np.maximum(0,m/290-1)
def search(fam,chem,seed,secs,pop=3000):
    r=np.random.default_rng(seed);nm=len(FILL[FAM[fam][1]]);lim=FAM[fam][2];t0=time.time();elite=[];ne=ns=0;hist=[]
    while time.time()-t0<secs:
        n=pop
        if len(elite)<30 or r.random()<.05: X=LO+(HI-LO)*r.random((n,10));X[:,7:]*=(r.random((n,3))<.5)*r.random((n,1));M=r.integers(0,nm,(n,3))
        else:
            e=np.minimum((r.random(n)**2*len(elite)).astype(int),len(elite)-1);X=np.array([elite[i][1] for i in e]);M=np.array([elite[i][2] for i in e])
            f=np.array([elite[i][1] for i in r.integers(0,len(elite),n)]);g=np.array([elite[i][1] for i in r.integers(0,len(elite),n)])
            mask=r.random((n,10))<.4;X=X+mask*(.6*(f-g)+(HI-LO)*r.normal(0,1,(n,10))*10**r.uniform(-4,-1,(n,1)))
            sw=r.random((n,3))<.06;M=np.where(sw,r.integers(0,nm,(n,3)),M);X[:,7:]*=r.random((n,3))>.03;X=np.clip(X,LO,HI)
        o=evaluate(X,M,fam,chem);J=score(o[0],o[1]);J[o[6]]=1e9;ne+=n
        full=len(elite)>=60;bar=elite[-1][0] if full else 1e8
        pick=np.argsort(J)[:60] if full else r.permutation(np.where(J<1e8)[0])[:200]
        for i in pick:
            if J[i]>=bar: continue
            ns+=1;p=burn(X[i],M[i],fam,chem,limit=lim*3,whl=o[4][i],rs=o[5][i])
            if DRY and FAM[fam][1]=='leaf' and p[1]<lim:      # the common reserve is lost: only the water already between the cells, usual data
                p2=burn(X[i],M[i],fam,chem,kjwh=5.2,body=.38 if FAM[fam][0]=='hex' else .5,T0=40.,limit=600.,whl=o[4][i],rs=o[5][i],pooled=False);p=p.copy();p[1]=max(p[1],lim*p2[1]/DRY)
            z=J[i]+4*max(0.,p[1]/lim-1)
            if z<bar:
                elite.append((z,X[i],M[i],p[1]));elite.sort(key=lambda z:z[0]);elite=elite[:60];bar=elite[-1][0] if len(elite)>=60 else 1e8
            if time.time()-t0>secs: break
        hist.append(elite[0][0] if elite else None)
    ok=[e for e in elite if e[3]<lim];return ok,ne,ns
def describe(x,m,fam,chem):
    o=evaluate(x[None],m[None],fam,chem);return dict(mass=float(o[0][0]),litres=float(o[1][0]*1e3),kWh=float(o[2][0]/1e3),cell_Wh=float(o[3][0]),stack_WhL=float(o[4][0]/1e3),rho=float(o[5][0]),W=float(o[7][0][0]),H=float(o[7][1][0]),C=float(o[9][0]),tiers=int(o[10][0]),x=[round(float(v),6) for v in x],gap=[(a,round(b*1e3,2)) for a,b in gaplist(x,m,fam)],m=[int(v) for v in m])
if __name__=='__main__':
    fam,chem,seed,secs=sys.argv[1],sys.argv[2],int(sys.argv[3]),float(sys.argv[4])
    e,ne,ns=search(fam,chem,seed,secs);b=e[0] if e else None
    print(json.dumps(dict(fam=fam,chem=chem,seed=seed,evaluated=ne,burned=ns,J=b and float(b[0]),peak=b and float(b[3]),**(describe(b[1],b[2],fam,chem) if b else {}))))
