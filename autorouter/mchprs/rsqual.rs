//! MCHPRS qualification harness for rsroute benches.
//!
//! Copied into an MCHPRS checkout as tests/rsqual.rs by autorouter/mchprs/run.sh and run with
//!   RSQ_SPEC=<file.mc.txt> [RSQ_ALLPAIRS=1] cargo test --release --test rsqual -- --nocapture
//! The spec (written by autorouter/qualify/mc_variant.py) lists blocks and nets. Hex nets are driven by
//! a 15-lever DAC (value v = lever v on), digital nets by one lever. Sinks are read from the dust after
//! the probe comparator (hex) or the probe repeater's powered flag (digital).
//!
//! Every check runs on three engines: MCHPRS's base redstone implementation, redpiler (direct backend)
//! and redpiler with optimizations. Results go to stdout as one JSON object per engine, prefixed "RSQ ".

use mchprs_blocks::blocks::Block;
use mchprs_blocks::BlockPos;
use mchprs_redpiler::{BackendVariant, Compiler, CompilerOptions};
use mchprs_world::testing::TestWorld;
use mchprs_world::World;
use std::collections::HashMap;

struct Net {
    name: String,
    hex: bool,
    pred: i64,
    levers: HashMap<u8, BlockPos>,
    barrel: Option<BlockPos>, // hex source driven by a barrel's comparator override (no room for levers)
    sinks: Vec<BlockPos>,
}

struct Spec {
    size: (i32, i32, i32),
    blocks: Vec<(BlockPos, Block)>,
    nets: Vec<Net>,
    unknown: Vec<String>,
}

fn parse_block(s: &str) -> Option<Block> {
    let (name, props) = match s.find('[') {
        Some(i) => (&s[..i], &s[i + 1..s.len() - 1]),
        None => (s, ""),
    };
    let mut b = Block::from_name(name)?;
    if !props.is_empty() {
        let m: HashMap<&str, &str> = props
            .split(',')
            .filter_map(|kv| kv.split_once('='))
            .collect();
        b.set_properties(m);
    }
    Some(b)
}

fn load(path: &str) -> Spec {
    let txt = std::fs::read_to_string(path).expect("spec");
    let mut sp = Spec { size: (0, 0, 0), blocks: vec![], nets: vec![], unknown: vec![] };
    for line in txt.lines() {
        let t: Vec<&str> = line.split_whitespace().collect();
        if t.is_empty() {
            continue;
        }
        let i = |k: usize| t[k].parse::<i32>().unwrap();
        match t[0] {
            "size" => sp.size = (i(1), i(2), i(3)),
            "block" => {
                let p = BlockPos::new(i(1), i(2), i(3));
                match parse_block(t[4]) {
                    Some(b) => sp.blocks.push((p, b)),
                    None => sp.unknown.push(t[4].to_string()),
                }
            }
            "net" => sp.nets.push(Net {
                name: t[1].to_string(),
                hex: t[2] == "hex",
                pred: t[3].parse().unwrap(),
                levers: HashMap::new(),
                barrel: None,
                sinks: vec![],
            }),
            "lever" => {
                let n = sp.nets.last_mut().unwrap();
                n.levers.insert(t[1].parse().unwrap(), BlockPos::new(i(2), i(3), i(4)));
            }
            "barrel" => sp.nets.last_mut().unwrap().barrel = Some(BlockPos::new(i(1), i(2), i(3))),
            "sink" | "sinkc" => sp.nets.last_mut().unwrap().sinks.push(BlockPos::new(i(1), i(2), i(3))),
            _ => panic!("bad line {line}"),
        }
    }
    sp
}

#[derive(Clone, Copy, PartialEq)]
enum Engine {
    Redstone,
    Redpiler(bool),
}

impl Engine {
    fn name(self) -> &'static str {
        match self {
            Engine::Redstone => "mchprs-redstone",
            Engine::Redpiler(false) => "mchprs-redpiler",
            Engine::Redpiler(true) => "mchprs-redpiler-optimized",
        }
    }
}

struct Runner {
    world: TestWorld,
    rp: Option<Compiler>,
}

fn set_barrel(world: &mut TestWorld, p: BlockPos, v: u8) {
    use mchprs_blocks::block_entities::{BlockEntity, ContainerType};
    world.set_block_entity(p, BlockEntity::Container { comparator_override: v, inventory: vec![], ty: ContainerType::Barrel });
}

