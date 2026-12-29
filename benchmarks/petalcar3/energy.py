"""Where every watt goes: the car at a steady speed and in the WLTC cycle, what can be won back, and what cold conductors would cost."""
import numpy as np
from . import vehicle as v
def steady(kmh,aux=250.):
    u=kmh/3.6; m=v.total(2)[0]; air=.5*v.RHO*v.CDA*u**3; roll=v.CRR*m*v.G*u; P=air+roll
    w=u/v.WMAX/v.RFR*v.RATIO; T=P/u*v.RFR/v.RATIO/.985; o=dict(air=air,tyres=roll,copper=21.6e3*(T/v.TF)**2,wind_of_the_rotors=2900*w**3,strands=300*w**2,gears=.012*P+90*w+25,inverter=60+.010*P+1800*(T/v.TF)**2*.6,lights_computers_cabin=aux)
    o['battery']=.004*sum(o.values()); t=sum(o.values()); heat=sum(o[k] for k in('copper','wind_of_the_rotors','strands','gears','inverter','battery'))
    return o,t,dict(battery_to_wheels=P/(t-aux),heat_W=heat)
def cycle():
    """WLTC with the driver: kinetic energy that comes back"""
    a=v.cycle()[0]; b=v.cycle(regen=0.)[0]; return dict(with_braking_kWh=a,without=b,saved=1-a/b)
def heat_engine(Q,Th=70.,Ta=25.,share=.45,kg_per_W=.05,kmh=110):
    """best allowed by nature and a good small machine (share of the limit); minus what its weight costs in rolling"""
    c=1-(Ta+273)/(Th+273); W=Q*c*share; kg=5+kg_per_W*W; cost=v.CRR*kg*v.G*kmh/3.6/.9; return dict(limit=c,limit_W=Q*c,machine_W=W,weight_kg=kg,weight_costs_W=cost,net_W=W-cost)
def cold(T,cop_share,I=400.,leads=6,static=3.,ac=0.):
    """electricity to keep the conductors of a motor at T. Best current leads: 1.0*I*sqrt(L0*(Th^2-Tc^2)) each; static: W through the insulation; ac: W of alternating losses at T"""
    L0=2.44e-8; Th=310.; q=leads*I*np.sqrt(L0*(Th**2-T**2))
    Q=q*.5+static+ac; cop=T/(Th-T)*cop_share; return dict(leads_W=q*.5,cold_W=Q,electric_W=Q/cop)      # .5: a lead made for the peak current brings in about half of its best heat when it carries almost none
def warm(kmh=110,air=25.,face=.050,share=.25,eff=.5):
    """how much warmer than the air the cooling liquid gets: radiator face, share of the speed that goes through it, effectiveness"""
    Q=steady(kmh)[2]['heat_W']; return dict(heat_W=Q,liquid_above_air_K=Q/(face*share*kmh/3.6*v.RHO*1005*eff))
def burst(seconds=10.,loss=.04,kg=60.,c=600.):
    """rise of motor, gears, inverter and oil together after full power, if no heat leaves"""
    return dict(heat_kW=v.PR*loss/1e3,rise_K=v.PR*loss*seconds/kg/c)
CELLS={'P50B (NCA, tubular), 18 Wh and 71 g':(18/.071,60*3.2/.071),            # datasheet: 60 A. 3.2 V under load is an assumption
 'LFP power cell 26650, 8.58 Wh and 76 g':(8.58/.076,120*2.5/.076),              # datasheet: 120 A for 10 s. 2.5 V under load is an assumption
 'BYD short blade 2 (LMFP), press figures':(160.,160.*16*.85)}                   # 160 Wh/kg and 16C come from the press, not from a datasheet. 15 % less voltage under load is an assumption
def battery(kwh=59.,kw=940.):
    """the box of today with three kinds of cell: kg of cells for the energy, for the power, and of the whole pack (1.35 times the cells)"""
    return {n:dict(cells_for_energy_kg=round(kwh*1e3/e),cells_for_power_kg=round(kw*1e3/p),pack_kg=round(max(kwh*1e3/e,kw*1e3/p)*1.35)) for n,(e,p) in CELLS.items()}
if __name__=='__main__':
    print(warm(),warm(50),burst())
    for k in(50,110,130):
        o,t,e=steady(k); print(k,'km/h total %.0f W, %.2f kWh/100 km'%(t,t/k/10),{a:round(float(b)) for a,b in o.items()},{a:round(float(b),3) for a,b in e.items()})
    print(cycle()); print(heat_engine(steady(110)[2]['heat_W']))
    print('77 K',cold(77.,.15),'30 K',cold(30.,.08))
    for a,b in battery().items(): print(a,b)
