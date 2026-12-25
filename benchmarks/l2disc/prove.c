/* Global minimum of the L2 star discrepancy of n points in the unit square.
 * Usage: prove n T [part parts]     (compile with -O3 -ffp-contract=off, never -ffast-math)
 * Lists small boxes that contain every critical point with D^2 <= T. See ../L2_DISCREPANCY.md.
 * Points are ordered by x. s[k] is the rank of y_k, A[k] counts the earlier points below point k.
 * Every bound is widened after rounding: factors 1 +- 2^-51 .. 2^-44 exceed the accumulated error. */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#define M 12
#define DOWN(e) (1 - 0x1p-##e)
#define UP(e) (1 + 0x1p-##e)
typedef struct { double xl[M], xh[M], yl[M], yh[M]; } Box;
static int n, s[M], inv[M], A[M];
static double T, Gmin, hull[4 * M];
static long nodes, leaves, perm_leaves;
static const double EPS = 1e-7;

static double max(double a, double b) { return a > b ? a : b; }

/* Point k satisfies n p (1+q) = c with c in [lo,hi]: tighten p and q. */
static int equation(double lo, double hi, double *pl, double *ph, double *ql, double *qh) {
    double t = lo / (1 + *qh) * DOWN(50);
    if (t > *pl) *pl = t;
    t = hi / (1 + *ql) * UP(50);
    if (t < *ph) *ph = t;
    if (*pl > *ph) return 0;
    t = lo / *ph * DOWN(50) - 1 - 1e-15;
    if (t > *ql) *ql = t;
    if (*pl > 0) { t = hi / *pl * UP(50) - 1 + 1e-15; if (t < *qh) *qh = t; }
    return *ql <= *qh;
}

/* One pass of the necessary conditions. Returns 0 if the box holds no candidate. */
static int sweep(Box *b) {
    for (int k = 0; k < n; k++) {
        double lo = 0, hi = 0, vl = (1 - b->yh[k]) * DOWN(51), vh = (1 - b->yl[k]) * UP(51);
        for (int j = 0; j < k; j++) if (s[j] > s[k]) {
            lo += (1 - b->yh[j]) / vh * DOWN(49);
            double q = vl > 0 ? (1 - b->yl[j]) / vl * UP(49) : 1;
            hi += q < 1 ? q : 1;
        }
        lo = (1 + 2 * (A[k] + lo)) * DOWN(47) / n; hi = (1 + 2 * (A[k] + hi)) * UP(47) / n;
        if (!equation(lo, hi, &b->xl[k], &b->xh[k], &b->yl[k], &b->yh[k])) return 0;
    }
    for (int k = 0; k < n; k++) {
        double lo = 0, hi = 0, vl = (1 - b->xh[k]) * DOWN(51), vh = (1 - b->xl[k]) * UP(51);
        for (int j = k + 1; j < n; j++) if (s[j] < s[k]) {
            lo += (1 - b->xh[j]) / vh * DOWN(49);
            double q = vl > 0 ? (1 - b->xl[j]) / vl * UP(49) : 1;
            hi += q < 1 ? q : 1;
        }
        lo = (1 + 2 * (A[k] + lo)) * DOWN(47) / n; hi = (1 + 2 * (A[k] + hi)) * UP(47) / n;
        if (!equation(lo, hi, &b->yl[k], &b->yh[k], &b->xl[k], &b->xh[k])) return 0;
    }
    for (int k = 1; k < n; k++) {
        int p = inv[k], q = inv[k - 1];
        if (b->xl[k] < b->xl[k - 1]) b->xl[k] = b->xl[k - 1];
        if (b->yl[p] < b->yl[q]) b->yl[p] = b->yl[q];
    }
    for (int k = n - 2; k >= 0; k--) {
        int p = inv[k], q = inv[k + 1];
        if (b->xh[k] > b->xh[k + 1]) b->xh[k] = b->xh[k + 1];
        if (b->yh[p] > b->yh[q]) b->yh[p] = b->yh[q];
    }
    double g1 = 0, g2 = 0;
    for (int k = 0; k < n; k++) {
        if (b->xl[k] > b->xh[k] || b->yl[k] > b->yh[k]) return 0;
        double u = 1 - b->xl[k], v = 1 - b->yl[k];
        g1 += u * u * v * (1 + b->yl[k]); g2 += v * v * u * (1 + b->xl[k]);
    }
    return (g1 < g2 ? g1 : g2) * UP(44) >= Gmin;
}

