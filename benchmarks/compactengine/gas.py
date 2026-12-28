"""Shifting-equilibrium LOX/CH4 expansion (Cantera, NASA polynomials)."""
import cantera as ct, numpy as np
from scipy.optimize import brentq
R=8314.462618
SP=['CH4','O2','H2O','CO2','CO','H2','OH','H','O','HO2']
def mk():
    allsp={s.name:s for s in ct.Species.list_from_file('nasa_gas.yaml')}
    return ct.Solution(thermo='ideal-gas',species=[allsp[s] for s in SP])
# liquid enthalpies at normal boiling point, J/mol (NASA CEA library: CH4(L) 111.643 K, O2(L) 90.17 K)
HL={'CH4':-89.233e3,'O2':-12.979e3}; W={'CH4':16.04246e-3,'O2':31.9988e-3}
class Exp:
    def __init__(s,pc,mr,dh=0.0):
        g=s.g=mk(); s.pc=pc
        h=(HL['CH4']/W['CH4']+mr*HL['O2']/W['O2'])/(1+mr)+dh
        yf=1/(1+mr); g.TPY=3500,pc,{'CH4':yf,'O2':1-yf}
        g.equilibrate('TP'); g.HP=h,pc; g.equilibrate('HP',rtol=1e-9)
        s.h0=g.enthalpy_mass; s.s0=g.entropy_mass; s.T0=g.T; s.M0=g.mean_molecular_weight; s.rho0=g.density
        s.cp0=g.cp_mass
        # table
        P=pc*np.logspace(0,-4.6,240); r=[];u=[];T=[];Mw=[]
        for p in P:
            g.SP=s.s0,p; g.equilibrate('SP',rtol=1e-9)
            r.append(g.density);u.append(np.sqrt(max(0,2*(s.h0-g.enthalpy_mass))));T.append(g.T);Mw.append(g.mean_molecular_weight)
        s.P=P;s.rho=np.array(r);s.u=np.array(u);s.T=np.array(T);s.W=np.array(Mw)
        G=s.rho*s.u
        i=np.argmax(G); lp=np.log(P)
        from scipy.interpolate import CubicSpline
        s.lG=CubicSpline(-lp,G); s.iu=CubicSpline(-lp,s.u); s.ir=CubicSpline(-lp,np.log(s.rho)); s.iT=CubicSpline(-lp,s.T)
        from scipy.optimize import minimize_scalar
        o=minimize_scalar(lambda x:-s.lG(x),bounds=(-lp[i-2],-lp[i+2]),method='bounded',options=dict(xatol=1e-10))
        s.pt=np.exp(-o.x); s.Gt=-o.fun; s.cstar=pc/s.Gt
    def exit(s,eps):
        f=lambda x:s.Gt/s.lG(x)-eps
        x=brentq(f,-np.log(s.pt)+1e-6,-np.log(s.P[-1]))
        return np.exp(-x),float(s.iu(x)),float(s.iT(x))
    def isp(s,eps,pa=0.0):
        p,u,T=s.exit(eps); return (u+(p-pa)*eps/s.Gt)/9.80665
