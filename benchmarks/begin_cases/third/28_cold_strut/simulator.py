import math

# Thermal conductivity integral of stainless steel 304 from 0 K, W/m
# (rounded handbook values; straight lines between them on log-log axes)
_T = [4.0, 6.0, 10.0, 20.0, 40.0, 60.0, 80.0, 100.0, 140.0, 200.0, 300.0]
_K = [0.5, 1.13, 3.4, 16.8, 82.9, 198.0, 349.0, 528.0, 939.0, 1660.0, 3060.0]


def _integral(t):
    if not _T[0] <= t <= _T[-1]:
        raise ValueError("temperature outside 4 to 300 K")
    i = 0
    while t > _T[i + 1]:
        i += 1
    f = math.log(t / _T[i]) / math.log(_T[i + 1] / _T[i])
    return _K[i] * (_K[i + 1] / _K[i]) ** f


def strut_load(positions, temperatures, length, section, warm=300.0, cold=4.2,
               carnot_fraction=0.2):
    """Heat that comes down a stainless support strut with cooled clamps on it.

    positions        distance of each clamp from the warm end (m)
    temperatures     temperature at which each clamp is held (K), same order
    length           of the strut between the warm and the cold end (m)
    section          area of steel (m2)
    warm, cold       temperatures of the two ends (K)
    carnot_fraction  how close the refrigerators come to an ideal one

    The clamps may be listed in any order. Returns (as a dict) the heat that
    reaches the cold end, 'cold_leak' in W, the heat taken away by all the
    clamps, 'clamp_heat' in W, and the electric power that the refrigerators
    need for both, 'power' in W.
    """
    if len(positions) != len(temperatures):
        raise ValueError("one temperature per clamp")
    x, k = 0.0, _integral(warm)
    t_last = warm
    flow, clamp_heat, power = None, 0.0, 0.0
    clamps = sorted(zip(positions, temperatures)) + [(length, cold)]
    for i, (position, temperature) in enumerate(clamps):
        if position <= x or temperature > t_last:
            raise ValueError("clamps must lie on the strut and get colder along it")
        k_next = _integral(temperature)
        flow_next = section * (k - k_next) / (position - x)
        if flow is not None:
            taken = flow - flow_next
            if taken < 0:
                raise ValueError("a clamp would have to heat the strut")
            clamp_heat += taken
            power += taken * (warm / t_last - 1) / carnot_fraction
        x, k, t_last, flow = position, k_next, temperature, flow_next
    power += flow * (warm / cold - 1) / carnot_fraction
    return {"cold_leak": flow, "clamp_heat": clamp_heat, "power": power}
