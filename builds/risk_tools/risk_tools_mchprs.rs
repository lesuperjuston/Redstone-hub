// Replays press scripts on the three MCHPRS engines. finish.py appends this to autorouter/mchprs/rsqual.rs.

fn lamps(r: &Runner, ps: &[BlockPos]) -> String {
    ps.iter().map(|p| match r.world.get_block(*p) {
        Block::RedstoneLamp { lit } => if lit { '1' } else { '0' },
        b => panic!("not a lamp: {:?}", b),
    }).collect()
}

#[test]
fn risk_tools() {
    let dir = std::env::var("RISK_DIR").unwrap();
    for f in std::env::var("RISK_FILES").unwrap().split(',') {
        unsafe { std::env::set_var("RSQ_DUMP", format!("{dir}/{f}.dust")) };
        let sp = load(&format!("{dir}/{f}.spec"));
        assert!(sp.unknown.is_empty(), "{:?}", sp.unknown);
        let script = std::fs::read_to_string(format!("{dir}/{f}.script")).unwrap();
        let ps = &sp.nets.iter().find(|n| n.name == "LAMPS").unwrap().sinks;
        let bars: HashMap<BlockPos, u8> = sp.nets.iter().filter_map(|n| n.barrel.map(|b| (b, n.pred as u8))).collect();
        for e in [Engine::Redstone, Engine::Redpiler(false), Engine::Redpiler(true)] {
            let mut r = Runner::new_with(&sp, e, &bars, &script);
            let (mut bad, mut n, mut worst, mut quiet) = (0, 0, 0, 0);
            for l in script.lines() {
                let t: Vec<&str> = l.split(' ').collect();
                if t[0] == "p" {
                    r.use_block(BlockPos::new(t[1].parse().unwrap(), t[2].parse().unwrap(), t[3].parse().unwrap()));
                    let (mut k, mut last, mut prev) = (0, 0, lamps(&r, ps));
                    while r.pending() && k < 1000 { r.tick(); k += 1; let c = lamps(&r, ps); if c != prev { prev = c; last = k; } }
                    worst = worst.max(last); quiet = quiet.max(k);
                } else if t[0] == "e" {
                    n += 1;
                    let g = lamps(&r, ps);
                    if g != t[1] { bad += 1; if bad < 5 { println!("BAD {f} {} #{n} want {} got {g}", e.name(), t[1]); } }
                }
            }
            println!("RISK {f} {} checks {n} errors {bad} lamps settle {worst} rt, quiet {quiet} rt", e.name());
        }
    }
}
