"""All M/vacancy orderings (half filled) on the fcc B' sublattice of A2(M1/2 v1/2)IO6, supercells of index 2 and 4, rattled + relaxed.
usage vac.py A M maxindex model"""
import sys,json,itertools
from multiprocessing import Pool
from core import *
from pymatgen.core import Lattice
from pymatgen.analysis.structure_matcher import StructureMatcher
A,Mm,IX,MODEL=sys.argv[1],sys.argv[2],int(sys.argv[3]),sys.argv[4]
a0=8.45 if A=='Ba' else 8.2
P=Structure.from_spacegroup('Fm-3m',Lattice.cubic(a0),[A,'Na','I','O'],[[.25,.25,.25],[.5,.5,.5],[0,0,0],[.226,0,0]]).get_primitive_structure()
def hnf(n):
    for a in range(1,n+1):
        if n%a: continue
        for c in range(1,n//a+1):
            if (n//a)%c: continue
            f=n//a//c
            for b in range(c):
                for d in range(f):
                    for e in range(f): yield np.array([[a,0,0],[b,c,0],[d,e,f]])
def gen():
    out=[];m=StructureMatcher(ltol=.05,stol=.05,angle_tol=1,primitive_cell=True,scale=False)
    fr=Structure(P.lattice,[s.specie for s in P],P.frac_coords);keys={}
    for n in range(2,IX+1,2):
        for H in hnf(n):
            S=fr.copy();S.make_supercell(H);na=[i for i,s in enumerate(S) if s.specie.symbol=='Na']
            for c in itertools.combinations(na,len(na)//2):
                if c[0]!=na[0]: continue
                T=Structure(S.lattice,['Cs' if i in c else 'Na' for i in na],[S[i].frac_coords for i in na])
                # fingerprint: sorted distances Cs-Cs in shells
                k=(n,)
                D=[]
                for i in range(len(na)):
                    if T[i].specie.symbol=='Cs':
                        nb=T.get_neighbors(T[i],a0*1.75);D.append(tuple(sorted((round(x.nn_distance,1)) for x in nb if x.specie.symbol=='Cs')))
                k=tuple(sorted(D))
                kk=(len(k) and tuple(sorted(set(k))),)
                if kk in keys: continue
                keys[kk]=1
                X=S.copy()
                for i in c:X[i]=Mm
                X.remove_sites([i for i in na if i not in c]);out.append(X)
    return out
def go(j):
    k,r,X=j
    try:
        a=AA.get_atoms(X);a.rattle(.08,seed=r);a,e=relax(a,MODEL,fmax=.03,steps=160)
        return e,k,len(a),AA.get_structure(a).as_dict()
    except Exception as x:return 9,k,repr(x),None
if __name__=='__main__':
    G=gen();print('orderings',len(G),[len(g) for g in G],flush=True)
    J=[(k,r,g) for k,g in enumerate(G) for r in range(2)];fn='vac_%s_%s_%s.jsonl'%(A,Mm,MODEL);open(fn,'w').close()
    with Pool(4) as p:
        for r in p.imap_unordered(go,J):open(fn,'a').write(json.dumps(r)+'\n')
