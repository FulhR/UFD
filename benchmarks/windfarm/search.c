/* Wind-farm layout search: ruin and recreate plus projected L-BFGS.
 *
 * search N R ndirs seconds seed out [mode]
 *
 * Maximizes annual energy (MWh) of N turbines whose hubs lie in a disc of radius R (m) and are at
 * least two rotor diameters apart, under the IEA Wind Task 37 case study 1 wake model. ndirs = 16
 * is the official wind rose. A multiple of 16 interpolates the same rose linearly between its bins.
 * mode 0 starts from the best skewed lattice and repairs it (default), 1 repairs random starts only,
 * 2 is plain multi-start gradient ascent. Modes 1 and 2 exist as baselines.
 * The output has one "x y" line per turbine. Check it with benchmarks/windfarm.py.
 */
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#define MAXN 64
#define MAXD 720
#define MEM 12
#define PEN 300.0
static const double D = 130.0, K = 0.0324555, CT = 8.0 / 9.0;
static const double ROSE[16] = {.025, .024, .029, .036, .063, .065, .100, .122,
                                .063, .038, .039, .083, .213, .046, .032, .022};
static int N, M;
static double GAP = 2 * 130.0 + 1e-6, R, W[MAXD], C[MAXD], S[MAXD], unit;
static uint64_t state;

static double rnd(void) {
    state ^= state << 13; state ^= state >> 7; state ^= state << 17;
    return (state >> 11) * (1.0 / 9007199254740992.0);
}
static double now(void) {
    struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec + 1e-9 * t.tv_nsec;
}

/* Energy (MWh) and gradient. Only pairs with the target downwind contribute. */
static double energy(const double *x, const double *y, int n, double *gx, double *gy) {
    double total = 0;
    if (gx) { memset(gx, 0, n * sizeof *gx); memset(gy, 0, n * sizeof *gy); }
    for (int d = 0; d < M; d++) {
        double u[MAXN], v[MAXN], gu[MAXN] = {0}, gv[MAXN] = {0};
        for (int i = 0; i < n; i++) { u[i] = x[i] * C[d] + y[i] * S[d]; v[i] = y[i] * C[d] - x[i] * S[d]; }
        for (int i = 0; i < n; i++) {
            double w[MAXN], sg[MAXN], rt[MAXN], on[MAXN], sum = 0;
            #pragma GCC ivdep
            for (int j = 0; j < n; j++) {
                double a = u[i] - u[j], b = v[i] - v[j];
                on[j] = a > 0 ? 1.0 : 0.0;
                a = a > 0 ? a : 0;
                double s = K * a + D / sqrt(8.0);
                double r = sqrt(1 - CT * D * D / (8 * s * s));
                double z = b / s;
                double q = (1 - r) * exp(-0.5 * z * z) * on[j];
                w[j] = q; sg[j] = s; rt[j] = r; sum += q * q;
            }
            double loss = sqrt(sum), t = (9.8 * (1 - loss) - 4.0) / 5.8;
            if (t <= 0) continue;
            total += W[d] * t * t * t;
            if (gx && loss > 1e-14) {
                double f = W[d] * 3 * t * t * (-9.8 / 5.8) / loss, su = 0, sv = 0;
                #pragma GCC ivdep
                for (int j = 0; j < n; j++) {
                    double b = v[i] - v[j], s = sg[j], q = w[j];
                    /* d log q / ds = z^2/s - r'/(1-r), r' = CT D^2/(8 s^3 r) */
                    double dl = b * b / (s * s * s) - CT * D * D / (8 * s * s * s * rt[j] * (1 - rt[j]));
                    double du = f * q * q * dl * K, dv = -f * q * q * b / (s * s);
                    su += du; sv += dv; gu[j] -= du; gv[j] -= dv;
                }
                gu[i] += su; gv[i] += sv;
            }
        }
        if (gx) for (int i = 0; i < n; i++) { gx[i] += gu[i] * C[d] - gv[i] * S[d]; gy[i] += gu[i] * S[d] + gv[i] * C[d]; }
    }
    return total * unit;
}

