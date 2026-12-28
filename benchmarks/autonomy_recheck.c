/* Second referee of AUTONOMY.md: scores and searches written again in C. It shares no code with the tool. See autonomy_recheck.py */
#include <complex.h>
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#define PI 3.14159265358979323846
#define MOST 6
#define WIDE 3
#define DIM 18
#define BAD INFINITY
enum { COATING, TRANSFORMER, REACTOR, COLUMN, DAMPERS, ACHROMAT, TARIFF, ORBITS, CRYOGENICS, SLIDE, WAREHOUSES, QUADRATURE, COILS, ANTENNAS };
typedef double Part[WIDE];

static double sq(double x) { return x * x; }

static int by_first(const void *a, const void *b) {
    const double *x = a, *y = b;
    return x[0] < y[0] ? -1 : x[0] > y[0] ? 1 : x[1] < y[1] ? -1 : x[1] > y[1];
}

/* The score of a design. If it is not allowed, -inf, or in cryogenics a negative number that grows with what is wrong, so that a search can come back */
double score(int problem, int m, const int *kind, Part *v, const double *P, int mesh) {
    double r = -INFINITY;
    if (problem == COATING) {
        double glass = P[0], band = P[1], total = 0;
        int n = 6 * mesh;
        for (int i = 0; i <= n; i++) {
            double wave = 1 + band * (2.0 * i / n - 1);
            double complex y = 1, z = glass; /* fields at the glass, carried to the front */
            for (int k = m - 1; k >= 0; k--) {
                double x = 2 * PI * v[k][1] * wave, p = cos(x), q = sin(x);
                double complex a = p * y + I * q / v[k][0] * z, b = I * v[k][0] * q * y + p * z;
                y = a, z = b;
            }
            total += sq(cabs((y - z) / (y + z)));
        }
        r = 1 / (total / (n + 1) + 1e-3);
    } else if (problem == TRANSFORMER) {
        double load = P[0], band = P[1], worst = 0;
        int n = 6 * mesh;
        for (int i = 0; i <= n; i++) {
            double wave = 1 + band * (2.0 * i / n - 1);
            double complex volt = load, amp = 1; /* voltage and current, not impedance */
            for (int k = 0; k < m; k++) {
                double x = 2 * PI * v[k][1] * wave, p = cos(x), q = sin(x), own = v[k][0];
                double complex a = p * volt + I * own * q * amp, b = p * amp + I * q / own * volt;
                volt = a, amp = b;
            }
            worst = fmax(worst, cabs((volt - amp) / (volt + amp)));
        }
        r = 1 / (worst + 0.01);
    } else if (problem == REACTOR) {
        double seed = P[0], total = P[1], whole = 0, x = 0;
        for (int k = 0; k < m; k++) whole += v[k][0];
        for (int k = 0; k < m; k++) {
            double t = total * v[k][0] / whole;
            if (kind[k] == 1) {
                double g = (seed + x) / (1 - x) * exp((1 + seed) * t);
                x = (g - seed) / (1 + g);
            } else {
                double b = 1 - t * (1 - seed);
                x = (-b + sqrt(b * b + 4 * t * (x + t * seed))) / (2 * t);
            }
        }
        r = 1 / (1 - x);
    } else if (problem == COLUMN) {
        double power = P[0], top = P[1], whole = 0, volume = 0;
        for (int k = 0; k < m; k++) whole += v[k][0], volume += v[k][0] * v[k][1];
        volume /= whole;
        double len[MOST], root[MOST];
        for (int k = 0; k < m; k++) len[k] = v[k][0] / whole, root[k] = pow(v[k][1] / volume, -power / 2); /* 1 / sqrt(stiffness) */
        /* The load where the shape turns by a right angle. Secant steps that never lose the root */
        double low = 0, high = sqrt(40), below = -PI / 2, above = 0;
        for (int i = -1, side = 0; i < 100 && high - low > 1e-13 * high; i++) {
            double s = i < 0 ? high : low - below * (high - low) / (above - below);
            double phase = atan(s * root[0] * top);
            for (int k = 0; k < m; k++) {
                if (k) { double turns = floor((phase + PI) / (2 * PI)); phase = atan2(sin(phase) * root[k] / root[k - 1], cos(phase)) + 2 * PI * turns; }
                phase += s * root[k] * len[k];
            }
            phase -= PI / 2;
            if (i < 0) { if (phase < 0) { low = high; break; } above = phase; continue; }
            if (phase < 0) { low = s, below = phase; if (side < 0) above /= 2; side = -1; }
            else { high = s, above = phase; if (side > 0) below /= 2; side = 1; }
            if (fabs(phase) < 1e-14) { low = s; break; }
        }
        r = low * low;
    } else if (problem == DAMPERS) {
        double mass = P[0], whole = 0, least = INFINITY;
        int n = 40 * mesh;
        for (int k = 0; k < m; k++) whole += v[k][0];
        for (int i = 0; i <= n; i++) {
            double w = 0.7 + 0.6 * i / n, w2 = w * w, re = 1 - w2, im = 0;
            for (int k = 0; k < m; k++) {
                double a = sq(v[k][1]), b = 2 * v[k][2] * v[k][1] * w, c = a - w2, d = c * c + b * b, f = w2 * mass * v[k][0] / whole;
                re -= f * (a * c + b * b) / d;
                im -= f * (b * c - a * b) / d;
            }
            least = fmin(least, re * re + im * im);
        }
        r = sqrt(least);
    } else if (problem == ACHROMAT) {
        double crown = P[0], flint = P[1], weight = P[2], whole = 0, colour = 0, strong = 0;
        for (int k = 0; k < m; k++) whole += v[k][0];
        if (fabs(whole) < 0.05) return -INFINITY;
        for (int k = 0; k < m; k++) colour += v[k][0] / whole / (flint + (crown - flint) * v[k][1]), strong += sq(v[k][0] / whole);
        r = 1 / (crown * fabs(colour) + weight * strong);
    } else if (problem == TARIFF) {
        double cost = P[0], low = P[1], money = 0;
        int n = 30 * mesh;
        for (int i = 0; i < n; i++) {
            double want = low + (1 - low) * (i + 0.5) / n, best = -1e-12, pay = 0;
            for (int k = 0; k < m; k++) {
                double units = fmax(0, want - v[k][1]), gain = units * units / 2 - v[k][0];
                if (gain > best) best = gain, pay = units > 0 ? v[k][0] + (v[k][1] - cost) * units : 0;
            }
            money += pay;
        }
        r = money / n;
    } else if (problem == ORBITS) {
        double ratio = P[0], speed = 1, at = 1, total = 0;
        for (int k = 0; k <= m; k++) {
            double to = k < m ? exp(v[k][0]) : ratio;
            total += fabs(sqrt(2 / at - 2 / (at + to)) - speed);
            speed = sqrt(2 / to - 2 / (at + to)), at = to;
        }
        r = 1 / (total + fabs(sqrt(1 / at) - speed));
    } else if (problem == CRYOGENICS) {
        double cold = P[0], loss = P[1], growth = 1 + P[2], rows[MOST + 1][2], place = 0, warm = cold, before = 0, work = 0, wrong = 0;
        double span = pow(300, growth) - pow(cold, growth);
        for (int k = 0; k < m; k++) rows[k][0] = v[k][0], rows[k][1] = cold * pow(300 / cold, v[k][1]);
        qsort(rows, m, sizeof rows[0], by_first);
        rows[m][0] = 1, rows[m][1] = 300;
        for (int k = 0; k <= m; k++) {
            double gap = rows[k][0] - place;
            if (gap < 1e-3) wrong += 1e-3 - gap, gap = 1e-3;
            if (rows[k][1] < warm) wrong += log(warm / rows[k][1]);
            double heat = (pow(rows[k][1], growth) - pow(warm, growth)) / span / gap;
            if (heat < before - 1e-12) wrong += (before - heat) / (1 + fabs(before));
            work += (heat - before) * (300 / warm - 1);
            before = heat, place = rows[k][0], warm = rows[k][1];
        }
        if (wrong > 0) return -1 - wrong;
        r = 1 / (work / (300 / cold - 1) + loss * m);
    } else if (problem == SLIDE) {
        double rows[MOST + 1][2], x = 0, y = 0, time = 0, speed = 0;
        for (int k = 0; k < m; k++) rows[k][0] = v[k][0], rows[k][1] = v[k][1];
        qsort(rows, m, sizeof rows[0], by_first);
        rows[m][0] = rows[m][1] = 1;
        for (int k = 0; k <= m; k++) {
            double now = sqrt(2 * rows[k][1]);
            if (speed + now <= 0) return -INFINITY;
            time += 2 * hypot((rows[k][0] - x) * P[0], rows[k][1] - y) / (speed + now);
            x = rows[k][0], y = rows[k][1], speed = now;
        }
        r = 1 / time;
    } else if (problem == WAREHOUSES) {
        double fixed = P[0], wide = P[1], total = 0;
        int n = 6 * mesh;
        for (int i = 0; i < n; i++)
            for (int j = 0; j < n; j++) {
                double x = wide * (i + 0.5) / n, y = (j + 0.5) / n, least = INFINITY;
                for (int k = 0; k < m; k++) least = fmin(least, sq(x - v[k][0] * wide) + sq(y - v[k][1]));
                total += sqrt(least);
            }
        r = 1 / (total / (n * n) + fixed * m);
    } else if (problem == QUADRATURE) { /* P: six pairs of frequency and phase */
        double whole = 0, worst = 0;
        for (int k = 0; k < m; k++) whole += v[k][1];
        for (int i = 0; i < 6; i++) {
            double w = P[2 * i], a = P[2 * i + 1], sum = 0;
            for (int k = 0; k < m; k++) sum += v[k][1] * cos(w * v[k][0] + a);
            worst = fmax(worst, fabs(sum / whole - (sin(w + a) - sin(a)) / w));
        }
        r = 1 / (worst + 1e-3);
    } else if (problem == COILS) {
        double worst = 0, middle = 0;
        int n = 6 * mesh;
        for (int k = 0; k < m; k++) middle += v[k][2] * sq(v[k][0]) / pow(sq(v[k][0]) + sq(v[k][1]), 1.5);
        if (fabs(middle) < 0.05) return -INFINITY;
        for (int i = -n; i <= n; i++) {
            double z = P[0] * i / n, field = 0;
            if (!i) continue;
            for (int k = 0; k < m; k++) { double s = sq(v[k][0]) + sq(z - v[k][1]); field += v[k][2] * sq(v[k][0]) / (s * sqrt(s)); }
            worst = fmax(worst, fabs(field / middle - 1));
        }
        r = -log10(worst + 1e-9);
    } else if (problem == ANTENNAS) {
        int pairs = (int)P[0], n = 60 * mesh;
        if (m != pairs) return -INFINITY;
        double first = P[1] / (pairs * 1.2), worst = 0;
        for (int i = 0; i <= n; i++) {
            double u = first + (1 - first) * i / n, x = 0, total = 0;
            for (int k = 0; k < m; k++) x += k ? v[k][0] : v[k][0] / 2, total += cos(2 * PI * x * u);
            worst = fmax(worst, fabs(total / m));
        }
        r = 1 / worst;
    }
    return isfinite(r) ? r : -INFINITY;
}

