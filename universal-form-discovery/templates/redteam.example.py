"""A cantilever beam that seems 26 % stiffer than its rival. Run it: python tools/ufd_redteam.py templates/redteam.example.py

One mistake is left on purpose: the rival, a straight taper, was never optimized. With its best taper the advantage disappears.
"""
HEIGHTS = [1.75, 1.4, 1.1, 0.75, 0.3]  # at equal distances from the wall to the tip


def stiffness(height, points):
    """1 / (deflection under a load at the tip), for the same mass."""
    places = [(i + 0.5) / points for i in range(points)]
    values = [height(x) for x in places]
    mass = sum(values) / points
    return 1 / (sum((1 - x) ** 2 / (h / mass) ** 3 for x, h in zip(places, values)) / points)


def shape(heights):
    def height(x):
        k = min(int(4 * x), 3)
        return heights[k] + (heights[k + 1] - heights[k]) * (4 * x - k)
    return height


case = {
    "name": "Tapered beam", "claim": 0.26,
    "design": HEIGHTS, "design_score": lambda d, mesh: stiffness(shape(d), 4 * mesh),
    "rival": [0.7], "rival_score": lambda r, mesh: stiffness(lambda x: 1 - (1 - r[0]) * x, 4 * mesh), "rival_bounds": [[0.05, 1]],
    "meshes": [1, 4, 16],
    # A uniform beam: the deflection is exactly one third.
    "published": [{"name": "uniform beam", "compute": lambda: stiffness(lambda x: 1.0, 200), "value": 3, "tolerance": 0.01}],
    "build": [{"name": "at least 0.2 high", "margin": lambda d: min(d) - 0.2}],
}
