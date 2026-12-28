"""Hand estimate of the stepped planetary gear that sits in the hole of each rotor. No dynamic or load-sharing factors."""
import math

TORQUE = 895e3 / 2 / 1953          # Nm on each rotor
SUN, BIG, SMALL, RING = 30, 52, 13, 54
STEEL = 189.8                      # elastic factor, sqrt(MPa)
ZONE = 2.495                       # zone factor for 20 degrees


def contact_ratio(z1, z2, inside=False):
    a = math.radians(20)
    def reach(z, add):
        return math.sqrt((z / 2 + add) ** 2 - (z / 2 * math.cos(a)) ** 2) - z / 2 * math.sin(a)
    second = -reach(z2, -1) if inside else reach(z2, 1)
    return (reach(z1, 1) + second) / (math.pi * math.cos(a))


def mesh(force, width, z1, z2, module, form, inside=False):
    """contact and tooth-root stress in MPa; force in N, sizes in mm; form = shape times notch factor of the pinion"""
    e = contact_ratio(z1, z2, inside)
    u = z2 / z1
    contact = STEEL * ZONE * math.sqrt((4 - e) / 3) * math.sqrt(force / (width * z1 * module) * (u + (-1 if inside else 1)) / u)
    return contact, force / (width * module) * form * (.25 + .75 / e)


def run():
    ratio = 1 + BIG / SUN * RING / SMALL
    out = TORQUE * ratio
    first = TORQUE / 3 / .015
    second = (out - TORQUE) / 3 / .054
    return dict(ratio=ratio, output_torque=out, first=mesh(first, 22, SUN, BIG, 1, 4.0), second=mesh(second, 30, SMALL, RING, 2, 4.6, True))


if __name__ == '__main__':
    print(run())