/* The objective in use. search_multi.c replaces it. */
static double (*objective)(const double *, const double *, int, double *, double *) = energy;

/* Smooth penalty keeps the 2D separation; polar coordinates make the disc a simple bound. */
static double cost(const double *p, double *g, double *x, double *y) {
    int n = N; double gx[MAXN], gy[MAXN], gap = GAP, pen = 0;
    for (int i = 0; i < n; i++) { x[i] = p[i] * cos(p[n + i] / R); y[i] = p[i] * sin(p[n + i] / R); }
    double e = objective(x, y, n, gx, gy) / unit;
    for (int i = 0; i < n; i++) { gx[i] = -gx[i]; gy[i] = -gy[i]; }
    for (int i = 0; i < n; i++) for (int j = 0; j < i; j++) {
        double a = x[i] - x[j], b = y[i] - y[j], r2 = a * a + b * b;
        if (r2 < gap * gap) {
            double r = sqrt(r2) + 1e-9, h = (gap - r) / D, f = -2 * PEN * h / D / r;
            pen += PEN * h * h;
            gx[i] += f * a; gy[i] += f * b; gx[j] -= f * a; gy[j] -= f * b;
        }
    }
    for (int i = 0; i < n; i++) {
        double c = cos(p[n + i] / R), s = sin(p[n + i] / R);
        g[i] = gx[i] * c + gy[i] * s; g[n + i] = (gy[i] * c - gx[i] * s) * p[i] / R;
    }
    return pen - e;
}

static int legal(const double *x, const double *y) {
    for (int i = 0; i < N; i++) {
        if (hypot(x[i], y[i]) > R) return 0;
        for (int j = 0; j < i; j++) if (hypot(x[i] - x[j], y[i] - y[j]) < 2 * D) return 0;
    }
    return 1;
}

static double polish(double *x, double *y, int iters, double tol) {
    int n = 2 * N, k = 0, cnt = 0;
    double p[2 * MAXN], g[2 * MAXN], q[2 * MAXN], h[2 * MAXN], dir[2 * MAXN], xx[MAXN], yy[MAXN];
    static double s[MEM][2 * MAXN], t[MEM][2 * MAXN], rho[MEM];
    double top = R * (1 - 1e-12);
    for (int i = 0; i < N; i++) { p[i] = fmin(hypot(x[i], y[i]), top); p[N + i] = R * atan2(y[i], x[i]); }
    double f = cost(p, g, xx, yy);
    for (int it = 0; it < iters; it++) {
        int fixed[2 * MAXN] = {0}; double al[MEM], gn = 0;
        for (int i = 0; i < N; i++) fixed[i] = (p[i] >= top && g[i] < 0) || (p[i] <= 0 && g[i] > 0);
        for (int i = 0; i < n; i++) { dir[i] = fixed[i] ? 0 : -g[i]; gn += dir[i] * dir[i]; }
        if (gn < 1e-24) break;
        for (int a = 0; a < cnt; a++) {
            int m = (k - 1 - a + 2 * MEM) % MEM; double z = 0;
            for (int i = 0; i < n; i++) z += s[m][i] * dir[i];
            al[m] = z * rho[m];
            for (int i = 0; i < n; i++) dir[i] -= al[m] * t[m][i];
        }
        double scale = 0;
        if (cnt) { int m = (k - 1 + MEM) % MEM; double tt = 0; for (int i = 0; i < n; i++) tt += t[m][i] * t[m][i]; scale = 1 / (rho[m] * tt); }
        else scale = 0.05 * R / sqrt(gn) / 5;
        for (int i = 0; i < n; i++) dir[i] *= scale;
        for (int a = cnt - 1; a >= 0; a--) {
            int m = (k - 1 - a + 2 * MEM) % MEM; double z = 0;
            for (int i = 0; i < n; i++) z += t[m][i] * dir[i];
            z = z * rho[m];
            for (int i = 0; i < n; i++) dir[i] += (al[m] - z) * s[m][i];
        }
        double slope = 0, big = 0;
        for (int i = 0; i < n; i++) { if (fixed[i]) dir[i] = 0; slope += dir[i] * g[i]; big = fmax(big, fabs(dir[i])); }
        if (slope >= 0) { if (!cnt) break; cnt = 0; continue; }
        double step = big > 0.15 * R ? 0.15 * R / big : 1, fn = 0; int ok = 0;
        for (int ls = 0; ls < 12; ls++, step *= 0.3) {
            double pred = 0;
            for (int i = 0; i < n; i++) { q[i] = p[i] + step * dir[i]; if (i < N) q[i] = fmin(fmax(q[i], 0), top); pred += (q[i] - p[i]) * g[i]; }
            fn = cost(q, h, xx, yy);
            if (fn <= f + 1e-4 * pred && pred < 0) { ok = 1; break; }
        }
        if (!ok) { if (!cnt) break; cnt = 0; continue; }
        double sy = 0;
        for (int i = 0; i < n; i++) { s[k][i] = q[i] - p[i]; t[k][i] = h[i] - g[i]; if (fixed[i]) s[k][i] = t[k][i] = 0; sy += s[k][i] * t[k][i]; }
        if (sy > 1e-14) { rho[k] = 1 / sy; k = (k + 1) % MEM; if (cnt < MEM) cnt++; }
        double drop = f - fn;
        memcpy(p, q, sizeof p); memcpy(g, h, sizeof g); f = fn;
        if (drop < tol) break;
    }
    cost(p, g, x, y);
    return objective(x, y, N, 0, 0);
}

