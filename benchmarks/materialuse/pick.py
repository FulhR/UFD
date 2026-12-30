import json,re,sqlite3,hashlib,pandas as pd,numpy as np,warnings;warnings.filterwarnings('ignore')
from pymatgen.core import Composition,Structure
from pymatgen.io.ase import AseAtomsAdaptor as AA
h=lambda s:hashlib.sha256(('material-2026-12-30'+s).encode()).hexdigest()
d=pd.read_pickle('data/mp.pkl');d=d[(~d.theoretical)&(d.energy_above_hull<.03)];db=sqlite3.connect('st.db')
def st(i): return json.loads(db.execute('select j from s where k=?',(i,)).fetchone()[0])
BAD=set('V Cr Mn Fe Co Ni Ru Rh Os Ir Pd Pt Re Tc Ce Pr Nd Pm Sm Eu Gd Tb Dy Ho Er Tm Yb Ac Th Pa U Np Pu Am H Tl Hg'.split())
g={}
for l in open('data/eg/expt_gap.json'):
    r=json.loads(l)
    try:c=Composition(r['composition'])
    except Exception:continue
    if all(abs(v-round(v))<1e-6 for v in c.values()): g.setdefault(c.reduced_formula,[]).append(r['experimental_bandgap'])
rows=[]
for f,v in g.items():
    e={x.symbol for x in Composition(f).elements}
    if e&BAD or len(e)<2 or max(v)-min(v)>.4 or not 1<=np.median(v)<=9: continue
    m=d[(d.formula_pretty==f)].sort_values('energy_above_hull')
    if f in ('NbSe2','TaN') or not len(m) or m.iloc[0].nsites>14 or m.iloc[0].energy_above_hull>1e-6: continue
    k='N' if 'N' in e else 'O' if 'O' in e else 'S' if e&{'S','Se'} else 'X' if e&{'F','Cl','Br','I'} else None
    if k: rows.append(dict(f=f,measured=float(np.median(v)),kind=k,id=m.iloc[0].material_id,n=int(m.iloc[0].nsites),sg=int(m.iloc[0].sg)))
r=pd.DataFrame(rows);r['h']=[h(f) for f in r.f];r=r[~r.f.isin(['MgO','ZnS'])].sort_values('h');print(r.kind.value_counts().to_dict())
dev=pd.concat([r[r.kind==k].iloc[:q] for k,q in dict(O=3,S=3,N=2,X=2).items()]);test=pd.concat([r[(r.kind==k)&~r.f.isin(dev.f)].iloc[:q] for k,q in dict(O=10,S=10,N=6,X=6).items()])
print(dev[['f','measured','kind','n']].to_string());print(test[['f','measured','kind','n']].to_string())
json.dump({t:{x.f:dict(st(x.id),measured=x.measured,id=x.id,sg=x.sg) for x in q.itertuples()} for t,q in dict(dev=dev,test=test).items()},open('gap_cases.json','w'))
# ions, measured
P={}
for l in open('ext/obelix/data/misc/laskowski_semi-fromatted.csv',encoding='utf8'):
    q=[x.strip().replace('\u0305','') for x in l.split(',')]
    try:c=Composition(q[0]);e=float(q[2]);s=float(q[1]);sg=int(q[4])
    except Exception:continue
    if any(abs(v-round(v))>1e-6 for v in c.values()) or {x.symbol for x in c.elements}&(BAD-{'H'}) or 'Cu' in c: continue
    P.setdefault((c.reduced_formula,sg),[]).append((e,s))
M={}
for (f,sg),v in P.items():
    m=d[(d.formula_pretty==f)&(d.sg==sg)&(d.nsites<=44)].sort_values('energy_above_hull')
    if len(m) and max(x[0] for x in v)-min(x[0] for x in v)<=.2: i=m.iloc[0].material_id;M[f+'_%d'%sg]=dict(st(i),id=i,measured=float(np.median([x[0] for x in v])),conductivity=float(np.median([x[1] for x in v])))
print(len(M),{k:(v['measured'],v['conductivity'],len(v['s'])) for k,v in M.items()});json.dump(M,open('ion_measured.json','w'))
# ions, density functional theory
J=json.load(open('ext/mbd/EM-COMPLETE-DATASET.json'));J=J if isinstance(J,list) else list(J.values());print(len(J),{k:str(v)[:80] for k,v in J[0].items()})
import ast
rows=[];ex={}
for x in J:
    ex[x['XC']]=ex.get(x['XC'],0)+1
    a=ast.literal_eval(x['structure_ini']) if isinstance(x['structure_ini'],str) else x['structure_ini'];b=ast.literal_eval(x['structure_fin']) if isinstance(x['structure_fin'],str) else x['structure_fin']
    el=set(a['elements']);t=float(x['target'])
    if 'Li' not in el or el&(BAD-{'H'}) or 'Ti' in el and 0 or len(a['elements'])!=len(b['elements']) or not 30<=len(a['elements'])<=130 or not re.match('GGA|PBE',x['XC']) or '+U' in x['XC'] or not .05<=t<=2: continue
    c=np.array(a['lattice_mat']);w=np.linalg.norm(c,axis=1).min()
    if w<7.5: continue
    rows.append(dict(k=str(x['jid'])+'_'+x['sys_name'],sys=x['sys_name'],t=t,n=len(a['elements']),xc=x['XC'],a=a,b=b))
print(ex);rows.sort(key=lambda r:h(r['k']));seen={};D={}
for r in rows:
    b=re.sub(r'_\d+$','',r['sys'])
    if seen.get(b,0)<3 and len(D)<30: seen[b]=seen.get(b,0)+1;D[r['k']]={**{q:r[q] for q in('a','b','t','n','xc')}}
print(len(rows),{k:(v['t'],v['n'],v['xc']) for k,v in D.items()});json.dump(D,open('ion_dft.json','w'))
C=lambda x:dict(symbols=x['s'],cell=x['n'],fractions=x['f'])
def Q(x):
    f=np.array(x['coords'],float)
    if str(x.get('cartesian'))=='True': f=f@np.linalg.inv(np.array(x['lattice_mat'],float))
    return dict(symbols=list(x['elements']),cell=x['lattice_mat'],fractions=f.round(6).tolist())
B='/home/user/UFD/benchmarks/materialuse/'
json.dump({k:dict(C(v),measured=v['measured'],conductivity=v['conductivity'],id=v['id']) for k,v in M.items()},open(B+'ions_measured.json','w'))
json.dump({k:dict(start=Q(v['a']),end=Q(v['b']),published=v['t']) for k,v in D.items()},open(B+'ions_paths.json','w'))
json.dump({t:{k:dict(C(v),measured=v['measured'],id=v['id']) for k,v in q.items()} for t,q in json.load(open('gap_cases.json')).items()},open(B+'gaps.json','w'))
