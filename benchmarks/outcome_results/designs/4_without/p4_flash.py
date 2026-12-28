"""Problem 4: 56 bits in ONE radio flash from 28 cells; 2 bits per cell = which one of 4 switched
oscillators (2 polarizations x 2 frequencies) fires. The wall divides every field amplitude by 1e9."""
import numpy as np, sys
c=2.998e8; kB=1.381e-23
P=dict(nx=4,ny=7,pitch=0.50,ap=0.48,D=0.70,f1=0.75e9,f2=1.10e9,Q=5.0,Z1=12.,Z2=8.5,V=90e3,
       eta_tx=0.40,loss_rx=0.85,Tsys=120.,wall=1e-9,jit=0.7e-9,fs=2.5e9,xpol=0.05,Vspread=0.05,
       T0=2.5e-9,Twin=12e-9,Herr=0.05,sync=0.4e-9)
def coupling(p,f):
    """28x28 aperture-to-aperture field coupling over the gap D (plane waves, uniform square apertures)."""
    k=2*np.pi*f/c; n=241; K=np.linspace(-1,1,n)*k; dk=K[1]-K[0]
    A=lambda q:np.sqrt(p['ap']/(2*np.pi))*np.sinc(q*p['ap']/2/np.pi)   # unit energy over all q; |q|>k is lost
    kx,ky=np.meshgrid(K,K,indexing='ij'); kz2=k*k-kx**2-ky**2; ok=kz2>0
    W=np.where(ok,(A(kx)*A(ky))**2*np.exp(-1j*np.sqrt(np.maximum(kz2,0))*p['D']),0)*dk*dk
    ex=np.exp(1j*np.outer(np.arange(p['nx'])*p['pitch'],K)); ey=np.exp(1j*np.outer(np.arange(p['ny'])*p['pitch'],K))
    G=ex@W@ey.T                                     # by |dx|,|dy|
    ix,iy=[a.ravel() for a in np.meshgrid(range(p['nx']),range(p['ny']),indexing='ij')]
    return G[abs(ix[:,None]-ix),abs(iy[:,None]-iy)]
def pulse(f,Q,t,t0):
    x=t-t0[...,None]; return np.where(x>0,np.exp(-np.pi*f*x/Q)*np.sin(2*np.pi*f*x),0.)
def run(p,trials,seed=1,verbose=True):
    rng=np.random.default_rng(seed); nc=p['nx']*p['ny']; N=128; fs=p['fs']; os=8
    fr=np.fft.rfftfreq(N,1/fs); use=(fr>0.45e9)&(fr<1.2499e9)
    H=np.zeros((len(fr),nc,nc),complex)
    for i in np.where(use)[0]: H[i]=coupling(p,fr[i])
    C=[1/(4*f)/Z for f,Z in((p['f1'],p['Z1']),(p['f2'],p['Z2']))]   # quarter-wave line capacitance
    Est=[.5*x*p['V']**2 for x in C]; Erad=[e*p['eta_tx'] for e in Est]
    N0=kB*p['Tsys']
    t=np.arange(N*os)/fs/os
    def spec(f,E,t0,sc):      # spectrum (sampled at fs, ideal antialias filter), energy E at the TX aperture
        s=pulse(f,p['Q'],t,t0); e0=(pulse(f,p['Q'],t,np.array([0.]))**2).sum()/fs/os
        return np.fft.rfft(s,axis=-1)[...,:len(fr)]/os*(np.sqrt(E/e0)*sc)[...,None]
    amp=p['wall']*np.sqrt(p['loss_rx'])
    # receiver filter: per frequency MMSE inverse of the known coupling matrix (measured or calculated beforehand)
    snrd=np.mean(Erad)*amp**2/N0
    W=np.zeros_like(H)
    for i in np.where(use)[0]:
        # the receiver only knows the matrix with a relative error Herr on every element
        h=H[i]*(1+p['Herr']*(rng.standard_normal((nc,nc))+1j*rng.standard_normal((nc,nc)))/np.sqrt(2)); W[i]=np.linalg.solve(h.conj().T@h+np.eye(nc)*(1/snrd),h.conj().T)
    tm=[spec(f,1.,np.array([0.]),np.array([1.]))[0]*use for f in(p['f1'],p['f2'])]
    # analytic matched filters whitened by the mean output noise of W
    nout=np.array([np.mean(np.sum(abs(W[i])**2,1)) if use[i] else np.inf for i in range(len(fr))])
    gain=np.array([np.mean(abs(np.diag(W[i]@H[i]))) if use[i] else 0 for i in range(len(fr))])
    mf=[np.conj(x)*gain/nout for x in tm]
    nrm=[np.sqrt(np.sum(abs(x)**2*gain**2/nout)) for x in tm]
    lagmax=int(round((2*p['T0'])*fs*4))      # arrival search range, 0.1 ns steps
    err=np.zeros(2*nc); cellerr=0; 
    for _ in range(trials):
        sym=rng.integers(0,4,nc); t0=np.maximum(p['T0']+p['jit']*rng.standard_normal(nc)+rng.uniform(-1,1)*p['sync'],0)
        sc=1+p['Vspread']*rng.standard_normal(nc)
        S=np.zeros((2,nc,len(fr)),complex)
        for m in range(4):
            j=np.where(sym==m)[0]
            if len(j): 
                s=spec((p['f1'],p['f2'])[m&1],Erad[m&1],t0[j],sc[j]); S[m>>1,j]+=s; S[1-(m>>1),j]+=p['xpol']*s
        Y=np.einsum('fij,pjf->pif',H,S)*amp
        n=rng.standard_normal((2,nc,N))*np.sqrt(N0/2*fs)           # white, double sided N0/2
        n[:,:,int(round(p['Twin']*fs)):]*=1
        y=np.fft.irfft(Y,N)+n; 
        gate=np.zeros(N); gate[:int(round(p['Twin']*fs))]=1; Y=np.fft.rfft(y*gate)
        Z=np.einsum('fij,pjf->pif',W,Y)
        st=np.zeros((4,nc))
        for m in range(4):
            q=np.zeros((nc,N*4),complex); q[:,:len(fr)]=Z[m>>1]*mf[m&1]
            st[m]=np.max(abs(np.fft.ifft(q,axis=1))[:,:lagmax+1],1)/nrm[m&1]
        d=st.argmax(0); x=d^sym; err[:nc]+=x&1; err[nc:]+=x>>1
    ber=err/trials
    diag=[float(np.sum(abs(tm[k][:]*np.array([H[i,9,9] for i in range(len(fr))]))**2)/np.sum(abs(tm[k])**2)) for k in(0,1)]
    r=dict(C_pF=[x*1e12 for x in C],E_store_J=Est,E_rad_J=Erad,direct_power_coupling=diag,
      EsN0_direct=[Erad[k]*amp**2*diag[k]/N0 for k in(0,1)],ber_mean=float(ber.mean()),ber_worst_bit=float(ber.max()),
      bits_per_min=56/p['Twin']*60)
    if verbose:
        for k,v in r.items(): print(k,v)
    return r
if __name__=='__main__':
    pass
