"""A4M(IO6)2: vacancy-ordered double perovskite (2 best orderings) and hexagonal form, full rival hull, two potentials."""
import sys,json
from multiprocessing import Pool
from core import *
from pymatgen.core import Lattice
db=DB()
V=sorted((json.loads(l) for l in open('vac_Ba_Ca_mpa0.jsonl')),key=lambda x:x[0])
T={'dp8':Structure.from_dict(V[0][3]),'dp0':Structure.from_dict([v for v in V if v[1]==0][0][3])}
l=[l for l in map(json.loads,open('screen.jsonl')) if l['f']=='Ba4Ca(IO6)2'][0];T['hex']=Structure(l['cell'],l['sym'],l['pos'])
C=[('Ba',m) for m in 'Ca Mg Zn Sr Na'.split() if m!='Na']+[('Sr',m) for m in 'Ca Mg Zn'.split()]
def go(j):
    t,A,M,m=j;s=T[t].copy();s.replace_species({'Ba':A,'Ca':M});
    if A=='Sr':s.scale_lattice(s.volume*.9)
    a=AA.get_atoms(s);a.rattle(.05,seed=1);a,e=relax(a,m,fmax=.02,steps=200);return t,A,M,m,e,AA.get_structure(a).as_dict()
def rv(j):
    i,m=j;c=Cache(m)
    try:s=structs([i],db)[i];c.put(i+'#r',relax(s,m,fmax=.03,steps=60)[1])
    except Exception as x:print(i,m,repr(x)[:90],flush=True)
if __name__=='__main__':
    with Pool(4,maxtasksperchild=8) as p:
        R=json.load(open('sib.json'))
        ids={(y[0],m) for A,M in C for m in('mpa0','r2') for y in db.rivals([A,M,'I','O'],.05) if y[2]<=120 and Cache(m).get(y[0]+'#r') is None}
        print('rivals',len(ids),flush=True);p.map(rv,sorted(ids),chunksize=1)
    for A,M in C:
        for m in('mpa0','r2'):
            c=Cache(m);en=[(y[1],c.get(y[0]+'#r'),y[0]) for y in db.rivals([A,M,'I','O'],.05) if c.get(y[0]+'#r') is not None]
            for t in T:
                e=[r[4] for r in R if tuple(r[:4])==(t,A,M,m)][0];h,d=ehull(A+'4'+M+'I2O12',e,en);print(A,M,m,t,'%.4f'%h,{k.split()[1]:float(v) for k,v in d.items()})
