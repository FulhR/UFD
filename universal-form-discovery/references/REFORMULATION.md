# From equations to exact certificates

From the Arjé root, run

~~~sh
python tools/ufd_certify.py templates/reformulate.example.json --out solutions.json
python tools/ufd_certify.py templates/reformulate.example.json --verify solutions.json
~~~

## Write the problem

Copy the [template](../templates/reformulate.example.json). In each case that uses the **auto** tool, declare the unknowns in **variables**, the independent intervals in **parameters** and the equations in **constraints**. The solver looks for one decision vector that is valid at every point of the parameter box. Omitting the parameters means a deterministic model.

~~~json
{
  "cases": [{
    "id": "example",
    "tool": "auto",
    "input": {
      "variables": ["u"],
      "parameters": {"k": [1, 2]},
      "constraints": ["abs(k*u - 1) <= 1/3", "abs(u) <= 1"]
    }
  }]
}
~~~

The result is $u=2/3$. The first endpoint requires $u\ge 2/3$ and the second requires $u\le 2/3$. Replacing 1/3 with 0.333333333333333333 makes the system infeasible.

## What the reformulation does

1. It reads decimals and fractions exactly. It accepts parentheses and the operators +, −, * and / with explicit multiplication. Write negative signs in the file with the ASCII hyphen.
2. It turns each equality into two inequalities. For $|f|\le h$ it requires $f\le h$ and $-f\le h$. It also accepts simple comparisons with <= and >=.
3. It checks that each inequality is affine in the unknowns and separately affine in each parameter. For a fixed decision, interpolating successively between the endpoints of each interval expresses the interior residual as a convex combination of the residuals at the vertices. It is therefore enough to check those vertices. Mixed corners are included and the identity of repeated parameters is preserved.
4. It looks for redundant rows in small systems. It removes a row only with nonnegative weights that reproduce its coefficients and whose weighted bound is equal or stricter. Each justification uses the final rows directly, without depending on other removed rows. The program may keep redundant constraints.
5. It solves the reduced form. It checks the witness or contradiction against the complete set, including the removed rows. When verifying a report it rebuilds the translation and checks the weights without repeating the search for reductions or the solution.

The output includes **linear_form** with the matrix A and the vector b of $Ax\le b$, **row_labels** with the origin of each row, **reduction** with zero-based indices and exact weights, and **certificate** and **audit** with the results of the [verification](CERTIFICATES.md).

### Limits

Up to 10 variables and 7 parameters are accepted, with at most 128 inequalities after expansion. The optional reduction studies up to 20 rows, 6 variables and 2048 candidate subsets, with rational components of up to 512 bits. Outside those limits the system is kept. Divisions by parameters and products of two unknowns are rejected. Multiplying two expressions that share a parameter is also rejected. For example, $k(1-k)u$ can vanish at both endpoints and be positive inside the interval. The parser is conservative even when terms cancel. For products and other nonlinear terms use the [decision engine](DECISION_ENGINE.md).

## Case 955

Seed 9876, index 955 counting from zero. The system has 13 rows and 4 unknowns. It can be checked directly with

$$
x=(3/2,\ 1/4,\ 23/4,\ 5/4).
$$

The smallest slack is $3/40$ in row 8. This interior point differs from the vertex returned by the algorithm. Both are valid.

| Procedure | Rows given to the solver | Combined pairs | Result |
|---|---:|---:|---|
| Previous elimination | 13 | 8192 | Budget exhausted |
| Selective projection | 13 | 234 | Feasible |
| Reduction and selective projection | 5 | 16 | Feasible |

The retained rows are 0, 3, 7, 8 and 11. When two variables remain and there are many pairs of bounds, the engine tries the admissible value closest to zero in the remaining coordinate. If the bounds of the other variable prevent it, the engine combines the two that conflict and repeats. The original procedure generated every pair without waiting to see whether it was needed.

The pair count does not measure time. The 234-pair route also evaluated 1010 scalar bounds. The 16-pair route requires finding and verifying the reduction. To reproduce both routes, run the following command from the repository root.

~~~sh
python -m benchmarks.case955
~~~
