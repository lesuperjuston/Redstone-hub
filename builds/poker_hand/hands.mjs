// Reference: hand rank 1-10 of five [rank 2-14, suit 1-4] cards, 0 when a card is missing.
export function handRank(R, S) {
  if (R.some((r) => !r)) return 0;
  const n = {}; for (const r of R) n[r] = (n[r] ?? 0) + 1;
  const c = Object.values(n).sort((a, b) => b - a), u = [...R].sort((a, b) => a - b);
  const flush = S.every((s) => s && s === S[0]);
  const straight = c.length === 5 && (u[4] - u[0] === 4 || u.join() === '2,3,4,5,14');
  if (straight && flush) return u[0] === 10 ? 10 : 9;
  if (c[0] === 4) return 8;
  if (c[0] === 3 && c[1] === 2) return 7;
  if (flush) return 6;
  if (straight) return 5;
  if (c[0] === 3) return 4;
  return c[0] === 2 ? (c[1] === 2 ? 3 : 2) : 1;
}
export function rng(seed) { return () => (seed = (seed * 1103515245 + 12345) % 2147483648) / 2147483648; }
export function shuffle(a, rnd) { for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(rnd() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; }
/** Every one of the 7,462 distinct hands (random card order and suits), 1,500 random deals, 500 with cards missing. */
export function cases() {
  const rnd = rng(11), int = (n) => Math.floor(rnd() * n);
  const out = [], suitsFor = (R) => {                      // legal suits for these ranks, never a flush
    for (;;) { const S = R.map(() => 1 + int(4)); if (new Set(R.map((r, i) => r * 5 + S[i])).size === 5 && new Set(S).size > 1) return S; }
  };
  const rec = (R, lo) => {
    if (R.length === 5) {
      if (R[0] === R[4]) return;
      const r = shuffle([...R], rnd); out.push([r, suitsFor(r)]);
      if (new Set(R).size === 5) out.push([shuffle([...R], rnd), Array(5).fill(1 + int(4))]);
      return;
    }
    for (let v = lo; v <= 14; v++) rec([...R, v], v);
  };
  rec([], 2);
  if (out.length !== 7462) throw new Error('classes ' + out.length);
  const deck = []; for (let r = 2; r <= 14; r++) for (let s = 1; s <= 4; s++) deck.push([r, s]);
  for (let i = 0; i < 2000; i++) {
    const c = shuffle([...deck], rnd).slice(0, 5), R = c.map((x) => x[0]), S = c.map((x) => x[1]);
    if (i >= 1500) for (let k = 0; k <= int(3); k++) { const j = int(5); R[j] = 0; S[j] = 0; }
    out.push([R, S]);
  }
  return shuffle(out, rnd);
}
if (process.argv[1]?.endsWith('hands.mjs')) for (const [R, S] of cases()) console.log(...R, ...S, handRank(R, S));   // for MCHPRS
