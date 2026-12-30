"""Which rivals could enter the best mixture? Slack of every phase over the hull of the rivals near the candidate, single points."""
from core import *
db=DB();out={}
for f in('Cs2Li2TiS4','RbGeNO','KSiNO'):
    for M in('mpa0','r2'):
        c=Cache(M);q=[y for y in db.rivals([e.symbol for e in Composition(f)],.05) if Composition(y[1]).reduced_formula!=Composition(f).reduced_formula]
        miss=[y for y in q if c.get(y[0]) is None and c.get(y[0]+'#r') is None and y[2]<=110]
        for y in miss: 
            for i,s in structs([y[0]],db).items(): c.put(i,relax(s,M,steps=0)[1])
        g=lambda y:(c.get(y[0]+'#r') if c.get(y[0]+'#r') is not None else c.get(y[0]))
        E=[PDEntry(Composition(y[1]),g(y)*Composition(y[1]).num_atoms,name=y[0]) for y in q if g(y) is not None];pd_=PhaseDiagram(E)
        mu=pd_.get_composition_chempots(Composition(f));n=0
        for y in q:
            if g(y) is None: continue
            C=Composition(y[1]);s=g(y)-sum(float(mu[e])*C.get_atomic_fraction(e) for e in C)
            if s<.03 and c.get(y[0]+'#r') is None: out.setdefault(M,{})[y[0]]=y;n+=1
        print(f,M,len(q),'missing',len(miss),'to relax',n,flush=True)
json.dump(out,open('slack.json','w'))