/* A family: for each number of each part, 0 is a fixed value, +i and -i are free number i-1 or its mirror image */
typedef struct {
    int problem, m, n, mesh;
    int kind[MOST], role[MOST][WIDE], width[MOST];
    double value[MOST][WIDE], low[MOST][WIDE], high[MOST][WIDE];
    const double *P;
    long used;
} Task;

static double cost(Task *t, const double *u) {
    Part v[MOST];
    for (int k = 0; k < t->m; k++)
        for (int j = 0; j < t->width[k]; j++) {
            int s = t->role[k][j];
            double x = s == 0 ? t->value[k][j] : s > 0 ? u[s - 1] : 1 - u[-s - 1];
            v[k][j] = t->low[k][j] + (t->high[k][j] - t->low[k][j]) * x;
        }
    t->used++;
    return -score(t->problem, t->m, t->kind, v, t->P, t->mesh);
}

typedef struct { uint64_t s; } Rng;
static double uniform(Rng *r) {
    uint64_t z = (r->s += 0x9E3779B97F4A7C15ull);
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ull, z = (z ^ (z >> 27)) * 0x94D049BB133111EBull;
    return ((z ^ (z >> 31)) >> 11) * 0x1.0p-53;
}
static double normal(Rng *r) { return sqrt(-2 * log(1 - uniform(r))) * cos(2 * PI * uniform(r)); }
static double clip(double x) { return x < 0 ? 0 : x > 1 ? 1 : x; }

