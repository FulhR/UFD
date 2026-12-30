import json,sys,glob
from core import *
db=DB();c=Cache()
def b(f):
    R=[json.loads(l) for l in open('poly_%s.jsonl'%f)];R=[r for r in R if r[3]];return min(R,key=lambda r:r[0])[0] if R else None
S={}
for l in open('screen.jsonl'):
    q=json.loads(l)
    if 'err' not in q: S[q['f']]=min(q['e'],S.get(q['f'],9))
def test(f,ex):
    e=S[f]
    if b(f): e=min(e,b(f))
    r=[y for y in db.rivals([x.symbol for x in Composition(f)],.02) if Composition(y[1]).reduced_formula!=Composition(f).reduced_formula]
    en=[(y[1],c.get(y[0]),y[0]) for y in r if c.get(y[0]) is not None]
    en2=en+[(k,v,'new') for k in ex for v in [b(k)] if v is not None]
    for t,q in(('db',en),('db+new',en2)): h,d=ehull(f,e,q);print(f,t,'%.1f meV'%(h*1e3),d)
if __name__=='__main__':
    test('Cs2Li2TiS4',['CsLiS','Cs2TiS3','Cs4TiS4'])
    test('RbGeNO',['RbGe2N3','Rb2GeO3'])
    test('KSiNO',['KSi2N3','K2SiO3'])
    test('KRb2BO3',['K3BO3','Rb3BO3']);test('CsRb2BO3',['Rb3BO3','K3BO3'])
