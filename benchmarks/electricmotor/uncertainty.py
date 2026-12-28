"""400 random combinations of the uncertain inputs, mostly pessimistic."""
import multiprocessing as mup
from .design import *
from . import heat
d0=D(h=1e-3); V=d0['v']
def one(s):
    r=np.random.default_rng(s); U=r.uniform
    br=BR*r.normal(1,.012); gap=U(1.4e-3,2.0e-3); fr=U(.50,.58); q=U(.75,1.25); k=U(.8,1.7); To=U(50,75); sm=U(1.,1.35); air=U(.8,2.); ed=U(1,2.5); ends=U(.93,1.)
    out=[]
    d=design(tuple(X)+tuple(V0),PP,2,om=OM,h=1e-3,gap=gap,ff=fr*.7742,br=br)
    act=d['active']; mass=act+(d['mass']-act)*sm
    G=d['G']*ends**2
    def st(P,extra_mag=0):
        T=P/2/OM+(d['Leddy']*ed+d['Lair']*air)/2/OM; L=2*T*T/G; J=np.sqrt(L/2/(RHO_E*d['g']['Vcu'])); 
        return heat.hot(J,0,d['Leddy']*ed/L,k=k,Toil=To,flow=1.,Q=L+d['Leddy']*ed,nu=8.23*q,fr=fr),J/1e6,L
    h1,J1,L1=st(895e3); h2,_,_=st(480e3)
    return mass,h1,h2,J1,L1+d['Leddy']*ed+d['Lair']*air
if __name__=='__main__':
    with mup.get_context('fork').Pool(4) as P: R=np.array(P.map(one,range(400)))
    print('mass',np.percentile(R[:,0],[2.5,50,97.5]).round(2),'<=12.1:',np.mean(R[:,0]<=12.1),' <=15.2',np.mean(R[:,0]<=15.2))
    print('hot 895 steady',np.percentile(R[:,1],[2.5,50,97.5]).round(0),'<=200:',np.mean(R[:,1]<=200),'<=220',np.mean(R[:,1]<=220))
    print('hot 480 steady',np.percentile(R[:,2],[2.5,50,97.5]).round(0),'J',np.percentile(R[:,3],[2.5,50,97.5]).round(0),'loss kW',np.percentile(R[:,4]/1e3,[2.5,50,97.5]).round(1)); print('all',np.mean((R[:,0]<=12.1)&(R[:,1]<=200)))
