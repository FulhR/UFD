"""Hand checks that a drawing must pass before it is worth simulating. SI units."""
import numpy as np
def arms(load=1057*9.81*.30,mu=1.2,bump=3.,r=.292,gap=.048,L=.40,lever=.45):
    """load: static on the most loaded wheel in a corner is taken as 1.8 times its share"""
    corner=1.8*1057*9.81/4*mu; pair=corner*r/gap; vertical=bump*1057*9.81/4
    I=2*(.050*.040**3-.042*.032**3)/12; s=vertical*lever*.020/I+ (pair)/(2*(.05*.04-.042*.032))
    EI=114e9*np.pi*.020**4/64; pcr=np.pi**2*EI/L**2
    return dict(cornering_N=corner,vertical_N=vertical,force_in_each_pair_N=pair,stress_lower_arm_MPa=s/1e6,yield_MPa=830,margin_arm=830/(s/1e6),link_N=pair/2,link_buckling_N=pcr,margin_link=pcr/(pair/2))
def bridge(hull=.5*388+20+35,g=4.,arm=.5,t=.003,w=.45,h=.09):
    M=hull*g*9.81*arm/2; I=2*w*t*(h/2)**2; return dict(moment_Nm=M,stress_MPa=M*h/2/I/1e6,allowed_MPa=300)
def head(seat=.198,hip=.09,back=.60,neck=.30,lean=42,roof=1.07):
    """crown of a person 1.90 m tall above the road; hip joint above the seat, hip to base of the neck, neck to crown (head upright)"""
    z=seat+hip+back*np.cos(np.radians(lean))+neck; return dict(crown_m=z,room_mm=1000*(roof-z))
if __name__=='__main__':
    for f in(arms,bridge,head): print(f.__name__,{k:round(float(v),3) for k,v in f().items()})
