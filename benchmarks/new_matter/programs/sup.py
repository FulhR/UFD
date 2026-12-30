"""Does a rival with a soft mode gain energy in a doubled, rattled cell?"""
import sys,json,itertools
from multiprocessing import Pool
from core import *
D=json.load(open('dftin.json'))
def go(j):
    k,n,sd=j;s=Structure(D[k]['n'],D[k]['s'],D[k]['f']);s.make_supercell(n);a=AA.get_atoms(s);a.rattle(.12,seed=sd);a,e=relax(a,fmax=.012,steps=350);return k,n,sd,(e-D[k]['ml'])*1e3,len(a),AA.get_structure(a).as_dict()
if __name__=='__main__':
    J=[('Cs2TiS3',n,sd) for n in((1,1,1),(2,1,1),(1,2,1),(1,1,2),(2,2,1),(2,1,2),(1,2,2)) for sd in(1,2)]+[('Rb6Ge2O7',n,1) for n in((1,1,1),(2,1,1),(1,2,1),(1,1,2))]
    with Pool(4) as p:
        for r in p.imap_unordered(go,J,chunksize=1): print(r[0],r[1],r[2],'%.2f meV'%r[3],r[4],flush=True);open('sup.jsonl','a').write(json.dumps(r)+'\n')
