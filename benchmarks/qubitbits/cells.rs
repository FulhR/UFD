// Search over the measurement axes for five or six bits. See ../QUBIT_BITS.md.
//
// Maximizes F = mean over signs of |s1 v1 + .. + sn vn| for unit vectors in space by branch and bound.
// v1 is the pole, v2 lies on a meridian and the others are ordered by their angle to v1. Pair (1,2) is the most parallel.
// A cell is discarded when F is below the best known value, when it is not in this order, when the pair (1,2) is not the
// most parallel one, or when it lies in the neighbourhood of the best known code covered by the local lemma.
// PAD is far above the rounding error of these short double computations.
//
// usage: cells n radius offset min_width [first last]
//   radius     of the local lemma, 0 to disable it
//   offset     added to the best known value of F to get the target
//   min_width  cells below this size are counted as left
//   first last range of the starting cells, to split a long search
use std::sync::atomic::{AtomicUsize, Ordering};
use std::thread;

const PAD: f64 = 1e-9;
const AXES: usize = 9; // angles for six vectors
const WIDE: usize = 18; // coordinates of six vectors
type V = [f64; 3];
type Cell = ([f64; AXES], [f64; AXES]);

fn dot(a: V, b: V) -> f64 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}

fn distance(a: V, b: V) -> f64 {
    ((a[0] - b[0]).powi(2) + (a[1] - b[1]).powi(2) + (a[2] - b[2]).powi(2)).sqrt()
}

fn point(theta: f64, phi: f64) -> V {
    [theta.sin() * phi.cos(), theta.sin() * phi.sin(), theta.cos()]
}

/// Largest distance from the centre of a cell to its points: length of the straight path in (theta, phi).
fn radius(theta: f64, half_theta: f64, half_phi: f64) -> f64 {
    let (lo, hi) = (theta - half_theta, theta + half_theta);
    let quarter = std::f64::consts::FRAC_PI_2;
    let sine = if lo <= quarter + PAD && quarter - PAD <= hi { 1.0 } else { lo.sin().max(hi.sin()) };
    (half_theta * half_theta + (sine * half_phi).powi(2)).sqrt() + PAD
}

struct Problem<const N: usize, const M: usize> {
    signs: [[f64; N]; M],
    target: f64,
    near: f64,
    codes: Vec<[V; N]>, // the best known code in every frame with a most parallel pair first
}

impl<const N: usize, const M: usize> Problem<N, M> {
    fn new(best: [V; N], near: f64, offset: f64) -> Self {
        let mut signs = [[1.0; N]; M];
        for (k, s) in signs.iter_mut().enumerate() {
            for i in 1..N {
                if k >> (i - 1) & 1 == 1 {
                    s[i] = -1.0;
                }
            }
        }
        let mut value = 0.0;
        for s in &signs {
            let mut sum = [0.0; 3];
            for i in 0..N {
                for x in 0..3 {
                    sum[x] += s[i] * best[i][x];
                }
            }
            value += dot(sum, sum).sqrt() / M as f64;
        }
        let pairs = || (0..N).flat_map(|i| (0..N).map(move |j| (i, j))).filter(|(i, j)| i != j);
        let largest = pairs().map(|(i, j)| dot(best[i], best[j]).abs()).fold(0.0, f64::max);
        let mut codes = vec![];
        for (i, j) in pairs().filter(|&(i, j)| dot(best[i], best[j]).abs() > largest - 1e-6) {
            let (z, g) = (best[i], dot(best[i], best[j]));
            let mut x = [0, 1, 2].map(|k| (best[j][k] - g * z[k]) * g.signum());
            let size = dot(x, x).sqrt();
            x = x.map(|a| a / size);
            let y = [z[1] * x[2] - z[2] * x[1], z[2] * x[0] - z[0] * x[2], z[0] * x[1] - z[1] * x[0]];
            let order: Vec<usize> = vec![i, j].into_iter().chain((0..N).filter(|&k| k != i && k != j)).collect();
            for side in [1.0, -1.0] {
                let mut code = [[0.0; 3]; N];
                for k in 0..N {
                    let v = best[order[k]];
                    code[k] = [dot(v, x), side * dot(v, y), dot(v, z)];
                }
                codes.push(code);
            }
        }
        Problem { signs, target: value + offset, near, codes }
    }

    /// Whether every configuration of the cell is within the radius of the local lemma of one code,
    /// after changing signs and the order of v3, v4, ...
    fn in_neighbourhood(&self, v: &[V; N], r: &[f64; N]) -> bool {
        self.codes.iter().any(|code| {
            let mut cost = [[0.0; N]; N];
            for i in 0..N {
                for j in 0..N {
                    let opposite = code[j].map(|a| -a);
                    cost[i][j] = (distance(v[i], code[j]).min(distance(v[i], opposite)) + r[i]).powi(2);
                }
            }
            cost[0][0] + cost[1][1] + assign(&cost, 2, 0) + PAD <= self.near * self.near
        })
    }

