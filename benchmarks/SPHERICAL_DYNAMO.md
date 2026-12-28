# A larger rigorous exclusion for no-slip spherical dynamos

Status: computer-assisted proof written and run by the same AI model. No human expert or outside team has reviewed it.
On 28 December 2026 a separate review tried to break it, with programs written from the argument and not from the code. It found no gap (see Second program).
The low-frequency bound is Petkov's method and code (hexagonmath.org 2612.05960; github.com/SamPetkov/spherical-dynamo-bounds, commit 3acdeac),
run again here. What is added is the treatment of everything above the low block.

## Statement
Unit ball, magnetic diffusivity 1, solenoidal velocity u with u=0 on the wall (it may depend on time), pseudo-vacuum wall for the field
(B x n = 0, div B = 0). Rm = rms vorticity (volume mean) x R^2 / eta.
**If Rm <= 9.632 at all times, the magnetic energy decays, so no such flow is a dynamo** (Lambda = 200, K = 100).
Pieces: mu_LL <= 0.037921, R_mid <= 0.00539936, R_tail <= 0.0039394; mu_LL^2 + R_mid + R_tail <= 0.01077677.
Previous published value found: 8.07920 (Petkov, 21 December 2026).
The section below raises 9.632 to 12.240.

## Sharper version (28 December 2026): Rm >= 12.240
**If Rm <= 12.240 at all times, the magnetic energy decays** (Lambda = 400, K = 160, D = 430, t = 0.4).
Same setting and same low block method, with a better treatment of the pairs of modes above it. Notation of the argument below; "low" means k <= K0 = sqrt(Lambda).

1. Two forms in u are kept apart: P_LH = V sum of e_ab^2 over a low, b high, and P_HH = V sum of e_ab^2 over ordered pairs with both high.
   The largest eigenvalue of the energy form is at most l whenever P_LH <= (l-m)(l-c), with m = mu_LL and c = sqrt(P_HH). As c <= s/2 + P_HH/(2s),
   it is enough that, for one s = (l-m)/(2t), **P_LH + t P_HH <= (l-m)(l - (l-m)/(4t))** for every u. The left side is one quadratic form, so it splits by degree and type.
   The value t = 1/2 gives back the earlier Frobenius bound.
2. Pairs with one mode above K, a below K. By Bessel's inequality and because e_ab = <E_b/|E_b|, D E_a>/k_b,
   sum_{k_b>K} e_ab^2 <= (1/K^2) ( |D E_a|^2 - sum_{k_b<=K} k_b^2 e_ab^2 ). The subtracted part is known: it comes from the same couplings as the finite part.
3. Pairs with both modes above K. e_ab = d_ab/(k_a k_b) with d symmetric, and 1/(k_a k_b)^2 <= (1/k_a^4 + 1/k_b^4)/2, so their ordered sum is at most
   sum_{k_a>K} |D E_a|^2/k_a^2, without the factor 2 used before.
4. So P_LH + t P_HH <= S(u) + C(t). S is a finite form with the signed weights [b high] - k_b^2/K^2 (a low) and t([b high] - 2 k_b^2/K^2) (a high), k_a, k_b <= K (`joint.py`).
   C(t) = (V/2) sup_x max_e tr(e^2 H)/|e|^2 with H = sum_low E E^T/K^2 + t (2 sum_{high, k<=K} E E^T/K^2 + sum_{k>K} E E^T/k^2) (`jtail.py`).

| Piece | Certified value |
|---|---|
| mu_LL, Lambda = 400 | 0.038513 |
| S(u), all 620 cases (degrees 1 to 310, two types) | 0.001603912, reached by degree 1 toroidal |
| C(t), 2708 cells and the centre | 0.000758387, reached at the wall |
| (l-m)(l-(l-m)/(4t)) at l = 1/12.240 | larger than the sum of the last two |

Rounding is controlled as in the first version. The part of u beyond polynomial degree D changes S by at most the printed `ex`, because S only sees products of modes with k <= K;
C(t) is a constant times |curl u|^2 and needs no basis. `joint_combine.py` joins the pieces with exact rationals and checks that no degree, type or cell is missing.
In `modes.py`, the remainder of the Taylor balls now also uses |j_l(y)| <= y^l/(2l+1)!! up to y = l+1, which only makes them tighter.

Second program (plain double precision, shares no code with the proof, same AI model): `joint_mid.py` repeats S for 16 of the 620 cases, always 2e-9 to 2e-8 below the certified
value, as the added margins imply. `joint_tail.py` gives C(0.4) = 0.000685 at the worst of 13 radii, so the certified value has some slack. `low.py` finds 0.038489137 for the
low block, below 0.038513, and a field with 0.037519. 
Consistency: with t = 1/2, S + C is 0.003204 for K = 60 and 0.002661 for K = 160, and both stay above 0.001921, the part of the exact sum with k <= 100.
The long part ran on two machines (Linux and Windows); 48 cases were computed twice there and agree in every digit.

