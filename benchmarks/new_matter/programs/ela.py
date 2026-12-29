import sys,json,os
os.environ['DT']='float64';os.environ['NT']='4'
from core import *
import phonopy
for m in('mpa0','r2'):
    ph=phonopy.load('fc_Ca_dp0_%s.yaml'%m)
    import itertools
    Q=[(i/3,j/3,k/2) for i in range(3) for j in range(3) for k in range(2)];ph.run_qpoints(Q);f=ph.get_qpoints_dict()['frequencies'];print(m,'commensurate min',f.min().round(3),'excluding acoustic at G',np.sort(f.ravel())[3:6].round(3))
    P=[(x,x,x) for x in(.02,.05,.0833,.12,.1667,.25,.33)];ph.run_qpoints(P);print(' along xxx',ph.get_qpoints_dict()['frequencies'][:,:4].round(2).tolist())
    # elastic tensor, relaxed ions
    from ase import Atoms
    from ase.optimize import FIRE,BFGS
    u=ph.unitcell;a=Atoms(u.symbols,cell=u.cell,scaled_positions=u.scaled_positions,pbc=True);a.calc=calc(m);a.get_forces()
    C=np.zeros((6,6));d=.004;V=[(0,0),(1,1),(2,2),(1,2),(0,2),(0,1)]
    for i,(p,q) in enumerate(V):
        S=[]
        for s in(1,-1):
            e=np.zeros((3,3));e[p,q]+=s*d/2;e[q,p]+=s*d/2
            if p==q:e[p,q]=s*d
            b=a.copy();b.calc=a.calc;b.set_cell(a.cell.array@(np.eye(3)+e),scale_atoms=True);BFGS(b,logfile=None).run(fmax=.0008,steps=200);S.append(b.get_stress())
        C[i]=(S[0]-S[1])/(2*d)*160.2177
    C=(C+C.T)/2;print(m,'elastic eigenvalues GPa',np.linalg.eigvalsh(C).round(1));print(C.round(0))
