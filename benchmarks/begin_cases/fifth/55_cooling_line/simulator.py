r"""
Cooling line for hot steel plates on a roller conveyor
======================================================

The plate goes through a row of zones.  A zone is a tuple whose first item
says what is blown on the plate (both faces):

    ("air",   length, speed)    speed of the air jets, m/s
    ("spray", length, flux)     water per plate area, litre/(m2 s)

Lengths in m, measured along the conveyor, zones in the order of travel.

Heat transfer coefficients (W/m2K)
    air    7.13 v**0.78                              (Juerges)
    spray  392.5 W**0.55 (1 - 0.0075 T_water)        (Nozaki)

The plate is thin (Bi < 0.1) so it has one temperature, which relaxes
exponentially in each zone.
"""
import math

RHO, CP = 7850.0, 560.0        # steel, average over the range
AIR = 1.2                      # kg/m3
OPEN = 0.04                    # nozzle area / plate area
FAN = 0.6                      # fan efficiency
KWH, WATER = 0.15, 0.40        # EUR/kWh, EUR/m3 pumped, filtered and cooled


def cooling_line(zones, entry_temperature, conveyor_speed, plate_thickness=0.012,
                 plate_width=1.5, ambient=25.0):
    """Run a plate through the line.

    :param zones: list of tuples, see the top of the file
    :param entry_temperature: of the plate, deg C
    :param conveyor_speed: m/s
    :param plate_thickness: m
    :param plate_width: m
    :param ambient: temperature of both the air and the water, deg C
    :returns: ``exit_temperature`` (deg C), ``peak_rate`` = fastest cooling seen
        by the plate (K/s), ``running_cost`` (EUR/h), ``line_length`` (m)
    :raises ValueError: for unknown zones or non-positive numbers
    """
    if conveyor_speed <= 0:
        raise ValueError("the conveyor has to move")
    T = entry_temperature
    peak = cost = total = 0.0
    heat_capacity = RHO * CP * plate_thickness      # J/m2K
    for zone in zones:
        medium, length, setting = zone
        if length <= 0 or setting <= 0:
            raise ValueError("lengths and settings must be positive: %r" % (zone,))
        area = 2 * plate_width * length
        if medium == "air":
            speed = setting
            h = 7.13 * speed ** 0.78
            power = 0.5 * AIR * speed ** 3 * OPEN * area / FAN      # W
            cost += power / 1000 * KWH
        elif medium == "spray":
            flux = setting
            h = 392.5 * flux ** 0.55 * (1 - 0.0075 * ambient)
            cost += flux * area * 3.6 * WATER
        else:
            raise ValueError("unknown zone %r" % (medium,))
        k = 2 * h / heat_capacity                   # 1/s
        peak = max(peak, k * (T - ambient))
        T = ambient + (T - ambient) * math.exp(-k * length / conveyor_speed)
        total += length
    return {"exit_temperature": T, "peak_rate": peak,
            "running_cost": cost, "line_length": total}
