"""A cantilever in steps, written without thinking of Arjé. Run: python tools/ufd_begin.py templates/begin.example.py --about templates/begin.example.txt --out begun"""


def cantilever(lengths, heights, load, width=0.02, steps=40):
    """Beam fixed at one end, in segments from the wall to the tip.

    lengths   of each segment [m]
    heights   of each segment [m]
    load      force at the tip [N]
    width     of the whole beam [m]
    steps     points for each segment

    Returns the deflection of the tip [m], the mass [kg] and the largest stress [Pa].
    """
    if len(lengths) != len(heights) or not lengths:
        raise ValueError("one height for each length")
    total, start, sag, mass, stress = sum(lengths), 0.0, 0.0, 0.0, 0.0
    for length, height in zip(lengths, heights):
        if length <= 0 or height <= 0:
            raise ValueError("sizes must be positive")
        inertia = width * height ** 3 / 12
        for i in range(steps):
            arm = total - start - length * (i + 0.5) / steps
            sag += load * arm ** 2 / (70e9 * inertia) * length / steps
        stress = max(stress, load * (total - start) * height / 2 / inertia)
        mass += 2700 * width * height * length
        start += length
    return {"deflection": sag,  # [m]
            "mass": mass,       # [kg]
            "stress": stress}   # [Pa]
