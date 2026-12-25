// MCHPRS check of the lever version: all 7^5 dice settings on the three MCHPRS engines.
// mchprs.py appends this to autorouter/mchprs/rsqual.rs (loader and engine runner) as tests/risk.rs.

fn lit(r: &Runner, p: BlockPos) -> bool {
    match r.world.get_block(p) {
        Block::RedstoneLamp { lit } => lit,
        b => panic!("not a lamp: {:?}", b),
    }
}

fn want_lamps(c: &[u8]) -> [bool; 4] {
    let s = |v: &[u8]| { let mut v: Vec<u8> = v.iter().copied().filter(|x| *x > 0).collect(); v.sort(); v.reverse(); v };
    let (a, d) = (s(&c[..3]), s(&c[3..]));
    let mut w = [false; 4]; // ATT1 DEF1 ATT2 DEF2
    for i in 0..a.len().min(d.len()).min(2) { w[2 * i + (a[i] > d[i]) as usize] = true; }
    w
}

#[test]
fn risk() {
    let sp = load(&std::env::var("RISK_SPEC").unwrap());
    assert!(sp.unknown.is_empty(), "{:?}", sp.unknown);
    let dice: Vec<&Net> = ["A1", "A2", "A3", "D1", "D2"].iter().map(|n| sp.nets.iter().find(|m| m.name == *n).unwrap()).collect();
    let lamps: Vec<BlockPos> = ["ATT1", "DEF1", "ATT2", "DEF2"].iter().map(|n| sp.nets.iter().find(|m| m.name == *n).unwrap().sinks[0]).collect();
    let bars: HashMap<BlockPos, u8> = sp.nets.iter().filter_map(|n| n.barrel.map(|b| (b, n.pred as u8))).collect();
    let mut cases: Vec<u32> = (0..16807).collect();
    let mut seed = 7u64;
    for i in (1..cases.len()).rev() {
        seed = (seed * 1103515245 + 12345) % 2147483648;
        cases.swap(i, (seed >> 8) as usize % (i + 1));
    }
    for e in [Engine::Redstone, Engine::Redpiler(false), Engine::Redpiler(true)] {
        let mut r = Runner::new_with(&sp, e, &bars);
        let (mut bad, mut worst, mut worst0) = (0, 0, 0);
        let mut go = |r: &mut Runner, c: &[u8]| {
            for (n, v) in dice.iter().zip(c) {
                for (k, p) in &n.levers { if r.lever_on(*p) != (k == v) { r.use_block(*p); } }
            }
            let mut prev: Vec<bool> = lamps.iter().map(|p| lit(r, *p)).collect();
            let (mut t, mut last) = (0, 0);
            while r.pending() && t < 500 {
                r.tick(); t += 1;
                let cur: Vec<bool> = lamps.iter().map(|p| lit(r, *p)).collect();
                if cur != prev { last = t; prev = cur; }
            }
            if t == 500 || prev != want_lamps(c) { bad += 1; if bad < 6 { println!("BAD {} {:?} got {:?} t{}", e.name(), c, prev, t); } }
            last
        };
        let dec = |n: u32| -> Vec<u8> { (0..5).map(|k| (n / 7u32.pow(k) % 7) as u8).collect() };
        for n in &cases { worst = worst.max(go(&mut r, &dec(*n))); }
        for n in cases.iter().filter(|n| *n % 5 == 0) { // from an empty table
            go(&mut r, &[0; 5]);
            worst0 = worst0.max(go(&mut r, &dec(*n)));
        }
        println!("RISK {} errors {} worst {} rt, from empty {} rt", e.name(), bad, worst, worst0);
    }
}
