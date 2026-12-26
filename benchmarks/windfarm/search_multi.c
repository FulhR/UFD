/* Layout search for two wake models at once, with varying wind speed.
 *
 * search_multi N R seconds seed out share [start-file]
 * search_multi N R 0 0 - share layout-file   print the energy (GWh) of both models and test the gradient
 *
 * Model A adds Gaussian wakes linearly and lets each wake scale with the local speed. Model B is close to
 * TurbOPark: ambient turbulence, squared sum and a mirrored ground. Both average over the rotor.
 * share is the weight of model A, from 0 to 1. Without a start file each round starts from a new layout.
 */
#define main single_model_main
#include "search.c"
#undef main
#include "curve.h"

#define SPEEDS 4
static const double SPEED[SPEEDS] = {6, 8, 10, 12};
static double PROB[SPEEDS], REST, share, norm[2], KA = 0.05;

static double look(const double *table, double u, double *slope) {
    double t = fmin(fmax(u, 0), 25.8) * 10; int i = (int)t; t -= i;
    *slope = (table[i + 1] - table[i]) * 10;
    return table[i] + t * *slope / 10;
}

/* Deficit of one wake at distance x > 0 downstream and y aside, with the derivatives needed. */
static inline double wake(int b, double x, double y, double ct, double *dx, double *dy) {
    double root = sqrt(1 - ct), eps = (b ? 0.25 : 0.2) * sqrt(0.5 * (1 + root) / root) * D, s, ds;
    if (b) {
        const double ti = 0.075, a = 1.5 * 0.075, t2 = sqrt(1 + a * a);
        double be = 0.8 * ti / sqrt(ct), z = a + be * x / D, t1 = sqrt(z * z + 1);
        s = 0.04 * ti * D / be * (t1 - t2 - log((t1 + 1) * a / ((t2 + 1) * z))) + eps;
        ds = 0.04 * ti * t1 / z;
    } else { s = KA * x + eps; ds = KA; }
    double s2 = s * s, q = ct * D * D / (8 * s2); int near = q >= 0.999; q = near ? 0.999 : q;
    double r = sqrt(1 - q), c = 1 - r, w2 = s2 + D * D / 16, f = s2 / w2, e = c * f * exp(-0.5 * y * y / w2);
    double dls = (near ? 0 : -q / (r * c * s)) + 2 * D * D / 16 / (s * w2) + y * y * s / (w2 * w2);
    if (b) { double m = exp(-220.0 * 220.0 / s2); double g = sqrt(1 + m); dls += m * 220.0 * 220.0 / (s2 * s) / (1 + m); e *= g; }
    *dx = e * dls * ds; *dy = -e * y / w2;
    return e;
}

/* Relative annual energy of model b. Turbines are solved from upwind to downwind, gradients backwards. */
static double farm(int b, const double *x, const double *y, int n, double *gx, double *gy) {
    static double d[MAXN][MAXN], ex[MAXN][MAXN], ey[MAXN][MAXN];
    double total = 0;
    for (int w = 0; w < M; w++) {
        double u[MAXN], v[MAXN]; int id[MAXN];
        for (int i = 0; i < n; i++) id[i] = i;
        for (int i = 0; i < n; i++) u[i] = x[i] * C[w] + y[i] * S[w];
        for (int i = 1; i < n; i++) { int k = id[i], j = i; while (j && u[id[j - 1]] > u[k]) { id[j] = id[j - 1]; j--; } id[j] = k; }
        for (int i = 0; i < n; i++) { u[i] = x[id[i]] * C[w] + y[id[i]] * S[w]; v[i] = y[id[i]] * C[w] - x[id[i]] * S[w]; }
        for (int k = 0; k < SPEEDS; k++) {
            double U0 = SPEED[k], U[MAXN], ct[MAXN], dc[MAXN], dp[MAXN], loss[MAXN], W0 = W[w] * PROB[k];
            for (int i = 0; i < n; i++) {
                double sum = 0;
                #pragma GCC ivdep
                for (int j = 0; j < i; j++) {
                    double e = wake(b, u[i] - u[j] + 1e-6, v[i] - v[j], ct[j], &ex[i][j], &ey[i][j]);
                    d[i][j] = e; sum += b ? e * e : e * U[j];
                }
                loss[i] = b ? sqrt(sum) : sum;
                U[i] = b ? U0 * (1 - loss[i]) : U0 - sum;
                if (U[i] < 0.5) U[i] = 0.5;
                total += W0 * look(POWER, U[i], &dp[i]);
                ct[i] = look(THRUST, U[i], &dc[i]);
            }
            if (!gx) continue;
            double lam[MAXN], fu[MAXN] = {0}, fv[MAXN] = {0};
            for (int i = 0; i < n; i++) lam[i] = W0 * dp[i];
            for (int i = n - 1; i > 0; i--) {
                double li = lam[i], si = b ? (loss[i] > 1e-12 ? -U0 / loss[i] : 0) : -1, su = 0, sv = 0;
                #pragma GCC ivdep
                for (int j = 0; j < i; j++) {
                    double z1, z2, e = d[i][j], de = li * si * (b ? e : U[j]);
                    double up = (wake(b, u[i] - u[j] + 1e-6, v[i] - v[j], ct[j] + 1e-5, &z1, &z2) - e) * 1e5;
                    lam[j] += de * up * dc[j] - (b ? 0 : li * e);
                    double pu = de * ex[i][j], pv = de * ey[i][j];
                    fu[j] -= pu; fv[j] -= pv; su += pu; sv += pv;
                }
                fu[i] += su; fv[i] += sv;
            }
            for (int i = 0; i < n; i++) { gx[id[i]] += fu[i] * C[w] - fv[i] * S[w]; gy[id[i]] += fu[i] * S[w] + fv[i] * C[w]; }
        }
    }
    return total + n * REST;
}

