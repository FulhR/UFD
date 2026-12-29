"""Stage 1. usage: screen.py N0 N1  -> relaxes ranked candidates [N0,N1), appends to screen.jsonl"""
import random,pickle,sys,json,collections,time,fcntl
from multiprocessing import Pool
from core import *
from pymatgen.analysis.structure_prediction.volume_predictor import DLSVolumePredictor
db=DB();GE=dict(zip(db.gn.MaterialId,db.gn['Uncorrected Energy']/db.gn.NSites))
def ranked():
    c=pickle.load(open('cand.pkl','rb'));best={}
    BAD={'H'}
    for (f,sg),v in c.items():
        if len(v[3])<4: continue
        # three swaps score low; sort by probability. Keep up to 2 prototypes per formula, 6 formulas per template
        best.setdefault(f,[]).append((v[0],sg)+v[1:])
    L=[(f,)+x for f,l in best.items() for x in sorted(l,reverse=True)[:2]]
    import random
    ex=set(db.mp.chemsys[~db.mp.theoretical]);new=lambda f:'-'.join(sorted(e.symbol for e in Composition(f)))not in ex
    L=[x for x in L if new(x[0])]
    L.sort(key=lambda x:-x[1]);n=collections.Counter();out=[]
    for x in L:
        if n[x[3]]>=6: continue
        n[x[3]]+=1;out.append(x)
    return out
def one(x):
    try:
        f,p,sg,mid,tf,mp_,ch,ns=x;t=time.time()
        c=Cache();s=structs(['mp:'+mid],db)['mp:'+mid];v0=s.volume
        s.replace_species(mp_)
        try: s=DLSVolumePredictor().get_predicted_structure(s)
        except Exception: pass
        if not .6<s.volume/v0<1.7: s.scale_lattice(v0)
        a,e=relax(s,fmax=.08,steps=14)
        r=[y for y in db.rivals([el.symbol for el in Composition(f)],.02) if Composition(y[1]).reduced_formula!=f]
        en=[]
        for y in r:
            v=c.get(y[0]);src='ml'
            if v is None and y[0][:3]=='gn:': v=GE[y[0][3:]]+.008
            if v is None and y[2]<=60:
                S1=structs([y[0]],db)
                if S1: v=relax(S1[y[0]],steps=0)[1];c.put(y[0],v)
            if v is not None: en.append((y[1],v,y[0]))
        h,dec=ehull(f,e,en);h0=h
        if h<.10: a,e=relax(a,fmax=.06,steps=60);h,dec=ehull(f,e,en)
        o=dict(f=f,p=p,sg=sg,tmpl=mid,tf=tf,h=h,h0=h0,dec=dec,e=e,n=len(a),fm=float(np.linalg.norm(a.get_forces(),axis=1).max()),t=time.time()-t,cell=a.cell.tolist(),sym=a.get_chemical_symbols(),pos=a.get_scaled_positions().tolist())
    except Exception as ex: o=dict(f=x[0],sg=x[2],err=repr(ex)[:200])
    with open('screen.jsonl','a') as g: fcntl.flock(g,2);g.write(json.dumps(o)+'\n')
    return o
if __name__=='__main__':
    L=ranked();print('ranked',len(L),flush=True);random.Random(7).shuffle(L);L=L[int(sys.argv[1]):int(sys.argv[2])]
    done={(o['f'],o['sg']) for o in map(json.loads,open('screen.jsonl'))};L=[x for x in L if (x[0],x[2]) not in done];print('todo',len(L),flush=True)
    with Pool(4,maxtasksperchild=60) as P:
        for o in P.imap_unordered(one,L): pass