    fn discard(&self, c: &[f64; AXES], h: &[f64; AXES]) -> bool {
        for i in 3..N {
            if c[2 * i - 5] - h[2 * i - 5] > c[2 * i - 3] + h[2 * i - 3] {
                return true;
            }
        }
        let (mut v, mut r) = ([[0.0, 0.0, 1.0]; N], [0.0; N]);
        v[1] = point(c[0], 0.0);
        r[1] = h[0] + PAD;
        for i in 2..N {
            let k = 2 * i - 3;
            v[i] = point(c[k], c[k + 1]);
            r[i] = radius(c[k], h[k], h[k + 1]);
        }
        let largest = (c[0] - h[0]).max(0.0).cos() + PAD;
        for i in 0..N {
            for j in i + 1..N {
                if (i, j) != (0, 1) && dot(v[i], v[j]).abs() - r[i] - r[j] - r[i] * r[j] > largest {
                    return true;
                }
            }
        }
        if self.upper_bound(&v, &r) < self.target {
            return true;
        }
        let size = r.iter().map(|x| x * x).sum::<f64>().sqrt();
        if size < 0.1 && self.sharp_bound(&v, size) < self.target {
            return true;
        }
        self.near > 0.0 && r.iter().all(|&x| x < self.near) && self.in_neighbourhood(&v, &r)
    }

    /// Upper bound of F for unit vectors within distances r of v.
    /// sqrt(a) <= (a/m + m)/2 for every m > 0, so F is at most a quadratic polynomial of the displacements.
    fn upper_bound(&self, v: &[V; N], r: &[f64; N]) -> f64 {
        let mut value = 0.0;
        let mut slope = [[0.0; 3]; N];
        let mut quad = [[0.0; N]; N];
        for s in &self.signs {
            let mut sum = [0.0; 3];
            for i in 0..N {
                for x in 0..3 {
                    sum[x] += s[i] * v[i][x];
                }
            }
            let square = dot(sum, sum);
            let m = square.sqrt().max(0.3);
            let inverse = 1.0 / m;
            value += square * inverse + m;
            for i in 0..N {
                for x in 0..3 {
                    slope[i][x] += s[i] * sum[x] * inverse;
                }
                for j in 0..=i {
                    quad[i][j] += s[i] * s[j] * inverse;
                }
            }
        }
        // A displacement d of a unit vector v has d.v = -|d|^2/2.
        let mut bound = value / 2.0;
        for i in 1..N {
            let along = dot(slope[i], v[i]);
            let across = (dot(slope[i], slope[i]) - along * along).max(0.0).sqrt();
            bound += across * r[i] + (quad[i][i] - along).max(0.0) / 2.0 * r[i] * r[i];
            for j in 1..i {
                bound += quad[i][j].abs() * r[i] * r[j];
            }
        }
        bound / M as f64 + PAD
    }