impl Runner {
    fn new(sp: &Spec, engine: Engine) -> Runner {
        Runner::new_with(sp, engine, &HashMap::new())
    }

    fn new_with(sp: &Spec, engine: Engine, barrels: &HashMap<BlockPos, u8>) -> Runner {
        let ch = |v: i32| (v + 15) / 16 + 1;
        let mut world = TestWorld::new(ch(sp.size.0), ch(sp.size.1), ch(sp.size.2));
        for (p, b) in &sp.blocks {
            world.set_block(*p, *b);
        }
        for n in &sp.nets {
            if let Some(bp) = n.barrel {
                set_barrel(&mut world, bp, *barrels.get(&bp).unwrap_or(&0));
            }
        }
        // dust shapes as a player placing each dust would get them (schematics may store bare dust;
        // vanilla keeps whatever shape is pasted, so the in-game export writes these shapes explicitly)
        let reads: Vec<BlockPos> = sp.nets.iter().flat_map(|n| n.sinks.clone()).collect();
        for (p, b) in &sp.blocks {
            if let Block::RedstoneWire(_) = b {
                if reads.contains(p) {
                    continue; // read dust stays a dot: redpiler keeps dots as outputs (wire_dot_out)
                }
                let w = mchprs_redstone::wire::get_state_for_placement(&world, *p);
                world.set_block(*p, Block::RedstoneWire(w));
            }
        }
        if let Ok(dump) = std::env::var("RSQ_DUMP") {
            let mut out = String::new();
            for (p, b) in &sp.blocks {
                if let Block::RedstoneWire(w) = world.get_block(*p) {
                    let _ = b;
                    let f = |s: mchprs_blocks::blocks::RedstoneWireSide| format!("{:?}", s).to_lowercase();
                    out += &format!("{} {} {} minecraft:redstone_wire[east={},north={},power=0,south={},west={}]\n",
                        p.x, p.y, p.z, f(w.east), f(w.north), f(w.south), f(w.west));
                }
            }
            std::fs::write(dump, out).unwrap();
        }
        // settle the pasted state with the base implementation: update every block, run pending ticks
        for (p, _) in &sp.blocks {
            let b = world.get_block(*p);
            mchprs_redstone::update(b, &mut world, *p);
        }
        let mut r = Runner { world, rp: None };
        r.settle(4000);
        if let Engine::Redpiler(optimize) = engine {
            let options = CompilerOptions {
                backend_variant: BackendVariant::Direct,
                optimize,
                wire_dot_out: true,
                ..Default::default()
            };
            let mut c = Compiler::default();
            let w = &r.world;
            let bounds = (
                BlockPos::new(0, 0, 0),
                BlockPos::new(w.x_size * 16 - 1, w.y_size * 16 - 1, w.z_size * 16 - 1),
            );
            c.compile(w, bounds, options, w.to_be_ticked.clone(), Default::default());
            r.rp = Some(c);
        }
        r
    }

    fn pending(&mut self) -> bool {
        match &mut self.rp {
            Some(c) => c.has_pending_ticks(),
            None => !self.world.to_be_ticked.is_empty(),
        }
    }

    fn tick(&mut self) {
        if let Some(c) = &mut self.rp {
            c.tick();
            c.flush(&mut self.world);
            return;
        }
        let w = &mut self.world;
        w.to_be_ticked.sort_by_key(|e| (e.ticks_left, e.tick_priority));
        for e in &mut w.to_be_ticked {
            e.ticks_left = e.ticks_left.saturating_sub(1);
        }
        while w.to_be_ticked.first().map_or(1, |e| e.ticks_left) == 0 {
            let e = w.to_be_ticked.remove(0);
            mchprs_redstone::tick(w.get_block(e.pos), w, e.pos);
        }
    }

    fn use_block(&mut self, p: BlockPos) {
        if let Some(c) = &mut self.rp {
            c.on_use_block(p);
            c.flush(&mut self.world);
            return;
        }
        mchprs_redstone::on_use(self.world.get_block(p), &mut self.world, p);
    }

    fn settle(&mut self, max: usize) -> bool {
        for _ in 0..max {
            if !self.pending() {
                return true;
            }
            self.tick();
        }
        !self.pending()
    }

    fn lever_on(&self, p: BlockPos) -> bool {
        matches!(self.world.get_block(p), Block::Lever { powered: true, .. })
    }

