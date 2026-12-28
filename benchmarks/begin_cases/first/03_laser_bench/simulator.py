"""Gaussian beam through thin lenses on an optical bench (ABCD law, ideal TEM00 beam)."""
import math
from collections import namedtuple
from dataclasses import dataclass


@dataclass
class Lens:
    """Thin lens; focal_length in mm, positive if it converges."""
    focal_length: float


@dataclass
class Space:
    """Free path in air; length in mm."""
    length: float


Beam = namedtuple("Beam", "spot_radius widest_on_lens working_distance curvature")


def trace_beam(bench, wavelength, waist):
    """Follow the beam from the laser window to the target.

    bench       list of Lens and Space objects in the order in which the light meets them;
                the target is at the end of the last one
    wavelength  in nm
    waist       1/e2 radius of the beam at the laser window, where it is collimated, in mm

    Returns a Beam:
      spot_radius       1/e2 radius on the target [micrometres]
      widest_on_lens    largest 1/e2 radius on any of the lenses [mm]
      working_distance  free path between the last lens and the target [mm]
      curvature         1/R of the wavefront on the target [1/mm]; zero at a focus
    """
    lam = wavelength * 1e-6                     # mm
    q = complex(0.0, math.pi * waist ** 2 / lam)
    widest = 0.0
    working = 0.0
    for item in bench:
        if isinstance(item, Lens):
            if item.focal_length == 0:
                raise ValueError("a lens cannot have zero focal length")
            widest = max(widest, _radius(q, lam))
            q = q / (1 - q / item.focal_length)
            working = 0.0
        else:
            if item.length < 0:
                raise ValueError("negative distance on the bench")
            q = q + item.length
            working += item.length
    return Beam(1000 * _radius(q, lam), widest, working, (1 / q).real)


def _radius(q, lam):
    return math.sqrt(-lam / (math.pi * (1 / q).imag))
