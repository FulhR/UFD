"""Referee, problem 4 design Q: capacity of the sensor/sender grid with a scattered field that obeys the wave equation (random plane waves, not independent numbers)."""
import numpy as np, math
from math import erfc
r=np.random.default_rng(2); c=2800.;kT=1.38e-23*293
yt=(np.arange(8)-3.5)*.02; z=(np.arange(128)-63.5)*.02; off=yt[-1]+.018+.58
yr=np.concatenate([-(off+np.arange(8)*.02),off+np.arange(8)*.02])
T=np.array([(a,b) for a in yt for b in z])+r.uniform(-.003,.003,(1024,2)); R=np.array([(a,b) for a in yr for b in z])+r.uniform(-.003,.003,(2048,2))
def Q(x): return .5*erfc(x/2**.5)
def need(b):
    M=2**b
    for s in np.arange(0,70,.05):
        g=10**(s/10)
        if 4/b*(1-M**-.5)*Q(math.sqrt(3*g/(M-1)))<=.0095: return s
th={b:need(b) for b in(2,4,6,8,10,12)}
def rate(f,wt,phys,scat=.5,Pac=1000.,eta=.1,wall=80.,al=50.):
    k=2*np.pi*f/c; dy=R[:,None,0]-T[None,:,0]; dz=R[:,None,1]-T[None,:,1]; rr=np.sqrt(dy**2+dz**2+.16)
    loss=np.maximum(wall,al*(f/1e5)**1.5*rr); ar=np.pi*.009**2
    # 45 degree wedge: gain near 1 in the wanted direction, piston of ka; intensity gain toward direction approximated by Gaussian of the main lobe
    ka=k*.009; q=max(1,ka**2); side=np.where((np.arange(1024)//128)%2,1.,-1.)
    c1=np.clip((.4*.7071+dy*side*.7071)/rr,-1,1); c2=np.clip((.4*.7071+abs(dy)*.7071)/rr,-1,1)
    D=lambda co:np.where(co>0,np.maximum(np.exp(-(ka**2)*(1-co**2)/4),1e-3),1e-3)
    G=q*D(c1)**2*D(c2)**2*ar/(4*np.pi*rr**2)*10**(-loss/10)
    H=np.sqrt(G*(1-scat))*np.exp(-1j*k*rr)
    if phys:   # incoming and outgoing plane waves over half space
        P=3000; u=lambda n:(lambda ct,ph:np.stack([np.sqrt(1-ct**2)*np.cos(ph),np.sqrt(1-ct**2)*np.sin(ph)],1))(np.sqrt(r.uniform(0,1,n)),r.uniform(0,2*np.pi,n))
        A=np.exp(1j*k*R@u(P).T); C=np.exp(1j*k*T@u(P).T); S=(A*((r.standard_normal(P)+1j*r.standard_normal(P))/2**.5))@C.T/np.sqrt(P)
        A2=None
    else: S=(r.standard_normal(H.shape)+1j*r.standard_normal(H.shape))/2**.5
    H=(H+np.sqrt(G*scat)*S)*np.sqrt(Pac*wt/1024*eta)
    N0=kT*2*160e3*1.25+1e-7*np.mean((abs(H)**2).sum(1))
    s=1/np.real(np.diag(np.linalg.inv(H.conj().T@H/N0+np.eye(1024))))-1; s=1/(1/np.maximum(s,1e-9)+10**-4.2); sd=10*np.log10(s)
    b=np.zeros(1024)
    for n in th: b[sd>=th[n]]=n
    ev=np.linalg.svd(H,compute_uv=False)**2/N0
    return b.sum(),np.median(sd),int((ev>10).sum())
if __name__=='__main__':
    fs=30e3+160e3*(np.arange(5)+.5)/5; w=np.exp(np.log(10)*np.linspace(0,1,5)); w/=w.mean()
    for ph in(False,True):
        x=[rate(f,a,ph) for f,a in zip(fs,w)]
        print('wave-equation scattering' if ph else 'independent numbers',[(int(f/1e3),int(b),round(m,1),n) for f,(b,m,n) in zip(fs,x)],'bit/min %.3g'%(np.mean([b for b,_,_ in x])*160e3*.862*60))
    print('min distance',math.sqrt(.58**2+.4**2))
    # one message of 56 bits
    print('56 bits in one 9 ms symbol: %.3g ; one pulse with 0.7 ms of flight spread and echoes %.3g ; with flight and pulse only (%.2f ms) %.3g ; with 6 s training %.3g'%(56/9e-3*60,56/.7e-3*60,(math.sqrt(.76**2+.4**2)/c+5e-5)*1e3,56/(math.sqrt(.76**2+.4**2)/c+5e-5)*60,56/6*60))
