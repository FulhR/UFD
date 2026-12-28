"""Yearly cost of an air compressor in several stages with a water cooler after each one."""
import math

_CP, _GAMMA = 1005.0, 1.4


def compressor(ratios, areas, flow, inlet_temperature=293.15, inlet_pressure=1.0e5,
               water_temperature=288.15, efficiency=0.78):
    """Air, ideal gas, constant heat capacity.

    ratios   pressure ratio of each stage, in the order the air goes through
    areas    surface of the cooler after each stage, m2 (the last one is the aftercooler)
    flow     air, kg/s
    inlet_temperature, water_temperature in K; inlet_pressure in Pa, absolute
    efficiency   isentropic efficiency of every stage

    The coolers have 180 W/m2K, water in excess and lose 2 % of the pressure each.

    Returns a dict:
      yearly_cost           electricity plus yearly share of the machines and coolers
      power                 shaft power, W
      delivery_pressure     after the last cooler, Pa absolute
      delivery_temperature  after the last cooler, K
      hottest               highest temperature at a stage outlet, K
    """
    if len(ratios) != len(areas) or not ratios:
        raise ValueError("every stage needs a ratio and a cooler")
    if min(ratios) <= 1 or min(areas) < 0:
        raise ValueError("ratios must be above 1 and areas not negative")
    temperature, pressure = inlet_temperature, inlet_pressure
    power = hottest = capital = 0.0
    for ratio, area in zip(ratios, areas):
        rise = temperature * (ratio ** ((_GAMMA - 1) / _GAMMA) - 1) / efficiency
        stage = flow * _CP * rise
        power += stage
        temperature += rise
        hottest = max(hottest, temperature)
        temperature = water_temperature + (temperature - water_temperature) * math.exp(-180.0 * area / (flow * _CP))
        pressure *= 0.98 * ratio
        capital += 9000.0 + 2600.0 * (stage / 1000) ** 0.65 + 900.0 * area ** 0.8
    electricity = power / 1000 / 0.94 * 6000 * 0.11      # motor 94 %, 6000 h a year, 0.11 per kWh
    return {"yearly_cost": electricity + 0.14 * capital, "power": power, "delivery_pressure": pressure,
            "delivery_temperature": temperature, "hottest": hottest}
