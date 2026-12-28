"""Air compression line: stages and coolers one after the other."""
from dataclasses import dataclass
import math

R_AIR = 287.05
CP = 1004.7
POLY_EFF = 0.82
P_ATM = 1.01325     # bar


@dataclass
class Stage:
    ratio: float            # outlet pressure / inlet pressure


@dataclass
class Cooler:
    effectiveness: float    # 0..1, referred to the water inlet temperature


def compression_line(line, flow, water_temp, inlet_temp=293.15):
    """
    Follow the air through the line.

    Parameters
    ----------
    line : list of Stage and Cooler
        In the order the air meets them.
    flow : float
        Air flow, kg/s.
    water_temp : float
        Temperature of the cooling water, K. The water flow is large, so it is
        taken as constant along the cooler.
    inlet_temp : float
        Air temperature at the intake, K.

    Returns
    -------
    dict
        shaft_power (kW), delivery_pressure (bar, absolute),
        hottest (K, highest air temperature in the line),
        heat_to_water (kW)

    Notes
    -----
    Perfect gas with constant cp, polytropic efficiency 0.82 in all the stages.
    A cooler loses 2 % of the pressure per transfer unit, NTU = -ln(1 - eff).
    """
    if not any(isinstance(item, Stage) for item in line):
        raise ValueError("there is no stage in the line")
    exponent = R_AIR / CP / POLY_EFF
    temp, pressure = inlet_temp, P_ATM
    hottest = temp
    power = heat = 0.0
    for item in line:
        if isinstance(item, Stage):
            if item.ratio < 1:
                raise ValueError("a stage cannot expand the air")
            out = temp * item.ratio ** exponent
            power += flow * CP * (out - temp)
            pressure *= item.ratio
        else:
            if not 0 <= item.effectiveness < 1:
                raise ValueError("effectiveness must be in [0, 1)")
            out = temp - item.effectiveness * (temp - water_temp)
            heat += flow * CP * (temp - out)
            pressure *= math.exp(0.02 * math.log(1 - item.effectiveness))
        temp = out
        hottest = max(hottest, temp)
    return {"shaft_power": power / 1000, "delivery_pressure": pressure,
            "hottest": hottest, "heat_to_water": heat / 1000}
