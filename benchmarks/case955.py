"""Compare full and reduced case 955 using the same elimination budget."""
from fractions import Fraction
from pathlib import Path
import json

from tools import ufd_certify, ufd_reformulate, ufd_reduce, ufd_linear, ufd_certificate


def run():
    root = Path(__file__).resolve().parents[1]
    case = ufd_certify.load(root/"templates/reformulate.example.json")["cases"][0]
    A, b, _, _ = ufd_reformulate.build(case["input"])
    reduction = ufd_reduce.reduce_rows(A, b)
    ufd_reduce.verify_reduction(A, b, reduction)
    point = {"status": "feasible", "witness": ["3/2", "1/4", "23/4", "5/4"]}
    audit = ufd_certificate.check(A, b, point)
    results = {"interior": point, "minimum_slack": str(min(map(Fraction, audit["slacks"])))}
    for key, indices in (("full", list(range(len(A)))), ("reduced", reduction["kept"])):
        stats = {}
        proof = ufd_linear.solve([A[i] for i in indices], [b[i] for i in indices], stats=stats)
        if proof["status"] != "feasible":
            raise ValueError(f"expected a point, received {proof['status']}")
        results[key] = {"rows": indices, "stats": stats, "certificate": proof,
                        "full_audit": ufd_certificate.check(A, b, proof)}
    return results


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
