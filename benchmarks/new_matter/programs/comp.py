"""Other Ba:Ca ratios, Ba(5-x)Ca(x)(IO6)2: does any undercut the tie lines Ba5 -- Ba4Ca -- Ca5 ?"""
import sys,json,itertools
from multiprocessing import Pool
from core import *
from pymatgen.symmetry.analyzer import SpacegroupAnalyzer as SA
D=json.load(open('dftin.json'));t=json.load(open('tasks.json'));mk=lambda k:Structure(D[k]['n'],D[k]['s'],D[k]['f'])
def J():
    o=[]
    for n,s,old in(('Pnma',mk('Ba5'),'Ba'),('R-3c',mk('Ca5'),'Ca')):
        eq=[g for g in SA(s,.05).get_symmetrized_structure().equivalent_indices if s[g[0]].specie.symbol==old];N=sum(map(len,eq))
        for q in range(0,len(eq)+1):
            for c in itertools.combinations(range(len(eq)),q):
                x=sum(len(eq[k]) for k in c)*5/N
                if abs(x-round(x))>1e-6: continue
                u=s.copy()
                for k,g in enumerate(eq):
                    for i in g:u[i]='Ca' if k in c else 'Ba'
                f=1+(.13 if old=='Ca' else -.0)*(1-x/5)*1.6 if old=='Ca' else 1-.19*x/5
                u.scale_lattice(s.volume*f);o.append((n+str(c),round(x),u))
    s=Structure.from_dict(t['Ca_dp0']);ba=[i for i,z in enumerate(s) if z.specie.symbol=='Ba']
    for q in(0,1,2,3):
        for c in itertools.combinations(ba,q):
            u=s.copy()
            for i in c:u[i]='Ca'
            u.scale_lattice(s.volume*(1-.03*q));o.append(('dp'+str(c),1+q,u))
    return o
def go(j):
    n,x,u=j;a=AA.get_atoms(u);a.rattle(.05,seed=3);a,e=relax(a,'mpa0',fmax=.04,steps=90);return x,e,n,len(a)
if __name__=='__main__':
    L=J();print(len(L),flush=True)
    with Pool(4) as p:R=p.map(go,sorted(L,key=lambda j:-len(j[2])),chunksize=1)
    e0=min(r[1] for r in R if r[0]==0);e1=min(r[1] for r in R if r[0]==1);e5=min(r[1] for r in R if r[0]==5);print('ends',e0,e1,e5)
    for x in range(6):
        for r in sorted(r for r in R if r[0]==x)[:4]:
            tie=e1+(e5-e1)*(x-1)/4 if x>=1 else e0;print(x,r[2],r[3],'%.4f'%r[1],'vs tie line Ba4Ca-Ca5 %+.4f'%(r[1]-tie),' vs Ba5-Ca5 %+.4f'%(r[1]-(e0+(e5-e0)*x/5)))
