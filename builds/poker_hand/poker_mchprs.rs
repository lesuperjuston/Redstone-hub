// MCHPRS check of the lever version: every hand in POKER_CASES, in order, without clearing the table in between.
// mchprs.py appends this to autorouter/mchprs/rsqual.rs (loader and engine runner) as tests/poker.rs.

fn lit(r: &Runner, p: BlockPos) -> bool {
    match r.world.get_block(p) {
        Block::RedstoneLamp { lit } => lit,
        b => panic!("not a lamp: {:?}", b),
    }
}

#[test]
fn poker() {
    let sp = load(&std::env::var("POKER_SPEC").unwrap());
    assert!(sp.unknown.is_empty(), "{:?}", sp.unknown);
    let net = |n: &str| sp.nets.iter().find(|m| m.name == n).unwrap();
    let cards: Vec<&Net> = ["R1", "R2", "R3", "R4", "R5", "S1", "S2", "S3", "S4", "S5"].iter().map(|n| net(n)).collect();
    let lamps: Vec<BlockPos> = net("LAMPS").sinks.clone();
    let bars: HashMap<BlockPos, u8> = sp.nets.iter().filter_map(|n| n.barrel.map(|b| (b, n.pred as u8))).collect();
    let text = std::fs::read_to_string(std::env::var("POKER_CASES").unwrap()).unwrap();
    let cases: Vec<Vec<u8>> = text.lines().map(|l| l.split(' ').map(|x| x.parse().unwrap()).collect()).collect();
    let only = std::env::var("POKER_ENGINE").unwrap_or_default();         // empty = all three
    std::thread::scope(|sc| for e in [Engine::Redstone, Engine::Redpiler(false), Engine::Redpiler(true)] {
        if !only.is_empty() && e.name() != only { continue; }
        let (sp, bars, cases, cards, lamps) = (&sp, &bars, &cases, &cards, &lamps);
        sc.spawn(move || {
            let mut r = Runner::new_with(sp, e, bars);
            let (mut bad, mut worst, mut sum) = (0, 0, 0);
            for c in cases {
                for (n, v) in cards.iter().zip(c) {
                    for (k, p) in &n.levers { if r.lever_on(*p) != (k == v) { r.use_block(*p); } }
                }
                let read = |r: &Runner| lamps.iter().map(|p| lit(r, *p)).collect::<Vec<bool>>();
                let mut prev = read(&r);
                let (mut t, mut last) = (0, 0);
                while r.pending() && t < 500 {
                    r.tick(); t += 1;
                    let cur = read(&r);
                    if cur != prev { last = t; prev = cur; }
                }
                let want: Vec<bool> = (1..=10).map(|k| k == c[10]).collect();
                if t == 500 || prev != want { bad += 1; if bad < 6 { println!("BAD {} {:?} got {:?} t{}", e.name(), c, prev, t); } }
                worst = worst.max(last); sum += last;
            }
            println!("POKER {} hands {} errors {} worst {} rt, mean {} rt", e.name(), cases.len(), bad, worst, sum / cases.len());
        });
    });
}
