/* Second search for five or six bits, in integers. See ../QUBIT_BITS.md.
 *
 * Same question as cells.rs with other coordinates and another arithmetic. An axis is a line through the origin, so it
 * meets one of the three faces x = 1, y = 1, z = 1 of the cube [-1,1]^3, and a cell is a square of that face.
 * Lengths are integers in units of 2^-28. SLACK covers all the roundings: each of the few hundred integer divisions and
 * roots loses at most one unit, and the sums over signs are averages, so the total stays far below it.
 *
 * usage: lines n radius_in_thousandths [first last]
 */
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef int64_t I;
#define BITS 28
#define ONE ((I)1 << BITS)
#define SLACK 512
#define SMALL_SLACK 64
#define MAXN 6
#define WIDE (3 * MAXN)
#define SMALLEST (ONE >> 13)

typedef struct { int face; I a, b, ha, hb; } Square; /* centre and half sides */
typedef struct { Square s[MAXN]; } Cell;             /* s[0] is not used: v1 = (0,0,1) */

static int n, signs, ncodes;
static I target, near_, code[256][MAXN][3];

static I root(I x) { /* floor of the square root */
    I r = (I)sqrt((double)x);
    while (r * r > x) r--;
    while ((r + 1) * (r + 1) <= x) r++;
    return r;
}
static I dot(const I *a, const I *b) { return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]; }
static I mul(I a, I b) { return (a * b) / ONE; }
static I absolute(I a) { return a < 0 ? -a : a; }

/* Unit vector v of the centre and a bound r of its distance to the unit vectors of the square. */
static void centre(const Square *s, I *v, I *r) {
    I p[3];
    p[0] = s->face == 0 ? ONE : s->a;
    p[1] = s->face == 1 ? ONE : s->b;
    p[2] = s->face == 2 ? ONE : (s->face == 0 ? s->a : s->b);
    I length = root(dot(p, p));
    for (int k = 0; k < 3; k++) v[k] = p[k] * ONE / length;
    I a = absolute(s->a) - s->ha, b = absolute(s->b) - s->hb;
    if (a < 0) a = 0;
    if (b < 0) b = 0;
    /* Projecting on a sphere of radius q does not increase distances between points outside it. */
    I q = root(ONE * ONE + a * a + b * b);
    *r = (root(s->ha * s->ha + s->hb * s->hb) + 1) * ONE / q + 8;
}

/* The order of v3, v4, ..: by face and then by a coordinate that the reflection y -> -y keeps, up to sign. */
static void key(const Square *s, I *lo, I *hi) {
    *lo = s->a - s->ha, *hi = s->a + s->ha;
    if (s->face == 1) {
        I m = absolute(s->a);
        *hi = m + s->ha;
        *lo = m > s->ha ? m - s->ha : 0;
    }
}

static I assign(I cost[MAXN][MAXN], int i, int used) {
    if (i == n) return 0;
    I best = INT64_MAX / 2;
    for (int j = 2; j < n; j++)
        if (!(used >> j & 1)) {
            I c = cost[i][j] + assign(cost, i + 1, used | 1 << j);
            if (c < best) best = c;
        }
    return best;
}

static int in_neighbourhood(I v[MAXN][3], const I *r) {
    for (int k = 0; k < ncodes; k++) {
        I cost[MAXN][MAXN];
        for (int i = 0; i < n; i++)
            for (int j = 0; j < n; j++) {
                I minus = 0, plus = 0;
                for (int x = 0; x < 3; x++) {
                    I a = v[i][x] - code[k][j][x], b = v[i][x] + code[k][j][x];
                    minus += a * a, plus += b * b;
                }
                I d = root(minus < plus ? minus : plus) + 8 + r[i];
                cost[i][j] = d * d;
            }
        if (cost[0][0] + cost[1][1] + assign(cost, 2, 0) <= near_ * near_) return 1;
    }
    return 0;
}

