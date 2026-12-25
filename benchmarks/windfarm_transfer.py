"""Score stored wind-farm layouts, unchanged, under more realistic wake models from PyWake.

python -m benchmarks.windfarm_transfer OUT.json MODEL[,MODEL...] FILE ...

Models: niayifar_2016, zong_2020, nygaard_2022, nygaard_2022_blockage (about 40 times slower),
blondel_2020, cumulative_2021.

Needs py_wake (tested with 2.6.20). Protocols: WIND_FARM_TRANSFER.md, WIND_FARM_ROBUST.md.
"""
import json
import sys
from pathlib import Path

import numpy as np

from benchmarks.windfarm import ROSE, read

SPEEDS = np.arange(3.0, 26.0)


def rose(directions):
    """The official 16-bin rose, interpolated linearly as in benchmarks.windfarm."""
    split = directions // 16 if directions % 16 == 0 else directions / 16
    k = np.arange(directions) / split
    low = np.floor(k).astype(int)
    table = np.array(ROSE)
    value = (1 - (k - low)) * table[low % 16] + (k - low) * table[(low + 1) % 16]
    return value / value.sum()


def models():
    from py_wake.deficit_models import SelfSimilarityDeficit2020
    from py_wake.literature.cumulative_sum import CumulativeWake
    from py_wake.literature.gaussian_models import (
        Blondel_Cathelain_2020, Niayifar_PorteAgel_2016, Zong_PorteAgel_2020)
    from py_wake.literature.turbopark import Nygaard_2022
    from py_wake.site import XRSite
    from py_wake.superposition_models import LinearSum
    from py_wake.turbulence_models import CrespoHernandez
    from py_wake.wind_farm_models import All2AllIterative
    from py_wake.wind_turbines.generic_wind_turbines import GenericWindTurbine
    import xarray as xr

    turbine = GenericWindTurbine("3.35MW", 130, 110, 3350, turbulence_intensity=0.075)
    site = XRSite(xr.Dataset({"P": 1.0, "TI": 0.075}))
    turbulence = CrespoHernandez()
    nygaard = Nygaard_2022(site, turbine)
    blockage = All2AllIterative(
        site, turbine, wake_deficitModel=nygaard.wake_deficitModel,
        superpositionModel=nygaard.superpositionModel,
        turbulenceModel=nygaard.turbulenceModel,
        blockage_deficitModel=SelfSimilarityDeficit2020(superpositionModel=LinearSum()))
    return turbine, {
        "niayifar_2016": Niayifar_PorteAgel_2016(site, turbine, turbulenceModel=turbulence),
        "zong_2020": Zong_PorteAgel_2020(site, turbine, turbulenceModel=turbulence),
        "nygaard_2022": nygaard,
        "nygaard_2022_blockage": blockage,
        "blondel_2020": Blondel_Cathelain_2020(site, turbine, turbulenceModel=turbulence),
        "cumulative_2021": CumulativeWake(site, turbine),
    }


def score(hubs, model, directions):
    """Annual energy in GWh for Weibull winds (scale 9 m/s, shape 2) and for a fixed 9.8 m/s."""
    x, y = np.array(hubs, dtype=float).T
    edges = np.concatenate([SPEEDS - 0.5, [SPEEDS[-1] + 0.5]])
    speed_share = -np.diff(np.exp(-(edges / 9.0) ** 2))
    speeds = np.append(SPEEDS, 9.8)
    share = rose(directions)
    angle = np.arange(directions) * 360 / directions
    total = np.zeros(len(speeds))
    for part in np.array_split(np.arange(directions), max(1, directions // 5)):
        order = np.argsort(speeds)
        power = model(x, y, wd=angle[part], ws=speeds[order]).Power.values.sum(0)
        back = np.empty_like(power)
        back[:, order] = power
        total += share[part] @ back
    return {"weibull": float(total[:-1] @ speed_share * 8.76e-6),
            "fixed": float(total[-1] * 8.76e-6)}


def main(args):
    if len(args) < 3:
        print(__doc__)
        return 2
    _, table = models()
    table = {key: table[key] for key in args[1].split(",")}
    rows = {}
    for name in args[2:]:
        hubs = read(name)
        rows[Path(name).stem] = {"turbines": len(hubs), **{
            f"{key}/{directions}": score(hubs, model, directions)
            for key, model in table.items() for directions in (16, 360)}}
        print(Path(name).stem, flush=True)
    Path(args[0]).write_text(json.dumps(rows, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
