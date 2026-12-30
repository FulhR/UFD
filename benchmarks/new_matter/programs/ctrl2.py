"""Control in two passes (one potential at a time, to save memory). ctrl2.py 1|2"""
import sys,gc
from ctrl import *
PH=int(sys.argv[1]);M='mpa0' if PH==1 else 'r2'
def hull(f,e):
    c=Cache(M);r=[y for y in db.rivals([q.symbol for q in Composition(f)],.02) if Composition(y[1]).reduced_formula!=f and y[2]<=60]
    for i,q in structs([y[0] for y in r if c.get(y[0]) is None],db).items(): c.put(i,relax(q,M,steps=0)[1])
    return ehull(f,e,[(y[1],c.get(y[0]),y[0]) for y in r if c.get(y[0]) is not None])[0]
def g1(j):
    x,kind,hu=j
    try:
        f,p,sg,mid,tf,mp_,ch,ns=x;s=structs(['mp:'+mid],db)['mp:'+mid];v0=s.volume;s.replace_species(mp_)
        try: s=DLSVolumePredictor().get_predicted_structure(s)
        except Exception: pass
        if not .6<s.volume/v0<1.7: s.scale_lattice(v0)
        a,e=relax(s,fmax=.06,steps=70)
        return dict(f=f,kind=kind,mp=hu,h1=hull(f,e),p=p,tf=tf,n=len(a),cell=a.cell.tolist(),sym=a.get_chemical_symbols(),pos=a.get_scaled_positions().tolist())
    except Exception as ex:return dict(f=x[0],kind=kind,err=repr(ex)[:150])
def g2(o):
    try: a,e=relax(Structure(o['cell'],o['sym'],o['pos']),M,fmax=.05,steps=40);o=dict(o,h2=hull(o['f'],e))
    except Exception as ex:o=dict(o,err=repr(ex)[:150])
    return o
if __name__=='__main__':
    fn='c%d.jsonl'%PH;open(fn,'a').close();done={json.loads(l)['f'] for l in open(fn)}
    J=[j for j in pick() if j[0][0] not in done] if PH==1 else [o for o in map(json.loads,open('c1.jsonl')) if 'err' not in o and o['f'] not in done]
    gc.collect();gc.freeze()
    with Pool(4,maxtasksperchild=30) as P:
        for o in P.imap_unordered(g1 if PH==1 else g2,J):
            with open(fn,'a') as g:g.write(json.dumps(o)+'\n')
    print('END')