/* Upper bound of F, up to a rotation, for all unit vectors v + d with |d|^2 = |d1|^2 + .. + |dn|^2 <= size^2. It is
 * step 4 of the text, value + max of g.d - d.M.d/2. Doubles only propose a factor L and a point x. Integers check that
 * M + shift - L.L^T is small, and that x is close to the maximizer.
 *
 * Near the flat direction, F falls by about 600 units only at the edge of the lemma, so this bound needs a smaller slack.
 * The displacements start at the integer vectors v. Their lengths, wrong by less than 2 units, change the bound by less
 * than 5. The roundings of value, product and the last sum add less than 30, and those of slope and form less than 5,
 * because they multiply displacements below 0.1. */
static I sharp_bound(I v[MAXN][3], I size) {
    static const I gamma = ONE / 2;
    const int wide = 3 * n;
    I value = 0, slope[MAXN][3] = {{0}}, form[WIDE][WIDE] = {{0}}, reach = root(n * size * size) + 1;
    for (int k = 0; k < signs; k++) {
        I x[3], y[3], block[3][3];
        int s[MAXN];
        memcpy(x, v[0], sizeof x);
        s[0] = 1;
        for (int i = 1; i < n; i++) {
            s[i] = k >> (i - 1) & 1 ? -1 : 1;
            for (int a = 0; a < 3; a++) x[a] += s[i] * v[i][a];
        }
        I square = dot(x, x), length = root(square), m = length;
        if (m < 3 * ONE / 10) m = 3 * ONE / 10;
        value += square / m + m + 1;
        int project = length > 2 * reach && length > 3 * ONE / 10;
        I weight = ONE * ONE / (project ? length - reach : m) + 1;
        for (int a = 0; a < 3; a++) y[a] = x[a] * ONE / m;
        for (int a = 0; a < 3; a++)
            for (int b = 0; b < 3; b++) block[a][b] = mul(weight, (a == b ? ONE : 0) - (project ? mul(y[a], y[b]) : 0));
        for (int i = 0; i < n; i++)
            for (int a = 0; a < 3; a++) {
                slope[i][a] += s[i] * y[a];
                for (int j = 0; j <= i; j++)
                    for (int b = 0; b < 3; b++) form[3 * i + a][3 * j + b] -= s[i] * s[j] * block[a][b];
            }
    }
    value = value / 2 / signs;
    I g[WIDE], turn[3][WIDE], square = mul(size, size) + 1;
    for (int i = 0; i < n; i++) {
        for (int a = 0; a < 3; a++) slope[i][a] /= signs;
        I along = dot(slope[i], v[i]) / ONE;
        const I rows[3][3] = {{0, -v[i][2], v[i][1]}, {v[i][2], 0, -v[i][0]}, {-v[i][1], v[i][0], 0}};
        for (int a = 0; a < 3; a++) {
            g[3 * i + a] = slope[i][a] - mul(along, v[i][a]);
            for (int b = 0; b < 3; b++) turn[b][3 * i + a] = rows[b][a];
        }
        for (int j = 0; j <= i; j++)
            for (int a = 0; a < 3; a++)
                for (int b = 0; b < 3; b++) {
                    I *cell = &form[3 * i + a][3 * j + b];
                    *cell /= signs;
                    if (i == j) *cell += mul(gamma, mul(v[i][a], v[i][b])) + (a == b ? along - mul(gamma, square) / 4 : 0);
                }
    }
    for (int i = 0; i < wide; i++)
        for (int j = 0; j <= i; j++)
            form[i][j] += (turn[0][i] * turn[0][j] + turn[1][i] * turn[1][j] + turn[2][i] * turn[2][j]) / ONE;

    I best = INT64_MAX;
    I shift = 7 * size / 10;
    for (int attempt = 0; attempt < 5; attempt++, shift *= 2) {
        double l[WIDE][WIDE], z[WIDE], unit = 1.0 / (double)ONE;
        int definite = 1;
        for (int i = 0; i < wide && definite; i++) {
            z[i] = (double)g[i] * unit;
            for (int j = 0; j <= i; j++) {
                double t = (double)(form[i][j] + (i == j ? shift : 0)) * unit;
                for (int k = 0; k < j; k++) t -= l[i][k] * l[j][k];
                if (i > j) l[i][j] = t / l[j][j];
                else if (t < 1e-5) definite = 0;
                else l[i][i] = sqrt(t);
            }
            if (!definite) break;
            for (int k = 0; k < i; k++) z[i] -= l[i][k] * z[k];
            z[i] /= l[i][i];
        }
        if (!definite) continue;
        for (int i = wide - 1; i >= 0; i--) {
            for (int k = i + 1; k < wide; k++) z[i] -= l[k][i] * z[k];
            z[i] /= l[i][i];
        }
        I low[WIDE][WIDE], x[WIDE], norm = 0, worst = 0, product = 0, residual = 0;
        for (int i = 0; i < wide; i++) {
            if (fabs(z[i]) > 1) goto next;
            x[i] = llround(z[i] * (double)ONE);
            norm += x[i] * x[i] / ONE;
            for (int j = 0; j <= i; j++) low[i][j] = llround(l[i][j] * (double)ONE);
        }
        norm = root((norm + wide) * ONE) + 1;
        for (int i = 0; i < wide; i++) {
            I image = 0, error;
            for (int j = 0; j < wide; j++) image += (i < j ? form[j][i] : form[i][j]) * x[j] / ONE;
            image += mul(shift, x[i]);
            product += mul(x[i], 2 * g[i] - image);
            residual += absolute(g[i] - image) + wide + 2;
            for (int j = 0; j <= i; j++) {
                error = 0;
                for (int k = 0; k <= j; k++) error += low[i][k] * low[j][k];
                error = absolute(form[i][j] + (i == j ? shift : 0) - error / ONE);
                if (error > worst) worst = error;
            }
        }
        /* With d = x + h: g.d - d.A.d/2 = x.(2g - A.x)/2 + (g - A.x).h - h.A.h/2, |h| <= size + |x|, and
         * h.A.h >= -wide (worst + 64) |h|^2, where 64 covers the roundings of the entries. */
        I h = size + norm;
        I bound = value + product / 2 + mul(residual, h) + wide * mul(worst + 64, mul(h, h) + 1) + mul(shift, square) / 2 + SMALL_SLACK;
        if (bound >= best) break; /* the bound is convex in the shift */
        best = bound;
        if (best < target || norm < size) break;
    next:;
    }
    return best;
}