Separate review (28 December 2026, same AI model, programs written from points 1 to 4 and not from the code): no gap was found.
* `joint_kernel.py` obtains S from products of radial kernels, without forming any e_ab. All 620 cases agree: the certified values lie 2e-9 to 1.5e-8 above, at t = 0.4 and 0.5.
* `joint_tail_wall.py` uses the known field density next to a conducting wall for the modes above its cutoff. C(0.4) = 0.000681 at the worst of 18 radii. The certified cells are above
  it at every radius, by 0.1% to 1.7% up to r = 0.998 and by 11% at the wall. With these values the same argument would give 12.41, so 12.240 has some slack.
* `joint_split.py` tests the split itself. Points 1 to 4 hold for about 3800 sets of random matrices, and point 1 is reached with equality. For K = 60 and every u of the basis in seven families,
  S(u) + C is larger than the exact sum over all modes with k <= 115; without C the inequality fails, as it should.
* `low.py` was run again on the certificate of Petkov's release: 0.038489137.
* The rise from 9.632 is explained step by step. The first split gives about 10.6 with Lambda = 400 and about 11.3 with K = 160 as well. Points 2 and 3 give 12.12, and t = 0.4 gives 12.24.
* The same low block limits any energy proof to 1/0.037519 = 26.65 or less, and the best known working flow is at 62.04, so nothing known contradicts 12.240.

Not reviewed by a person. The low block for Lambda = 400 is Petkov's published certificate (release v1.0, SHA-256 b601a8e7...55ca51), checked here with his own auditor (`logs/low_block_L400.log`).

```sh
python joint.py 160 430 prep 1 400                    # 8 minutes, stores the modes
python joint.py 160 430 PART 16 400                   # PART = 0..15, about 10 core-hours in total, can be interrupted and repeated
python jtail.py 160 400 PART 4 .0002                  # PART = 0..3, about 1.5 core-hours in total
python joint_combine.py 310 0.038513 'logs/joint_160_400.log' 'logs/jtail_160_400.log'
# review, from second_program, numpy only
python joint_kernel.py 160 400 4 all                  # about 35 minutes with four cores and 3 GB
python joint_tail_wall.py 160 400 330 && python joint_split.py
```

The rest of this page is the first version, with the result 9.632.

## Argument
1. d/dt |B|^2/2 = -|curl B|^2 + T(u,B), T = int u.(B x curl B) = int B.D(u)B, D = symmetric gradient. Let V = 4 pi/3 and
   kappa(u) = sup T/|curl B|^2 for |curl u| = 1 (L2 norms). Energy decays when Rm < 1/(sqrt(V) kappa).
