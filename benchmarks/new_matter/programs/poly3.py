"""poly.py for many formulas with one database load; prototypes already made in a laboratory, up to 60 atoms (30 if theoretical)."""
import sys,json,os,gc,time
sys.argv=['poly.py','K3BO3','60']+[a for a in sys.argv[1:] if '=' in a]
import poly
from poly import *
FS=(os.environ.get('FS') or 'Cs2Li2TiS4 RbGeNO KSiNO KRb2BO3 CsRb2BO3 Cs4Na2TeO6 K3BO3 Rb3BO3 K2Ag2SiS4 Cs2Ag2GeS4 RbLu2Cu3S5 RbSc2Cu3S5 CsAgCO3').split()
def g(x): poly.F=x[0];return x[0],one(x[1])
if __name__=='__main__':
    al=dict(zip(poly.db.mp.material_id,zip(poly.db.mp.theoretical,poly.db.mp.nsites)));full=poly.db.mp;full['an']=[Composition(f).anonymized_formula for f in full.formula_pretty]
    T=[]
    for f in FS:
        poly.F=f;poly.C=Composition(f).reduced_composition;poly.an=poly.C.anonymized_formula
        poly.db.mp=full[full.an==poly.an];J=poly.jobs();fn='poly_%s.jsonl'%f;open(fn,'a').close();done={json.loads(l)[2] for l in open(fn)}
        J=[j for j in J if j[0] not in done and al[j[0]][1]<=((int(os.environ.get('TH','30')) if al[j[0]][0] else int(os.environ.get('MD','60'))) if len(poly.C)>2 and f not in('K3BO3','Rb3BO3') else (0 if al[j[0]][0] else 28)) or j[0]=='mp-aaacgahs'];print(f,len(J),flush=True);T+=[(f,j) for j in J]
    poly.db.mp=full;gc.collect();gc.freeze()
    with Pool(4,maxtasksperchild=40) as p:
        for i,(f,r) in enumerate(p.imap(g,T)):
            open('poly_%s.jsonl'%f,'a').write(json.dumps(list(r))+'\n')
            if i%50==0: print(i,f,time.strftime('%H:%M'),flush=True)
    print('END')