/* Nelder and Mead's simplex inside the unit box, started again with a new simplex until it stops improving */
static double simplex(Task *t, double *u, double value, double step, long budget) {
    int n = t->n;
    long end = t->used + budget;
    double p[DIM + 1][DIM], f[DIM + 1];
    if (!n) return value;
    for (int round = 0; round < 40 && t->used < end; round++) {
        double start = value;
        memcpy(p[0], u, n * sizeof(double)), f[0] = value;
        for (int i = 1; i <= n; i++) {
            memcpy(p[i], u, n * sizeof(double));
            double d = round % 2 ? -step : step;
            if (p[i][i - 1] + d > 1 || p[i][i - 1] + d < 0) d = -d;
            p[i][i - 1] = clip(p[i][i - 1] + d), f[i] = cost(t, p[i]);
        }
        while (t->used < end) {
            int best = 0, worst = 0, second = 0;
            for (int i = 1; i <= n; i++) { if (f[i] < f[best]) best = i; if (f[i] > f[worst]) worst = i; }
            second = best;
            for (int i = 0; i <= n; i++) if (i != worst && f[i] > f[second]) second = i;
            double size = 0;
            for (int i = 0; i <= n; i++) for (int j = 0; j < n; j++) size = fmax(size, fabs(p[i][j] - p[best][j]));
            if (size < 1e-10 || f[worst] - f[best] <= 1e-14 * fabs(f[best])) break;
            double c[DIM] = {0}, x[DIM], y[DIM], fx, fy;
            for (int i = 0; i <= n; i++) if (i != worst) for (int j = 0; j < n; j++) c[j] += p[i][j] / n;
            for (int j = 0; j < n; j++) x[j] = clip(2 * c[j] - p[worst][j]);
            fx = cost(t, x);
            if (fx < f[best]) {
                for (int j = 0; j < n; j++) y[j] = clip(c[j] + 2 * (c[j] - p[worst][j]));
                fy = cost(t, y);
                if (fy < fx) memcpy(x, y, sizeof x), fx = fy;
            } else if (fx >= f[second]) {
                for (int j = 0; j < n; j++) y[j] = c[j] + 0.5 * ((fx < f[worst] ? x[j] : p[worst][j]) - c[j]);
                fy = cost(t, y);
                if (fy < fmin(fx, f[worst])) memcpy(x, y, sizeof x), fx = fy;
                else {
                    for (int i = 0; i <= n; i++) if (i != best) {
                        for (int j = 0; j < n; j++) p[i][j] = 0.5 * (p[i][j] + p[best][j]);
                        f[i] = cost(t, p[i]);
                    }
                    continue;
                }
            }
            memcpy(p[worst], x, n * sizeof(double)), f[worst] = fx;
        }
        for (int i = 0; i <= n; i++) if (f[i] < value) value = f[i], memcpy(u, p[i], n * sizeof(double));
        step *= 0.4;
        if (round > 3 && start - value <= 1e-9 * fabs(value)) break;
    }
    return value;
}

