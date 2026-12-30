import json
from core import *
from pymatgen.symmetry.analyzer import SpacegroupAnalyzer as SA
t=json.load(open('tasks.json'));db=DB();o=json.load(open('dftin.json'))
def mp(f):
    q=Composition(f).reduced_composition;d=db.mg['-'.join(sorted(e.symbol for e in q))];d=d[[Composition(x).reduced_composition==q for x in d.formula_pretty]]
    i='mp:'+d.sort_values('energy_above_hull').material_id.iloc[0];return structs([i],db)[i],i
def best(f):
    R=[json.loads(l) for l in open('poly_%s.jsonl'%f)];return Structure.from_dict(min((r for r in R if r[3]),key=lambda r:r[0])[3]),'poly'
K={'Cs2Li2TiS4':best,'Cs2TiS3':best,'Li2S':mp,'RbGeNO':best,'Rb6Ge2O7':mp,'Ge3N4':mp,'RbGe2N3':best,'Rb2GeO3':best,'KSiNO':best,'K6Si2O7':mp,'KSi5N7':mp,'KSi2N3':mp,'Si3N4':mp,'K2SiO3':mp}
for f,g in K.items():
    try:s,i=g(f)
    except Exception as x: print(f,repr(x)[:80]);continue
    E={}
    for m in('mpa0','r2'):
        a,e=relax(s,m,fmax=.03,steps=100);E[m]=e
        if m=='mpa0':
            u=AA.get_structure(a);p=SA(u,.05).get_primitive_standard_structure();u=p if len(p)<=len(u) else u
    o[f]=dict(n=u.lattice.matrix.tolist(),s=[x.specie.symbol for x in u],f=u.frac_coords.tolist(),ml=E['mpa0'],r2=E['r2'],id=i);print(f,i,len(u),u.get_space_group_info(1e-2),E,flush=True)
    json.dump(o,open('dftin.json','w'))
