# Fixed-cell relaxation in GPAW: how much energy does each phase gain per IO6 group from leaving the MACE geometry?
import json,sys,numpy as np
from ase import Atoms
from ase.build import niggli_reduce
from ase.optimize import BFGS
from gpaw import GPAW,PW,FermiDirac
from ase.parallel import world
D=json.load(open('dftin.json'))
for a_ in sys.argv[1:]:
    k,n,kp=a_.split(':');x=D[k];a=Atoms(x['s'],cell=x['n'],scaled_positions=x['f'],pbc=True);niggli_reduce(a)
    a.calc=GPAW(mode=PW(450),xc='PBE',kpts=dict(size=tuple(map(int,kp)),gamma=True),occupations=FermiDirac(.05),convergence=dict(energy=1e-5),txt=None)
    e0=a.get_potential_energy();o=BFGS(a,logfile=None,maxstep=.05);I=x['s'].count('I')
    for i in range(int(n)):
        o.run(fmax=.03,steps=1);f=np.abs(a.get_forces()).max();e=a.get_potential_energy()
        if world.rank==0: open('gprelax.log','a').write('%s step %d gain per IO6 %.4f eV, fmax %.3f\n'%(k,i+1,(e-e0)/I,f))
        if f<.03: break
