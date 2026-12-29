"""Harmonic phonons by finite displacements with a potential. usage: phon.py tag model  (tag keys in tasks.json)"""
import sys,json,os
os.environ['DT']='float64'
from multiprocessing import Pool
from core import *
import phonopy
from phonopy import Phonopy
from phonopy.structure.atoms import PhonopyAtoms
def prep(tag,m):
    s=Structure.from_dict(json.load(open('tasks.json'))[tag]);a=AA.get_atoms(s)
    from ase.optimize import FIRE
    from ase.filters import FrechetCellFilter
    a.calc=calc(m);FIRE(FrechetCellFilter(a),logfile=None).run(fmax=.001,steps=500)
    L=np.linalg.norm(a.cell.array,axis=1);
    import itertools
    n=[1,1,1];MI=float(os.environ.get('MI','10.5'))
    from pymatgen.core import Lattice
    while True:   # grow until every image is >= 10.5 A away
        lat=(np.array(n)[:,None]*a.cell.array);sh=[np.linalg.norm(np.dot(v,lat)) for v in itertools.product((-1,0,1),repeat=3) if any(v)]
        if min(sh)>=MI: break
        # enlarge the direction taking part in the shortest vector
        v=min((v for v in itertools.product((-1,0,1),repeat=3) if any(v)),key=lambda v:np.linalg.norm(np.dot(v,lat)));k=min((i for i in range(3) if v[i]),key=lambda i:n[i]*L[i]);n[k]+=1
    ph=Phonopy(PhonopyAtoms(symbols=a.get_chemical_symbols(),cell=a.cell.array,scaled_positions=a.get_scaled_positions()),supercell_matrix=np.diag(n),primitive_matrix='P',symprec=1e-2)
    ph.generate_displacements(distance=.015);return a,ph,n
def F(j):
    m,sy,c,p=j
    from ase import Atoms
    a=Atoms(sy,cell=c,scaled_positions=p,pbc=True);a.calc=calc(m);return a.get_forces()
def do(tag,m):
    a,ph,n=prep(tag,m);sc=ph.supercells_with_displacements;print(tag,m,'atoms',len(a),'supercell',n,len(ph.supercell),'disp',len(sc),flush=True)
    with Pool(int(os.environ.get('NP','4')),maxtasksperchild=4) as p: ph.forces=np.array(p.map(F,[(m,x.symbols,x.cell,x.scaled_positions) for x in sc]))
    ph.produce_force_constants();ph.symmetrize_force_constants()
    ph.save('fc_%s_%s.yaml'%(tag,m),settings={'force_constants':True})
    ph.run_mesh([6,6,6]);f=ph.get_mesh_dict()['frequencies'];q=ph.get_mesh_dict()['qpoints']
    i=np.unravel_index(f.min(-1).argmin(),f.shape[:1])[0]
    ph.run_qpoints([[0,0,0],[.5,0,0],[0,.5,0],[0,0,.5],[.5,.5,0],[.5,0,.5],[0,.5,.5],[.5,.5,.5]]);g=ph.get_qpoints_dict()['frequencies'][:,:4]
    ph.run_thermal_properties(t_min=0,t_max=1500,t_step=300);t=ph.get_thermal_properties_dict()
    r=dict(tag=tag,model=m,n=len(a),epa=float(a.get_potential_energy()/len(a)),fmin=float(f.min()),qmin=q[i].tolist(),low=np.round(g,2).tolist(),T=t['temperatures'].tolist(),F=(np.array(t['free_energy'])/96.4853/len(a)).tolist(),struct=AA.get_structure(a).as_dict())
    open('phon.jsonl','a').write(json.dumps(r)+'\n');print(tag,m,'min freq THz %.3f at %s'%(f.min(),q[i]),'low',np.round(g,2).tolist(),'F eV/at',np.round(r['F'],4).tolist(),flush=True)
if __name__=='__main__':
    for t in sys.argv[1].split(','):
        for m in sys.argv[2].split(','): do(t,m)