    fn read(&self, p: BlockPos) -> u8 {
        match self.world.get_block(p) {
            Block::RedstoneWire(w) => w.power,
            Block::Repeater(r) => {
                if r.powered { 15 } else { 0 }
            }
            Block::Comparator(c) => {
                // base engine: exact output from the block entity; redpiler does not flush it, so only
                // on/off is visible there (reported as 15/0 and compared as on/off, see got())
                if self.rp.is_none() {
                    if let Some(mchprs_blocks::block_entities::BlockEntity::Comparator { output_strength }) =
                        self.world.get_block_entity(p)
                    {
                        return *output_strength;
                    }
                }
                if c.powered { 115 } else { 100 }
            }
            _ => 255,
        }
    }
}

/// Drive net `n` to value v (hex 0..15; digital 0 or 15). Toggles happen in the same tick.
fn set(r: &mut Runner, n: &Net, v: u8) {
    if let Some(bp) = n.barrel {
        // base engine only (redpiler compiles containers as constants; see run())
        set_barrel(&mut r.world, bp, v);
        for d in [BlockPos::new(1, 0, 0), BlockPos::new(-1, 0, 0), BlockPos::new(0, 0, 1), BlockPos::new(0, 0, -1)] {
            let q = BlockPos::new(bp.x + d.x, bp.y, bp.z + d.z);
            let b = r.world.get_block(q);
            mchprs_redstone::update(b, &mut r.world, q);
        }
        return;
    }
    let want: Vec<(BlockPos, bool)> = if n.hex {
        (1..=15u8).map(|k| (n.levers[&k], k == v)).collect()
    } else {
        vec![(n.levers[&15], v > 0)]
    };
    for (p, on) in want {
        if r.lever_on(p) != on {
            r.use_block(p);
        }
    }
}

fn want(n: &Net, v: u8) -> u8 {
    if n.hex { v } else if v > 0 { 15 } else { 0 }
}

/// What a read should show: comparator reads under redpiler (raw >= 100) only show on/off.
fn want_raw(n: &Net, raw: u8, v: u8) -> u8 {
    if raw >= 100 { if v > 0 { 15 } else { 0 } } else { want(n, v) }
}

fn got(n: &Net, x: u8) -> u8 {
    if x == 255 { x } else if x >= 100 { if x > 100 { 15 } else { 0 } } else if n.hex { x } else if x > 0 { 15 } else { 0 }
}

fn run_static_rebuild(sp: &Spec, engine: Engine) -> String {
    // redpiler with barrel sources: values are compile-time constants, so every static round is a fresh
    // compile with the barrels preset; transitions and latency are measured on the base engine only.
    let t0 = std::time::Instant::now();
    let mut errors: Vec<String> = vec![];
    for t in 0..16u8 {
        let mut bar = HashMap::new();
        let mut cur = vec![0u8; sp.nets.len()];
        for (i, n) in sp.nets.iter().enumerate() {
            let v = (t + 5 * i as u8) % 16;
            cur[i] = if n.hex { v } else if v & 1 == 1 { 15 } else { 0 };
            if let Some(bp) = n.barrel { bar.insert(bp, cur[i]); }
        }
        let mut r = Runner::new_with(sp, engine, &bar);
        for (i, n) in sp.nets.iter().enumerate() {
            if n.barrel.is_none() { set(&mut r, n, cur[i]); }
        }
        r.settle(20000);
        for (i, n) in sp.nets.iter().enumerate() {
            for s in &n.sinks {
                let g = got(n, r.read(*s));
                if g != want_raw(n, r.read(*s), cur[i]) && errors.len() < 20 {
                    errors.push(format!("static {} t{} sink {:?} want {} got {}", n.name, t, s, want(n, cur[i]), g));
                }
            }
        }
    }
    format!(
        "{{\"engine\":\"{}\",\"errors\":{},\"first_errors\":{:?},\"transitions\":0,\"latency_rt\":{{}},\"router_arrival_rt\":{{}},\"pulse\":{{}},\"unknown_blocks\":{:?},\"static_only\":true,\"seconds\":{:.2}}}",
        engine.name(), errors.len(), errors, sp.unknown, t0.elapsed().as_secs_f64())
}

