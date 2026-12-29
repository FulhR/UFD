"""Follow soft modes: rattled supercells of each ordering, tight relaxation; report energy and symmetry."""
import sys,json,os
os.environ['DT']='float64'
from multiprocessing import Pool
from core import *
t=json.load(open('tasks.json'))
CELLS={'Ca_dp0':[[2,2,1],[1,1,1]],'Ca_dp8':[[2,1,1],[1,1,1]],'Mg_dp0':[[2,2,1]]}
def go(j):
    k,n,r,m=j;s=Structure.from_dict(t[k]);s.make_supercell(n);a=AA.get_atoms(s);a.rattle(.12,seed=r);a,e=relax(a,m,fmax=.005,steps=400);S=AA.get_structure(a)
    return e,k,n,r,m,[S.get_space_group_info(x) for x in(.02,.08,.2)],S.as_dict()
if __name__=='__main__':
    J=[(k,n,r,'mpa0') for k in CELLS for n in CELLS[k] for r in(1,2)]
    with Pool(4) as p:
        R=[]
        for r in p.imap_unordered(go,sorted(J,key=lambda j:-np.prod(j[1]))):
            R.append(r);print('%.5f'%r[0],r[1:6],flush=True)
    json.dump(R,open('ground.json','w'))