static int discard(const Cell *c) {
    I v[MAXN][3] = {{0, 0, ONE}}, r[MAXN] = {0};
    for (int i = 2; i + 1 < n; i++) {
        const Square *s = &c->s[i], *t = s + 1;
        I a, b, x, y;
        if (s->face > t->face) return 1;
        key(s, &a, &x), key(t, &y, &b);
        if (s->face == t->face && a > b) return 1;
    }
    for (int i = 1; i < n; i++) centre(&c->s[i], v[i], &r[i]);
    I largest = absolute(v[1][2]) + r[1] + SLACK;
    for (int i = 0; i < n; i++)
        for (int j = i + 1; j < n; j++)
            if (i + j != 1 && absolute(dot(v[i], v[j]) / ONE) - r[i] - r[j] - mul(r[i], r[j]) > largest) return 1;

    /* The upper bound of cells.rs: sqrt(a) <= (a/m + m)/2 makes F at most quadratic in the displacements. */
    I value = 0, slope[MAXN][3] = {{0}}, quad[MAXN][MAXN] = {{0}};
    for (int k = 0; k < signs; k++) {
        I x[3];
        int s[MAXN];
        memcpy(x, v[0], sizeof x);
        for (int i = 1; i < n; i++) {
            s[i] = k >> (i - 1) & 1 ? -1 : 1;
            for (int a = 0; a < 3; a++) x[a] += s[i] * v[i][a];
        }
        I square = dot(x, x), m = root(square);
        if (m < 3 * ONE / 10) m = 3 * ONE / 10;
        value += square / m + m + 1;
        I inverse = ONE * ONE / m, y[3];
        for (int a = 0; a < 3; a++) y[a] = x[a] * ONE / m;
        for (int i = 1; i < n; i++) {
            for (int a = 0; a < 3; a++) slope[i][a] += s[i] * y[a];
            for (int j = 1; j <= i; j++) quad[i][j] += s[i] * s[j] * inverse;
        }
    }
    I bound = value / 2 / signs + SLACK;
    for (int i = 1; i < n; i++) {
        I g[3], t[3];
        for (int a = 0; a < 3; a++) g[a] = slope[i][a] / signs;
        I along = dot(g, v[i]) / ONE, curve = quad[i][i] / signs - along + 4;
        for (int a = 0; a < 3; a++) t[a] = g[a] - mul(along, v[i][a]);
        bound += mul(root(dot(t, t)) + 8, r[i]) + 1;
        if (curve > 0) bound += mul(curve, mul(r[i], r[i]) + 1) / 2 + 1;
        for (int j = 1; j < i; j++) bound += mul(absolute(quad[i][j]) / signs + 1, mul(r[i], r[j]) + 1) + 1;
    }
    if (bound < target) return 1;
    I size = 0;
    for (int i = 1; i < n; i++) size += r[i] * r[i];
    size = root(size) + 1;
    if (size < ONE / 10 && sharp_bound(v, size) < target) return 1;
    for (int i = 1; i < n; i++)
        if (r[i] >= near_) return 0;
    return in_neighbourhood(v, r);
}

