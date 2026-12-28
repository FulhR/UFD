"""For tools/ufd_redteam.py: is the disc really shorter than the shortest bell with the same payload?"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from benchmarks.compactengine import system as S
import numpy as np
B=S.calibrate(); FILM=(B['Lcyl']+B['conv'])/B['Dc']*1.03
def length(o,flat=False):
    if o['kind']=='bell':
        z=o['Lcyl']+o['conv']+.1; return o['tca']+max(.22,(.9 if flat else 1.1)-z+.1) if o['Dc']/2+.46<=.65 else o['tca']+S.RAPTOR['head']
    return o['L'] if flat else o['L_up']
def score(kind,N,x,pay=-1.5,flat=False):
    o=S.engine(kind,N,344e5,x[0],x[1],(x[2]*1e-3,x[3]*1e-3))
    bad=max(0,pay-S.dpay(o,B))+max(0,o['Tw']-900.5)/20+max(0,(o['Lcyl']+o['conv'])/o['Dc']-FILM)*10
    return 10/(length(o,flat)+bad)
D=[1.0,8.0,.6,.6]; b=[[.55,1.2],[2.,8.],[.5,1.],[.5,1.2]]
case=dict(name='compact disc of 19 cells',claim=.25,design=D,rival=[.7,2.5,1.,1.],
 design_score=lambda d,m:score('tile',19,d),rival_score=lambda r,m:score('bell',1,r),meshes=[1,2],design_bounds=b,rival_bounds=b,
 published=[dict(name='Raptor 2 vacuum impulse over ideal, DLR',compute=lambda:S.Exp(300e5,3.6).isp(32)*.9476,value=347.4,tolerance=.5),
  dict(name='vacuum Raptor, same loss factor, DLR 365.9 s',compute=lambda:S.Exp(300e5,3.6).isp(100)*.9476,value=365.9,tolerance=2.),
  dict(name='Raptor 2 sea level, DLR',compute=lambda:S.Exp(300e5,3.6).isp(32)*.9476-101325*32/S.Exp(300e5,3.6).Gt/9.80665,value=326.4,tolerance=1.)],
 limits=[],build=[dict(name='printed feature of 0.5 mm',margin=lambda d:min(d[2],d[3])-.5)],
 rules=[dict(name='without the payload rule',design_score=lambda d,m=1:score("tile",19,d,-99),rival_score=lambda r,m=1:score("bell",1,r,-99)),
        dict(name='pumps lying down',design_score=lambda d,m=1:score("tile",19,d,flat=True),rival_score=lambda r,m=1:score("bell",1,r,flat=True))],samples=[])
