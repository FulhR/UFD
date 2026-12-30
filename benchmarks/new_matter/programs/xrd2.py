"""Powder pattern and CIF of the candidates of round 2. usage: xrd2.py outdir"""
import json,sys
from core import *
from pymatgen.analysis.diffraction.xrd import XRDCalculator
from pymatgen.io.cif import CifWriter
from pymatgen.symmetry.analyzer import SpacegroupAnalyzer as SA
D=json.load(open('dftin.json'));x=XRDCalculator('CuKa')
for k in('Cs2Li2TiS4','RbGeNO','KSiNO'):
    s=Structure(D[k]['n'],D[k]['s'],D[k]['f']);c=SA(s,.05).get_conventional_standard_structure()
    p=x.get_pattern(c,two_theta_range=(8,60));L=sorted(zip(p.x,p.y),key=lambda t:-t[1])[:7]
    print(k,s.get_space_group_info(.05),'abc',[round(v,3) for v in c.lattice.abc],'density %.2f'%s.density,[(round(t,1),round(y)) for t,y in sorted(L)])
    CifWriter(c,symprec=.05).write_file(sys.argv[1]+'/'+k+'.cif')
