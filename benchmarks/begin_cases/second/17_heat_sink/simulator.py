"""Vertical aluminium plate-fin heat sink cooled by natural convection."""
import math
from collections import namedtuple

_Result = namedtuple("HeatSink", "temperature mass fins fin_efficiency")
_K_FIN, _RHO_FIN = 200.0, 2700.0


def _film(spacing, length, rise, ambient):
    """Mean coefficient between two isothermal plates, W/m2K (Bar-Cohen and Rohsenow)."""
    t = ambient + 273.15 + rise / 2                         # film temperature
    k = 0.0263 * (t / 300) ** 0.85
    nu = 15.9e-6 * (t / 300) ** 1.75
    alpha = nu / 0.71
    elenbaas = 9.81 * rise / t * spacing ** 4 / (nu * alpha * length)
    return k / spacing * (576 / elenbaas ** 2 + 2.873 / math.sqrt(elenbaas)) ** -0.5


def heat_sink(spacing, fin_thickness, fin_height, power, ambient=25.0, width=0.10, length=0.15,
              base_thickness=0.005):
    """Temperature of the base for a given heat load.

    spacing         clear gap between fins, m
    fin_thickness   m
    fin_height      from the base outwards, m
    power           heat to get rid of, W
    ambient         air, degC
    width, length   base plate, across the fins and along the air, m
    base_thickness  m

    The number of fins is not rounded, so that the trends stay smooth. Radiation is ignored
    and the base is taken as isothermal.
    Returns temperature (degC), mass (kg), fins and fin_efficiency.
    """
    if min(spacing, fin_thickness, fin_height) <= 0:
        raise ValueError("dimensions must be positive")
    if spacing + 2 * fin_thickness > width:
        raise ValueError("two fins do not fit on the base")
    fins = (width + spacing) / (spacing + fin_thickness)
    low, high = 1e-3, 2000.0
    for _ in range(40):
        rise = math.sqrt(low * high)
        h = _film(spacing, length, rise, ambient)
        m = math.sqrt(2 * h / (_K_FIN * fin_thickness)) * fin_height
        efficiency = math.tanh(m) / m
        area = 2 * fins * fin_height * efficiency + (fins - 1) * spacing
        if h * area * length * rise < power:
            low = rise
        else:
            high = rise
    mass = _RHO_FIN * length * (width * base_thickness + fins * fin_thickness * fin_height)
    return _Result(ambient + rise, mass, fins, efficiency)