static double both(const double *x, const double *y, int n, double *gx, double *gy) {
    double total = 0, weight[2] = {share, 1 - share};
    if (gx) { memset(gx, 0, n * sizeof *gx); memset(gy, 0, n * sizeof *gy); }
    for (int b = 0; b < 2; b++) if (weight[b] > 0) {
        double ax[MAXN] = {0}, ay[MAXN] = {0};
        total += weight[b] / norm[b] * farm(b, x, y, n, gx ? ax : 0, gx ? ay : 0);
        if (gx) for (int i = 0; i < n; i++) { gx[i] += weight[b] / norm[b] * ax[i]; gy[i] += weight[b] / norm[b] * ay[i]; }
    }
    return total * unit;
}

static void load(const char *path, double *x, double *y) {
    FILE *f = fopen(path, "r"); if (!f) { perror(path); exit(1); }
    for (int i = 0; i < N; i++) if (fscanf(f, "%lf %lf", x + i, y + i) != 2) { fprintf(stderr, "bad layout\n"); exit(1); }
    fclose(f);
}

/* Wind table and constants. Needs share and M. */
static void prepare(void) {
    for (int d = 0; d < M; d++) {
        double a = 2 * M_PI * d / M, t = (d % 4) / 4.0;
        W[d] = ((1 - t) * ROSE[d / 4] + t * ROSE[(d / 4 + 1) % 16]) / 4; C[d] = -sin(a); S[d] = -cos(a);
    }
    #define CDF(u) (1 - exp(-(u) * (u) / 81.0))
    for (int k = 0; k < SPEEDS; k++) PROB[k] = CDF(SPEED[k] + 1) - CDF(SPEED[k] - 1);
    REST = CDF(25.5) - CDF(13.0);
    unit = 8760 * 3.35; norm[0] = norm[1] = 1; objective = both;
    GAP = 2 * D + 0.05;   /* the penalty is soft, so aim slightly wide to stay legal */
}

int main(int argc, char **argv) {
    if (argc < 7) { fprintf(stderr, "usage: search_multi N R seconds seed out share [start-file]\n"); return 2; }
    N = atoi(argv[1]); R = atof(argv[2]); M = 64; share = atof(argv[6]);
    double limit = atof(argv[3]); int seed = atoi(argv[4]);
    if (N < 2 || N > MAXN) return 2;
    state = 88172645463325252ULL ^ ((uint64_t)(seed + 1) * 0x9E3779B97F4A7C15ULL);
    for (int i = 0; i < 20; i++) rnd();
    prepare();
    double x[MAXN], y[MAXN], cx[MAXN], cy[MAXN], bx[MAXN], by[MAXN], gx[MAXN], gy[MAXN], best = 0, start = now();
    if (limit <= 0) {
        load(argv[7], x, y);
        printf("%.4f %.4f", farm(0, x, y, N, 0, 0) * unit / 1000, farm(1, x, y, N, 0, 0) * unit / 1000);
        both(x, y, N, gx, gy); x[1] += 1e-3; double p = both(x, y, N, 0, 0); x[1] -= 2e-3; p -= both(x, y, N, 0, 0);
        printf("  gradient %.6f, difference %.6f\n", gx[1] * unit, p / 2e-3);
        return 0;
    }
    long it = 0;
    while (now() - start < limit) {
        int n = 0;
        if (argc > 7) load(argv[7], cx, cy);
        else { while (n < N) insert(cx, cy, &n, 60, 0.3); objective = energy; polish(cx, cy, 200, 1e-6); objective = both; }
        double cur = polish(cx, cy, 60, 1e-5), epoch = now(), round_time = argc > 7 ? limit : limit / 3;
        while (now() - epoch < round_time && now() - start < limit) {
            memcpy(x, cx, sizeof x); memcpy(y, cy, sizeof y);
            int k = 1 + (int)(rnd() * rnd() * 6); n = N;
            double a = 2 * M_PI * rnd(), r = R * sqrt(rnd()), px = r * cos(a), py = r * sin(a); int near = rnd() < 0.6;
            for (int z = 0; z < k; z++) {
                int c = (int)(rnd() * n);
                if (near) { double m = 1e300; for (int i = 0; i < n; i++) { double e = hypot(x[i] - px, y[i] - py) * (0.7 + 0.6 * rnd()); if (e < m) { m = e; c = i; } } }
                n--; x[c] = x[n]; y[c] = y[n];
            }
            while (n < N) insert(x, y, &n, 300, 0.05 * rnd());
            double e = polish(x, y, 25, 2e-5), T = (1 - (now() - epoch) / round_time) * cur * 5e-5;
            if (e > cur + T * log(rnd() + 1e-300)) { memcpy(cx, x, sizeof x); memcpy(cy, y, sizeof y); cur = e; }
            if (e > best && legal(x, y)) { best = e; memcpy(bx, x, sizeof x); memcpy(by, y, sizeof y); save(argv[5], bx, by); }
            it++;
        }
    }
    if (best) { memcpy(x, bx, sizeof x); memcpy(y, by, sizeof y); double e = finish(x, y); if (e > best && legal(x, y)) { best = e; memcpy(bx, x, sizeof x); memcpy(by, y, sizeof y); save(argv[5], bx, by); } }
    if (!best) return 5;
    printf("%d %d %.4f %.4f %ld\n", N, seed, farm(0, bx, by, N, 0, 0) * unit / 1000, farm(1, bx, by, N, 0, 0) * unit / 1000, it);
    return 0;
}
