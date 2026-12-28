"""Ultrasound through the wall, many transducers at once. One-way link, no knowledge of the message at the receiver.
Every sender element drives its own data stream; receiver separates them (regularised inverse of the measured channel matrix).
Wall loss = the larger of (a) the stated 1e-4 in amplitude and (b) a pessimistic material loss that grows with frequency;
spreading, oblique incidence and directivity are charged ON TOP of it."""
import numpy as np, math, sys, json
kT=1.380649e-23*293.15
def J1(x):
    t=np.linspace(0,np.pi,201); x=np.asarray(x)[...,None]
    y=np.cos(t-x*np.sin(t)); return ((y[...,1:]+y[...,:-1])/2).sum(-1)*(t[1]-t[0])/np.pi
_x=np.linspace(0,12,2401); _d=np.where(_x<1e-6,1.0,2*J1(_x)/np.maximum(_x,1e-9))
def dirv(x): return np.interp(x,_x,_d)
def Q(x): return 0.5*math.erfc(x/math.sqrt(2))
def ber(b,s):                       # uncoded Gray QAM (b even), PAM-like factor for odd b, BPSK b=1
    if b==1: return Q(math.sqrt(2*s))
    M=2**b; return 4/b*(1-2**(-b/2))*Q(math.sqrt(3*s/(M-1)))
smin=np.array([0]+[next(s for s in 10**np.arange(0,9,.01) if ber(b,s)<=0.0095) for b in range(1,21)])
def bits(s,cap): 
    b=np.searchsorted(smin,s,side='right')-1; b=np.minimum(b,cap); return np.where(b>1,b-b%2,b)          # only square constellations, or two phases
D=dict(f1=30e3,f2=190e3,c=2800.,d=0.4,a=0.009,       # band Hz, mean wave speed m/s, wall m, element radius m
  Nty=8,Ntz=128,pt=0.020,                            # sender grid and pitch
  Nry=16,Nrz=128,pr=0.020,gapy=0.58,                  # receiver grid (half on each side), lateral gap m
  Pac=1000.,                                          # total sound power into the brick, W
  wall=1e-4,al100=50.,p=1.5,                         # stated amplitude factor; material loss dB/m at 100 kHz, exponent
  eta=0.1,NF=10**0.3,Ldrv=1.0,                       # receiver conversion, noise factor
  evm=-42.,adc=-70.,est=1.25,refl=0.5,scat=0.5,cap=12, # sender distortion dB, ADC floor dB, channel estimate penalty, reflection per pass, scattered share
  tilt=45.,wtop=10.,cp=1e-3,Tu=8e-3,train=0.03)
def run(P=None,nf=7,seed=1,verbose=False,hook=None,**kw):
    p=dict(D); p.update(kw); rng=np.random.default_rng(seed)
    yt=(np.arange(p['Nty'])-(p['Nty']-1)/2)*p['pt']; zt=(np.arange(p['Ntz'])-(p['Ntz']-1)/2)*p['pt']
    y0=yt[-1]+p['a']+p['gapy']+p['a']; h=p['Nry']//2
    yr=np.concatenate([-(y0+np.arange(h)*p['pr'])[::-1],y0+np.arange(h)*p['pr']]); zr=(np.arange(p['Nrz'])-(p['Nrz']-1)/2)*p['pr']
    T=np.array([(y,z) for y in yt for z in zt]); R=np.array([(y,z) for y in yr for z in zr]); Nt,Nr=len(T),len(R)
    T=T+rng.uniform(-.003,.003,T.shape); R=R+rng.uniform(-.003,.003,R.shape)
    lat2=((R[:,None,:]-T[None,:,:])**2).sum(-1); dmin=math.sqrt((yr[h]-p['a']-yt[-1]-p['a'])**2+p['d']**2)
    ar=math.pi*p['a']**2; B=p['f2']-p['f1']; fs=p['f1']+B*(np.arange(nf)+.5)/nf; wf=np.exp(np.log(p['wtop'])*np.linspace(0,1,nf)); wf/=wf.mean(); tot=[];ex=[]
    for f,wt in zip(fs,wf):
        k=2*np.pi*f/p['c']; ka=k*p['a']; q=ka**2/(1-J1(2*ka)/ka)
        H=np.zeros((Nr,Nt),complex); mean=np.zeros((Nr,Nt))
        for n in range(3):
            X=p['d']*(2*n+1); r=np.sqrt(lat2+X*X); ct=X/r; ta=math.radians(p['tilt'])
            dy=R[:,None,0]-T[None,:,0]; side=np.where(np.arange(Nt)//p['Ntz']%2,1.,-1.)          # sender columns lean left, right, left...
            c1=np.clip((X*math.cos(ta)+dy*side*math.sin(ta))/r,-1,1); c2=np.clip((X*math.cos(ta)+abs(dy)*math.sin(ta))/r,-1,1)
            dd=(dirv(ka*np.sqrt(1-c1**2))*dirv(ka*np.sqrt(1-c2**2)))**2*(c1>0)*np.maximum(c2,0)
            mat=(p['al100']*(f/1e5)**p['p'])*r                       # dB by the material on this path
            loss=np.maximum(-20*math.log10(p['wall']),mat)           # dB, never better than the stated rule
            g=q*dd*ar/(4*np.pi*r**2)*10**(-loss/10)*(p['refl']**(2*n))
            H+=np.sqrt(g*(1-p['scat']))*np.exp(-1j*k*r); mean+=g*p['scat']
        H+=np.sqrt(mean/2)*(rng.normal(size=H.shape)+1j*rng.normal(size=H.shape))
        H=H*math.sqrt(p['Pac']*wt/Nt*p['eta'])                          # sqrt(W) per stream over whole band
        N0=kT*p['NF']*B*p['est']+10**(p['adc']/10)*np.mean((abs(H)**2).sum(1))
        G=np.linalg.inv(H.conj().T@H/N0+np.eye(Nt)); s=1/np.real(np.diag(G))-1
        s=1/(1/np.maximum(s,1e-9)+10**(p['evm']/10)); b=bits(s,p['cap']); hook and hook(f,H,N0,b,p); tot.append(b.sum()); ex.append(np.median(10*np.log10(s)))
        if verbose: print(f"  f={f/1e3:5.0f} kHz  mean gain {10*np.log10((abs(H)**2).mean()/(p['Pac']*wt/Nt*p['eta'])):6.1f} dB  median SINR {ex[-1]:5.1f} dB  bits/stream {b.mean():5.2f}")
    eff=p['Tu']/(p['Tu']+p['cp'])*(1-p['train']); rate=np.mean(tot)*B*eff
    if verbose: print(f"  Nt={Nt} Nr={Nr} dmin={dmin:.3f} m  sender {p['Nty']*p['pt']:.2f}x{p['Ntz']*p['pt']:.2f} m receiver 2x{h*p['pr']:.2f}x{p['Nrz']*p['pr']:.2f} m eff={eff:.3f}")
    return rate*60
if __name__=='__main__':
    print('base',f"{run(verbose=True):.3g} bit/min")
    for k in [dict(scat=0.0),dict(scat=1.0),dict(wall=1e-5),dict(wall=1e-6),dict(al100=0),dict(al100=80),dict(Pac=100),dict(evm=-30),dict(eta=0.01),dict(Nrz=64,Ntz=64),dict(Nty=1,Ntz=1,Pac=10.),]:
        print(k,f"{run(nf=3,**k):.3g}",flush=True)
