import math

ZE = 189.8     # elasticity factor, steel on steel, sqrt(MPa)
ZH = 2.495     # zone factor, 20 degree spur teeth
STEEL = 7.85e-6   # kg/mm3


def gear_train(ratios, pinion_diameters, face_widths, input_torque,
               application_factor=1.25, efficiency=0.98):
    """
    Spur gear reducer, stages in series from the motor to the output shaft.

    :param ratios: speed reduction of each stage (wheel teeth / pinion teeth)
    :param pinion_diameters: pitch diameter of each pinion, mm
    :param face_widths: tooth width of each stage, mm
    :param input_torque: torque on the first pinion, N m
    :param application_factor: overload on the nominal torque
    :param efficiency: of one stage
    :return: dict with ``mass`` (pinions and wheels as solid discs, kg),
             ``ratio`` (overall reduction), ``contact_stress`` (the highest
             Hertz pressure of all the stages, MPa) and ``output_torque`` (N m)
    :raises ValueError: for lists of different length or a stage that speeds up
    """
    if not (len(ratios) == len(pinion_diameters) == len(face_widths)) or not ratios:
        raise ValueError("give one ratio, diameter and width per stage")
    torque, overall, mass, worst = input_torque, 1.0, 0.0, 0.0
    for u, d, b in zip(ratios, pinion_diameters, face_widths):
        if u < 1 or d <= 0 or b <= 0:
            raise ValueError("bad stage")
        tangential = 2000 * torque * application_factor / d      # N
        pressure = ZE * ZH * math.sqrt(tangential / (b * d) * (u + 1) / u)
        worst = max(worst, pressure)
        mass += STEEL * math.pi / 4 * b * d ** 2 * (1 + u ** 2)
        overall *= u
        torque *= u * efficiency
    return {"mass": mass, "ratio": overall, "contact_stress": worst,
            "output_torque": torque}
