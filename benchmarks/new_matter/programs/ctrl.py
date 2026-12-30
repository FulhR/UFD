"""Control: swaps whose formula is in Materials Project. ctrl.py -> ctrl.jsonl (both potentials)"""
import sys
from screen import *
def pick():
    c=pickle.load(open('ctrlcand.pkl','rb'));m=db.mp.groupby('formula_pretty').agg(made=('theoretical',lambda x:(~x).any()),hull=('energy_above_hull','min'));B={}
    ran={x[0] for x in json.load(open('ranked.json'))}
    for (f,sg),v in c.items():
        if len(v[3])<4 or f not in m.index: continue
        if f not in B or B[f][1]<v[0]: B[f]=(f,v[0],sg)+v[1:]
    A=[];T=[]
    for f,x in sorted(B.items()):
        r=m.loc[f]
        if r.made and r.hull<.03: A.append((x,'made',float(r.hull)))
        elif not r.made and r.hull>=.02: T.append((x,'theoretical',float(r.hull)))
    print('pool made',len(A),'theoretical',len(T));R=random.Random(11);return R.sample(A,min(80,len(A)))+R.sample(T,min(80,len(T)))
def go(j):
    x,kind,hull=j
    try:
        f,p,sg,mid,tf,mp_,ch,ns=x;s=structs(['mp:'+mid],db)['mp:'+mid];v0=s.volume;s.replace_species(mp_)
        try: s=DLSVolumePredictor().get_predicted_structure(s)
        except Exception: pass
        if not .6<s.volume/v0<1.7: s.scale_lattice(v0)
        a,e=relax(s,fmax=.06,steps=70);H=[]
        for M in('mpa0','r2'):
            c=Cache(M) if M!='mpa0' else Cache()
            if M=='r2': a,e=relax(a,M,fmax=.05,steps=40)
            r=[y for y in db.rivals([q.symbol for q in Composition(f)],.02) if Composition(y[1]).reduced_formula!=f and y[2]<=60]
            miss=[y[0] for y in r if c.get(y[0]) is None]
            for i,q in structs(miss,db).items(): c.put(i,relax(q,M,steps=0)[1])
            H.append(ehull(f,e,[(y[1],c.get(y[0]),y[0]) for y in r if c.get(y[0]) is not None])[0])
        o=dict(f=f,kind=kind,mp=hull,h=H,p=p,tf=tf,n=len(a))
    except Exception as ex:o=dict(f=x[0],kind=kind,err=repr(ex)[:150])
    with open('ctrl.jsonl','a') as g:fcntl.flock(g,2);g.write(json.dumps(o)+'\n')
if __name__=='__main__':
    J=pick();random.Random(1).shuffle(J)
    with Pool(4,maxtasksperchild=30) as P:list(P.imap_unordered(go,J))
