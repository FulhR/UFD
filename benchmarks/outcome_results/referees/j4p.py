"""Referee, problem 4 design P: own simulation of the 56-bit flash. Coupling by FFT-free angular spectrum on a 0.02 k grid, time-domain gate, array filter + envelope detection."""
import numpy as np, sys
from multiprocessing import Pool
c=2.998e8;kB=1.380649e-23;fs=2.5e9;N=128
ix,iy=[a.ravel() for a in np.meshgrid(range(4),range(7),indexing='ij')]; nc=28
fr=np.fft.rfftfreq(N,1/fs); use=np.where((fr>.45e9)&(fr<1.249e9))[0]
def Hf(f,a=.48,p=.5,D=.7):
    k=2*np.pi*f/c; n=301; th=(np.arange(n)+.5)/n*np.pi/2; ph=(np.arange(400)+.5)/400*2*np.pi
    T,Ph=np.meshgrid(th,ph,indexing='ij'); qx=k*np.sin(T)*np.cos(Ph); qy=k*np.sin(T)*np.sin(Ph)
    w=k*k*np.sin(T)*np.cos(T)*(np.pi/2/n)*(2*np.pi/400)*(a/2/np.pi)**2*(np.sinc(qx*a/2/np.pi)*np.sinc(qy*a/2/np.pi))**2*np.exp(-1j*k*np.cos(T)*D)
    G=np.array([[np.sum(w*np.cos(qx*i*p)*np.cos(qy*j*p)) for j in range(7)] for i in range(4)])
    return G[abs(ix[:,None]-ix),abs(iy[:,None]-iy)]
H=np.array([Hf(fr[i]) for i in use])
F0=(.75e9,1.10e9); Es=(.5*(1/(4*.75e9)/12)*140e3**2,.5*(1/(4*1.1e9)/8.5)*140e3**2)
to=np.arange(N*16)/fs/16
def spec(f,Q,t0):   # unit energy, analytic spectrum of damped sine, one per t0 (nb, len(use))
    x=to-np.atleast_1d(t0)[:,None]; s=np.where(x>0,np.exp(-np.pi*f*np.maximum(x,0)/Q)*np.sin(2*np.pi*f*x),0)
    e=(np.exp(-2*np.pi*f*to/Q)*np.sin(2*np.pi*f*to)**2).sum()/fs/16
    return np.fft.rfft(s,axis=1)[:,use]/16/np.sqrt(e)
def run(a):
    eta,Ts,jit,T0,Tw,Q,herr,trials,seed=a; r=np.random.default_rng(seed); N0=kB*Ts; g=1e-9*np.sqrt(.85)
    Er=[eta*e for e in Es]; amp=[np.sqrt(e/N0)*g for e in Er]            # noise density 1
    dH=1+herr*(r.standard_normal(H.shape)+1j*r.standard_normal(H.shape))/2**.5; K=H*dH
    snr=np.mean(np.square(amp)); W=np.array([np.linalg.solve(h.conj().T@h*snr*1+np.eye(nc),h.conj().T) for h in K])
    nv=np.einsum('fij,fij->fi',W,W.conj()).real; ga=np.einsum('fij,fji->fi',W,K)
    lag=np.arange(0,2*T0+.05e-9,.1e-9); ph=np.exp(2j*np.pi*fr[use][None]*lag[:,None])
    tm=[spec(f,Q,0.)[0] for f in F0]; mf=[np.conj(tm[m]*ga.T)/nv.T for m in(0,1)]; nr=[np.sqrt(np.sum(abs(tm[m]*ga.T)**2/nv.T,1)) for m in(0,1)]
    gate=(np.arange(N)<round(Tw*fs)); err=np.zeros((2,nc))
    for _ in range(trials):
        sy=r.integers(0,4,nc); t0=np.maximum(0,T0+jit*r.standard_normal(nc)+r.uniform(-.4e-9,.4e-9)); sc=1+.05*r.standard_normal(nc)
        X=np.zeros((2,nc,len(use)),complex)
        for m in(0,1):
            j=np.where(sy%2==m)[0]
            if len(j): 
                q=spec(F0[m],Q,t0[j])*(amp[m]*sc[j])[:,None]; X[sy[j]//2,j]+=q; X[1-sy[j]//2,j]+=.05*q
        Y=np.zeros((2,nc,N//2+1),complex); Y[:,:,use]=np.einsum('fij,pjf->pif',H,X)
        y=(np.fft.irfft(Y,N,axis=2)*fs/fs+r.standard_normal((2,nc,N))*np.sqrt(fs/2))*gate
        Z=np.einsum('fij,pjf->pif',W,np.fft.rfft(y,axis=2)[:,:,use])
        st=np.array([[abs((Z[p]*mf[m])@ph.T).max(1)/nr[m] for m in(0,1)] for p in(0,1)])   # p,m,cell
        d=st.reshape(4,nc).argmax(0)^sy; err[0]+=d&1; err[1]+=d>>1
    return err/trials
def many(lab,eta=.4,Ts=120.,jit=.5e-9,T0=1.6e-9,Tw=8e-9,Q=6.,herr=.05,tr=750):
    with Pool(4) as P: e=np.mean(P.map(run,[(eta,Ts,jit,T0,Tw,Q,herr,tr,s) for s in range(4)]),0)
    print(f'{lab:44s} mean {e.mean():.4f} worst {e.max():.4f} rate {56/Tw*60:.3g}',flush=True); return e
if __name__=='__main__':
    d=[abs(H[np.argmin(abs(fr[use]-f)),9,9])**2 for f in F0]; print('direct coupling',d,'Es/N0',[.4*Es[m]*1e-18*.85*d[m]/kB/120 for m in(0,1)])
    many('as given')
    many('gate 7 ns',Tw=7.2e-9)
    many('eta .28',eta=.28); many('eta .28 gate 10',eta=.28,Tw=10e-9); many('eta .2 gate 16',eta=.2,Tw=16e-9)
    many('T 160',Ts=160.); many('T 160 gate 10',Ts=160.,Tw=10e-9); many('T 200 gate 12',Ts=200.,Tw=12e-9)
    many('jitter 1, gate 12',jit=1e-9,T0=3e-9,Tw=12e-9); many('eta .3,T 150,jit 1,gate 14',eta=.3,Ts=150.,jit=1e-9,T0=3e-9,Tw=14e-9)
    many('eta .1 gate 16',eta=.1,Tw=16e-9)
    # spark: resistive phase (J. C. Martin) and inductance
    for gas,E,rho in(('SF6 5 bar',35,25),('H2 100 bar',130,7)):
        for Z in(12,8.5): print(gas,'Z',Z,'resistive time ns',88/Z**(1/3)/E**(4/3)*rho**.5,'L/Z at 1 nH ns',1/Z)
