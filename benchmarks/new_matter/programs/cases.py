"""Writes the case files of tools/ufd_matter.py from the stored energies (eV per atom, rounded to 0.1 meV)."""
import json,sys
from core import *
db=DB();OUT=sys.argv[1]
G={}
for l in open('gp.jsonl'):
    r=json.loads(l)
    if r['ec']!=600: continue
    G[r['k']]={'GPAW PBE':r['pbe']/r['n'],'GPAW PBEsol':r['X']['PBEsol']/r['n'],'GPAW r2SCAN':r['X']['MGGA_X_R']/r['n']}
sib=[(t,A,M,m,e) for t,A,M,m,e,_ in json.load(open('sib.json'))]
N={'mpa0':'MACE PBE','r2':'MACE r2SCAN'}
def case(M,tests):
    a,b=Cache('mpa0'),Cache('r2');R=[]
    gk={'Ba5(IO6)2':'Ba5','Ca5(IO6)2':'Ca5','MgO':'MgO','Ba(IO3)2':'BaIO3','O2':'O2'};done=set()
    for i,f,n in db.rivals(['Ba',M,'I','O'],.05):
        E={N[m]:round(c.get(i+'#r'),5) for m,c in(('mpa0',a),('r2',b)) if c.get(i+'#r') is not None}
        if not E: continue
        R.append(dict(formula=f,structure=i,energies=E))
    for f,k in gk.items():
        q=[r for r in R if r['formula']==f]
        if q and k in G and (k not in('MgO','BaIO3','O2') or M=='Mg') and not(k=='Ca5' and M=='Mg'):
            z=min(q,key=lambda r:r['energies'].get('MACE PBE',9));z['energies'].update({x:round(v,5) for x,v in G[k].items()})
    f='Ba4%s(IO6)2'%M;E={}
    for m in N: E[N[m]]=round(min(e for t,A,Q,mm,e in sib if (A,Q,mm)==('Ba',M,m)),5)
    for m in N: 
        h=[e for t,A,Q,mm,e in sib if (t,A,Q,mm)==('hex','Ba',M,m)][0]
        r=[r for r in R if r.get('structure')=='hexagonal, layers of 12'];
        if r:r[0]['energies'][N[m]]=round(h,5)
        else:R.append(dict(formula=f,structure='hexagonal, layers of 12',energies={N[m]:round(h,5),**{x:round(v,5) for x,v in G[M+'_hex'].items()}}))
    E.update({x:round(v,5) for x,v in G[M+'_dp0'].items()})
    json.dump({'schema':'ufd.matter.v1','about':'Energies in eV per atom. MACE: trained potentials, every phase relaxed. GPAW: density functional theory at the geometry of MACE.','candidate':{'formula':f,'energies':E},'rivals':R,'margin':.005,'tests':tests},open(OUT+'/ba4%s.json'%M.lower(),'w'),indent=1);print(f,len(R))
if __name__=='__main__':
    T=json.load(open(OUT+'/tests.json')) if os.path.exists(OUT+'/tests.json') else {'Ca':{},'Mg':{}}
    for M in('Ca','Mg'):case(M,T[M])
