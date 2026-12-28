import math

# four square rubber blocks per layer, one under each foot
SIDE = 0.10            # m
BLOCKS = 4
E0 = 1.5e6             # Pa, soft natural rubber, static
STIFFENING = 1.3       # dynamic / static modulus
LOSS = 0.10            # loss factor
# plates are as large as the machine base
PLATE_AREA = 0.75      # m2
RHO_STEEL = 7850.0


def _rubber_stiffness(t):
    # bonded block: apparent modulus rises with the shape factor side / (4 t)
    shape = SIDE / (4 * t)
    return BLOCKS * E0 * (1 + 2 * shape ** 2) * SIDE ** 2 / t


def isolator(layers, machine_mass, frequency):
    """Vertical vibration of a machine on a sandwich mount.

    layers go from the machine down to the floor (rigid). Each one is
    {"type": "rubber", "thickness": m} or {"type": "steel", "thickness": m}.
    Machine and plates move as rigid masses, rubber is a massless spring with
    damping. The machine shakes at `frequency` (Hz).

    out: transmissibility  force on the floor / shaking force
         sag               static, m
         height            m
         plate_mass        kg
    """
    omega2 = (2 * math.pi * frequency) ** 2
    # March down with unit amplitude at the machine. push = force handed on by
    # what is above; the shaking force itself is unknown until the floor, so
    # everything is carried as (value, part proportional to the shaking force).
    x, xf = 1.0 + 0j, 0j
    p, pf = machine_mass * omega2 + 0j, 1.0 + 0j
    weight = machine_mass
    sag = height = plates = 0.0
    soft = False
    for layer in layers:
        t = layer["thickness"]
        if t <= 0:
            raise ValueError("thickness must be positive")
        height += t
        if layer["type"] == "rubber":
            k = _rubber_stiffness(t)
            kd = k * STIFFENING * (1 + 1j * LOSS)
            x, xf = x - p / kd, xf - pf / kd
            sag += weight * 9.81 / k
            soft = True
        elif layer["type"] == "steel":
            m = RHO_STEEL * PLATE_AREA * t
            p, pf = p + m * omega2 * x, pf + m * omega2 * xf
            weight += m
            plates += m
        else:
            raise ValueError(f"unknown layer {layer['type']!r}")
    if not soft:
        raise ValueError("at least one rubber layer is needed")
    # The floor does not move: amplitude * x + force * xf = 0, force = 1
    amplitude = -xf / x
    return {"transmissibility": abs(amplitude * p + pf), "sag": sag,
            "height": height, "plate_mass": plates}