/* Evolution with covariance adaptation (Hansen), from a point */
static double evolve(Task *t, double *u, double value, double sigma, long budget, Rng *rng) {
    int n = t->n, lambda = 8 + (int)(3 * log(n)), mu = lambda / 2;
    long end = t->used + budget;
    double w[64], sum = 0, sum2 = 0, C[DIM][DIM] = {{0}}, B[DIM][DIM], D[DIM], mean[DIM], pc[DIM] = {0}, ps[DIM] = {0}, x[64][DIM], y[64][DIM], f[64];
    for (int i = 0; i < mu; i++) w[i] = log(mu + 0.5) - log(i + 1), sum += w[i];
    for (int i = 0; i < mu; i++) w[i] /= sum, sum2 += w[i] * w[i];
    double mueff = 1 / sum2, cc = (4 + mueff / n) / (n + 4 + 2 * mueff / n), cs = (mueff + 2) / (n + mueff + 5), c1 = 2 / (sq(n + 1.3) + mueff);
    double cmu = fmin(1 - c1, 2 * (mueff - 2 + 1 / mueff) / (sq(n + 2) + mueff)), damp = 1 + 2 * fmax(0, sqrt((mueff - 1) / (n + 1)) - 1) + cs;
    double chi = sqrt(n) * (1 - 1.0 / (4 * n) + 1.0 / (21.0 * n * n)), start = sigma;
    for (int i = 0; i < n; i++) C[i][i] = 1, mean[i] = u[i];
    for (int g = 0; t->used < end; g++) {
        double A[DIM][DIM]; /* Jacobi's method for the axes */
        memcpy(A, C, sizeof A);
        for (int i = 0; i < n; i++) for (int j = 0; j < n; j++) B[i][j] = i == j;
        for (int sweep = 0; sweep < 12; sweep++) {
            double off = 0, all = 0;
            for (int i = 0; i < n; i++) for (int j = 0; j < n; j++) *(i == j ? &all : &off) += sq(A[i][j]);
            if (off < 1e-22 * all) break;
            for (int p = 0; p < n; p++) for (int q = p + 1; q < n; q++) {
                if (fabs(A[p][q]) < 1e-300) continue;
                double th = (A[q][q] - A[p][p]) / (2 * A[p][q]), tn = (th >= 0 ? 1 : -1) / (fabs(th) + sqrt(th * th + 1)), c = 1 / sqrt(tn * tn + 1), s = tn * c;
                for (int k = 0; k < n; k++) { double a = A[k][p], b = A[k][q]; A[k][p] = c * a - s * b, A[k][q] = s * a + c * b; }
                for (int k = 0; k < n; k++) { double a = A[p][k], b = A[q][k]; A[p][k] = c * a - s * b, A[q][k] = s * a + c * b; }
                for (int k = 0; k < n; k++) { double a = B[k][p], b = B[k][q]; B[k][p] = c * a - s * b, B[k][q] = s * a + c * b; }
            }
        }
        double top = 0, least = INFINITY;
        for (int i = 0; i < n; i++) D[i] = sqrt(fmax(A[i][i], 1e-300)), top = fmax(top, D[i]), least = fmin(least, D[i]);
        if (sigma * top < 1e-9 || sigma > 1e3 * start || top > 1e8 * least) break;
        for (int k = 0; k < lambda; k++) {
            double z[DIM], out = 0;
            for (int i = 0; i < n; i++) z[i] = D[i] * normal(rng);
            for (int i = 0; i < n; i++) { y[k][i] = 0; for (int j = 0; j < n; j++) y[k][i] += B[i][j] * z[j]; }
            double inside[DIM];
            for (int i = 0; i < n; i++) x[k][i] = mean[i] + sigma * y[k][i], inside[i] = clip(x[k][i]), out += sq(x[k][i] - inside[i]);
            f[k] = cost(t, inside);
            if (f[k] < value) value = f[k], memcpy(u, inside, n * sizeof(double));
            f[k] = isfinite(f[k]) ? f[k] + out * (1 + fabs(value)) : 1e300 * (1 + out);
        }
        int order[64];
        for (int i = 0; i < lambda; i++) { int j = i; while (j && f[order[j - 1]] > f[i]) order[j] = order[j - 1], j--; order[j] = i; }
        double step[DIM] = {0}, white[DIM] = {0}, norm = 0;
        for (int i = 0; i < mu; i++) for (int j = 0; j < n; j++) step[j] += w[i] * y[order[i]][j];
        for (int j = 0; j < n; j++) mean[j] += sigma * step[j];
        for (int i = 0; i < n; i++) { double a = 0; for (int j = 0; j < n; j++) a += B[j][i] * step[j]; for (int j = 0; j < n; j++) white[j] += B[j][i] * a / D[i]; }
        for (int j = 0; j < n; j++) ps[j] = (1 - cs) * ps[j] + sqrt(cs * (2 - cs) * mueff) * white[j], norm += sq(ps[j]);
        norm = sqrt(norm);
        int h = norm / sqrt(1 - pow(1 - cs, 2 * (g + 1))) / chi < 1.4 + 2.0 / (n + 1);
        for (int j = 0; j < n; j++) pc[j] = (1 - cc) * pc[j] + h * sqrt(cc * (2 - cc) * mueff) * step[j];
        for (int i = 0; i < n; i++) for (int j = 0; j < n; j++) {
            double rank = 0;
            for (int k = 0; k < mu; k++) rank += w[k] * y[order[k]][i] * y[order[k]][j];
            C[i][j] = (1 - c1 - cmu) * C[i][j] + c1 * (pc[i] * pc[j] + (1 - h) * cc * (2 - cc) * C[i][j]) + cmu * rank;
        }
        sigma *= exp(fmin(1, cs / damp * (norm / chi - 1)));
    }
    return value;
}