/* Converge, widening the penalized gap until the true separation holds. */
static double finish(double *x, double *y) {
    double e = polish(x, y, 400, 1e-12);
    for (int t = 0; t < 30 && !legal(x, y); t++) {
        double m = 1e300;
        for (int i = 0; i < N; i++) for (int j = 0; j < i; j++) m = fmin(m, hypot(x[i] - x[j], y[i] - y[j]));
        GAP += fmax(0, 2 * D - m) * 1.1 + 1e-6; e = polish(x, y, 200, 1e-12);
    }
    GAP = 2 * D + 1e-6;
    return e;
}

/* Place one more turbine at the best of many random points, scored exactly. */
static void insert(double *x, double *y, int *n, int tries, double noise) {
    static double u[MAXD][MAXN], v[MAXD][MAXN], sq[MAXD][MAXN], pw[MAXD][MAXN];
    for (int d = 0; d < M; d++) for (int i = 0; i < *n; i++) { u[d][i] = x[i] * C[d] + y[i] * S[d]; v[d][i] = y[i] * C[d] - x[i] * S[d]; }
    for (int d = 0; d < M; d++) for (int i = 0; i < *n; i++) {
        double sum = 0;
        for (int j = 0; j < *n; j++) { double a = u[d][i] - u[d][j], b = v[d][i] - v[d][j]; if (a > 0) { double s = K * a + D / sqrt(8.0), q = (1 - sqrt(1 - CT * D * D / (8 * s * s))) * exp(-0.5 * b * b / (s * s)); sum += q * q; } }
        sq[d][i] = sum; double t = (9.8 * (1 - sqrt(sum)) - 4) / 5.8; pw[d][i] = t > 0 ? t * t * t : 0;
    }
    double best = -1e300, bx = 0, by = 0;
    for (int c = 0; c < tries; c++) {
        double r = rnd() < 0.35 ? R : R * sqrt(rnd()), a = 2 * M_PI * rnd(), px = r * cos(a) * (1 - 1e-12), py = r * sin(a) * (1 - 1e-12), sc = 0;
        int bad = 0;
        for (int i = 0; i < *n; i++) if (hypot(px - x[i], py - y[i]) < 2 * D) bad = 1;
        if (bad) continue;
        for (int d = 0; d < M; d++) {
            double pu = px * C[d] + py * S[d], pv = py * C[d] - px * S[d], own = 0, gain = 0;
            #pragma GCC ivdep
            for (int i = 0; i < *n; i++) {
                double e = u[d][i] - pu, b = v[d][i] - pv, s = K * fabs(e) + D / sqrt(8.0);
                double q = (1 - sqrt(1 - CT * D * D / (8 * s * s))) * exp(-0.5 * b * b / (s * s)); q *= q;
                double t = (9.8 * (1 - sqrt(sq[d][i] + q)) - 4) / 5.8; t = t > 0 ? t * t * t : 0;
                own += e < 0 ? q : 0; gain += e > 0 ? t - pw[d][i] : 0;
            }
            double t = (9.8 * (1 - sqrt(own)) - 4) / 5.8;
            sc += W[d] * (gain + (t > 0 ? t * t * t : 0));
        }
        sc += noise * rnd();
        if (sc > best) { best = sc; bx = px; by = py; }
    }
    if (best == -1e300) { double a = 2 * M_PI * rnd(), r = R * sqrt(rnd()); bx = r * cos(a); by = r * sin(a); }
    x[*n] = bx; y[*n] = by; ++*n;
}

