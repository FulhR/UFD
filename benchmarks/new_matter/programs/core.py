"""Shared: MP structures, GNoME structures, MACE energies with an on-disk cache, hulls."""
import pandas as pd,pyarrow.parquet as pq,pyarrow.compute as pc,zipfile,json,sqlite3,itertools,os,warnings,numpy as np
warnings.filterwarnings('ignore')
from pymatgen.core import Structure,Composition
from pymatgen.io.ase import AseAtomsAdaptor as AA
from pymatgen.analysis.phase_diagram import PhaseDiagram,PDEntry
D=os.environ.get('UFD_MATTER_DATA','../data')+'/'
class DB:
    def __init__(s):
        s.mp=pd.read_pickle('mp.pkl');s.mp=s.mp[~s.mp.deprecated]
        s.gn=pd.read_pickle('gn2.pkl')
        s.mg=dict(tuple(s.mp.groupby('chemsys')));s.gg=dict(tuple(s.gn.groupby('chemsys')))
        s.z=zipfile.ZipFile(D+'by_id.zip')
    def subs(s,els):
        for n in range(1,len(els)+1):
            for c in itertools.combinations(sorted(els),n): yield '-'.join(c)
    def rivals(s,els,cut=.03):
        """(id, formula, nsites, DFT corrected eV/atom or None)"""
        r=[]
        for c in s.subs(els):
            if c in s.mg:
                x=s.mg[c];x=x[x.energy_above_hull<=cut];r+=[('mp:'+a,f,n) for a,f,n in zip(x.material_id,x.formula_pretty,x.nsites)]
            if c in s.gg:
                x=s.gg[c];r+=[('gn:'+a,f,n) for a,f,n in zip(x.MaterialId,x['Reduced Formula'],x.NSites)]
        return r
_z={}
def _zip():
    p=os.getpid()
    if p not in _z: _z[p]=zipfile.ZipFile(D+'by_id.zip')
    return _z[p]
def structs(ids,db):
    out={};c=sqlite3.connect('st.db')
    for i in ids:
        if i[:3]=='gn:': out[i]=Structure.from_str(_zip().read('by_id/'+i[3:]+'.CIF').decode(),fmt='cif').get_primitive_structure()
        else:
            r=c.execute('select j from s where k=?',(i,)).fetchone()
            if r: out[i]=Structure(*json.loads(r[0]))
    return out
_c={}
def calc(m='mpa0'):
    if m not in _c:
        import torch;torch.set_num_threads(int(os.environ.get('NT','1')))
        from mace.calculators import MACECalculator
        kw={}
        if m.startswith('mh1'): kw={'head':m.split(':')[1]}
        _c[m]=MACECalculator(model_paths=D+m.split(':')[0]+'.model',device='cpu',default_dtype=os.environ.get('DT','float32'),**kw)
    return _c[m]
def relax(st,m='mpa0',fmax=.1,steps=30):
    from ase.optimize import FIRE,LBFGS
    from ase.filters import FrechetCellFilter
    a=AA.get_atoms(st) if isinstance(st,Structure) else st.copy()
    a.calc=calc(m)
    if steps: o=FIRE(FrechetCellFilter(a),logfile=None);o.run(fmax=fmax,steps=steps)
    return a,a.get_potential_energy()/len(a)
def ehull(formula,epa,ents):
    """energy above hull (negative = below) against the others, eV/atom; ents: (formula,eV/atom,id)"""
    c=Composition(formula);rf=c.reduced_formula
    es=[PDEntry(Composition(f),e*Composition(f).num_atoms,name=i) for f,e,i in ents]
    pd_=PhaseDiagram([e for e in es if set(e.composition.elements)<=set(c.elements)])
    dec,h=pd_.get_decomp_and_e_above_hull(PDEntry(c,epa*c.num_atoms),allow_negative=True)
    return h,{k.name+' '+k.composition.reduced_formula:round(v,3) for k,v in dec.items()}
class Cache:
    def __init__(s,m='mpa0'):
        s.c=sqlite3.connect('cache.db',timeout=120);s.m=m
        s.c.execute('create table if not exists e(k text primary key,e real)');s.c.commit()
    def get(s,i): 
        r=s.c.execute('select e from e where k=?',(s.m+'|'+i,)).fetchone();return r[0] if r else None
    def put(s,i,e): s.c.execute('insert or replace into e values(?,?)',(s.m+'|'+i,float(e)));s.c.commit()
