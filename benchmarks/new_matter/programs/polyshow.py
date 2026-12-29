import sys,json
from core import *
from pymatgen.analysis.structure_matcher import StructureMatcher
for F in sys.argv[1:]:
    R=sorted((json.loads(l) for l in open('poly_%s.jsonl'%F)),key=lambda x:x[0]);e0=R[0][0];print(F,len(R));m=StructureMatcher();seen=[]
    for e,f,i,s in R[:40]:
        if s is None: continue
        S=Structure.from_dict(s)
        if any(m.fit(S,x) for x in seen): continue
        seen.append(S);print('%+.4f %.4f'%(e-e0,e),f,i,len(S),S.get_space_group_info(.1))
        if len(seen)>6: break
