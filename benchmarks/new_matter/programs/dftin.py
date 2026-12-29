import json,sys
from core import *
from multiprocessing import Pool
from pymatgen.symmetry.analyzer import SpacegroupAnalyzer as SA
t=json.load(open('tasks.json'));db=DB()
def mp(f):
    q=Composition(f).reduced_composition;d=db.mg['-'.join(sorted(e.symbol for e in q))];d=d[[Composition(x).reduced_composition==q for x in d.formula_pretty]]
    i='mp:'+d.sort_values('energy_above_hull').material_id.iloc[0];return structs([i],db)[i]
K={'Ba5':'Ba5(IO6)2','Ca5':'Ca5(IO6)2','MgO':'MgO','BaIO3':'Ba(IO3)2','Ba2NaIO6':'Ba2NaIO6'}
def go(k):
    s=Structure.from_dict(t[k]) if k in('Mg_dp0','Ca_dp0') else mp(K[k])
    a,e=relax(s,'mpa0',fmax=.03,steps=100);s=AA.get_structure(a);x=SA(s,.05).get_primitive_standard_structure()
    s=x if len(x)<=len(s) else s
    return k,s.composition.reduced_formula,s.get_space_group_info(1e-2),dict(n=s.lattice.matrix.tolist(),s=[x.specie.symbol for x in s],f=s.frac_coords.tolist(),ml=e)
if __name__=='__main__':
    o={}
    with Pool(4) as p:
        for k,f,g,d in p.imap_unordered(go,['Ca5','Ba5','Mg_dp0','Ca_dp0','BaIO3','MgO','Ba2NaIO6'],chunksize=1):
            o[k]=d;print(k,f,g,len(d['s']),flush=True);json.dump(o,open('dftin.json','w'))
