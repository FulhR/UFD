/* The two-model energy of search_multi.c as a shared library, so that other optimizers can use the same objective.
 *
 * gcc -Ofast -march=native -shared -fPIC -o energy.so benchmarks/windfarm/energy.c -lm
 */
#include "search_multi.c"

void energy_setup(double weight) { M = 64; share = weight; prepare(); }

/* Weighted annual energy in MWh, and its gradient when gx is not null. */
double energy_value(const double *x, const double *y, int n, double *gx, double *gy) {
    double total = both(x, y, n, gx, gy);
    if (gx) for (int i = 0; i < n; i++) { gx[i] *= unit; gy[i] *= unit; }
    return total;
}
