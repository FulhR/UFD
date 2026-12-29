"""Rival structures of one formula: every MP/GNoME prototype with the same anonymous formula and compatible roles.
usage: poly.py SrSbPO5 maxatoms"""
import sys,json,itertools
from multiprocessing import Pool
from core import *
from pymatgen.analysis.structure_prediction.volume_predictor import DLSVolumePredictor
from pymatgen.analysis.structure_matcher import StructureMatcher
F=sys.argv[1];MX=int(sys.argv[2]);db=DB();C=Composition(F).reduced_composition;an=C.anonymized_formula
# role compatibility: template ion must carry the same charge as the ion that replaces it
from pymatgen.core import Species
CH={'Li':1,'Na':1,'K':1,'Rb':1,'Cs':1,'Ag':1,'Cu':1,'Mg':2,'Ca':2,'Sr':2,'Ba':2,'Zn':2,'B':3,'Al':3,'Ga':3,'In':3,'Sc':3,'Y':3,'La':3,'Lu':3,'Bi':3,'Sb':3,'C':4,'Si':4,'Ge':4,'Sn':4,'Ti':4,'Zr':4,'Hf':4,'P':5,'Nb':5,'Ta':5,'O':-2,'S':-2,'Se':-2,'Te':-2,'F':-1,'Cl':-1,'Br':-1,'I':-1,'N':-3,'H':-1}
for a in sys.argv[3:]: k,v=a.split('=');CH[k]=int(v)
import re
def jobs():
    d=db.mp;d=d[np.array([Composition(f).anonymized_formula==an if n==len(C) else False for f,n in zip(d.formula_pretty,d.nelements)])&(d.nsites<=MX).values]
    J=[]
    for r in d.itertuples():
        t=Composition(r.formula_pretty)
        q={}
        if r.possible_species is None or len(r.possible_species)!=len(C):
            if 'LOOSE' not in os.environ: continue
            q={x.symbol:(-1 if x.symbol in 'O F S Se Cl Br I N'.split() else 1) for x in t}
            r=r._replace(possible_species=[])
        for s in r.possible_species:
            m=re.match(r'([A-Z][a-z]?)(\d*)([+-])',s)
            if m:q[m[1]]=int(m[2] or 1)*(1 if m[3]=='+' else -1)
        if len(q)!=len(C): continue
        for p in itertools.permutations([e.symbol for e in C]):
            mp_=dict(zip(q,p))
            if all(abs(t[a]-C[b])<1e-6 and (q[a]==CH[b] or ('LOOSE' in os.environ and (q[a]<0)==(CH[b]<0))) for a,b in mp_.items()): J.append((r.material_id,r.formula_pretty,mp_))
    return J
def one(j):
    try:
        s=structs(['mp:'+j[0]],db)['mp:'+j[0]];v=s.volume;s.replace_species(j[2])
        try:s=DLSVolumePredictor().get_predicted_structure(s)
        except Exception: pass
        if not .6<s.volume/v<1.7:s.scale_lattice(v)
        a,e=relax(s,fmax=.1,steps=15)
        L=[json.loads(l)[0] for l in open('poly_%s.jsonl'%F)] or [9]
        if e<min(L)+.12: a,e=relax(a,fmax=.05,steps=60)
        return e,j[1],j[0],AA.get_structure(a).as_dict()
    except Exception as x:return 9,j[1],repr(x)[:80],None
if __name__=='__main__':
    J=jobs();print(F,'prototypes',len(J),flush=True)
    fn='poly_%s.jsonl'%F;open(fn,'a').close();done={(json.loads(l)[2]) for l in open(fn)}
    J=[j for j in J if j[0] not in done]
    with Pool(4,maxtasksperchild=30) as p:
        for r in p.imap_unordered(one,J):
            r=[r[0],r[1],r[2] if r[3] else r[2],r[3]]
            open(fn,'a').write(json.dumps(r)+'\n')