2. Let E_a be the eigenfields of curl curl with this wall, curl curl E_a = k_a^2 E_a, normalised by |curl E_a| = 1, so |E_a| = 1/k_a.
   They are complete (toroidal: j_l(k)=0; poloidal: (y j_l)'(k)=0; k^2 > l(l+1)). With B = sum b_a E_a, |curl B|^2 = sum b_a^2 and T = b.e(u).b,
   e_ab = int E_a.D(u)E_b.
3. Split at K0 = sqrt(Lambda). Low-low block: |T| <= m |b_low|^2, m sqrt(V) <= mu_LL (Petkov). If beta, c bound the operator norms of the mixed and high blocks,
   the largest eigenvalue is at most that of [[m,beta],[beta,c]], hence at most its Frobenius norm sqrt(m^2+2 beta^2+c^2), and
   2 beta^2 + c^2 <= sum of e_ab^2 over ordered pairs with max(k_a,k_b) > K0. So V kappa^2 <= mu_LL^2 + R_mid(K0,K) + R_tail(K):
   R_mid takes K0 < max <= K, R_tail takes max > K.
4. R_mid is V times the largest eigenvalue of a quadratic form in u. By rotation and inversion symmetry it splits by degree l = 1..2 lmax(K) and type.
   The basis is the set of polynomial no-slip fields (Jacobi polynomials, orthonormal for the curl inner product). Products E_a x curl E_b are superpositions
   of plane waves with wave number <= 2K, so they are polynomials of degree D up to 2 sum_{n>D}|J_n(2K)|; Stokes problems in the ball with polynomial data have
   polynomial solutions, so the part of u outside the basis contributes at most `dD`, added to the square root.
5. R_tail. In a pair with k_a <= k_b, k_b > K: e_ab^2 = <E_b/|E_b|, D E_a>^2 / k_b^2. Summing over b with Bessel's inequality, then over a, with a factor 2 for order:
   R_tail <= 2V int tr(D^2 H), H(x) = sum_a E_a E_a^T / max(K,k_a)^2. As int |D|^2 = 1/2, R_tail <= V sup_x max_e tr(e^2 H)/|e|^2 over symmetric
   trace-free e. H = diag(hR,hT,hT) in spherical axes, so that maximum is max( (2hR+hT)/3, (hR+hT)/2, hT ).
6. H = (sum over all modes of E E^T/k^2) - (sum over k<=K of E E^T (1/k^2-1/K^2)). The full sum for each l is a power of a Green's function on the diagonal and has
   a closed form (`tail_sym.py`): r c1 + r^(2l-2)(A s^2+B s+C), s = 1-r^2, with A,B,C,c1 rational in l.

## Rounding control
The programs are in [spherical_dynamo](spherical_dynamo/) and the outputs in its `logs` folder.
* `modes.py`: ball arithmetic (Arb). Every zero is enclosed, and the search intervals are proved to contain no others, so the list is complete.
* `tail.py`: [0,1] is covered by cells; value and slope at the centre plus a ball bound of the second derivative. Degrees above 600 use exact inequalities (`tail_check.py`).
* `mid_cert.py`: Arb gives node values with radius below double rounding; doubles are used only in matrix products, with an a-priori bound (`dF`) added;
  Gauss quadrature error bounded on a Bernstein ellipse; largest eigenvalue certified by a shifted Cholesky factorisation (Rump). 1e-8 is added before printing.
* `combine.py`: exact rationals, checks that every degree, type and cell is present.

## Second checks (not proofs)
* `brute.py`: reduced angular formula against direct 3-D quadrature with explicit Cartesian fields: 8 couplings agree to all 12 printed decimals.
* An earlier program with different basis code (double precision, not included) gives the same R_mid to six decimals for every degree tested
  (K=60: toroidal 1, 2, 3, 5, 8, 14, 30, poloidal 1; K=100: 1, 2, 3, 5).
* `tail2.py`: closed kernels against numerical Green integrals, worst relative difference 3.8e-13; SciPy modes give R_tail slightly below the certified value.
* An energy proof cannot exceed about 26.7 (numerical), so this does not settle the critical value; the best known dynamo flow is at about 62.04.

## Second program (not a proof: plain double precision)
[second_program](spherical_dynamo/second_program/) shares no code with the proof. It has its own Bessel functions, zeros, couplings and velocity basis, and needs only numpy.
It was written by the same AI model, so it is a check against program faults and slips in the algebra, not an outside review.

| Piece | Proof | Second program |
|---|---|---|
| `mid.py`, R_mid, all 190 degrees and both types | 0.00539936 | 0.00539935; the 1140 values (380 cases, three cutoffs) lie 1e-8 to 2e-8 below the proved ones, as the added 1e-8 implies |
| `tail.py`, R_tail, 13 radii, modes up to k = 400 plus an estimate of the rest | 0.0039394 | about 0.0034 to 0.0036 at the worst radius, so the proved value has some slack |
| `low.py`, low block, 44 symmetry blocks | 0.037921 | 0.037904878 with the stored certificate, equal to the value stated by Petkov's solver to nine decimals |

`low.py` also checks that the certificate adds nothing on real magnetic fields (5e-16 or less of mu^2 on six random fields, against 8e-4 on a field that is not real), and a search
finds fields with 0.037463, so the low block cannot be improved by more than 1.3%. The pieces were joined again: 1/sqrt(0.037921^2 + 0.00539936 + 0.0039394) = 9.6328.
The search value also puts the limit of any energy proof at or below 1/0.037463 = 26.69, above 9.632, so there is no conflict with known fields.
The first version of this page had the wrong sign in front of int B.D(u)B. Only squares and both signs of u are used, so no number changes.

## Reproduce
Needs numpy, scipy, sympy and python-flint. From `benchmarks/spherical_dynamo`:

```sh
python tail_sym.py && python tail_check.py            # closed kernels and exact inequalities, seconds
python mid_cert.py 100 300 0 4 > mid_0.log            # parts 0..3 of 4, about an hour of four cores in total
python tail.py 100 0 1 .00025 > tail.log              # about 10 minutes
python combine.py 100 192 'mid_*.log' 'tail.log'      # Rm >= 9.632
```
Second program, from `spherical_dynamo/second_program`: `python mid.py 100 0 1` (under an hour of one core), `python tail.py 100 400`, `python low.py cert200.bin 200`.

The low block needs Petkov's repository: `so3_sos_solver --lambda 200 --Nu 28 --iters 200 --save cert200.bin`, then
`audit_certificate.py 200 cert200.bin`. Our auditor output is `logs/low_block_L200.log`; the 9 MB certificate is not stored.

## Literature
Searched three times on 28 December 2026, the last at 18:00 UTC. Nothing above 8.07920 was found for this norm and these walls.
* Petkov's submission (physics-commons issue 5120, accepted on 23 December as checked by AI) was read, with its comments: no larger value. His repository had no newer commit.
* `radiatus-generis/physics-commons-problem-38` is a working flow at 62.0399, not an exclusion.
* The related problem PC-1301 (vacuum outside, a different magnetic wall) has 3^(7/4) pi/4 = 5.37 for the sphere.
* Classical bounds such as Backus and Childress (arXiv 2510.05884) limit the largest strain or speed, not the rms vorticity, and are not comparable.
* Not read: the earlier issue 1097 (5.30), known only through Petkov's paper. Work that is not indexed cannot be excluded.
