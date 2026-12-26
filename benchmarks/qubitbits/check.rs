// Second proof for four bits, without the kernel vector used by the certificates. See ../QUBIT_BITS.md.
//
// Maximizes F = mean over signs of |s1 v1 + .. + s4 v4| for unit vectors in space by branch and bound.
// v1 is the pole and v2 lies on a meridian. Pair (1,2) is the most parallel pair, up to sign.
// A cell is discarded when F is below the target, when no maximizer can lie in it because the gradient
// does not vanish, or when the pair (1,2) is not the most parallel one. Pairs with |v1.v2| >= 0.97 are
// covered by the lemma. PAD is far above the rounding error of these short double computations.
//
// usage: check [target]   prints the cells examined and the cells left undecided (must be 0)
//        check test       compares the two bounds with random points of random cells
use std::sync::atomic::{AtomicUsize, Ordering};
use std::thread;

const PAD: f64 = 1e-9;
const NEAR: f64 = 0.97;
const MIN_WIDTH: f64 = 1e-4;
type V = [f64; 3];

fn dot(a: V, b: V) -> f64 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}

fn point(theta: f64, phi: f64) -> V {
    [theta.sin() * phi.cos(), theta.sin() * phi.sin(), theta.cos()]
}

/// Largest distance from the centre of a cell to its points: length of the straight path in (theta, phi).
fn radius(theta: f64, half_theta: f64, half_phi: f64) -> f64 {
    let (lo, hi) = (theta - half_theta, theta + half_theta);
    let quarter = std::f64::consts::FRAC_PI_2;
    let sine = if lo <= quarter && quarter <= hi { 1.0 } else { lo.sin().max(hi.sin()) };
    (half_theta * half_theta + (sine * half_phi).powi(2)).sqrt() + PAD
}

fn vectors(c: &[f64; 5]) -> [V; 4] {
    [[0.0, 0.0, 1.0], point(c[0], 0.0), point(c[1], c[2]), point(c[3], c[4])]
}

/// c, h: centres and half widths of (theta2, theta3, phi3, theta4, phi4).
fn discard(c: &[f64; 5], h: &[f64; 5], target: f64) -> bool {
    let v = vectors(c);
    let r = [0.0, h[0] + PAD, radius(c[1], h[1], h[2]), radius(c[3], h[3], h[4])];
    // The pair (1,2) has the largest |v_i . v_j|. Its angle lies in [0, pi/2].
    let largest = (c[0] - h[0]).cos() + PAD;
    for i in 0..4 {
        for j in i + 1..4 {
            if (i, j) != (0, 1) && dot(v[i], v[j]).abs() - r[i] - r[j] - r[i] * r[j] > largest {
                return true;
            }
        }
    }

    let (bound, tilt) = estimate(&v, &r);
    bound < target || tilt.iter().any(|&x| x > 0.0)
}

/// For unit vectors within distances r of v: an upper bound of F, and for each i a lower bound of the part of
/// the gradient with respect to v_i that is perpendicular to v_i. That part is zero at a maximizer.
fn estimate(v: &[V; 4], r: &[f64; 4]) -> (f64, [f64; 4]) {
    // sqrt(a) <= (a/m + m)/2 for every m > 0, so F is at most a quadratic polynomial of the displacements.
    let total: f64 = r.iter().sum();
    let mut value = 0.0;
    let mut slope = [[0.0; 3]; 4]; // gradient of the quadratic bound
    let mut unit = [[0.0; 3]; 4]; // gradient of F
    let mut quad = [[0.0; 4]; 4];
    let mut change = 0.0;
    for k in 0..8usize {
        let s = [1.0, 1.0 - 2.0 * (k & 1) as f64, 1.0 - (k & 2) as f64, 1.0 - (k & 4) as f64 / 2.0];
        let mut sum = [0.0; 3];
        for i in 0..4 {
            for x in 0..3 {
                sum[x] += s[i] * v[i][x];
            }
        }
        let length = dot(sum, sum).sqrt();
        let m = length.max(0.3);
        value += (length * length / m + m) / 16.0;
        // |x/|x| - y/|y|| <= 2|x-y| / (|x|+|y|)
        change += if 2.0 * length > 2.0 * total { (2.0 * total / (2.0 * length - total)).min(2.0) } else { 2.0 } / 8.0;
        for i in 0..4 {
            for x in 0..3 {
                slope[i][x] += s[i] * sum[x] / m / 8.0;
                unit[i][x] += s[i] * sum[x] / length.max(1e-300) / 8.0;
            }
            for j in 0..4 {
                quad[i][j] += s[i] * s[j] / m / 16.0;
            }
        }
    }
    // A displacement d of a unit vector v has d.v = -|d|^2/2.
    let mut bound = value;
    for i in 1..4 {
        let along = dot(slope[i], v[i]);
        let across = (dot(slope[i], slope[i]) - along * along).max(0.0).sqrt();
        bound += across * r[i] + (quad[i][i] - along / 2.0).max(0.0) * r[i] * r[i];
        for j in 1..i {
            bound += 2.0 * quad[i][j].abs() * r[i] * r[j];
        }
    }
    let mut tilt = [0.0; 4];
    for i in 0..4 {
        let along = dot(unit[i], v[i]);
        let size = dot(unit[i], unit[i]).sqrt();
        let across = (size * size - along * along).max(0.0).sqrt();
        tilt[i] = across - change - (size + change) * r[i] - 1e-7;
    }
    (bound + PAD, tilt)
}

