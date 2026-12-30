import json
G={}
for l in open('gp.jsonl'):
    d=json.loads(l)
    if d['ec']==600: G[d['k']]=d
D=json.load(open('dftin.json'))
def E(k,m,z):
    # energy per formula unit times count; z = formula units in the cell
    if m in('mpa0','r2'): return D[k]['ml' if m=='mpa0' else 'r2']*len(D[k]['s'])/z
    g=G[k];return (g['pbe'] if m=='PBE' else g['X'][m])/z
Z=dict(Li2S=1,Cs2TiS3=2,Cs2Li2TiS4=2,RbGeNO=4,RbGe2N3=2,Rb2GeO3=2,Ge3N4=4,Rb6Ge2O7=2,KSiNO=4,KSi2N3=2,Si3N4=2,K6Si2O7=2)
R=[('Cs2Li2TiS4',1,9,dict(Cs2TiS3=1,Li2S=1)),
('RbGeNO',3,12,dict(RbGe2N3=1,Rb2GeO3=1)),('RbGeNO',7,28,dict(Rb6Ge2O7=1,RbGe2N3=1,Ge3N4=1)),
('KSiNO',7,28,dict(K6Si2O7=1,KSi2N3=1,Si3N4=1))]
for p,n,na,r in R:
    print(p,r,{m[:8]:round((n*E(p,m,Z[p])-sum(c*E(k,m,Z[k]) for k,c in r.items()))/na*1e3,1) for m in('mpa0','r2','PBE','PBEsol','MGGA_X_R')})
