"""Freeze the honeycomb with water in its walls: round numbers, tried against 1500 doubtful sets of data, fed and drained."""
import numpy as np
from . import search as s,fire,cell
F='hex_leaf';T=fire.TAB.copy();ins=[fire.NAMES.index(n) for n in('ceramic_paper','aerogel')]
def X(d,H,water,wall,paper,q=1.87,ep=.27,en=.27): return np.array([q,ep,en,d/2.2,H,.06,.0005,paper/.25,water/.6,wall/.1])
def draws(x,n,seed=1,pooled=True,chem='silicon',water_loss=1.,F=F,m=np.array([1,0,0]),fluid=1.):
    r=np.random.default_rng(seed);out=[];w,_,rs=cell.dens(x[0],x[1],x[2],s.AN[chem]);bl=fire.boil_limit
    for i in range(n):
        kj,b,T0,ki,cf,kc,kf=r.uniform(4.5,7),r.uniform(.2,.6),r.uniform(20,50),r.uniform(.8,2),r.uniform(.25,1),r.uniform(.7,1.6),r.uniform(.8,1.5);y=x.copy();y[8]*=r.uniform(.75,1.05)
        fire.TAB[:]=T;fire.TAB[ins[0],[0,7]]*=ki;fire.TAB[ins[1],[0,7]]*=ki;fire.TAB[fire.LEAF,[5,7]]*=ki
        fire.boil_limit=lambda g,h,mix=.6:bl(g,h,cf)
        out.append((s.burn(y,m,F,chem,kjwh=kj,body=b,T0=T0,pooled=pooled)[1],kj*b,T0,ki,cf))
    fire.TAB[:]=T;fire.boil_limit=bl;return np.array(out)
if __name__=='__main__':
    for d,H,wa,al,pa in((.0476,.13,.0006,.0003,0),(.0476,.13,.001,.0003,0),(.0476,.13,.0008,.00035,.0002),(.042,.13,.001,.0003,0),(.042,.13,.0008,.0003,.0002),(.042,.13,.001,.0003,.0003),(.036,.13,.001,.0003,.0002),(.042,.10,.001,.0003,.0002),(.042,.13,.0015,.0003,.0002)):
        x=X(d,H,wa,al,pa);o=s.describe(x,np.array([1,0,0]),F,'silicon');a=draws(x,250)[:,0];b=draws(x,250,pooled=False)[:,0]
        print(d,H,wa,al,pa,'| L',round(o['litres'],1),'kg',round(o['mass'],1),'Wh',round(o['cell_Wh']),'W',round(o['W'],2),'| water',np.percentile(a,(50,95,100)).round(),'<130',(a<130).mean().round(3),'| drained',np.percentile(b,(50,95,100)).round(),'<150',(b<150).mean().round(2),'<180',(b<180).mean().round(2))
