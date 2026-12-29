"""Random search of sheets without coat. python -m benchmarks.muonrecycling.sheet_search SEED SECONDS > file"""
import json
import sys
import time

import numpy as np

from .ion import BRANCHES, constant_for
from .sheets import DECAY, STICKING, flight

LEAK = .107                            # atoms lost in each cycle x thickness in micrometres, from wander()

if __name__ == "__main__":
    rng, end = np.random.default_rng(int(sys.argv[1])), time.time() + float(sys.argv[2])
    while time.time() < end:
        sheet = float(np.exp(rng.uniform(np.log(25), np.log(250))))
        gap = sheet*1e-4/float(np.exp(rng.uniform(np.log(2e-4), np.log(3e-3))))
        field, tesla = float(rng.choice([10, 10, 30])), float(rng.choice([5, 10, 10]))
        share, work = flight(sheet, gap, field, tesla, constant_for(BRANCHES["theory"]), rng, ions=150, length=1000., radius=150.)
        total = 1/(DECAY/193 + LEAK/sheet + STICKING*(1 - share["returned"]))
        print(json.dumps(dict(s=round(sheet), g=round(gap, 1), E=field, B=tesla, ret=share["returned"], stop=share["ion stopped"],
                              left=share["left"], dec=share["decayed"], w=round(work, 1), N=round(total))), flush=True)
