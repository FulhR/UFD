"""Thrust efficiency of nozzles without friction, from the space-marching solver.

python -m benchmarks.compactengine.nozzle check    a 15 degree cone against its classical formula
python -m benchmarks.compactengine.nozzle table    best parabola for each length and area ratio, half a minute with 4 cores
"""
import itertools
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

from .flow import march, ideal
from .shapes import bell, nodes

TABLE = Path(__file__).with_name("efficiency.json")
g = 1.15                                   # exponent that follows the equilibrium expansion of the real gas
gs = np.sqrt(g) * (2 / (g + 1)) ** ((g + 1) / 2 / (g - 1))


def run(x,Rf,phi,nj,M0=1.04,A0=None,nit=400,tol=1e-6):
    Y,Z=nodes(x,Rf,phi,nj); W,pw,Aw,its,G=march(x,Y,Z,g,M0,nit,tol)
    sec=np.pi/(phi[-1]-phi[0])   # to half... full circle factor
    ful=2*np.pi/(phi[-1]-phi[0])
    def area(i):
        a=(Y[i,1:,1:]-Y[i,:-1,:-1])*(Z[i,:-1,1:]-Z[i,1:,:-1])-(Y[i,:-1,1:]-Y[i,1:,:-1])*(Z[i,1:,1:]-Z[i,:-1,:-1]); return .5*abs(a)
    A=area(len(x)-1); q=W[-1]
    m0=(lambda t:(t**(1/(g-1)))*M0*np.sqrt(g*t))(1/(1+(g-1)/2*M0**2))*area(0).sum()
    t=1/(1+(g-1)/2*M0**2); F0=t**(g/(g-1))*(1+g*M0**2)*area(0).sum()
    FW=F0-(pw*Aw[:,:,0]).sum()    # n0 of wall outward; flow pushes wall
    Fe=G[...,1].sum(); me=G[...,0].sum()
    return dict(W=W,pw=pw,Aw=Aw,F_wall=FW*ful,F_exit=Fe*ful,mdot=m0*ful,merr=me/m0-1,its=its.mean(),eps=A.sum()*ful/np.pi)


def efficiency(eps, length, start, end, n=140, nj=30):
    x, r = bell(eps, length, start, end, n=n)
    o = run(x, lambda i, p: np.full_like(p, r[i]), np.linspace(-.05, .05, 2), nj)
    return o["F_wall"] / o["mdot"] / (ideal(o["eps"], g)[2] / gs)


def best(eps, length, x0):
    def loss(t):
        if not (8 < t[0] < 48 and 0 < t[1] < t[0] - 3):
            return 0
        try:
            return -efficiency(eps, length, *t)
        except ValueError:
            return 0
    s = minimize(loss, x0, method="Nelder-Mead", options=dict(xatol=.1, fatol=2e-6, initial_simplex=[x0, (x0[0] + 3, x0[1]), (x0[0], x0[1] + 2)]))
    return -s.fun, s.x


def job(a):
    eps, length = a
    start = {.5: (40, 17), .6: (38, 13.3), .7: (35.5, 10), .8: (33.5, 7.6), .9: (32, 5.7), 1.: (31.5, 4.1), 1.2: (30.5, 1.9), 1.4: (29, 1)}[length]
    e, t = best(eps, length, start)
    return eps, length, e, float(t[0]), float(t[1])


def cone(eps=32, angle=15, n=280, nj=60):
    a, d = np.radians(angle), .382
    x = (np.sqrt(eps) - 1) / np.tan(a) * np.expm1(3.5 * np.linspace(0, 1, n + 1)) / np.expm1(3.5)
    xn, rn = d * np.sin(a), 1 + d * (1 - np.cos(a))
    r = np.where(x < xn, 1 + d - np.sqrt(np.maximum(d ** 2 - np.minimum(x, .38) ** 2, 0)), rn + (x - xn) * np.tan(a))
    o = run(x, lambda i, p: np.full_like(p, r[i]), np.linspace(-.05, .05, 2), nj)
    return o["F_wall"] / o["mdot"] / (ideal(o["eps"], g)[2] / gs), (1 + np.cos(a)) / 2


if __name__ == "__main__":
    if sys.argv[1:] == ["table"]:
        with ProcessPoolExecutor(4) as ex:
            rows = list(ex.map(job, itertools.product((22, 32, 45), (.5, .6, .7, .8, .9, 1., 1.2, 1.4))))
        TABLE.write_text(json.dumps(rows))
        for r in rows:
            print(*[round(float(v), 5) for v in r])
    else:
        print("cone of 15 degrees: solver %.4f, formula %.4f" % cone())
