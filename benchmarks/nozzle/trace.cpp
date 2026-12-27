// Charged particles from a point on the axis of circular loops. The angular momentum with the field stays 0, so each
// path is a plane curve in the potential (A / p)^2 / 2, with A the vector potential and p the momentum in tesla metres.
#include <algorithm>
#include <cmath>
#include <vector>
typedef double D;
const D MU = 4e-7 * M_PI;

static void elliptic(D m, D &k, D &e) {  // arithmetic-geometric mean
  D a = 1, b = sqrt(1 - m), c = sqrt(m), sum = m / 2, two = 1;
  for (int i = 0; i < 12 && fabs(c) > 1e-15; i++) {
    D mean = (a + b) / 2;
    c = (a - b) / 2; b = sqrt(a * b); a = mean; two *= 2; sum += two * c * c / 2;
  }
  k = M_PI / 2 / a; e = k * (1 - sum);
}

static D loop(D radius, D height, D soft, D r, D z) {  // vector potential of one ampere. soft: squared core size
  if (r < 1e-9) return 0;
  D h = (z - height) * (z - height) + soft, q = (radius + r) * (radius + r) + h, m = 4 * radius * r / q, k, e;
  if (m < 1e-6) return MU / 4 * radius * radius * r / pow(radius * radius + r * r + h, 1.5);
  elliptic(m, k, e);
  return MU / (M_PI * sqrt(m)) * sqrt(radius / r) * ((1 - m / 2) * k - e);
}

extern "C" {
void potential(int n, const D *radius, const D *height, const D *amps, const D *soft, int m, const D *r, const D *z, D *out) {
  for (int i = 0; i < m; i++) {
    out[i] = 0;
    for (int k = 0; k < n; k++) out[i] += amps[k] * loop(radius[k], height[k], soft[k], r[i], z[i]);
  }
}

// out: cosine of the final direction with the axis, 0 if the particle hits a conductor or does not leave the box.
// Conductors are boxes with direction (tx, tz), half length half and half thickness thick.
void trace(int n, const D *radius, const D *height, const D *amps, const D *soft, const D *tx, const D *tz, const D *half, D thick,
           D size, D cell, int count, const D *angle, const D *p, const D *x0, const D *z0, D step, D *out) {
  int nr = size / cell + 3, nz = 2 * size / cell + 3;
  std::vector<D> table((nr + 1) * nz);
  for (int j = 0; j < nz; j++)
    for (int i = 0; i <= nr; i++) {
      D r = i * cell, z = -size + (j - 1) * cell;
      potential(n, radius, height, amps, soft, 1, &r, &z, &table[j * (nr + 1) + i]);
    }
  auto at = [&](int i, int j) { return i < 0 ? -table[j * (nr + 1) - i] : table[j * (nr + 1) + i]; };
  auto weights = [](D t, D *c, D *d) {  // cubic interpolation and its slope
    c[0] = ((-t + 2) * t - 1) * t / 2; c[1] = ((3 * t - 5) * t * t + 2) / 2; c[2] = ((-3 * t + 4) * t + 1) * t / 2; c[3] = (t - 1) * t * t / 2;
    d[0] = (-3 * t * t + 4 * t - 1) / 2; d[1] = (9 * t * t - 10 * t) / 2; d[2] = (-9 * t * t + 8 * t + 1) / 2; d[3] = (3 * t * t - 2 * t) / 2;
  };
  for (int s = 0; s < count; s++) {
    D x = x0[s], z = z0[s], px = sin(angle[s]), pz = cos(angle[s]), fx, fz;
    auto force = [&]() {
      D side = x < 0 ? -1 : 1, u = fabs(x) / cell, w = (z + size) / cell + 1, cu[4], du[4], cw[4], dw[4], v = 0, gx = 0, gz = 0;
      int i = std::min(std::max((int)u, 0), nr - 2), j = std::min(std::max((int)w, 1), nz - 3);
      weights(u - i, cu, du); weights(w - j, cw, dw);
      for (int q = 0; q < 4; q++) {
        D f = 0, g = 0;
        for (int k = 0; k < 4; k++) { D y = at(i - 1 + k, j - 1 + q); f += cu[k] * y; g += du[k] * y; }
        v += cw[q] * f; gx += cw[q] * g; gz += dw[q] * f;
      }
      fx = -side * v * gx / cell / p[s] / p[s]; fz = -v * gz / cell / p[s] / p[s];
    };
    bool hit = false, gone = false;
    force();
    for (int k = 0; k < (int)(60 * size / step) && !hit && !gone; k++) {
      px += step / 2 * fx; pz += step / 2 * fz; x += step * px; z += step * pz;
      if (fabs(x) > size - 2 * cell || fabs(z) > size - 2 * cell) { gone = true; break; }
      for (int c = 0; c < n && !hit; c++) {
        D a = fabs(x) - radius[c], b = z - height[c], q = a * a + b * b;
        if (q < half[c] * half[c] + thick * thick) { D u = a * tx[c] + b * tz[c]; hit = fabs(u) <= half[c] && q - u * u < thick * thick; }
      }
      force();
      px += step / 2 * fx; pz += step / 2 * fz;
    }
    out[s] = gone ? pz / sqrt(px * px + pz * pz) : 0;
  }
}
}
