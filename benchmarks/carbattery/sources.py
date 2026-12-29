"""Could something that is not a battery feed the car? 53 kWh used, 960 kW for ten seconds. Printed: kg and litres of the storing part alone."""
import math
E=53e3;P=960e3;MU=4e-7*math.pi
print('supercapacitor-battery hybrid (Skeleton SuperBattery D60 data sheet: 65 Wh/kg, 136 Wh/L, 4.0 kW from a 0.81 kg cell):',round(E/65),'kg',round(E/136),'L')
print('supercapacitors (8 Wh/kg, 10 Wh/L, estimate):',round(E/8),'kg',round(E/10),'L')
s,r=6.4e9,1800;print('carbon flywheel: ideal thin ring at the breaking stress of the fibre, Wh/kg',round(.5*s/r/3600),'; at a third of the stress',round(.5*s/3/r/3600),'; energy let go if it bursts, kg of TNT',round(E*3600/4.184e6,1))
print('superconducting coil: field to hold it in 100 L, T',round((2*MU*E*3600/.1)**.5),'; least structure by the virial theorem at 1 GPa, 1800 kg/m3:',round(E*3600/(1e9/1800)),'kg')
p=30e6;print('air at 300 bar, ideal and isothermal:',round(E*3600/(p*math.log(300))*1e3),'L')
m=E/.55/33.3e3;print('hydrogen at 55% efficiency:',round(m,2),'kg; tank at 5.7% of its weight',round(m/.057),'kg; and still a battery for the 960 kW')
import numpy as np
from . import cell,search
c=float(np.exp(search.SURF['silicon']((np.log(1.4),.34,.27))));e=P/.8116/c;w=cell.dens(1.4,.34,.27,cell.SIL);print('smallest battery that gives 960 kW for 10 s in the electrode model: kWh',round(e/1e3,1),'stack kg',round(e/w[1]),'L',round(e/w[0]))
ev=1.602e-19;dose,events,beam=4.1e19,3,250e6
back=(11.65+10.8+10.2+230)*1e6*ev;spent=dose*beam*ev/events
print('element 118: beam energy per atom, J',f'{spent:.2e}','; everything one atom can give back, J',f'{back:.2e}','; ratio',f'{spent/back:.1e}','; atoms for one charge',f'{E*3600/back:.1e}')
print('plutonium-238 (0.57 W/g heat) for 960 kW at 100%:',round(P/.57/1e3),'kg')
