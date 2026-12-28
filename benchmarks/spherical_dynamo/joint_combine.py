"""Joins the certified pieces in exact rational arithmetic.
With l=1/Rm, m=mu_LL, s=(l-m)/(2t): the form is at most l if S_LH+t*S_HH+C(t) <= (l-m)(l-(l-m)/(4t)) for one t of the grid.
joint_combine.py LMAX mu_LL 'joint logs' 'tail logs'"""
import sys,glob
from fractions import Fraction as Q
TG=[Q(v,100) for v in(30,35,40,45,50,55,60,65,70,80)]
lm=int(sys.argv[1]);m=Q(sys.argv[2]);S={};C={};n=set()
for f in glob.glob(sys.argv[3]):
    for z in open(f):
        p=z.split()
        if p and p[-1]=='END': S[int(p[0]),p[1]]=[Q(v) for v in p[5:15]]
for f in glob.glob(sys.argv[4]):
    for z in open(f):
        p=z.split()
        if p[0]=='CELLS': n.add(int(p[1]))
        elif p[-1]=='END': C[p[0]]=(float(p[1]),float(p[2]),[Q(v) for v in p[3:13]])
need={(l,t) for l in range(1,lm+1) for t in'TP'};assert set(S)>=need,sorted(need-set(S))[:9]
assert len(n)==1;n=n.pop();assert set(C)=={'C'}|{str(i) for i in range(n)},len(C)
o=[C['C']]+[C[str(i)] for i in range(n)];assert o[0][0]==0 and o[-1][1]==1. and all(a[1]==b[0] for a,b in zip(o,o[1:]))
best=0
for i,t in enumerate(TG):
    s=max(S[k][i] for k in need);w=max(need,key=lambda k:S[k][i]);c=max(v[2][i] for v in o)
    ok=lambda x:(lambda l:l>m and (l-m)*(l-(l-m)/(4*t))>=s+c)(Q(1000,x))
    x=0
    for d in(1000,100,10,1):
        while ok(x+d): x+=d
    print('t %.2f'%float(t),'S %.9f at'%float(s),w,'C %.9f'%float(c),'Rm >= %.3f'%(x/1000));best=max(best,x)
print('mu_LL',float(m),'BEST Rm >= %.3f'%(best/1000))
