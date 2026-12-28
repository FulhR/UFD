# Constant-phase element ("fractional capacitor") out of ordinary parts:
# series R-C branches, all connected in parallel between the two terminals.
import cmath
import math


def cpe_network(resistors, capacitors, f_start, f_stop, wanted_phase, points=50):
    """
    resistors[i] (ohm) is in series with capacitors[i] (farad).
    Sweeps f_start..f_stop (Hz, log spacing) and compares the phase of the
    impedance with wanted_phase (degrees, e.g. -45; a pure capacitor is -90).

    returns dict: phase_error        worst deviation, degrees
                  total_capacitance  F
                  impedance          magnitude at the geometric mean frequency, ohm
    """
    if len(resistors) != len(capacitors):
        raise ValueError("need one resistor for each capacitor")
    if not resistors or min(resistors) <= 0 or min(capacitors) <= 0:
        raise ValueError("component values must be positive")

    def _z(f):
        jw = 2j * math.pi * f
        return 1 / sum(jw * c / (1 + jw * r * c) for r, c in zip(resistors, capacitors))

    step = math.log(f_stop / f_start) / (points - 1)
    worst = 0.0
    for i in range(points):
        phase = math.degrees(cmath.phase(_z(f_start * math.exp(i * step))))
        worst = max(worst, abs(phase - wanted_phase))
    return {
        "phase_error": worst,
        "total_capacitance": sum(capacitors),
        "impedance": abs(_z(math.sqrt(f_start * f_stop))),
    }
