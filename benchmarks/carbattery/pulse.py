"""Ten-second full-power pulses with a porous-electrode (DFN) model. Electrode data of the measured Molicel P45B (JES 2026, doi 10.1149/1945-7111/aea1c1), open-circuit curves of Chen 2020."""
import warnings;warnings.filterwarnings('ignore')
import pybamm,numpy as np,json,sys,time;pybamm.set_logging_level('ERROR')
FAR=96485.33
def params(q=2.80,ep=.206,en=.273,es=.40,T=298.15,sep=12e-6,scale=1.):
    """q: mAh/cm2 per side; loads keep the coating composition of the P45B (thickness set by q and porosity)"""
    p=pybamm.ParameterValues('Chen2020'); a=1e-4
    ap,an=.717/(1-.206),.643/(1-.273)
    Lp=38.9e-6*q/2.80*(1-.206)/(1-ep); Ln=50.8e-6*q/2.80*(1-.273)/(1-en)
    cp,cn=p['Maximum concentration in positive electrode [mol.m-3]'],p['Maximum concentration in negative electrode [mol.m-3]']
    fp,fn=ap*(1-ep),an*(1-en)
    # 0.72 of the positive and 0.90 of the negative range are used between empty and full; capacity per area fixes the concentrations
    Q=q*36e3; cp=Q/(FAR*Lp*fp*.685); cn=Q/(FAR*Ln*fn*.875)
    j0=lambda k,cm:(lambda ce,cs,csm,T:k*pybamm.sqrt(ce/1000)*2*pybamm.sqrt(pybamm.maximum(cs/csm*(1-cs/csm),1e-6)))
    p.update({'Positive electrode thickness [m]':Lp,'Negative electrode thickness [m]':Ln,'Separator thickness [m]':sep,'Separator porosity':es,
     'Positive electrode porosity':ep,'Negative electrode porosity':en,'Positive electrode active material volume fraction':fp,'Negative electrode active material volume fraction':fn,
     'Maximum concentration in positive electrode [mol.m-3]':cp,'Maximum concentration in negative electrode [mol.m-3]':cn,
     'Positive particle radius [m]':3.2e-6,'Negative particle radius [m]':2.9e-6,'Positive particle diffusivity [m2.s-1]':1.1e-13,'Negative particle diffusivity [m2.s-1]':6.18e-14,
     'Positive electrode exchange-current density [A.m-2]':j0(4.20*scale,cp),'Negative electrode exchange-current density [A.m-2]':j0(3.19*scale,cn),
     'Electrolyte diffusivity [m2.s-1]':2.98e-10,'Electrode width [m]':1.,'Electrode height [m]':1e-4,'Nominal cell capacity [A.h]':q*1e-3,
     'Lower voltage cut-off [V]':1.5,'Upper voltage cut-off [V]':4.4,'Ambient temperature [K]':T,'Initial temperature [K]':T,'Current function [A]':q*1e-3})
    return p,cp,cn
def at(soc): return .27+.685*(1-soc),.015+.875*soc
def pulse(crate,soc,t=10,**k):
    p,cp,cn=params(**k);q=k.get('q',2.80);y,x=at(soc);i=q*crate
    p.update({'Current function [A]':i*1e-3,'Initial concentration in positive electrode [mol.m-3]':y*cp,'Initial concentration in negative electrode [mol.m-3]':x*cn})
    m=pybamm.lithium_ion.DFN({'cell geometry':'arbitrary'})
    s=pybamm.Simulation(m,parameter_values=p,var_pts={'x_n':16,'x_s':8,'x_p':16,'r_n':20,'r_p':20},solver=pybamm.IDAKLUSolver())
    r=s.solve([0,t],t_interp=np.linspace(0,t,21)); V=r['Voltage [V]'].entries; ocv=float(r['Bulk open-circuit voltage [V]'].entries[0]); 
    return dict(V0=ocv,V=float(V[-1]),end=float(r.t[-1]),asr=(ocv-float(V[-1]))/i*1000,ce=float(r['Electrolyte concentration [mol.m-3]'].entries.min()),Vs=[float(v) for v in V[::5]])
if __name__=='__main__':
    t=time.time()
    for s in(.1,.3,.5,.8,1.): print('soc',s,pulse(1,s))
    print(time.time()-t)
    for c in(2,8,12,16.3,20): print('C',c,pulse(c,.3))
    for k in(dict(q=2.),dict(q=3.6),dict(q=5),dict(q=3.6,ep=.3,en=.35)): print(k,pulse(16.3,.3,**k))
    print(time.time()-t)