fn run(sp: &Spec, engine: Engine, allpairs: bool) -> String {
    if engine != Engine::Redstone && sp.nets.iter().any(|n| n.barrel.is_some()) {
        return run_static_rebuild(sp, engine);
    }
    let t0 = std::time::Instant::now();
    let mut r = Runner::new(sp, engine);
    let mut errors: Vec<String> = vec![];
    let mut cur: Vec<u8> = vec![0; sp.nets.len()];
    for (i, n) in sp.nets.iter().enumerate() {
        set(&mut r, n, 0);
        cur[i] = 0;
    }
    if !r.settle(20000) {
        errors.push("not stable at start".into());
    }
    // static: 16 rounds, every net at once with an offset
    for t in 0..16u8 {
        for (i, n) in sp.nets.iter().enumerate() {
            let v = (t + 5 * i as u8) % 16;
            cur[i] = if n.hex { v } else if v & 1 == 1 { 15 } else { 0 };
            set(&mut r, n, cur[i]);
        }
        r.settle(20000);
        for (i, n) in sp.nets.iter().enumerate() {
            for s in &n.sinks {
                let g = got(n, r.read(*s));
                if g != want_raw(n, r.read(*s), cur[i]) && errors.len() < 20 {
                    errors.push(format!("static {} t{} sink {:?} want {} got {}", n.name, t, s, want(n, cur[i]), g));
                }
            }
        }
    }
    // transitions with latency and isolation
    let pairs: Vec<(u8, u8)> = if allpairs {
        (0..256).map(|i| ((i >> 4) as u8, (i & 15) as u8)).collect()
    } else {
        vec![(0, 15), (15, 0), (7, 8), (8, 7), (0, 1), (1, 0), (14, 15), (15, 14), (3, 12), (12, 3)]
    };
    let all: Vec<(usize, BlockPos)> = sp
        .nets
        .iter()
        .enumerate()
        .flat_map(|(i, n)| n.sinks.iter().map(move |s| (i, *s)))
        .collect();
    let mut lat: HashMap<String, usize> = HashMap::new();
    let mut transitions = 0;
    for (ni, n) in sp.nets.iter().enumerate() {
        let ps: Vec<(u8, u8)> = if n.hex { pairs.clone() } else { vec![(0, 15), (15, 0)] };
        for (a, b) in ps {
            set(&mut r, n, a);
            r.settle(20000);
            let mut before: Vec<u8> = all.iter().map(|(_, s)| r.read(*s)).collect();
            let mut last: Vec<usize> = vec![0; all.len()];
            set(&mut r, n, b);
            let trace = std::env::var("RSQ_TRACE").ok();
            let mut hist: Vec<Vec<(usize, u8)>> = vec![vec![]; all.len()];
            let mut gt = 0; // redstone ticks
            while r.pending() && gt < 20000 {
                r.tick();
                gt += 1;
                for (k, (m, s)) in all.iter().enumerate() {
                    let v = r.read(*s);
                    if v != before[k] {
                        if *m != ni && errors.len() < 20 {
                            errors.push(format!("isolation {} {}->{} disturbed {:?} gt {}", n.name, a, b, s, gt));
                        }
                        last[k] = gt;
                        before[k] = v;
                        hist[k].push((gt, v));
                    }
                }
            }
            transitions += 1;
            if let Some(t) = &trace {
                for (k, (_, s)) in all.iter().enumerate() {
                    if format!("{},{},{}", s.x, s.y, s.z) == *t && r.rp.is_none() {
                        println!("TRACE {} {}->{} {:?}", n.name, a, b, hist[k]);
                    }
                }
            }
            for (k, (m, s)) in all.iter().enumerate() {
                if *m != ni {
                    continue;
                }
                let g = got(n, r.read(*s));
                if g != want_raw(n, r.read(*s), b) && errors.len() < 20 {
                    errors.push(format!("transition {} {}->{} sink {:?} want {} got {}", n.name, a, b, s, want(n, b), g));
                }
                let key = format!("{}@{},{},{}:{}", n.name, s.x, s.y, s.z, if a < b { "rise" } else { "fall" });
                let e = lat.entry(key).or_insert(0);
                *e = (*e).max(last[k]);
            }
        }
        set(&mut r, n, cur[ni]);
        r.settle(20000);
    }
    // 2 rt pulses on digital nets (MCHPRS ticks are redstone ticks)
    let mut pulses: Vec<String> = vec![];
    for n in sp.nets.iter().filter(|n| !n.hex) {
        for (base, name) in [(15u8, "low2"), (0u8, "high2")] {
            set(&mut r, n, base);
            r.settle(20000);
            set(&mut r, n, 15 - base);
            let mut seen = vec![false; n.sinks.len()];
            for gt in 0..2000 {
                if gt == 2 {
                    set(&mut r, n, base);
                }
                if gt > 2 && !r.pending() {
                    break;
                }
                r.tick();
                for (k, s) in n.sinks.iter().enumerate() {
                    if got(n, r.read(*s)) == want(n, 15 - base) {
                        seen[k] = true;
                    }
                }
            }
            let ok = seen.iter().all(|x| *x) && got(n, r.read(n.sinks[0])) == want(n, base);
            pulses.push(format!("\"{}:{}\":\"{}\"", n.name, name, if ok { "ok" } else { "LOST" }));
        }
    }
    let mut lat_s: Vec<String> = lat
        .iter()
        .map(|(k, v)| format!("\"{}\":{}", k, *v))
        .collect();
    lat_s.sort();
    let preds: Vec<String> = sp.nets.iter().map(|n| format!("\"{}\":{}", n.name, n.pred)).collect();
    format!(
        "{{\"engine\":\"{}\",\"errors\":{},\"first_errors\":{:?},\"transitions\":{},\"latency_rt\":{{{}}},\"router_arrival_rt\":{{{}}},\"pulse\":{{{}}},\"unknown_blocks\":{:?},\"seconds\":{:.2}}}",
        engine.name(),
        errors.len(),
        errors,
        transitions,
        lat_s.join(","),
        preds.join(","),
        pulses.join(","),
        sp.unknown,
        t0.elapsed().as_secs_f64()
    )
}

