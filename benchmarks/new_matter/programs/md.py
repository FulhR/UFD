import sys,json,os
os.environ['NT']='1'
from core import *
from ase.md.nose_hoover_chain import IsotropicMTKNPT
from ase.md.velocitydistribution import MaxwellBoltzmannDistribution,Stationary
from ase import units
k,T,ps=sys.argv[1],float(sys.argv[2]),float(sys.argv[3]);t=json.load(open('tasks.json'))
s=Structure.from_dict(t[k]).get_reduced_structure();s.make_supercell([2,2,1] if len(s)==19 else [1,1,1]);a=AA.get_atoms(s);a.calc=calc('mpa0')
r0=a.positions.copy();c0=a.cell.array.copy();MaxwellBoltzmannDistribution(a,temperature_K=T,rng=np.random.default_rng(1));Stationary(a);dt=2.
d=IsotropicMTKNPT(a,dt*units.fs,temperature_K=T,pressure_au=0,tdamp=100*units.fs,pdamp=1000*units.fs);O=[i for i,z in enumerate(a.get_chemical_symbols()) if z=='O'];H=[i for i in range(len(a)) if i not in O]
n=int(ps*1000/dt);acc=[]
def log():
    f=np.linalg.solve(a.cell.array.T,(a.positions-a.get_center_of_mass()).T).T;f0=np.linalg.solve(c0.T,(r0-np.average(r0,axis=0,weights=a.get_masses())).T).T
    u=(f-f0)@a.cell.array;m=(u**2).sum(1);D=a.get_all_distances(mic=True);I=[i for i,z in enumerate(a.get_chemical_symbols()) if z=='I'];nb=(D[np.ix_(I,O)]<2.4).sum(1)
    open('md_%s_%g.log'%(k,T),'a').write('%.2f ps T %.0f V/at %.3f msdO %.3f msdcat %.3f coordI %d-%d E %.4f\n'%(d.nsteps*dt/1000,a.get_temperature(),a.get_volume()/len(a),m[O].mean(),m[H].mean(),nb.min(),nb.max(),a.get_potential_energy()/len(a)))
d.attach(log,interval=125);d.run(n)
