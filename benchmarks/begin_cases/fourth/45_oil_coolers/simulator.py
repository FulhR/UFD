"""Product cooling train: oil passes one exchanger after another.

Counterflow exchangers, effectiveness-NTU, constant properties, no heat loss.
Prices are plant accounting values.
"""
from math import exp
from typing import List, NamedTuple, Union
from dataclasses import dataclass

CP_WATER = 4.18            # kJ/kg/K
HOURS = 8000               # running hours per year


@dataclass
class TowerCooler:
    """Exchanger on cooling tower water (supplied at 25 degC)."""
    area: float            # m2
    water: float           # kg/s


@dataclass
class ChilledCooler:
    """Exchanger on chilled water (supplied at 6 degC)."""
    area: float            # m2
    water: float           # kg/s


class TrainResult(NamedTuple):
    outlet_temp: float     # oil leaving the last exchanger, degC
    return_temp: float     # hottest water sent back by any exchanger, degC
    duty: float            # heat removed, kW
    yearly_cost: float     # water plus written-off equipment, EUR per year


# class: (supply temperature degC, U in kW/m2/K, water price EUR per tonne)
_SERVICE = {TowerCooler: (25.0, 0.40, 0.03), ChilledCooler: (6.0, 0.35, 0.22)}


def _effectiveness(ntu: float, ratio: float) -> float:
    if abs(1.0 - ratio) < 1e-6:
        return ntu / (1.0 + ntu)
    e = exp(-ntu * (1.0 - ratio))
    return (1.0 - e) / (1.0 - ratio * e)


def cooling_train(train: List[Union[TowerCooler, ChilledCooler]],
                  oil_flow: float,
                  oil_inlet: float,
                  cp_oil: float = 2.1) -> TrainResult:
    """Rate a cooling train.

    train      exchangers in the order in which the oil goes through them
    oil_flow   kg/s
    oil_inlet  degC
    cp_oil     kJ/kg/K
    """
    c_oil = oil_flow * cp_oil
    temp = oil_inlet
    hottest = 0.0
    cost = 0.0
    for unit in train:
        if unit.area <= 0 or unit.water <= 0:
            raise ValueError("area and water flow must be positive")
        supply, u, price = _SERVICE[type(unit)]
        c_water = unit.water * CP_WATER
        c_min, c_max = min(c_oil, c_water), max(c_oil, c_water)
        q = _effectiveness(u * unit.area / c_min, c_min / c_max) * c_min * (temp - supply)
        temp -= q / c_oil
        hottest = max(hottest, supply + q / c_water)
        cost += 1200.0 + 420.0 * unit.area ** 0.7
        cost += unit.water * 3.6 * HOURS * price
    return TrainResult(temp, hottest, c_oil * (oil_inlet - temp), cost)
