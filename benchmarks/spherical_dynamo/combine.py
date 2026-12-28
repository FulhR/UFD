"""Collects the certified pieces and prints Rm >= 1/sqrt(mu_LL^2+R_mid+R_tail), rounded down with exact rationals.
combine.py K lmax 'mid logs' 'tail logs' ntailparts"""
import sys,glob,re
from fractions import Fraction as Q
K=sys.argv[1];lm=int(sys.argv[2]);d={}
for f in glob.glob(sys.argv[3]):
    t=open(f).read()
    for l,ty,a,b,c in re.findall(r"^(\d+) ([TP]) nc \d+ R_mid<= \['([\d.]+)', '([\d.]+)', '([\d.]+)'\]",t,re.M): d[int(l),ty]=(Q(a),Q(b),Q(c))
need={(l,t) for l in range(1,lm+1) for t in'TP'};assert set(d)>=need,need-set(d)
cells=[];cen=None;best=Q(0)
for f in glob.glob(sys.argv[4]):
    for s in open(f):
        p=s.split()
        if p[0]=='PART': n=int(p[4]);best=max(best,Q(re.search(r'best \(([\d.]+)',s)[1]))
        elif p[0]=='centre': cen=Q(re.search(r'\(([\d.]+)',s)[1])
        else: cells.append((float(p[0]),float(p[1]),Q(p[2])))
assert len(cells)==n,(len(cells),n);cells.sort();assert abs(cells[-1][1]-1)<1e-9 and all(abs(a[1]-b[0])<2e-6 for a,b in zip(cells,cells[1:]))
T=max(max(c[2] for c in cells)+Q(1,10**7),best,cen);print('K',K,'R_tail<=%.7f'%float(T),'cells',n,'worst mid',[max((float(d[k][i]),k) for k in need) for i in range(3)])
mu={150:Q(37350,10**6),200:Q(37921,10**6)}
if len(sys.argv)>5: mu[400]=Q(sys.argv[5])
for i,L in enumerate((150,200,400)):
    if L not in mu: continue
    M=max(d[k][i] for k in need);s=mu[L]**2+M+T
    x=0
    for step in(1000,100,10,1):                       # largest x/1000 with (x/1000)^2*s<=1
        while Q(x+step,1000)**2*s<=1: x+=step
    print('Lambda',L,'mu_LL',float(mu[L]),'R_mid',float(M),'sum %.8f'%float(s),'=> Rm >=',x/1000)