fn state_map(r: &Runner, sp: &Spec) -> HashMap<(i32, i32, i32), i32> {
    use mchprs_blocks::block_entities::BlockEntity;
    let mut m = HashMap::new();
    for (p, _) in &sp.blocks {
        let v = match r.world.get_block(*p) {
            Block::RedstoneWire(w) => w.power as i32,
            Block::Comparator(_) => match r.world.get_block_entity(*p) {
                Some(BlockEntity::Comparator { output_strength }) => 100 + *output_strength as i32,
                _ => 199,
            },
            Block::Repeater(x) => 200 + x.powered as i32,
            _ => continue,
        };
        m.insert((p.x, p.y, p.z), v);
    }
    m
}

/// RSQ_FULLTRACE="NET A B": print every wire/comparator change per redstone tick (base engine).
fn full_trace(sp: &Spec, arg: &str) {
    let t: Vec<&str> = arg.split_whitespace().collect();
    let n = sp.nets.iter().find(|n| n.name == t[0]).unwrap();
    let (a, b): (u8, u8) = (t[1].parse().unwrap(), t[2].parse().unwrap());
    let mut r = Runner::new(sp, Engine::Redstone);
    for m in &sp.nets { set(&mut r, m, 0); }
    set(&mut r, n, a);
    r.settle(20000);
    let mut prev = state_map(&r, sp);
    set(&mut r, n, b);
    let mut gt = 0;
    loop {
        let cur = state_map(&r, sp);
        let mut ch: Vec<String> = cur.iter().filter(|(k, v)| prev.get(k) != Some(v))
            .map(|(k, v)| format!("{},{},{}={}", k.0, k.1, k.2, v)).collect();
        ch.sort();
        if !ch.is_empty() { println!("FT {} {}", gt, ch.join(" ")); }
        prev = cur;
        if !r.pending() || gt > 200 { break; }
        r.tick();
        gt += 1;
    }
}

#[test]
fn rsqual() {
    if let (Ok(path), Ok(ft)) = (std::env::var("RSQ_SPEC"), std::env::var("RSQ_FULLTRACE")) {
        full_trace(&load(&path), &ft);
        return;
    }
    let Ok(path) = std::env::var("RSQ_SPEC") else {
        eprintln!("RSQ_SPEC not set, nothing to do");
        return;
    };
    let allpairs = std::env::var("RSQ_ALLPAIRS").is_ok();
    let sp = load(&path);
    for e in [Engine::Redstone, Engine::Redpiler(false), Engine::Redpiler(true)] {
        println!("RSQ {}", run(&sp, e, allpairs));
    }
}
