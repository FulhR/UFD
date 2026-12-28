import math

MU0 = 4e-7 * math.pi


def choke(turns, gap, leg, win_w, win_h, wire, i_rms, i_peak, mu_r=2000.0):
    """Gapped ferrite E-core choke with a round-wire winding on the centre leg.

    turns  : number of turns
    gap    : air gap in the centre leg, mm
    leg    : side of the square centre leg, mm (outer legs and yokes are half as wide)
    win_w  : width of each window, mm
    win_h  : height of the window, mm
    wire   : bare copper diameter, mm
    i_rms, i_peak : winding current, A

    Fringing at the gap and skin effect are left out. Copper at 100 degC.
    Output: inductance [uH], flux_density [T] at i_peak, fill [-] (copper over
    window), copper_loss [W], weight [g] of ferrite and copper together.
    """
    if min(turns, leg, win_w, win_h, wire) <= 0 or gap < 0:
        raise ValueError("dimensions must be positive")
    if gap >= win_h:
        raise ValueError("gap does not fit in the leg")
    area = leg ** 2                                            # mm2
    path = 2 * (win_h + win_w + leg)                           # mm, mean line of force
    reluctance = (gap + (path - gap) / mu_r) / (MU0 * area) * 1e3   # 1/H
    inductance = turns ** 2 / reluctance
    flux_density = turns * i_peak / reluctance / (area * 1e-6)

    copper = math.pi * wire ** 2 / 4                           # mm2
    wire_len = turns * (4 * leg + math.pi * win_w)             # mm, mean turn
    copper_loss = i_rms ** 2 * 2.26e-8 * wire_len * 1e-3 / (copper * 1e-6)

    ferrite = leg * ((2 * leg + 2 * win_w) * (win_h + leg) - 2 * win_w * win_h) - area * gap
    weight = ferrite * 4.8e-3 + wire_len * copper * 8.96e-3
    return {"inductance": inductance * 1e6, "flux_density": flux_density,
            "fill": turns * copper / (win_w * win_h),
            "copper_loss": copper_loss, "weight": weight}