/* Second-order bound: a critical point p in the box has F(p) >= F(centre) - Q. */
static int too_high(const Box *b) {
    double F = 0, Q = 0, cx[M], cy[M], dx[M], dy[M];
    for (int k = 0; k < n; k++) {
        cx[k] = (b->xl[k] + b->xh[k]) / 2; cy[k] = (b->yl[k] + b->yh[k]) / 2;
        dx[k] = (b->xh[k] - b->xl[k]) / 2 + 1e-15; dy[k] = (b->yh[k] - b->yl[k]) / 2 + 1e-15;
    }
    for (int k = 0; k < n; k++) {
        double x = cx[k], y = cy[k], c = 1 + 2 * A[k], f = 0, q = 0;
        double z = max(c / n - 2 * b->xl[k] * b->yl[k], 2 * b->xh[k] * b->yh[k] - c / n);
        for (int j = 0; j < k; j++) if (s[j] > s[k]) { f += 1 - cy[j]; q += dy[j]; }
        F += -(1 - x * x) * (1 - y * y) * n / 2 + c * (1 - x) * (1 - y) + 2 * (1 - x) * f;
        Q += n * (0.5 * (1 - b->yl[k] * b->yl[k]) * dx[k] * dx[k]
                  + 0.5 * (1 - b->xl[k] * b->xl[k]) * dy[k] * dy[k] + z * dx[k] * dy[k]) + 2 * dx[k] * q;
    }
    return F - Q * (1 + 1e-12) - 1e-10 >= n * n * (T - 1 / 9.);
}

static double width(const Box *b) {
    double w = 0;
    for (int k = 0; k < n; k++) w += b->xh[k] - b->xl[k] + b->yh[k] - b->yl[k];
    return w;
}

static void search(Box b) {
    nodes++;
    for (double w = width(&b);;) {
        if (!sweep(&b)) return;
        double w2 = width(&b);
        if (w2 > 0.9 * w || w2 < EPS) break;
        w = w2;
    }
    if (too_high(&b)) return;
    double m = 0; int a = 0;
    for (int k = 0; k < n; k++) {
        if (b.xh[k] - b.xl[k] > m) m = b.xh[k] - b.xl[k], a = k;
        if (b.yh[k] - b.yl[k] > m) m = b.yh[k] - b.yl[k], a = k + M;
    }
    if (m < EPS) {
        double *lo[2] = {b.xl, b.yl}, *hi[2] = {b.xh, b.yh};
        for (int d = 0; d < 2; d++) for (int k = 0; k < n; k++) {
            double *h = hull + 2 * (d * n + k);
            if (!perm_leaves || lo[d][k] < h[0]) h[0] = lo[d][k];
            if (!perm_leaves || hi[d][k] > h[1]) h[1] = hi[d][k];
        }
        leaves++; perm_leaves++;
        return;
    }
    Box c = b;
    double *lo = a < M ? &c.xl[a] : &c.yl[a - M], *hi = a < M ? &b.xh[a] : &b.yh[a - M];
    double *from = a < M ? &b.xl[a] : &b.yl[a - M];
    *lo = *hi = (*from + *hi) / 2;
    search(b); search(c);
}

static int next_permutation(void) {
    int i = n - 2, j = n - 1, t;
    while (i >= 0 && s[i] > s[i + 1]) i--;
    if (i < 0) return 0;
    while (s[j] < s[i]) j--;
    t = s[i], s[i] = s[j], s[j] = t;
    for (i++, j = n - 1; i < j; i++, j--) t = s[i], s[i] = s[j], s[j] = t;
    return 1;
}

int main(int argc, char **argv) {
    long part = 0, parts = 1, perms = 0, done = 0;
    if (argc != 3 && argc != 5) return fprintf(stderr, "usage: prove n T [part parts]\n"), 2;
    n = atoi(argv[1]); T = atof(argv[2]) * UP(50);
    if (argc == 5) part = atol(argv[3]), parts = atol(argv[4]);
    if (n < 1 || n > M || !(T > 0 && T < 1 / 9.) || parts < 1 || part < 0 || part >= parts) return 2;
    Gmin = 2 * n * (1 / 9. - T) * (1 - 1e-12);
    for (int k = 0; k < n; k++) s[k] = k;
    do {
        int cmp = 0;
        for (int k = 0; k < n; k++) inv[s[k]] = k;
        for (int k = 0; k < n && !cmp; k++) cmp = s[k] - inv[k];
        if (cmp > 0 || perms++ % parts != part) continue; /* reflection: one of s, s^-1 is enough */
        done++;
        Box b;
        for (int k = 0; k < n; k++) {
            A[k] = 0;
            for (int j = 0; j < k; j++) A[k] += s[j] < s[k];
            b.xl[k] = b.yl[k] = 0; b.xh[k] = b.yh[k] = 1;
        }
        perm_leaves = 0;
        search(b);
        if (perm_leaves) {
            printf("{\"order\":[");
            for (int k = 0; k < n; k++) printf("%s%d", k ? "," : "", s[k]);
            printf("],\"leaves\":%ld,\"hull\":[", perm_leaves);
            for (int k = 0; k < 2 * n; k++) printf("%s[%.17g,%.17g]", k ? "," : "", hull[2 * k], hull[2 * k + 1]);
            printf("]}\n"); fflush(stdout);
        }
    } while (next_permutation());
    printf("{\"n\":%d,\"T\":\"%s\",\"part\":%ld,\"parts\":%ld,\"orders\":%ld,\"nodes\":%ld,\"leaves\":%ld}\n",
           n, argv[2], part, parts, done, nodes, leaves);
    return 0;
}