/* Fill the disc with a skewed lattice: angle, aspect, shear, density and offset. */
static int lattice(const double *q, double *x, double *y) {
    double area = M_PI * R * R / N * q[3], a = sqrt(area * exp(q[1])), h = area / a, c = cos(q[0]), s = sin(q[0]);
    double px[4 * MAXN], py[4 * MAXN], pr[4 * MAXN]; int n = 0, big = (int)(2 * R / fmin(a, h)) + 3;
    for (int j = -big; j <= big; j++) {
        double v = (j + q[5]) * h; if (fabs(v) > R) continue;
        double shift = (j + q[5]) * q[2]; shift -= floor(shift);
        for (int i = -big; i <= big; i++) {
            double u = (i + shift + q[4]) * a, r = hypot(u, v);
            if (r <= R * 1.03 && n < 4 * MAXN) { double f = fmin(1, R * (1 - 1e-12) / r); px[n] = f * (u * c - v * s); py[n] = f * (u * s + v * c); pr[n++] = r; }
        }
    }
    while (n > N) { int k = 0; for (int i = 1; i < n; i++) if (pr[i] > pr[k]) k = i; n--; px[k] = px[n]; py[k] = py[n]; pr[k] = pr[n]; }
    memcpy(x, px, n * sizeof *x); memcpy(y, py, n * sizeof *y);
    return n;
}

static void crystal(double *x, double *y) {
    double q[6], b[6], f = -1;
    for (int t = 0; t < 1200; t++) {
        double w = t < 400 ? 0 : pow(0.995, t - 400);
        if (t < 400) { q[0] = M_PI * rnd(); q[1] = 1.4 * (rnd() - 0.5); q[2] = rnd(); q[3] = 0.85 + 0.35 * rnd(); q[4] = rnd(); q[5] = rnd(); }
        else { memcpy(q, b, sizeof q); for (int i = 0; i < 6; i++) if (rnd() < 0.5) q[i] += 0.1 * w * (rnd() - 0.5); }
        int n = lattice(q, x, y);
        if (n < N - 3) continue;
        double e = energy(x, y, n, 0, 0) + (N - n) * unit * 0.45;
        if (e > f) { f = e; memcpy(b, q, sizeof b); }
    }
    int n = lattice(b, x, y);
    while (n < N) insert(x, y, &n, 400, 0);
}

static void save(const char *path, const double *x, const double *y) {
    FILE *f = fopen(path, "w"); if (!f) { perror(path); exit(1); }
    for (int i = 0; i < N; i++) fprintf(f, "%.17g %.17g\n", x[i], y[i]);
    fclose(f);
}

