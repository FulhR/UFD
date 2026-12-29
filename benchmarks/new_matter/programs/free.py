import json
P={}
for l in open('phon.jsonl'):
    r=json.loads(l)
    if r['model']=='mpa0' and r['tag']!='Ca_g0': P[r['tag']]=r
F=lambda k:P[k]['F']
# O2 gas at 0.21 bar: enthalpy and entropy from the NIST-JANAF tables, H(T)-H(0) kJ/mol and S J/mol/K; zero point 0.098 eV
O2={300:(8.735,205.3),600:(17.927,226.451),900:(27.924,239.931)}
print({k:round(v['fmin'],2) for k,v in P.items()})
for i,T in enumerate((0,300,600,900,1200)):
    out='%4d K '%T
    if 'Ca5' in P: out+='Ca vib part of P-(.8Ba5+.2Ca5): %.1f meV/at  '%(1000*(F('Ca_dp0')[i]-(.8*19*F('Ba5')[i]+.2*19*F('Ca5')[i])/19))
    if T in O2:
        import math
        h,s=O2[T];g=.098+(h*1000-T*(s-8.314*math.log(.2095)))/96485
        out+='Mg part: %.1f meV/at (O2 %.2f eV)'%(1000*(F('Mg_dp0')[i]-(.75*19*F('Ba5')[i]+.25*9*F('BaIO3')[i]+2*F('MgO')[i]+.25*g)/19),g)
    print(out)
