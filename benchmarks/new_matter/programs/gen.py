# Enumerate charge-preserving ion swaps on experimentally known structures; count, and drop formulas already in MP or GNoME.
import pandas as pd,itertools,re,json,pickle,collections
from pymatgen.core import Species,Composition
from pymatgen.analysis.structure_prediction.substitution_probability import SubstitutionProbability
sp=SubstitutionProbability()
d=pd.read_pickle('mp.pkl');g=pd.read_pickle('gn.pkl')
known=set(d.formula_pretty)|{Composition(f).reduced_formula for f in g['Reduced Formula']}
print('known formulas',len(known),flush=True)
pal={1:['Li','Na','K','Rb','Cs','Cu','Ag'],2:['Mg','Ca','Sr','Ba','Zn'],3:['B','Al','Ga','In','Sc','Y','La','Lu','Bi','Sb'],4:['C','Si','Ge','Sn','Ti','Zr','Hf'],5:['P','Nb','Ta','Sb'],6:['S','Se','Te'],7:['I'],-1:['H','F','Cl','Br','I'],-2:['O','S','Se','Te'],-3:['N','P'],-4:['C']}
t=d[(~d.theoretical)&(~d.deprecated)&(d.nsites<=26)&(d.nelements.isin([3,4,5]))&(d.energy_above_hull<.04)]
print('templates',len(t))
rx=re.compile(r'([A-Z][a-z]?)(\d*)([+-])')
import functools
@functools.lru_cache(None)
def opts(el,ch):
    try: s0=Species(el,ch)
    except Exception: return []
    r=[]
    for e in pal.get(ch,[]):
        try: p=sp.cond_prob_list([Species(e,ch)],[s0]) if False else sp.cond_prob(Species(e,ch),s0)
        except Exception: continue
        if e==el: r.append((e,1.0,1))
        elif p>1e-3: r.append((e,p,0))
    return r
out={};n=0;seen=collections.Counter()
for row in t.itertuples():
    ps=row.possible_species
    if ps is None or len(ps)==0: continue
    q=[]
    for s in ps:
        m=rx.match(s)
        if m: q.append((m[1],int(m[2] or 1)*(1 if m[3]=='+' else -1)))
    els=[a for a,_ in q]
    if len(q)!=row.nelements or len(set(els))!=len(els): continue   # one valence per element
    comp=Composition(row.formula_pretty)
    if abs(sum(comp[a]*c for a,c in q))>1e-6: continue
    O=[opts(*x) for x in q]
    if any(not o for o in O): continue
    for combo in itertools.product(*O):
        n+=1
        ne=[c[0] for c in combo]
        if len(set(ne))!=len(ne): continue
        same=sum(c[2] for c in combo)
        if same==len(q): continue
        p=1
        for c in combo: p*=c[1]
        f=Composition({e:comp[a] for e,a in zip(ne,els)}).reduced_formula
        if f in known: seen['known']+=1; continue
        k=(f,row.sg)
        if k not in out or out[k][0]<p: out[k]=(p,row.material_id,row.formula_pretty,dict(zip(els,ne)),dict(zip(ne,[c for _,c in q])),row.nsites)
print('hypotheses',n,'known',seen,'new (formula,sg)',len(out),'formulas',len({k[0] for k in out}))
pickle.dump(out,open('cand.pkl','wb'))
r=sorted(out.items(),key=lambda x:-x[1][0]);print(*[(k,v[0],v[2]) for k,v in r[:25]],sep='\n')
