"""Check a sufficient obstruction to uniform H^s regularity for delayed integral fields."""
from fractions import Fraction

REQUIRED = {
    "smooth_bounded_domain": "A bounded smooth Euclidean domain with nonempty interior.",
    "l2_neighborhood": "The Hilbert-Schmidt kernel set contains every sufficiently small positive step perturbation in one excitatory column.",
    "common_history": "The same history through t=0, continuous in time into H^s, is used for both kernels.",
    "common_forcing": "The same additive forcing in L2 is used for both kernels at a.e. time.",
    "fixed_dynamics": "Common positive time constants, bounded nonnegative measurable delays and continuous bounded activation.",
    "positive_activation": "The excitatory activation is strictly positive over the bounded history range.",
    "c1_from_initial_time": "Solutions are C^1 in time into H^s up to t=0 and solve the model a.e.",
}


def analyze(spec: dict) -> dict:
    """Check applicability of one analytic argument. Hypotheses are user assertions."""
    if not isinstance(spec, dict) or set(spec) - {"dimension", "sobolev_order", "assumptions", "radius"}:
        raise ValueError("expected dimension, sobolev_order, assumptions and optional radius")
    d, s = spec.get("dimension"), spec.get("sobolev_order")
    if any(type(v) is not int or v < 1 for v in (d, s)):
        raise ValueError("dimension and integer Sobolev order must be positive")
    asserted = spec.get("assumptions", {})
    if (not isinstance(asserted, dict) or set(asserted) - REQUIRED.keys()
            or any(type(v) is not bool for v in asserted.values())):
        raise ValueError("expected named boolean assumptions")
    missing = [key for key in REQUIRED if not asserted.get(key)]
    if 2*s <= d:
        missing.append("strict_embedding_2s_gt_d")
    radius = spec.get("radius", 1)
    if type(radius) not in (int, float) or not 0 < radius < float("inf"):
        raise ValueError("radius must be finite and positive")
    radius = Fraction(str(radius))
    # A unit-volume ball split in half, zero history, sigma(0)=1/2 and tau=1.
    # In any volume, choose amplitude smaller than radius / sqrt(|A||Omega|).
    amplitude = radius/2
    example = {
        "setting": "unit-volume ball, half-ball step, zero history, sigma(0)=1/2, tau=1",
        "radius": str(radius), "amplitude": str(amplitude),
        "squared_l2_distance": str(amplitude**2/2),
        "derivative_jump": str(amplitude/2),
    }
    return {
        "status": "inconclusive" if missing else "conditional_obstruction",
        "model": "tau*u_t = -u + integral W(x,y)*sigma(u(y,t-delay(x,y))) dy + f",
        "requirements": dict(REQUIRED), "unmet_or_unconfirmed": missing,
        "example": example,
        "derivation": [
            "Perturb one excitatory entry by epsilon*1_A(x). Its L2 norm is epsilon*sqrt(|A||Omega|).",
            "Subtract the equations at common full-measure times tending to zero. The input cancels.",
            "Continuity into H^s and 2s>d give uniform spatial continuity of the histories in time.",
            "The common kernel terms cancel in the limit by boundedness and the Hilbert-Schmidt bound.",
            "The difference of initial derivatives times tau is epsilon*1_A times an integral bounded away from zero.",
            "This jump has no continuous representative, contradicting H^s embedding when all assumptions hold.",
        ],
        "limitations": [
            "A conditional analytical argument, not a machine-checked proof. The example checks arithmetic only.",
            "No exclusion follows here for smoother kernel classes, kernel-dependent forcing or weaker regularity.",
        ],
    }