/* Fit many families. roles: MOST*WIDE per family, values: fixed values in units of the bounds, u: DIM per family, start and result.
   `given` says that u holds a start. samples random points, the best `starts` of them and the given one are improved. */
void fit(int problem, const double *P, int mesh, int count, const int *ms, const int *kinds, const int *widths, const int *roles, const double *values,
         const double *lows, const double *highs, const int *ns, int samples, int starts, long simplex_budget, long evolve_budget, uint64_t seed, int given, double *u, double *out) {
    for (int c = 0; c < count; c++) {
        Task t = {.problem = problem, .m = ms[c], .n = ns[c], .mesh = mesh, .P = P};
        for (int k = 0; k < t.m; k++) {
            t.kind[k] = kinds[c * MOST + k], t.width[k] = widths[t.kind[k]];
            for (int j = 0; j < t.width[k]; j++)
                t.role[k][j] = roles[(c * MOST + k) * WIDE + j], t.value[k][j] = values[(c * MOST + k) * WIDE + j],
                t.low[k][j] = lows[t.kind[k] * WIDE + j], t.high[k][j] = highs[t.kind[k] * WIDE + j];
        }
        Rng rng = {seed * 1000003ull + c * 7919ull};
        int n = t.n, keep = starts + 1 > 64 ? 64 : starts + 1;
        double best[64][DIM], f[64], *own = u + c * DIM;
        for (int i = 0; i < keep; i++) f[i] = INFINITY;
        if (n == 0) { out[c] = -cost(&t, own); continue; }
        for (int s = 0; s < samples * n; s++) {
            double x[DIM], v;
            for (int j = 0; j < n; j++) x[j] = uniform(&rng);
            v = cost(&t, x);
            int i = starts - 1;
            if (i < 0 || !(v < f[i])) continue;
            while (i && f[i - 1] > v) f[i] = f[i - 1], memcpy(best[i], best[i - 1], sizeof x), i--;
            f[i] = v, memcpy(best[i], x, sizeof x);
        }
        if (given) memcpy(best[starts], own, n * sizeof(double)), f[starts] = cost(&t, own);
        double value = INFINITY;
        for (int i = 0; i < keep; i++) {
            if (!isfinite(f[i])) continue;
            if (evolve_budget && n > 1) f[i] = evolve(&t, best[i], f[i], i == starts ? 0.05 : 0.25, evolve_budget, &rng);
            f[i] = simplex(&t, best[i], f[i], 0.1, simplex_budget * n);
            if (f[i] < value) value = f[i], memcpy(own, best[i], n * sizeof(double));
        }
        out[c] = -value;
    }
}

