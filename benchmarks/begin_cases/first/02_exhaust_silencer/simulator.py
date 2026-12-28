"""Transmission loss of a reactive exhaust silencer, plane waves, no mean flow."""
import numpy as np

_R_AIR = 287.05
_GAMMA = 1.38
_PRESSURE = 101325.0
_VISCOSITY = 3.3e-5     # hot exhaust gas [Pa s]


def silencer(elements, gas_temperature, low_frequency, high_frequency,
             port_diameter=0.05, points=101):
    """Four-pole (transfer matrix) model of a silencer between two equal pipes.

    `elements` is a list of dictionaries, from the engine side to the tailpipe:

        {"type": "pipe", "length": m, "diameter": m}
            a straight tube; a wide one is an expansion chamber
        {"type": "resonator", "neck_diameter": m, "neck_length": m, "volume": m3}
            a Helmholtz resonator on the side of the duct

    gas_temperature is in degC, the band low_frequency..high_frequency in Hz, and
    port_diameter is the pipe before and after the silencer.

    Returns the lowest and the mean transmission loss over the band [dB].
    """
    kelvin = gas_temperature + 273.15
    rho = _PRESSURE / (_R_AIR * kelvin)
    c = (_GAMMA * _R_AIR * kelvin) ** 0.5
    omega = 2 * np.pi * np.linspace(low_frequency, high_frequency, points)
    k = omega / c

    # running product of the matrices, pressure and volume velocity
    a = np.ones(points, complex)
    b = np.zeros(points, complex)
    g = np.zeros(points, complex)
    h = np.ones(points, complex)
    for e in elements:
        if e["type"] == "pipe":
            z = rho * c / _area(e["diameter"])
            cos, sin = np.cos(k * e["length"]), 1j * np.sin(k * e["length"])
            a, b = a * cos + b * sin / z, a * sin * z + b * cos
            g, h = g * cos + h * sin / z, g * sin * z + h * cos
        elif e["type"] == "resonator":
            y = 1.0 / _resonator_impedance(e, omega, rho, c)
            a, g = a + b * y, g + h * y
        else:
            raise ValueError("unknown element: %r" % e["type"])

    z0 = rho * c / _area(port_diameter)
    loss = 20 * np.log10(np.abs(a + b / z0 + g * z0 + h) / 2)
    return {"lowest_loss": float(loss.min()), "mean_loss": float(loss.mean())}


def _area(diameter):
    return np.pi * diameter ** 2 / 4


def _resonator_impedance(e, omega, rho, c):
    radius = e["neck_diameter"] / 2
    s = np.pi * radius ** 2
    effective = e["neck_length"] + 1.7 * radius            # both ends flanged
    resistance = np.sqrt(2 * _VISCOSITY * rho * omega) * effective / (radius * s)
    return resistance + 1j * (omega * rho * effective / s - rho * c ** 2 / (omega * e["volume"]))
