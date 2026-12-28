import math


def cyclone(body_diameter, inlet_height, inlet_width, outlet_diameter, cylinder_height, total_height,
            gas_flow, particle_density=2000.0, gas_density=1.2, viscosity=1.8e-5):
    """Reverse-flow cyclone with a tangential slot inlet, Iozia & Leith (1990) model.

    Parameters
    ----------
    body_diameter : float
        Inside diameter of the barrel [m].
    inlet_height, inlet_width : float
        Sides of the rectangular inlet [m].
    outlet_diameter : float
        Diameter of the gas outlet pipe (vortex finder) [m]. The pipe hangs 10 % lower
        than the bottom of the inlet.
    cylinder_height : float
        Height of the straight part of the body [m].
    total_height : float
        Straight part plus cone [m]. The dust outlet is 3/8 of the body diameter. A cone
        whose wall is less than 60 degrees from the horizontal is refused, dust sticks to it.
    gas_flow : float
        Volume flow at working conditions [m3/s].
    particle_density, gas_density : float
        [kg/m3]
    viscosity : float
        Of the gas [Pa s].

    Returns
    -------
    dict
        cut_size : particle diameter caught with 50 % efficiency [micrometre]
        pressure_drop : [Pa], Shepherd and Lapple
        inlet_velocity : [m/s]

    Raises
    ------
    ValueError
        When the geometry cannot be built.
    """
    D, a, b, De, h, H = (body_diameter, inlet_height, inlet_width, outlet_diameter,
                         cylinder_height, total_height)
    if min(D, a, b, De, h, H, gas_flow) <= 0:
        raise ValueError("all dimensions and the flow must be positive")
    if b > (D - De) / 2:
        raise ValueError("the inlet jet would hit the outlet pipe")
    S = 1.1 * a
    if S > h or h >= H:
        raise ValueError("heights do not fit together")
    B = 0.375 * D
    if H - h < (D - B) / 2 * math.tan(math.radians(60)):
        raise ValueError("cone too flat")

    v = gas_flow / (a * b)
    v_core = 6.1 * v * (a * b / D**2) ** 0.61 * (De / D) ** -0.74 * (H / D) ** -0.33
    d_core = 0.47 * D * (a * b / D**2) ** -0.25 * (De / D) ** 1.4
    z_core = H - S
    if d_core > B:      # core touches the cone before it reaches the bottom
        z_core -= (H - h) / (D / B - 1) * (d_core / B - 1)
    if z_core <= 0 or d_core >= D:
        raise ValueError("no room for the vortex core")

    cut = math.sqrt(9 * viscosity * gas_flow / (math.pi * z_core * particle_density * v_core**2))
    return {"cut_size": cut * 1e6,
            "pressure_drop": 0.5 * gas_density * v**2 * 16 * a * b / De**2,
            "inlet_velocity": v}
