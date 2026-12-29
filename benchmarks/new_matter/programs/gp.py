import json,sys,numpy as np,time
from ase import Atoms
from ase.build import niggli_reduce
from gpaw import GPAW,PW,FermiDirac
from ase.parallel import parprint,world
tags=sys.argv[1].split(',');ec=float(sys.argv[2]);kd=float(sys.argv[3]);D=json.load(open('dftin.json'))
for k in tags:
    t=time.time()
    if k=='O2': a=Atoms('O2',[[0,0,0],[0,0,1.234]],cell=[8,8.1,8.2],pbc=True);a.center();a.set_initial_magnetic_moments([1,1]);kp=(1,1,1);extra=dict(spinpol=True)
    else:
        x=D[k];a=Atoms(x['s'],cell=x['n'],scaled_positions=x['f'],pbc=True);niggli_reduce(a);r=np.linalg.norm(np.array(a.cell.reciprocal()),axis=1);kp=tuple(int(max(1,np.ceil(q/kd-.05))) for q in r);extra={}
    c=GPAW(mode=PW(ec),xc='PBE',kpts=dict(size=kp,gamma=True),occupations=FermiDirac(.01 if k=='O2' else .05),convergence=dict(energy=1e-5),txt='gp_%s_%g.txt'%(k,ec),**extra)
    a.calc=c;e=a.get_potential_energy();f=float(np.abs(a.get_forces()).max())
    X={}
    for n in('PBEsol','MGGA_X_R2SCAN+MGGA_C_R2SCAN'):
        try:X[n[:8]]=float(e+c.get_xc_difference(n))
        except Exception as ex:parprint(n,repr(ex)[:200])
    try:h,l=c.get_homo_lumo();gap=float(l-h)
    except Exception:gap=None
    r=dict(k=k,n=len(a),ec=ec,kp=kp,pbe=float(e),X=X,fmax=f,gap=gap,t=time.time()-t)
    if world.rank==0:open('gp.jsonl','a').write(json.dumps(r)+'\n');print(r,flush=True)
