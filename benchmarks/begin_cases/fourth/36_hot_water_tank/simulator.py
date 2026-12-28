import math


def hot_water_tank(diameter, height, insulation, water_temp, room_temp=18.0):
    """Upright cylindrical storage tank with mineral wool all around.

    diameter, height: inside, m. insulation: wool thickness, m (same on the
    shell and on both ends). Temperatures in degrees C.

    returns volume in litres, heat loss in kWh per day and price in euro
    """
    if min(diameter, height, insulation) <= 0:
        raise ValueError("sizes must be positive")
    k = 0.040    # W/mK, mineral wool when warm
    h = 8.0      # W/m2K outside, convection and radiation together
    r = diameter / 2
    ro = r + insulation

    # shell: wool and outer film in series; steel and water side ignored
    r_shell = (math.log(ro / r) / (2 * math.pi * k * height)
               + 1 / (h * 2 * math.pi * ro * height))
    # two flat ends, one-dimensional; edges ignored
    end = math.pi * r ** 2
    r_ends = (insulation / k + 1 / h) / (2 * end)
    # pipe stubs and feet: measured on the old tanks, 0.35 W/K
    ua = 1 / r_shell + 1 / r_ends + 0.35
    loss = ua * (water_temp - room_temp) * 24 / 1000

    # welded sheet 210 eur/m2; wool in place 340 eur/m3; cladding 45 eur/m2
    steel = math.pi * diameter * height + 2 * end
    outside = 2 * math.pi * ro * (height + 2 * insulation) + 2 * math.pi * ro ** 2
    wool = math.pi * ro ** 2 * (height + 2 * insulation) - end * height
    price = 400 + 210 * steel + 340 * wool + 45 * outside
    return {"volume": 1000 * end * height, "heat_loss": loss, "price": price}