/* ------------------------------------------------------------ sampling: every plan with whole numbers is tried */

static double chance[2][201][18]; /* Poisson's law for each rate, size and count of defects */

static int classes(const int *x, int m, int mirror) { /* numbers that are neither equal nor mirror images */
    int n = 0;
    for (int i = 0; i < m; i++) {
        int seen = 0;
        for (int j = 0; j < i; j++) seen |= x[i] == x[j] || x[i] == mirror - x[j];
        n += !seen;
    }
    return n;
}

typedef struct { double f[2], live[2][18]; int s[3], a[3], g[3]; } Plan;
typedef struct { double best, simple, bound; int design[10], rival[10]; int numbers; } Found;

static double penalty(double yes, double no) { return 1 + 20 * fmax(0, 0.95 - yes) + 20 * fmax(0, no - 0.10); }

static void finish(Found *f, const Plan *p, int m, double pieces) {
    int gaps = 0, g[3] = {0}, ids;
    for (int i = 0; i < m - 1; i++) if (p->g[i] != 1 && p->g[i] != 8) g[gaps++] = p->g[i];
    ids = classes(p->s, m, 205) + classes(p->a, m, 8) + classes(g, gaps, 9);
    double *best[2] = {&f->best, &f->simple};
    int *where[2] = {f->design, f->rival};
    for (int k = 0; k < 2; k++) if ((k == 0 || ids <= f->numbers) && pieces < *best[k]) {
        *best[k] = pieces, where[k][0] = m;
        for (int i = 0; i < m; i++) where[k][1 + 3 * i] = p->s[i], where[k][2 + 3 * i] = p->a[i], where[k][3 + 3 * i] = i < m - 1 ? p->g[i] : 1;
    }
    f->bound = f->simple;
}