static I cells, left; /* totals of all threads */

/* Every 12 halvings the search continues in new tasks, so that all threads share the few starts with most of the work. */
static void search(const Cell *c, int depth, I *seen, I *open);

static void spawn(const Cell *c, int depth) {
    Cell d = *c;
#pragma omp task firstprivate(d, depth)
    {
        I seen = 0, open = 0;
        search(&d, depth, &seen, &open);
#pragma omp atomic
        cells += seen;
#pragma omp atomic
        left += open;
    }
}

static void search(const Cell *c, int depth, I *seen, I *open) {
    ++*seen;
    if (discard(c)) return;
    int axis = 0;
    I widest = 0;
    for (int i = 1; i < n; i++) {
        if (c->s[i].ha > widest) widest = c->s[i].ha, axis = 2 * i;
        if (c->s[i].hb > widest) widest = c->s[i].hb, axis = 2 * i + 1;
    }
    if (widest <= SMALLEST) {
        ++*open;
        return;
    }
    for (int side = -1; side <= 1; side += 2) {
        Cell d = *c;
        Square *s = &d.s[axis / 2];
        I *middle = axis % 2 ? &s->b : &s->a, *half = axis % 2 ? &s->hb : &s->ha;
        *half /= 2; /* exact: every half side is a power of two */
        *middle += side * *half;
        if ((depth + 1) % 12) search(&d, depth + 1, seen, open);
        else spawn(&d, depth + 1);
    }
}