    /// Upper bound of F for all unit vectors v + d, up to a rotation, with |d|^2 = |d1|^2 + .. + |dn|^2 <= size^2.
    /// It is the largest value of a quadratic form in d that keeps the negative curvature of F. See step 4 of the text.
    fn sharp_bound(&self, v: &[V; N], size: f64) -> f64 {
        const GAMMA: f64 = 0.5;
        let reach = (N as f64).sqrt() * size;
        let mut value = 0.0;
        let mut slope = [[0.0; 3]; N];
        let mut form = [[0.0; WIDE]; WIDE]; // minus the quadratic form, lower triangle
        for s in &self.signs {
            let mut sum = [0.0; 3];
            for i in 0..N {
                for x in 0..3 {
                    sum[x] += s[i] * v[i][x];
                }
            }
            let length = dot(sum, sum).sqrt();
            let m = length.max(0.3);
            value += (length * length / m + m) / 2.0;
            let u = sum.map(|x| x / m);
            // sqrt(A^2 + b^2) <= A + b^2/(2A) if the sum stays long, and the bound of upper_bound otherwise.
            let project = length > 2.0 * reach && length > 0.3;
            let weight = if project { 1.0 / (length - reach) } else { 1.0 / m } / M as f64;
            let mut block = [[0.0; 3]; 3];
            for x in 0..3 {
                for y in 0..3 {
                    block[x][y] = weight * ((x == y) as u8 as f64 - if project { u[x] * u[y] } else { 0.0 });
                }
            }
            for i in 0..N {
                for x in 0..3 {
                    slope[i][x] += s[i] * u[x] / M as f64;
                }
                for j in 0..=i {
                    let sign = s[i] * s[j];
                    for x in 0..3 {
                        for y in 0..3 {
                            form[3 * i + x][3 * j + y] -= sign * block[x][y];
                        }
                    }
                }
            }
        }
        value /= M as f64;
        let mut linear = [0.0; WIDE];
        let mut turns = [[0.0; WIDE]; 3];
        for i in 0..N {
            let along = dot(slope[i], v[i]);
            for x in 0..3 {
                linear[3 * i + x] = slope[i][x] - along * v[i][x];
                form[3 * i + x][3 * i + x] += along - GAMMA * size * size / 4.0;
                for y in 0..3 {
                    form[3 * i + x][3 * i + y] += GAMMA * v[i][x] * v[i][y];
                }
            }
            let [x, y, z] = v[i];
            for (k, row) in [[0.0, -z, y], [z, 0.0, -x], [-y, x, 0.0]].iter().enumerate() {
                turns[k][3 * i..3 * i + 3].copy_from_slice(row);
            }
        }
        for i in 0..3 * N {
            for j in 0..=i {
                form[i][j] += (0..3).map(|k| turns[k][i] * turns[k][j]).sum::<f64>();
            }
        }
        // For every shift that makes the form positive definite:
        // linear.d - d.form.d/2 <= linear.(form + shift)^-1.linear/2 + shift size^2/2.
        let mut best = f64::INFINITY;
        let mut shift = 0.7 * size;
        for _ in 0..5 {
            if let Some((product, length)) = solve(&form, &linear, shift, 3 * N) {
                best = best.min(value + product / 2.0 + shift * size * size / 2.0 + PAD);
                if best < self.target || length < size {
                    break;
                }
            }
            shift *= 2.0;
        }
        best
    }

    fn run(&self, min_width: f64, range: Option<(usize, usize)>) {
        let pi = std::f64::consts::PI;
        // v2 in the quarter circle, the others in the upper hemisphere, v3 on one side of the meridian plane.
        let (mut centre, mut half, mut parts) = ([0.0; AXES], [0.0; AXES], [1usize; AXES]);
        (centre[0], half[0], parts[0]) = (pi / 4.0, pi / 4.0, 4);
        for i in 2..N {
            let full = if i == 2 { pi } else { 2.0 * pi };
            (centre[2 * i - 3], half[2 * i - 3], parts[2 * i - 3]) = (pi / 4.0, pi / 4.0, 2);
            (centre[2 * i - 2], half[2 * i - 2], parts[2 * i - 2]) = (full / 2.0, full / 2.0, if i == 2 { 4 } else { 8 });
        }
        let total: usize = parts.iter().product();
        let (first, last) = range.unwrap_or((0, total));
        let next = AtomicUsize::new(first);
        let threads = thread::available_parallelism().map_or(1, |x| x.get());
        let counts: Vec<[u64; 2]> = thread::scope(|scope| {
            let jobs: Vec<_> = (0..threads)
                .map(|_| {
                    scope.spawn(|| {
                        let mut count = [0, 0];
                        loop {
                            let id = next.fetch_add(1, Ordering::Relaxed);
                            if id >= last.min(total) {
                                return count;
                            }
                            // A stride spreads the hard starting cells over the ranges.
                            let mut k = id * 7919 % total;
                            let (mut c, mut h) = (centre, half);
                            for x in 0..2 * N - 3 {
                                h[x] = half[x] / parts[x] as f64 + 1e-12;
                                c[x] += half[x] * ((2 * (k % parts[x]) + 1) as f64 / parts[x] as f64 - 1.0);
                                k /= parts[x];
                            }
                            self.search((c, h), min_width, &mut count);
                        }
                    })
                })
                .collect();
            jobs.into_iter().map(|job| job.join().unwrap()).collect()
        });
        let sum = counts.iter().fold([0, 0], |a, b| [a[0] + b[0], a[1] + b[1]]);
        println!("n {N} target {} starts {first}-{} of {total} cells {} left {}", self.target, last.min(total), sum[0], sum[1]);
    }

    fn search(&self, start: Cell, min_width: f64, count: &mut [u64; 2]) {
        let mut stack = vec![start];
        while let Some((c, h)) = stack.pop() {
            count[0] += 1;
            if self.discard(&c, &h) {
                continue;
            }
            let mut scaled = h;
            for i in 2..N {
                scaled[2 * i - 2] *= (c[2 * i - 3] + h[2 * i - 3]).min(1.5707).sin();
            }
            let axis = (0..2 * N - 3).max_by(|&a, &b| scaled[a].total_cmp(&scaled[b])).unwrap();
            if scaled[axis] < min_width {
                count[1] += 1;
                continue;
            }
            for side in [-0.5, 0.5] {
                let (mut c2, mut h2) = (c, h);
                c2[axis] += side * h[axis];
                // The two halves must cover the cell in spite of rounding.
                h2[axis] = 0.5 * h[axis] + 1e-15;
                stack.push((c2, h2));
            }
        }
    }
}