/* before: accepted so far for each rate, `lost`: rejected good lots so far, pieces so far for good lots */
static void deeper(Found *f, Plan *p, int i, const double live[2][18], const double *accepted, double lost, double pieces) {
    double alive = 0;
    for (int h = 0; h < 18; h++) alive += live[0][h];
    for (int s = 5; s <= 200; s++) {
        double now = pieces + s * alive;
        if (now * penalty(1 - lost, accepted[1]) >= f->bound) break;
        p->s[i] = s;
        for (int a = 0; a <= 8; a++) {
            p->a[i] = a;
            double yes[2] = {accepted[0], accepted[1]};
            for (int r = 0; r < 2; r++) for (int h = 0; h <= a; h++) for (int k = 0; h + k <= a; k++) yes[r] += live[r][h] * chance[r][s][k];
            double value = now * penalty(yes[0], yes[1]);
            if (value < f->bound) finish(f, p, i + 1, value); /* this sample is the last one */
            if (i == 2 || now * penalty(1 - lost, yes[1]) >= f->bound) continue;
            for (int g = 2; g <= 8; g++) { /* with a gap of 1 nothing is left open */
                double next[2][18] = {{0}}, open = 0;
                for (int r = 0; r < 2; r++) for (int h = 0; h < 18; h++) if (live[r][h] > 0)
                    for (int k = 0; h + k < a + g; k++) if (h + k > a) next[r][h + k] += live[r][h] * chance[r][s][k];
                for (int h = 0; h < 18; h++) open += next[0][h];
                p->g[i] = g;
                double gone = 1 - yes[0] - open;
                if ((now + 5 * open) * penalty(1 - gone, yes[1]) < f->bound) deeper(f, p, i + 1, next, yes, gone, now);
            }
        }
    }
}

/* bound: pieces of a known simple plan, or a large number. Returns the pieces of the best plan and of the best simple plan */
void sampling(double good, double bad, int numbers, double bound, int *design, int *rival, double *out) {
    double rate[2] = {good, bad};
    for (int r = 0; r < 2; r++) for (int s = 1; s <= 200; s++) {
        double p = exp(-s * rate[r]);
        for (int k = 0; k < 18; k++) chance[r][s][k] = p, p *= s * rate[r] / (k + 1);
    }
    Found f = {.best = INFINITY, .simple = INFINITY, .bound = bound, .numbers = numbers};
    Plan p;
    double live[2][18] = {{1}, {1}}, none[2] = {0, 0};
    memset(&p, 0, sizeof p);
    deeper(&f, &p, 0, live, none, 0, 0);
    memcpy(design, f.design, sizeof f.design), memcpy(rival, f.rival, sizeof f.rival);
    out[0] = f.best, out[1] = f.simple;
}