/// Count violations of both bounds over random points of random cells.
fn test() {
    let mut state = 0x9E3779B97F4A7C15u64;
    let mut random = || {
        state ^= state << 13;
        state ^= state >> 7;
        state ^= state << 17;
        (state >> 11) as f64 / (1u64 << 53) as f64
    };
    let pi = std::f64::consts::PI;
    let (mut wrong, mut useful, trials) = (0, 0, 2_000_000);
    for _ in 0..trials {
        let size = 10f64.powf(-3.0 * random());
        let c = [random() * pi / 2.0, random() * pi / 2.0, random() * pi, random() * pi / 2.0, random() * 2.0 * pi];
        let h = [0; 5].map(|_| 0.5 * size * random());
        let mut p = c;
        for i in 0..5 {
            p[i] += h[i] * (2.0 * random() - 1.0);
        }
        let r = [0.0, h[0] + PAD, radius(c[1], h[1], h[2]), radius(c[3], h[3], h[4])];
        let (bound, tilt) = estimate(&vectors(&c), &r);
        let (value, exact) = estimate(&vectors(&p), &[0.0; 4]);
        // With zero radii both estimates are the values at the point, up to their safety margins.
        useful += tilt.iter().any(|&x| x > 0.0) as u32;
        wrong += (value > bound + 2.0 * PAD || (0..4).any(|i| tilt[i] > exact[i] + 2e-7)) as u32;
    }
    println!("random cells {trials}, with a usable gradient {useful}, wrong {wrong}");
}

fn search(c: [f64; 5], h: [f64; 5], target: f64, count: &mut [u64; 2]) {
    count[0] += 1;
    if discard(&c, &h, target) {
        return;
    }
    let mut scaled = h;
    scaled[2] *= (c[1] + h[1]).min(1.5707).sin();
    scaled[4] *= (c[3] + h[3]).min(1.5707).sin();
    let axis = (0..5).max_by(|&a, &b| scaled[a].total_cmp(&scaled[b])).unwrap();
    if scaled[axis] < MIN_WIDTH {
        count[1] += 1;
        return;
    }
    for side in [-0.5, 0.5] {
        let (mut c2, mut h2) = (c, h);
        c2[axis] += side * h[axis];
        h2[axis] *= 0.5;
        // The two halves must cover the cell in spite of rounding.
        h2[axis] += 1e-15;
        search(c2, h2, target, count);
    }
}

fn main() {
    let best = (2f64.sqrt() + 6f64.sqrt()) / 2.0;
    let argument = std::env::args().nth(1);
    if argument.as_deref() == Some("test") {
        return test();
    }
    let target: f64 = argument.map_or(best, |x| x.parse().unwrap());
    let pi = std::f64::consts::PI;
    let first = NEAR.acos() - 1e-9;
    let width = (pi / 2.0 + 1e-9 - first) / 2.0;
    // v2 in the quarter circle, v3 and v4 in the upper hemisphere, v3 on one side of the meridian plane.
    let mut start = vec![];
    let n = [16, 8, 16, 8, 32];
    let root_c = [first + width, pi / 4.0, pi / 2.0, pi / 4.0, pi];
    let root_h = [width, pi / 4.0 + 1e-9, pi / 2.0 + 1e-9, pi / 4.0 + 1e-9, pi + 1e-9];
    for id in 0..n.iter().product::<usize>() {
        let (mut c, mut h, mut k) = (root_c, root_h, id);
        for x in 0..5 {
            h[x] = root_h[x] / n[x] as f64 + 1e-15;
            c[x] += root_h[x] * ((2 * (k % n[x]) + 1) as f64 / n[x] as f64 - 1.0);
            k /= n[x];
        }
        start.push((c, h));
    }
    let next = AtomicUsize::new(0);
    let threads = thread::available_parallelism().map_or(1, |x| x.get());
    let counts: Vec<[u64; 2]> = thread::scope(|scope| {
        let jobs: Vec<_> = (0..threads)
            .map(|_| {
                scope.spawn(|| {
                    let mut count = [0, 0];
                    loop {
                        let i = next.fetch_add(1, Ordering::Relaxed);
                        if i >= start.len() {
                            return count;
                        }
                        search(start[i].0, start[i].1, target, &mut count);
                    }
                })
            })
            .collect();
        jobs.into_iter().map(|job| job.join().unwrap()).collect()
    });
    let sum = counts.iter().fold([0, 0], |a, b| [a[0] + b[0], a[1] + b[1]]);
    println!("target {target} cells {} left {}", sum[0], sum[1]);
}
