import pyarrow.parquet as pq,pandas as pd,time,pickle
from pymatgen.core import Structure,Composition
c=['material_id','formula_pretty','chemsys','nelements','nsites','theoretical','energy_above_hull','formation_energy_per_atom','energy_per_atom','uncorrected_energy_per_atom','is_stable','band_gap','symmetry','origins','possible_species','deprecated','volume']
d=pq.read_table('../data/mp.parquet',columns=c).to_pandas()
d['sg']=[s['number'] if s else 0 for s in d.symmetry];d['xo']=[[ (o['name'],o['task_id']) for o in s] if s is not None else None for s in d.origins]
d=d.drop(columns=['symmetry','origins']);d.to_pickle('mp.pkl')
print(d.head(3).T);print(d.theoretical.value_counts(),d.deprecated.value_counts());print(d.nelements.value_counts())
x=d[(~d.theoretical)];print('exp',len(x),x.groupby('nelements').size().to_dict())
y=x[(x.nsites<=28)&(x.energy_above_hull<.03)];print('exp small',y.groupby('nelements').size().to_dict())
g=pd.read_csv('../data/stable_materials_summary.csv',usecols=['Reduced Formula','Elements','NSites','Space Group Number','MaterialId','Corrected Energy','Uncorrected Energy']);print(len(g),g.Elements.str.count("'").floordiv(2).value_counts().to_dict())
g.to_pickle('gn.pkl')
