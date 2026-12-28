"""Reverse-osmosis train: stages in series on the brine side, permeate collected in one header."""
import math

# water permeability (L/m2/h/bar) and salt permeability (L/m2/h) at 25 C
_MEMBRANES = {"tight": (1.4, 0.06), "loose": (4.2, 0.45)}
_K_FILM = 90.0        # mass transfer coefficient at the membrane, L/m2/h
_PUMP_EFF = 0.80
_TURBINE_EFF = 0.75   # energy recovery on the last brine
_DROP = 0.4           # bar lost along each stage


def _osmotic(c, temp_c):
    """bar, NaCl solution of c g/L (van 't Hoff, two ions)"""
    return 2 * c / 58.44 * 0.083145 * (temp_c + 273.15)


def _local_flux(p, c, A, B, temp_c, guess):
    """Water flux and permeate salinity where the brine has p bar and c g/L.

    Solution-diffusion with film polarisation. The flux is the root of
    J = A (p - osmotic(cm - cp)), found by Newton inside a bracket.
    """
    pi1 = _osmotic(1.0, temp_c)
    lo, hi = 0.0, A * p
    J = min(max(guess, 0.0), hi)
    for _ in range(40):
        e = math.exp(-J / _K_FILM)
        den = B + J * e
        diff = c * J / den                                   # cm - cp
        f = J - A * (p - pi1 * diff)
        if f > 0:
            hi = J
        else:
            lo = J
        new = J - f / (1 + A * pi1 * c * (den - J * e * (1 - J / _K_FILM)) / den ** 2)
        if not lo < new < hi:
            new = 0.5 * (lo + hi)
        if abs(new - J) < 1e-7 * (1 + J):
            J = new
            break
        J = new
    return J, c * B / (B + J * math.exp(-J / _K_FILM))


def ro_train(stages, feed_flow, feed_salinity, temperature=25.0, cells=30):
    """
    :param stages: list of dicts in the order the brine passes them, each with
        ``membrane``  "tight" (seawater grade) or "loose" (brackish grade)
        ``area``      membrane area, m2
        ``boost``     pressure added by the pump in front of the stage, bar
    :param feed_flow: m3/h
    :param feed_salinity: g/L
    :param temperature: feed temperature in deg C; membranes pass about 3 % more per degree
    :param cells: slices per stage for the marching along the membrane
    :returns: dict with ``specific_energy`` (kWh per m3 of product), ``product_flow`` (m3/h),
        ``product_salinity`` (g/L), ``peak_pressure`` (bar), ``recovery`` (-)
    :raises ValueError: if the brine pressure is lost or a stage would run dry
    """
    if not stages:
        raise ValueError("no stages")
    q, c, p = float(feed_flow), float(feed_salinity), 0.0
    product = salt = power = peak = 0.0
    speed = 1.03 ** (temperature - 25.0)
    for s in stages:
        A, B = (speed * v for v in _MEMBRANES[s["membrane"]])
        if s["boost"] < 0 or s["area"] <= 0:
            raise ValueError("boost must not be negative and area must be positive")
        power += q * s["boost"] / 36.0 / _PUMP_EFF           # kW, 1 m3/h * 1 bar = 1/36 kW
        p += s["boost"]
        peak = max(peak, p)
        if p <= _DROP:
            raise ValueError("no pressure left on the brine side")
        da = s["area"] / cells
        J = A * p / 2
        for i in range(cells):
            J, cp = _local_flux(p - _DROP * (i + 0.5) / cells, c, A, B, temperature, J)
            dq = J * da / 1000.0
            if dq >= 0.5 * q:
                raise ValueError("stage runs dry")
            product += dq
            salt += dq * cp
            c = (q * c - dq * cp) / (q - dq)
            q -= dq
        p -= _DROP
    power -= q * p / 36.0 * _TURBINE_EFF
    return {"specific_energy": power / product, "product_flow": product,
            "product_salinity": salt / product, "peak_pressure": peak,
            "recovery": product / feed_flow}
