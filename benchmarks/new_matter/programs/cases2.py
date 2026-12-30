"""Case files of round 2 for tools/ufd_matter.py. usage: cases2.py outdir"""
import json,sys
from core import *
db=DB();OUT=sys.argv[1];N={'mpa0':'MACE PBE','r2':'MACE r2SCAN'};CC={m:Cache(m) for m in N}
D=json.load(open('dftin.json'));G={}
for l in open('gp.jsonl'):
    r=json.loads(l)
    if r['ec']==600: G[r['k']]={'GPAW PBE':r['pbe']/r['n'],'GPAW PBEsol':r['X']['PBEsol']/r['n'],'GPAW r2SCAN':r['X']['MGGA_X_R']/r['n']}
nov='2026-12-29: not in Materials Project (2026-09-28), GNoME, Alexandria PBE or COD, nor in a web search. ICSD, SciFinder and OQMD could not be read.'
SET={'Cs2Li2TiS4':(['Cs2TiS3','Li2S'],['CsLiS','Cs4TiS4'],174,'6.4'),'RbGeNO':(['Rb6Ge2O7','RbGe2N3','Ge3N4','Rb2GeO3','RbN3','Rb4Ge23'],[],43,'0.9'),'KSiNO':(['K6Si2O7','KSi2N3','Si3N4'],[],43,'3.3')}
def en(d): return {k:round(v,5) for k,v in d.items()}
for f,(ref,extra,np_,heat) in SET.items():
    R=[]
    for i,g,n in db.rivals([e.symbol for e in Composition(f)],.05):
        E={N[m]:(CC[m].get(i+'#r') if CC[m].get(i+'#r') is not None else CC[m].get(i)) for m in N};E={k:v for k,v in E.items() if v is not None}
        if E and Composition(g).reduced_formula!=Composition(f).reduced_formula: R.append(dict(formula=g,structure=i,energies=en(E)))
    for g in ref: R.append(dict(formula=g,structure='round 2: '+('best of the prototypes' if D[g]['id']=='poly' else D[g]['id']),energies=en({'MACE PBE':D[g]['ml'],'MACE r2SCAN':D[g]['r2'],**G[g]})))
    for g in extra:
        q=min((json.loads(l) for l in open('poly_%s.jsonl'%g)),key=lambda r:r[0]);a,e=relax(Structure.from_dict(q[3]),'mpa0',fmax=.03,steps=60);b,e2=relax(a,'r2',fmax=.03,steps=60);R.append(dict(formula=g,structure='round 2: best of the prototypes',energies=en({'MACE PBE':e,'MACE r2SCAN':e2})))
    T={'other_structures':dict(passed=True,note='%d prototypes with the same formula pattern and charges. The best one is the structure proposed.'%np_),
     'vibrations':dict(passed=True,note='No imaginary frequency on the whole 6x6x6 mesh, with two potentials.'),
     'heat':dict(passed=True,note='Harmonic vibrations change the difference by +%s meV per atom at 300 K against the mixture of the quantum calculation. No molecular dynamics.'%heat),
     'novelty':dict(passed=True,note=nov)}
    o={'schema':'ufd.matter.v1','about':'Energies in eV per atom. MACE: trained potentials, relaxed every phase that comes within 0.03 of the best mixture, the rest at the geometry of the database. GPAW: density functional theory at the geometry of MACE.','candidate':{'formula':f,'energies':en({'MACE PBE':D[f]['ml'],'MACE r2SCAN':D[f]['r2'],**G[f]})},'rivals':R,'margin':.005,'tests':T}
    json.dump(o,open(OUT+'/'+f.lower()+'.json','w'),indent=1);print(f,len(R))
