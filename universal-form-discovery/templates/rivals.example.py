"""A beam against a uniform rival. Run it: python tools/ufd_rivals.py templates/rivals.example.py

The only rival proposed is a uniform beam. The tool finds that a beam in steps is a stronger kind of rival.
"""


def stiffness(segments, mesh):
    """1 / (deflection of a cantilever under a load at the tip), for the same mass."""
    total, start, mass, sag, n = sum(v[0] for _, v in segments), 0.0, 0.0, 0.0, 8 * mesh
    for _, (length, height) in segments:
        length /= total
        mass += length * height
        for i in range(n):
            sag += length / n * (1 - start - length * (i + 0.5) / n) ** 2 / height ** 3
        start += length
    return 1 / (sag * mass ** 3)


problem = {
    "name": "Beam in steps", "score": stiffness, "meshes": [1, 4], "ordered": True,  # from the wall to the tip
    "parts": {"segment": {"length": [0.05, 1], "height": [0.2, 1]}},
    "rivals": [[["segment", {"length": 1}]]],
    "numbers": 4, "most": 4,
}
