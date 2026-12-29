"""The chosen battery: 460 windings in a honeycomb with water inside its walls, two tiers of 23 columns by 10 rows."""
import numpy as np
from . import search as s,fire,cell,pick
D,H,WATER,WALL,PAPER,Q,EP,EN=.0376,.136,.0010,.0003,.0003,1.87,.27,.27
SER,PAR,COL,ROW,TIER=230,2,23,10,2;x=pick.X(D,H,WATER,WALL,PAPER,Q,EP,EN);m=np.array([1,0,0])
s.LO[4]=.05
def build(chem='silicon'):
    an=s.AN[chem];w,wk,rs=cell.dens(Q,EP,EN,an);g=2*PAPER+WATER+2*WALL+2e-4;p=D+g;act=(.866*D*D*.985-np.pi/4*(.1*D)**2)*.93*(H-.0055);Wh=act*w*1e3;n=SER*PAR
    c=dict(windings=n*act*rs);ring=(p*p-D*D)*.866*H;c['walls, insulation, liners']=n*ring*(2*PAPER*180+2*WALL*2700+.02*2+2e-4*1500)/g;c['water and glycol in the walls']=n*ring*WATER*1070/g
    c['lids, floors, terminals']=n*(p*p*.866*2.5e-3*2700+.0024*(D/.021)**2);c['spare water, header']=3.;L,W,Ht=(ROW+.5)*p+.008+.012,COL*p*3**.5/2+p*.134+s.FIX_V/.42/.295+.003/.42/.295+.012,TIER*(H+.004)+.015+.012
    inner=((L-.012),(W-.012),(Ht-.012));c['shell']=2*(inner[0]*inner[1]+(inner[0]+inner[1])*inner[2])*s.BOX_M;c['gas duct, feed plate']=n*p*p*.866*(1.5+1.5/2);c['busbars, contactors, fuses, electronics']=12.
    return dict(kg=sum(c.values()),parts={k:round(v,1) for k,v in c.items()},cell_Wh=Wh,cell_Ah=Wh/an['V'],kWh=n*Wh/1e3,C10=float(np.exp(s.SURF[chem]((np.log(Q),EP,EN)))),size_mm=[round(v*1e3) for v in(L,W,Ht)],litres=L*W*Ht*1e3,V_nominal=SER*an['V'],V_full=SER*4.2,V_end=SER*(2.8 if chem=='silicon' else 2.9),pitch_mm=p*1e3,rho=rs,whl=w)
def crash_box():
    """mass and outline after the crash study: frame, floors glued to the windings, water in zones"""
    from . import crash,crash_draws
    b=build();p=b['parts'];q=crash.pack(**crash_draws.BOX);L,W=q['hi']-q['lo'];A=L*W;solid=.0054;holed=.0040     # floor and lid; two middle floors that are 40 % metal
    c={'windings, walls, water':p['windings']+p['walls, insulation, liners']+p['water and glycol in the walls']+3.,'terminals':SER*PAR*.0024*(D/.021)**2,'floors and lids':A*(solid+holed)*2700,'frame':q['frame_kg'],'filler':8.4e-3*300,'box of the electronics':1.7,'guard above and below, duct, zone walls':2.4,'mounts':2.,'busbars, contactors, fuses, electronics':12.}
    return dict(kg=round(sum(c.values()),1),parts={k:round(v,1) for k,v in c.items()},outline_mm=[round(L*1e3),round(W*1e3+80),309],litres=round(L*(W+.08)*.309*1e3,1),net_floor_mm=(solid+.4*holed)*1e3)
if __name__=='__main__':
    b=build();print({k:(round(v,2) if isinstance(v,float) else v) for k,v in b.items()});P=b['kWh']*b['C10']*2.8/3.45;print('power for 10 s from 30% charge, kW',round(P),'water kg',b['parts']['water and glycol in the walls']+3)
    a=s.burn(x,m,'hex_leaf','silicon',kjwh=6.5,body=.5,T0=45.);print('hard data, neighbour',a.round(1))
    for seed in(1,2): 
        o=pick.draws(x,1000,seed);c=pick.draws(x,1000,seed,False);print('fed: 5 50 95 100%',np.percentile(o[:,0],(5,50,95,100)).round(),'below 130',(o[:,0]<130).mean(),'| drained',np.percentile(c[:,0],(5,50,95,100)).round(),'<130',(c[:,0]<130).mean(),'<150',(c[:,0]<150).mean(),'<180',(c[:,0]<180).mean())
    r=np.array([.0476/2.2])
    for nm,fam,y,mm in(('round, aerogel, best of the usual data','round_self_safe',np.array([1.876,.27,.27,.0216,.12,.1,.0004,0,.00044,0]),np.array([1,2,2])),('round in dielectric fluid','round_immersed',np.array([1.875,.27,.27,.0251,.12,.1,.0004,.001,0,0]),np.array([0,0,0]))):
        o=pick.draws(y,1000,1,F=fam,m=mm);d=pick.draws(y,1000,1,False,F=fam,m=mm);print(nm,np.percentile(o[:,0],(5,50,95,100)).round(),'<130',(o[:,0]<130).mean(),'| drained',np.percentile(d[:,0],(5,50,95,100)).round(),'<180',(d[:,0]<180).mean())
    e=b['cell_Wh'];w,_,rs=b['whl'],0,b['rho'];z=s.burn(x,m,'hex_leaf','silicon',kjwh=5.2,body=.38,T0=40.,pooled=False);print('drained, usual data',z.round())
    print('gas per cell L',round(e*.573),'CO L',round(e*.573*.25),'heat of one cell kJ',round(e*5.8),'water to boil all of it, kg',round(e*5.8/1100,2))
    print('after the crash study',crash_box())
