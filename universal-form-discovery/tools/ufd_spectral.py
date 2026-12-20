"""Bounds for independent, real, parallel Gaussian channels per use.

Let s_i = P * mu_i**2 / noise_variance, where mu_i are singular values,
and let p be a feasible vector of power fractions summing to one. Write
F(p) = sum_i ln(1+s_i*p_i). For every feasible q, concavity gives

    F(q) <= F(p) + max_i d_i - min_{p_i > 0} d_i,
    d_i = s_i / (1+s_i*p_i).

For unseen modes p_i = 0. Their gradients are bounded by the declared
tail envelope and monotone ordering. This inequality works for every
finite extension and hence for the supremum over all truncations.
Divide both sides by 2 ln(2) to obtain bits per real channel use.
The tangent gap also covers the finite precision of the allocation.
"""
from __future__ import annotations

import math
from decimal import Context, Decimal, ROUND_CEILING, ROUND_FLOOR
from fractions import Fraction

_TICKS = 10**48


def _number(value, name):
    if type(value) not in (int, float) or not 0 <= value <= 1e100:
        raise ValueError(f"{name} must be a finite number in [0, 1e100]")
    return Fraction(str(value))


def _waterfill(snr):
    """Allocate integer ticks by raising the lowest inverse-SNR levels."""
    floors = [_TICKS // s for s in snr if s]
    if not floors:
        return [0] * len(snr)
    level_sum = _TICKS + floors[0]
    active = 1
    for floor in floors[1:]:
        if active * floor >= level_sum:
            break
        active += 1
        level_sum += floor
    level, rest = divmod(level_sum, active)
    return [level - floors[i] + (i < rest) if i < active else 0
            for i in range(len(snr))]


def _as_float(x, upper):
    """Round outward from the exact rational endpoint."""
    try:
        y = float(x)
    except OverflowError as exc:
        raise ValueError("rescale the inputs to obtain a representable bound") from exc
    if (upper and y < x) or (not upper and y > x):
        return math.nextafter(y, math.inf if upper else -math.inf)
    if not math.isfinite(y):
        raise ValueError("rescale the inputs to obtain a representable bound")
    return y


def _interval(snr, ticks, tail_snr):
    if not any(ticks):
        return 0.0, 0.0
    # Decimal.ln is correctly rounded to nearest. The adjacent decimal
    # numbers enclose the exact logarithm even at a rounding boundary.
    down, up = (Context(prec=64, rounding=r) for r in (ROUND_FLOOR, ROUND_CEILING))
    base = down.ln(Decimal(2))
    base_lo, base_hi = Fraction(down.next_minus(base)), Fraction(up.next_plus(base))
    lo = hi = Fraction(0)
    max_gradient, min_active = tail_snr, snr[0]
    for s, k in zip(snr, ticks):
        ratio = 1 + s * Fraction(k, _TICKS)
        gradient = s / ratio
        max_gradient = max(max_gradient, gradient)
        if not k:
            continue
        min_active = min(min_active, gradient)
        a, b = ratio.numerator, ratio.denominator
        if a & (a - 1) == 0 and b & (b - 1) == 0:
            # Preserve exact equality at dyadic powers, including ratio=1.
            bits = Fraction(a.bit_length() - b.bit_length(), 2)
            lo += bits
            hi += bits
        elif (a - b) * 10**60 < b:
            # x/(1+x) <= log(1+x) <= x. Avoid next_minus(log(1))
            # when a tiny positive signal disappears under decimal rounding.
            x = ratio - 1
            lo += x * (1 - x) / (2 * base_hi)
            hi += x / (2 * base_lo)
        else:
            low = down.next_minus(down.ln(down.divide(Decimal(a), Decimal(b))))
            high = up.next_plus(up.ln(up.divide(Decimal(a), Decimal(b))))
            lo += max(Fraction(0), Fraction(low)) / (2 * base_hi)
            hi += Fraction(high) / (2 * base_lo)
    hi += (max_gradient - min_active) / (2 * base_lo)
    return _as_float(lo, False), _as_float(hi, True)


def analyze(spec: dict) -> dict:
    """Input numbers use their decimal string representation.

    Optional tail means mu_k <= amplitude * k**(-exponent) for every k>N,
    with one-based indexing. Omitting tail specifies an exactly finite model.
    """
    keys = {"singular_values", "power", "noise_variance", "tail", "target_bits_per_use"}
    if not isinstance(spec, dict) or set(spec) - keys:
        raise ValueError("expected a spectral specification with known fields")
    values = spec.get("singular_values")
    if not isinstance(values, list) or not 1 <= len(values) <= 4096:
        raise ValueError("supply 1 to 4096 singular values")
    mu = [_number(v, "singular value") for v in values]
    if any(a < b for a, b in zip(mu, mu[1:])):
        raise ValueError("singular values must be nonincreasing")
    power = _number(spec.get("power"), "power")
    variance = _number(spec.get("noise_variance"), "noise_variance")
    if not variance:
        raise ValueError("noise_variance must be positive")
    target = (_number(spec["target_bits_per_use"], "target_bits_per_use")
              if "target_bits_per_use" in spec else None)
    snr = [power * m*m / variance for m in mu]
    tail_snr = Fraction(0)
    if "tail" in spec:
        tail = spec["tail"]
        if not isinstance(tail, dict) or set(tail) != {"amplitude", "exponent"}:
            raise ValueError("tail requires amplitude and exponent")
        scale = _number(tail["amplitude"], "amplitude")
        alpha = _number(tail["exponent"], "exponent")
        if alpha <= Fraction(1, 2):
            raise ValueError("the square-summable power-law envelope requires exponent > 1/2")
        # Rounding the squared exponent down gives a conservative rational bound.
        degree = min(128, math.floor(2 * alpha))
        max_square = min(mu[-1]**2, scale**2 / (len(mu) + 1)**degree)
        tail_snr = power * max_square / variance

    ticks = _waterfill(snr)
    lower, upper = _interval(snr, ticks, tail_snr)
    status = "bounds_only"
    if target is not None:
        status = ("below_target" if upper < target else
                  "target_met" if lower >= target else "inconclusive")
    return {
        "status": status,
        "model": "parallel_real_gaussian",
        "scope": "bounded_tail" if "tail" in spec else "finite",
        "lower_bits_per_use": lower,
        "upper_bits_per_use": upper,
        "power_allocation": [_as_float(power * k / _TICKS, False) for k in ticks],
        "allocation_ticks": ticks,
        "ticks_per_budget": _TICKS,
        "allocation_note": "Displayed allocations round down. Exact power fractions are allocation_ticks/ticks_per_budget.",
        "active_modes": sum(k > 0 for k in ticks),
        "tail_squared_exponent_used": degree if "tail" in spec else None,
        "bound_method": "feasible water filling and concave tangent with ordered tail envelope",
        "exponent_only_counterexample": (
            "For any positive power P, noise variance v, finite target R >= 0 and alpha > 1/2, "
            "take mu_k = A*k^(-alpha), A^2 > v*(2^(2R)-1)/P. The first channel alone "
            "exceeds R bits/use. Decay without a fixed amplitude cannot force a universal ceiling."
        ),
        "limitations": [
            "Conditional on independent real Gaussian channels and a shared power budget.",
            "Per-use information does not determine a temporal rate, controllability or perceptual fidelity.",
            "The envelope is an assumption for all unseen modes. Missing tail means an exactly finite model.",
            "A proxy achieving the target gives no existence proof for a nonlinear inverse operator.",
        ],
    }
