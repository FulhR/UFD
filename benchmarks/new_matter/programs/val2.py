import pickle,random,sys
from multiprocessing import Pool
from core import *
PAL=set('Li Na K Rb Cs Cu Ag Mg Ca Sr Ba Zn B Al Ga In Sc Y La Lu Bi Sb C Si Ge Sn Ti Zr Hf P Nb Ta S Se Te H F Cl Br I O N'.split())
db=DB();old=pickle.load(open('old.pkl','rb'))
d=db.mp;d=d[d.nelements.isin([3,4])&(d.nsites<=20)]
d=d[[set(x.split('-'))<=PAL for x in d.chemsys]]
e=d[~d.theoretical];t=d[d.theoretical&(d.energy_above_hull>=.05)&(d.energy_above_hull<.25)]
print('pool exp',len(e),'theo unstable',len(t))
e=e.sample(70,random_state=1);t=t.sample(50,random_state=1)
T=[(r.material_id,r.formula_pretty,r.chemsys,r.energy_above_hull,k) for k,x in(('exp',e),('theo',t)) for r in x.itertuples()]
need={}
R={}
for m,f,c,h,k in T:
    r=[x for x in db.rivals(c.split('-')) if Composition(x[1]).reduced_formula!=f]
    R[m]=r
    for i,_,n in r: need[i]=n
    need['mp:'+m]=1
print('energies needed',len(need),'atoms',sum(need.values()),flush=True)
def w(ids):
    c=Cache();S=structs([i for i in ids if c.get(i) is None],db)
    for i,s in S.items():
        try: c.put(i,relax(s,steps=0)[1])
        except Exception as ex: print(i,ex)
if __name__=='__main__':
    ids=sorted(need,key=lambda i:-need[i]);ch=[ids[i::200] for i in range(200)]
    with Pool(4) as p: list(p.imap_unordered(w,ch))
    c=Cache();res=[]
    for m,f,cs,h,k in T:
        en=[(f2,c.get(i),i) for i,f2,_ in R[m] if c.get(i) is not None]
        try: hm,dec=ehull(f,c.get('mp:'+m),en)
        except Exception as ex: print(f,ex);continue
        # DFT number without same-formula rivals: use MP uncorrected energies where every rival is MP
        res.append((k,f,h,hm,dec))
    pickle.dump(res,open('val2.pkl','wb'))
    r=pd.DataFrame(res,columns=['k','f','dft','ml','dec'])
    print(r[['k','f','dft','ml']].to_string())
    for k,x in r.groupby('k'): print(k,len(x),'MAE(dft>0) %.4f'%(x.ml-x.dft)[x.dft>0].abs().mean(),'<=25meV',(x.ml<=.025).mean(),'<=0',(x.ml<=0).mean())
