// Second program for the L2 star discrepancy minimum. Integer arithmetic only, all n! orders,
// no use of the reflection symmetry and no second-order bound. Usage: check n T [part parts]
// Numbers are integers in units of 2^-30. Lower bounds round down, upper bounds round up.
use std::env;
const Q: u64 = 1 << 30;
const EPS: u64 = 1 << 10; // about 1e-6
fn md(a: u64, b: u64) -> u64 { a * b >> 30 }
fn mu(a: u64, b: u64) -> u64 { (a * b + Q - 1) >> 30 }
fn dd(a: u64, b: u64) -> u64 { (a << 30) / b }
fn du(a: u64, b: u64) -> u64 { ((a << 30) + b - 1) / b }

#[derive(Clone)]
struct Order { below: Vec<u64>, above: [Vec<Vec<usize>>; 2], by_y: Vec<usize> }
type Side = Vec<(u64, u64)>;

struct Run { n: usize, gmin: u64, nodes: u64, leaves: u64, hull: Option<[Side; 2]> }

impl Run {
    // p[k] (1 + q[k]) n = 1 + 2 below[k] + 2 sum over j in above[k] of (1-q[j])/(1-q[k])
    fn half(&self, p: &mut Side, q: &mut Side, below: &[u64], above: &[Vec<usize>]) -> bool {
        let n = self.n as u64;
        for k in 0..self.n {
            let (vl, vh) = (Q - q[k].1, Q - q[k].0);
            let (mut lo, mut hi) = (0, 0);
            for &j in &above[k] {
                if vh == 0 { return false; }
                lo += dd(Q - q[j].1, vh).min(Q);
                hi += if vl > 0 { du(Q - q[j].0, vl).min(Q) } else { Q };
            }
            let lo = ((1 + 2 * below[k]) * Q + 2 * lo) / n;
            let hi = ((1 + 2 * below[k]) * Q + 2 * hi + n - 1) / n;
            p[k].0 = p[k].0.max(dd(lo, Q + q[k].1));
            p[k].1 = p[k].1.min(du(hi, Q + q[k].0));
            if p[k].0 > p[k].1 || p[k].1 == 0 { return false; }
            q[k].0 = q[k].0.max(dd(lo, p[k].1).saturating_sub(Q));
            if p[k].0 > 0 {
                let t = du(hi, p[k].0);
                if t < Q { return false; }
                q[k].1 = q[k].1.min(t - Q);
            }
            if q[k].0 > q[k].1 { return false; }
        }
        true
    }
    fn monotone(p: &mut Side, seq: impl DoubleEndedIterator<Item = usize> + Clone) -> bool {
        let mut m = 0;
        for i in seq.clone() { m = p[i].0.max(m); p[i].0 = m; }
        let mut m = Q;
        for i in seq.rev() { m = p[i].1.min(m); p[i].1 = m; if p[i].0 > m { return false; } }
        true
    }
    fn gain(&self, p: &Side, q: &Side) -> u64 { // upper bound of sum (1-p)^2 (1-q^2)
        (0..self.n).map(|k| { let u = Q - p[k].0; mu(mu(u, u), Q - md(q[k].0, q[k].0)) }).sum()
    }
    fn search(&mut self, mut x: Side, mut y: Side, o: &Order) {
        self.nodes += 1;
        let width = |x: &Side, y: &Side| x.iter().chain(y).map(|t| t.1 - t.0).sum::<u64>();
        loop {
            let w = width(&x, &y);
            if !self.half(&mut x, &mut y, &o.below, &o.above[0])
                || !self.half(&mut y, &mut x, &o.below, &o.above[1])
                || !Self::monotone(&mut x, 0..self.n)
                || !Self::monotone(&mut y, o.by_y.iter().copied())
                || self.gain(&x, &y).min(self.gain(&y, &x)) < self.gmin { return; }
            if width(&x, &y) * 8 > w * 7 { break; }
        }
        let (i, t) = x.iter().chain(&y).enumerate().max_by_key(|(_, t)| t.1 - t.0).unwrap();
        let (lo, hi) = *t;
        if hi - lo < EPS {
            self.leaves += 1;
            let old = self.hull.take().unwrap_or([x.clone(), y.clone()]);
            let join = |a: &Side, b: &Side| a.iter().zip(b).map(|(a, b)| (a.0.min(b.0), a.1.max(b.1))).collect();
            self.hull = Some([join(&old[0], &x), join(&old[1], &y)]);
            return;
        }
        let mid = (lo + hi) / 2;
        for part in [(lo, mid), (mid, hi)] {
            let (mut a, mut b) = (x.clone(), y.clone());
            if i < self.n { a[i] = part } else { b[i - self.n] = part }
            self.search(a, b, o);
        }
    }
}

fn orders(n: usize, prefix: &mut Vec<usize>, visit: &mut dyn FnMut(&[usize])) {
    if prefix.len() == n { return visit(prefix); }
    for r in 0..n { if !prefix.contains(&r) { prefix.push(r); orders(n, prefix, visit); prefix.pop(); } }
}

fn main() {
    let a: Vec<String> = env::args().collect();
    let n: usize = a[1].parse().unwrap();
    assert!((1..=12).contains(&n));
    // T is a decimal "0.ddd" with at most 15 digits. Need sum >= 2n(1/9 - T), rounded down.
    let digits = a[2].strip_prefix("0.").expect("decimal");
    assert!(digits.len() <= 15);
    let den = 10u128.pow(digits.len() as u32);
    let num: u128 = digits.parse().unwrap();
    let gmin = ((2 * n as u128 * (den - 9 * num)) << 30) / (9 * den);
    let (part, parts): (u64, u64) = if a.len() > 4 { (a[3].parse().unwrap(), a[4].parse().unwrap()) } else { (0, 1) };
    let mut run = Run { n, gmin: gmin as u64, nodes: 0, leaves: 0, hull: None };
    let (mut index, mut done) = (0u64, 0u64);
    orders(n, &mut vec![], &mut |s| {
        index += 1;
        if (index - 1) % parts != part { return; }
        done += 1;
        let pick = |f: &dyn Fn(usize, usize) -> bool| -> Vec<Vec<usize>> {
            (0..n).map(|k| (0..n).filter(|&j| f(j, k)).collect()).collect()
        };
        let mut by_y = vec![0; n];
        for k in 0..n { by_y[s[k]] = k; }
        let o = Order {
            below: pick(&|j, k| j < k && s[j] < s[k]).iter().map(|v| v.len() as u64).collect(),
            above: [pick(&|j, k| j < k && s[j] > s[k]), pick(&|j, k| j > k && s[j] < s[k])],
            by_y,
        };
        run.search(vec![(0, Q); n], vec![(0, Q); n], &o);
        if let Some(h) = run.hull.take() {
            let f = |t: &(u64, u64)| format!("[{},{}]", t.0 as f64 / Q as f64, t.1 as f64 / Q as f64);
            let v: Vec<String> = h[0].iter().chain(&h[1]).map(f).collect();
            println!("{{\"order\":{:?},\"hull\":[{}]}}", s, v.join(","));
        }
    });
    println!("{{\"n\":{n},\"T\":\"{}\",\"part\":{part},\"parts\":{parts},\"orders\":{done},\"nodes\":{},\"leaves\":{}}}", a[2], run.nodes, run.leaves);
}