/// x.b and |x| for the solution of (a + shift) x = b, or None if a + shift is not clearly positive definite.
fn solve(a: &[[f64; WIDE]; WIDE], b: &[f64; WIDE], shift: f64, n: usize) -> Option<(f64, f64)> {
    let mut l = [[0.0; WIDE]; WIDE];
    let mut x = *b;
    let mut product = 0.0;
    for i in 0..n {
        for j in 0..=i {
            let mut t = a[i][j] + if i == j { shift } else { 0.0 };
            for k in 0..j {
                t -= l[i][k] * l[j][k];
            }
            if i == j {
                if t < 1e-5 {
                    return None;
                }
                l[i][i] = t.sqrt();
            } else {
                l[i][j] = t / l[j][j];
            }
        }
        for k in 0..i {
            x[i] -= l[i][k] * x[k];
        }
        x[i] /= l[i][i];
        product += x[i] * x[i];
    }
    for i in (0..n).rev() {
        for k in i + 1..n {
            x[i] -= l[k][i] * x[k];
        }
        x[i] /= l[i][i];
    }
    Some((product, x[..n].iter().map(|y| y * y).sum::<f64>().sqrt()))
}

/// Smallest total cost of assigning rows i.. to the columns 2.. not used yet.
fn assign<const N: usize>(cost: &[[f64; N]; N], i: usize, used: usize) -> f64 {
    if i == N {
        return 0.0;
    }
    (2..N).filter(|j| used >> j & 1 == 0).map(|j| cost[i][j] + assign(cost, i + 1, used | 1 << j)).fold(f64::INFINITY, f64::min)
}

fn main() {
    let a: Vec<f64> = std::env::args().skip(1).map(|x| x.parse().expect("a number")).collect();
    assert!(a.len() == 4 || a.len() == 6, "usage: cells n radius offset min_width [first last]");
    let range = (a.len() == 6).then(|| (a[4] as usize, a[5] as usize));
    let h = 0.5f64.sqrt();
    if a[0] == 5.0 {
        let best = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0], [0.0, h, h], [0.0, h, -h]];
        Problem::<5, 16>::new(best, a[1], a[2]).run(a[3], range);
    } else {
        assert!(a[0] == 6.0, "n must be 5 or 6");
        let best = [[0.0, h, h], [0.0, h, -h], [h, 0.0, h], [h, 0.0, -h], [h, h, 0.0], [h, -h, 0.0]];
        Problem::<6, 32>::new(best, a[1], a[2]).run(a[3], range);
    }
}

/// Both bounds must be above F at random points of random neighbourhoods, half of them close to the best known code.
#[test]
fn bounds_hold_at_random_points() {
    let h = 0.5f64.sqrt();
    let best = [[0.0, h, h], [0.0, h, -h], [h, 0.0, h], [h, 0.0, -h], [h, h, 0.0], [h, -h, 0.0]];
    let problem = Problem::<6, 32>::new(best, 0.0, 0.0);
    let mut state = 88172645463325252u64;
    let mut random = || {
        state ^= state << 13;
        state ^= state >> 7;
        state ^= state << 17;
        (state >> 11) as f64 / (1u64 << 52) as f64 - 1.0
    };
    let unit = |a: V| {
        let size = dot(a, a).sqrt();
        a.map(|x| x / size)
    };
    for k in 0..300_000 {
        let spread = if k % 2 == 0 { 0.1 * random().abs() } else { 100.0 };
        let v = best.map(|b| unit(b.map(|x| x + spread * random())));
        let step = 0.05 * random().abs();
        let mut w = v.map(|b| unit(b.map(|x| x + step * random())));
        w[0] = v[0]; // the cells keep the first vector fixed
        let mut r = [0.0; 6];
        for i in 0..6 {
            r[i] = distance(v[i], w[i]);
        }
        let size = r.iter().map(|x| x * x).sum::<f64>().sqrt();
        let mean = problem.signs.iter().map(|s| {
            let sum = [0, 1, 2].map(|x| (0..6).map(|i| s[i] * w[i][x]).sum::<f64>());
            dot(sum, sum).sqrt() / 32.0
        });
        let value: f64 = mean.sum();
        assert!(value <= problem.upper_bound(&v, &r));
        assert!(value <= problem.sharp_bound(&v, size));
    }
}
