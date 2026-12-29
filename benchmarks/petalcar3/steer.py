"""Steering: turning circle, rack and tie rods, and how far the wheel angles are from rolling without slip."""
import numpy as np
from scipy.optimize import brentq,differential_evolution
L=2.70;KP=.765;YT=.815;HF=.1175
def ideal(inner): R=L/np.tan(np.radians(inner))+KP; return np.degrees(np.arctan(L/(R+KP))),R   # outer wheel; radius of the middle of the rear axle
def circle(inner):
    """diameter between kerbs: the outermost point of the outer front tyre"""
    o,R=ideal(inner); d=np.radians(o); x=L+HF*np.sin(d); y=R+KP+(YT-KP+HF)*np.cos(d); return 2*np.hypot(x-HF*np.sin(d)*0,y)
def link(p):
    """p: arm end behind and inside the kingpin, rack ball behind the axle and from the middle"""
    bx,by,rx,ry=p; tie=np.hypot(bx-rx,KP-by-ry)
    def ang(s,side):                        # wheel angle for a rack movement s to the right; side +1 right wheel
        f=lambda d:np.hypot(KP*side+(-by*side)*np.cos(d)-bx*np.sin(d)*1-(ry*side+s),(bx*np.cos(d)-by*side*np.sin(d)*1)-rx)-tie
        g=np.radians(np.linspace(-62,62,125)); v=np.array([f(q) for q in g]); k=np.where(np.sign(v[:-1])!=np.sign(v[1:]))[0]
        if not len(k): return np.nan
        r=[brentq(f,g[i],g[i+1]) for i in k]; return np.degrees(min(r,key=lambda q:abs(q+s/.11)))
    return ang,tie
def curve(p,n=9):
    ang,_=link(p); o=[]
    for s in np.linspace(0,.09,n):
        a,b=ang(s,1),ang(s,-1); o.append((s,abs(a),abs(b)))
    return np.array(o)
if __name__=='__main__':
    for i in(37,39,40): print(i,'outer %.1f'%ideal(i)[0],'circle %.2f m'%circle(i))
    def cost(p):
        c=curve(p,7); hi,lo=np.maximum(c[:,1],c[:,2]),np.minimum(c[:,1],c[:,2])
        if np.isnan(c).any() or hi[-1]<39.5: return 99
        k=(hi>3)&(hi<41); return np.abs(lo[k]-np.array([ideal(h)[0] for h in hi[k]])).max()
    r=differential_evolution(cost,[(.10,.14),(-.02,.06),(.07,.12),(.20,.32)],maxiter=25,popsize=8,seed=1,polish=False); print(r.x.round(4),'worst error %.2f deg'%r.fun); print(curve(r.x).round(3),link(r.x)[1])
