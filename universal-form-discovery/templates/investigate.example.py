"""Which cantilever gains most from a free shape? Run it: python tools/ufd_investigate.py templates/investigate.example.py --out study

Three questions, one for each way in which the height of a beam makes it stiffer. The program chooses one and works alone.
"""


def beam(power):
    def stiffness(segments, mesh):
        """1 / (deflection under a load at the tip), for the same mass."""
        total, start, mass, sag, n = sum(v[0] for _, v in segments), 0.0, 0.0, 0.0, 4 * mesh
        for _, (length, height) in segments:
            length /= total
            mass += length * height
            for i in range(n):
                sag += length / n * (1 - start - length * (i + 0.5) / n) ** 2 / height ** power
            start += length
        return 1 / (sag * mass ** power)
    return {
        "name": f"stiffness as height to the power {power}",
        "problem": {"name": "beam", "score": stiffness, "meshes": [1, 4, 16], "ordered": True, "parts": {"segment": {"length": [0.05, 1], "height": [0.1, 1]}},
                    "rivals": [[["segment", {"length": 1}]]], "numbers": 3, "most": 6},
        # A uniform beam: the deflection is exactly one third.
        "published": [{"name": "uniform beam", "compute": lambda: stiffness([("segment", [1, 1])], 50), "value": 3, "tolerance": 1e-3}],
        "samples": [], "rules": [],
    }


field = {"name": "Cantilevers in steps", "questions": [beam(1), beam(2), beam(3)]}