int main(int argc, char **argv) {
    if (argc < 7) { fprintf(stderr, "usage: search N R ndirs seconds seed out [mode]\n"); return 2; }
    N = atoi(argv[1]); R = atof(argv[2]); M = atoi(argv[3]);
    double limit = atof(argv[4]); int seed = atoi(argv[5]);
    if (N < 1 || N > MAXN || M < 16 || M > MAXD || M % 16) return 2;
    state = 88172645463325252ULL ^ ((uint64_t)(seed + 1) * 0x9E3779B97F4A7C15ULL);
    for (int i = 0; i < 20; i++) rnd();
    double ws = 0; int f = M / 16;
    for (int d = 0; d < M; d++) {
        double a = 2 * M_PI * d / M, t = (d % f) / (double)f;   /* wind from angle a, clockwise from north */
        W[d] = ((1 - t) * ROSE[d / f] + t * ROSE[(d / f + 1) % 16]) / f; ws += W[d];
        C[d] = -sin(a); S[d] = -cos(a);
    }
    if (fabs(ws - 1) > 1e-9) return 3;
    unit = 8760 * 3.35;
    double x[MAXN], y[MAXN], cx[MAXN], cy[MAXN], bx[MAXN], by[MAXN], best = 0, cur = 0, start = now(), epoch = start;
    int tries = N <= 16 ? 400 : N <= 36 ? 500 : 600; long it = 0, rounds = 0;
    int mode = argc > 7 ? atoi(argv[7]) : 0; double round_time = mode == 2 ? 0 : 0.1 * N * M / 16;
    while (now() - start < limit) {
        if (cur == 0) {
            int n = 0;
            if (!mode && rounds % (M == 16 ? 4 : 3) != (M == 16 ? 3 : 1)) crystal(cx, cy);
            else while (n < N) insert(cx, cy, &n, 60, mode == 2 ? 1e9 : 0.3);
            cur = polish(cx, cy, 300, 1e-7); rounds++; epoch = now();
            if (cur > best && legal(cx, cy)) { best = cur; memcpy(bx, cx, sizeof x); memcpy(by, cy, sizeof y); }
        }
        if (mode == 2) { cur = finish(cx, cy); if (cur > best && legal(cx, cy)) { best = cur; memcpy(bx, cx, sizeof x); memcpy(by, cy, sizeof y); } cur = 0; it++; continue; }
        memcpy(x, cx, sizeof x); memcpy(y, cy, sizeof y);
        int k = 1 + (int)(rnd() * rnd() * (N < 20 ? 5 : 9)), n = N, near = (int)(rnd() * 3);
        double ax = 0, ay = 0;
        if (near) { double a = 2 * M_PI * rnd(), r = R * sqrt(rnd()); ax = r * cos(a); ay = r * sin(a); }
        for (int z = 0; z < k; z++) {
            int c = (int)(rnd() * n);
            if (near) { double m = 1e300; for (int i = 0; i < n; i++) { double e = hypot(x[i] - ax, y[i] - ay) * (0.7 + 0.6 * rnd()); if (e < m) { m = e; c = i; } } }
            n--; x[c] = x[n]; y[c] = y[n];
        }
        double noise = rnd() < 0.5 ? 0 : 0.03 * rnd();
        while (n < N) insert(x, y, &n, tries, noise);
        double e = polish(x, y, 40, 3e-4);
        /* Threshold falls linearly inside each round, then a new round starts. */
        double phase = fmin(1, (now() - epoch) / round_time), T = (1 - phase) * cur * 2.5e-4;
        if (e > cur - T * -log(rnd() + 1e-300) * 0.5) { memcpy(cx, x, sizeof x); memcpy(cy, y, sizeof y); cur = e; }
        it++;
        if (now() - epoch > round_time) { cur = finish(cx, cy); if (cur > best && legal(cx, cy)) { best = cur; memcpy(bx, cx, sizeof x); memcpy(by, cy, sizeof y); save(argv[6], bx, by); } fprintf(stderr, "seed %d round %ld end %.3f best %.4f\n", seed, rounds, cur, best); cur = 0; continue; }
        if (e > best - 0.0001 * best) {
            if (e > best - 0.00002 * best) e = finish(x, y);
            if (e > best + 1e-7 && legal(x, y)) { best = e; memcpy(bx, x, sizeof x); memcpy(by, y, sizeof y); memcpy(cx, x, sizeof x); memcpy(cy, y, sizeof y); cur = e; save(argv[6], bx, by); }
        }
    }
    if (!best) { fprintf(stderr, "no legal layout found\n"); return 5; }
    save(argv[6], bx, by);
    printf("%d %d %.6f %ld\n", N, seed, best, it);
    return 0;
}