/* The best known code in every frame where v1 is the pole and v2 is one of the most parallel axes to it. */
static void make_codes(void) {
    static const double five[5][3] = {{1, 0, 0}, {0, 1, 0}, {0, 0, 1}, {0, 1, 1}, {0, 1, -1}};
    static const double six[6][3] = {{0, 1, 1}, {0, 1, -1}, {1, 0, 1}, {1, 0, -1}, {1, 1, 0}, {1, -1, 0}};
    double b[MAXN][3], g[MAXN][MAXN], largest = 0, value = 0;
    for (int i = 0; i < n; i++) {
        const double *p = n == 5 ? five[i] : six[i];
        double size = sqrt(p[0] * p[0] + p[1] * p[1] + p[2] * p[2]);
        for (int k = 0; k < 3; k++) b[i][k] = p[k] / size;
    }
    for (int k = 0; k < signs; k++) {
        double x[3] = {b[0][0], b[0][1], b[0][2]};
        for (int i = 1; i < n; i++)
            for (int a = 0; a < 3; a++) x[a] += (k >> (i - 1) & 1 ? -1 : 1) * b[i][a];
        value += sqrt(x[0] * x[0] + x[1] * x[1] + x[2] * x[2]) / signs;
    }
    target = (I)floor(value * (double)ONE) - 1;
    for (int i = 0; i < n; i++)
        for (int j = 0; j < n; j++) {
            g[i][j] = b[i][0] * b[j][0] + b[i][1] * b[j][1] + b[i][2] * b[j][2];
            if (i != j && fabs(g[i][j]) > largest) largest = fabs(g[i][j]);
        }
    for (int i = 0; i < n; i++)
        for (int j = 0; j < n; j++) {
            if (i == j || fabs(g[i][j]) < largest - 1e-6) continue;
            double x[3], size = sqrt(1 - g[i][j] * g[i][j]) * (g[i][j] > 0 ? 1 : -1);
            for (int k = 0; k < 3; k++) x[k] = (b[j][k] - g[i][j] * b[i][k]) / size;
            double y[3] = {b[i][1] * x[2] - b[i][2] * x[1], b[i][2] * x[0] - b[i][0] * x[2], b[i][0] * x[1] - b[i][1] * x[0]};
            for (int side = -1; side <= 1; side += 2, ncodes++)
                for (int k = 0, rest = 2; k < n; k++) {
                    I *out = code[ncodes][k == i ? 0 : k == j ? 1 : rest++];
                    out[0] = llround((b[k][0] * x[0] + b[k][1] * x[1] + b[k][2] * x[2]) * (double)ONE);
                    out[1] = llround(side * (b[k][0] * y[0] + b[k][1] * y[1] + b[k][2] * y[2]) * (double)ONE);
                    out[2] = llround((b[k][0] * b[i][0] + b[k][1] * b[i][1] + b[k][2] * b[i][2]) * (double)ONE);
                }
        }
}

int main(int argc, char **argv) {
    if (argc != 3 && argc != 5) return fprintf(stderr, "usage: lines n radius_in_thousandths [first last]\n"), 2;
    n = atoi(argv[1]);
    if (n != 5 && n != 6) return fprintf(stderr, "n must be 5 or 6\n"), 2;
    signs = 1 << (n - 1);
    near_ = atoi(argv[2]) * ONE / 1000;
    make_codes();
    /* Starting cells: v2 in the plane y = 0 on the face z = 1 or x = 1, 4 halves of v3 squares, 4 squares per other face. */
    int others = n - 3, total = 2 * 3 * 2;
    for (int i = 0; i < others; i++) total *= 12;
    int first = argc == 5 ? atoi(argv[3]) : 0, last = argc == 5 ? atoi(argv[4]) : total;
    if (last > total) last = total;
#pragma omp parallel
#pragma omp single
    for (int id = first; id < last; id++) {
        int k = (int)((I)id * 7919 % total);
        I half = ONE / 2;
        Cell c = {{{0}}};
        /* v2 = (a,0,1) or (1,0,a) with 0 <= a <= 1 */
        c.s[1] = (Square){k % 2 ? 2 : 0, half, 0, half, 0};
        k /= 2;
        /* v3: b >= 0 on the faces x and z, a >= 0 on the face y, by the reflection y -> -y */
        int face = k % 3, part = k / 3 % 2 ? 1 : -1;
        k /= 6;
        c.s[2] = face == 1 ? (Square){1, half, part * half, half, half} : (Square){face, part * half, half, half, half};
        for (int i = 3; i < n; i++, k /= 12)
            c.s[i] = (Square){k % 3, (k / 3 % 2 ? 1 : -1) * half, (k / 6 % 2 ? 1 : -1) * half, half, half};
        spawn(&c, 0);
    }
    printf("n %d target %.9f starts %d-%d of %d cells %lld left %lld\n", n, (double)target / (double)ONE, first, last, total,
           (long long)cells, (long long)left);
    return 0;
}
