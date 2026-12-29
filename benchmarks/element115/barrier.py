"""Tunnelling of an alpha particle with spin and inside a gas of electrons, relative to the simple formula."""
import math
import numpy as np
from .nucleus import E2

T_, W_ = np.polynomial.legendre.leggauss(200)
HC = 197.32698
AMU = 931.494


def action(Z, A, Q, L=0, cell=math.inf):
    """2 * integral of the wave number under the barrier. cell: radius of the sphere of electrons around the nucleus, fm."""
    zd, ad = Z-2, A-4
    mu = AMU*4*ad/A
    R = 1.2*(ad**(1/3)+4**(1/3))
    if Q <= 0:
        return math.inf

    def V(r):
        s = 0 if cell == math.inf else np.where(r < cell, 1/r-1.5/cell+r*r/(2*cell**3), 0)
        c = 1/r if cell == math.inf else s
        return 2*zd*E2*c+HC**2*L*(L+1)/(2*mu*r*r)
    grid = np.geomspace(R, 5000, 6000)
    above = np.nonzero(V(grid) > Q)[0]
    if not len(above):
        return 0.
    a, b = grid[above[0]], grid[above[-1]]
    t = (T_+1)*math.pi/4                      # r = a + (b-a) sin^2 t softens the turning point
    r = a+(b-a)*np.sin(t)**2
    k = np.sqrt(np.maximum(2*mu*(V(r)-Q), 0))/HC
    return 2*(W_*math.pi/4*k*(b-a)*2*np.sin(t)*np.cos(t)).sum()


def extra(Z, A, Q, L=0, cell=math.inf, Q0=None):
    """log10 of how many times longer it takes than the same decay with energy Q0, no spin and no electrons."""
    x = action(Z, A, Q, L, cell)
    return math.inf if x == math.inf else (x-action(Z, A, Q0 or Q))/math.log(10)
