"""Hot spot of a litz ribbon with oil on both faces. Resistivity follows the temperature. Laminar channel."""
import numpy as np
RIB=1.2e-3;CH=.35e-3;FR=.555      # ribbon, oil channel, copper share of the ribbon  -> total fill .43
def hot(J,rad,extra=0.,k=1.0,koil=.13,Toil=60.,flow=1.0,Q=None,nu=8.23,rib=RIB,ch=CH,fr=FR,t_end=None):
    """J in A/m2 rms; extra = strand loss relative to copper loss at 155 C ; flow kg-free litres per s for both windings; Q total heat W at 155 C"""
    T=155.
    for _ in range(60):
        rho=1.72e-8*(1+.00393*(T-20)); s=(rho/(1.72e-8*1.5306))
        q=rho*J**2*fr*(1+extra/s**2)*rib/2
        rise=(Q*s if Q else 0)/(flow*800*2.2)
        Tn=Toil+rise+q/(nu*koil/(2*ch))+q*rib/2/2/k
        if Tn>900: return 900.
        T=.5*T+.5*Tn
    return T
if __name__=='__main__':
    for J in(50e6,70e6,91e6,100e6,114e6): print(J/1e6,hot(J,0,.02,Q=46e3*(J/91e6)**2))
