"""Screen cathode hosts with the pretrained CHGNet interatomic potential: mean voltage, volume change, cost of losing oxygen when charged.
Usage: python benchmarks/carbattery/atoms.py PART PARTS OUT.jsonl"""
import sys,json,time,warnings,itertools,os;warnings.filterwarnings('ignore')
import numpy as np,torch;torch.set_num_threads(1)
from chgnet.model import CHGNet,StructOptimizer
from pymatgen.core import Structure,Lattice
ALT={'olivine':['Fe','Mn','Co','Ni','V','Mg','Zn','Cu'],'layered':['Ni','Co','Mn','Al','Ti','Fe','Cr','Mg','V'],'spinel':['Mn','Ni','Co','Fe','Cr','Ti','V','Al','Mg']}
def host(kind):
    if kind=='olivine': return Structure.from_spacegroup('Pnma',Lattice.orthorhombic(10.33,6.01,4.69),['Li','Fe','P','O','O','O'],[[0,0,0],[.282,.25,.975],[.095,.25,.418],[.097,.25,.743],[.457,.25,.206],[.166,.047,.285]])
    if kind=='layered':
        s=Structure.from_spacegroup('R-3m',Lattice.hexagonal(2.87,14.2),['Li','Fe','O'],[[0,0,.5],[0,0,0],[0,0,.24]]).get_primitive_structure(); s.make_supercell([2,2,1]); return s
    if kind=='spinel': return Structure.from_spacegroup('Fd-3m',Lattice.cubic(8.2),['Li','Fe','O'],[[0,0,0],[.625,.625,.625],[.3875,.3875,.3875]]).get_primitive_structure()
def jobs():
    for kind,els in ALT.items():
        n=sum(x.specie.symbol=='Fe' for x in host(kind))
        for c in itertools.combinations_with_replacement(els,n): yield kind,c
def main(part,parts,out):
    m=CHGNet.load(verbose=False); opt=StructOptimizer(model=m,use_device='cpu')
    def E(s,st=120):
        r=opt.relax(s,verbose=False,fmax=.1,steps=st);f=r['final_structure'];n=len(r['trajectory'].energies);return float(m.predict_structure(f)['e'])*len(f),f,n
    li=E(Structure(Lattice.cubic(3.44),['Li','Li'],[[0,0,0],[.5,.5,.5]]))[0]/2
    done={tuple(json.loads(l)['key']) for l in open(out)} if os.path.exists(out) else set()
    J=list(jobs()); np.random.default_rng(0).shuffle(J:=[(k,)+c for k,c in J])
    known=[('olivine',)+(a,)*4 for a in('Fe','Mn','Co','Ni')]+[('layered',)+(a,)*4 for a in('Ni','Co')]+[('spinel',)+('Mn',)*4,('spinel','Mn','Mn','Mn','Ni')]
    J=known+[tuple(j) for j in J if tuple(j) not in known]
    inert={'Al','Mg','Zn','Ti','Cu'};J.sort(key=lambda j:(len(inert&set(j[1:]))>0,j[0]=='spinel'))      # those whose metals can all give electrons go first
    f=open(out,'a')
    for i,j in enumerate(J):
        if i%parts!=part or tuple(j) in done: continue
        t=time.time();kind,c=j[0],[str(x) for x in j[1:]]
        try:
            s=host(kind);at=[k for k,x in enumerate(s) if x.specie.symbol=='Fe']
            for k,e in zip(at,np.random.default_rng(1).permutation(c)): s.replace(k,str(e))
            nli=sum(x.specie.symbol=='Li' for x in s); e1,f1,n1=E(s)
            d=f1.copy();d.remove_species(['Li']);e2,f2,n2=E(d)
            ox=[k for k,x in enumerate(f2) if x.specie.symbol=='O'];best=9e9;n3=0
            # first pass without relaxing for every oxygen, then relax the two easiest
            un=[]
            for k in ox:
                v=f2.copy();v.remove_sites([k]);un.append((float(m.predict_structure(v)['e'])*len(v),k))
            for _,k in sorted(un)[:1]:
                v=f2.copy();v.remove_sites([k]);e3,_,n=E(v,40);n3+=n;best=min(best,e3)
            mass=float(f1.composition.weight);V=-(e1-e2-nli*li)/nli
            row=dict(key=list(j),V=V,mAhg=26801*nli/mass,Whkg=26801*nli/mass*V,dens=mass/f1.volume*1.66054,dvol=f2.volume/f1.volume-1,eox=best-e2-4.95,steps=[n1,n2,n3],e=[e1,e2],s=time.time()-t)
        except Exception as ex: row=dict(key=list(j),error=repr(ex)[:200])
        f.write(json.dumps(row)+'\n');f.flush()
if __name__=='__main__': main(int(sys.argv[1]),int(sys.argv[2]),sys.argv[3])
