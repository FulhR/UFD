"""Small-signal estimate of a chain of common-emitter stages, AC coupled."""
import math

_KT = 1.380649e-23 * 300
_Q = 1.602176634e-19
_BETA, _RB = 200.0, 40.0                    # current gain, base resistance (ohm)
_CMU, _CJE, _TAU = 1.5e-12, 4e-12, 0.4e-9   # collector-base F, emitter F, transit time s


def amplifier(stages, source_resistance, supply=9.0, output_load=10e3, output_capacitance=20e-12):
    """Gain, noise, speed and consumption of the chain.

    stages  list of dicts from the input to the output:
              "current"   collector current, A
              "resistor"  collector resistor, ohm
    source_resistance   of the sensor or generator, ohm
    supply              V; a stage needs 1 V left across the transistor, if not ValueError
    output_load, output_capacitance   what the last stage drives, ohm and F

    Returns a dict:
      gain_db       voltage at the load over the open-circuit source voltage, mid band
      noise_db      noise figure at 300 K, base and collector shot noise and resistor noise, no 1/f
      bandwidth     Hz, from the pole of each node (Miller), 1/f^2 = sum of 1/f_i^2
      power         drawn from the supply, W
    The bias networks are taken as ideal and the Early effect is ignored.
    """
    if not stages:
        raise ValueError("no stages")
    source, emf_gain, noise, slow = source_resistance, 1.0, 4 * _KT * source_resistance, 0.0
    for i, stage in enumerate(stages):
        current, resistor = stage["current"], stage["resistor"]
        if current <= 0 or resistor <= 0:
            raise ValueError("current and resistor must be positive")
        if supply - current * resistor < 1.0:
            raise ValueError("stage %d saturates" % (i + 1))
        gm = _Q * current / _KT
        rpi = _BETA / gm
        if i + 1 < len(stages):
            following = _RB + _BETA * _KT / _Q / stages[i + 1]["current"]
        else:
            following = output_load
        loaded = resistor * following / (resistor + following)
        r = source + _RB
        divider = rpi / (rpi + r)
        # noise of this stage as a voltage in series with its source, then referred to the input
        own = 4 * _KT * _RB + 2 * _Q * current / _BETA * r * r + 2 * _Q * current / (gm * divider) ** 2
        own += 4 * _KT / resistor / (gm * divider) ** 2
        noise += own / emf_gain ** 2
        capacitance = _CJE + gm * _TAU + _CMU * (1 + gm * loaded)
        slow += (2 * math.pi * capacitance * r * divider) ** 2
        emf_gain *= divider * gm * resistor
        source = resistor
    gain = emf_gain * output_load / (output_load + source)
    slow += (2 * math.pi * (output_capacitance + _CMU) * loaded) ** 2
    return {"gain_db": 20 * math.log10(gain),
            "noise_db": 10 * math.log10(noise / (4 * _KT * source_resistance)),
            "bandwidth": 1 / math.sqrt(slow),
            "power": supply * sum(s["current"] for s in stages)}
