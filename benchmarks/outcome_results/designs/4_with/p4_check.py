"""Second method: send real random symbols through the same channel, separate them with a channel that was itself measured with noise, count wrong bits."""
import numpy as np
from p4_sim import run
rng=np.random.default_rng(5); tot=[0,0,0]
def gray(n): return n^(n>>1)
def hook(f,H,N0,b,p,ns=60):
    Nr,Nt=H.shape; n0=N0/p['est']; cn=lambda *s:(rng.normal(size=s)+1j*rng.normal(size=s))/np.sqrt(2)
    He=H+cn(Nr,Nt)*np.sqrt(n0/(4*Nt))                                    # training with codes as long as Nt, four times
    W=np.linalg.solve(He.conj().T@He/N0+np.eye(Nt),He.conj().T/N0); bias=np.real(np.einsum('ij,ji->i',W,He))
    L=np.where(b>1,2**(b//2),2); ai=rng.integers(0,1<<30,(Nt,ns))%L[:,None]; aq=rng.integers(0,1<<30,(Nt,ns))%L[:,None]
    nrm=np.where(b>1,np.sqrt(3/(2*(L**2-1.))),1.)[:,None]; one=(b==1)[:,None]; on=(b>0)[:,None]
    x=((2*ai-L[:,None]+1)+1j*np.where(one,0,2*aq-L[:,None]+1))*nrm; x=np.where(on,x,1.)
    y=H@(x+cn(Nt,ns)*10**(p['evm']/20))+cn(Nr,ns)*np.sqrt(n0); z=(W@y)/bias[:,None]/nrm
    di=np.clip(np.round((z.real+L[:,None]-1)/2),0,L[:,None]-1).astype(int); dq=np.clip(np.round((z.imag+L[:,None]-1)/2),0,L[:,None]-1).astype(int)
    pc=np.vectorize(lambda v:bin(v).count('1'))
    ei=pc(gray(ai)^gray(di)).sum(1); eq=np.where(b>1,pc(gray(aq)^gray(dq)).sum(1),0); e=np.where(b>0,ei+eq,0)
    n=b.sum()*ns; tot[0]+=e.sum(); tot[1]+=n
    big=e[b>0]/(b[b>0]*ns); print(f"  f={f/1e3:.0f} kHz: {n} bits sent, {e.sum()} wrong = {e.sum()/n:.4f}; mean of the worst tenth of the streams {np.sort(big)[-len(big)//10:].mean():.4f}")
r=run(nf=5,hook=hook); print(f"rate {r:.3g} bit/min, measured share of wrong bits {tot[0]/tot[1]:.4f}")
