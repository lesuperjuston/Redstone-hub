// node all_orders.mjs: every order five ranks can come in (13^5 minus five of a kind = 371,280), random suits, 40% of the
// all-different ones suited. Writes /tmp/all0-3.txt; run the MCHPRS test with POKER_CASES set to each.
import { handRank, rng, shuffle } from './hands.mjs';
import { writeFileSync } from 'node:fs';
const rnd = rng(3), out = [];
for (let i = 0; i < 13 ** 5; i++) { const R = [0,1,2,3,4].map((k) => 2 + Math.floor(i / 13 ** k) % 13); if (R.every((r) => r === R[0])) continue;
  let S; if (new Set(R).size === 5 && rnd() < .4) S = Array(5).fill(1 + Math.floor(rnd() * 4)); else S = R.map(() => 1 + Math.floor(rnd() * 4));
  if (new Set(S).size === 1 && new Set(R).size < 5) S[0] = S[1] % 4 + 1;
  out.push([...R, ...S, handRank(R, S)].join(' ')); }
shuffle(out, rnd); for (let p = 0; p < 4; p++) writeFileSync(`/tmp/all${p}.txt`, out.filter((_, i) => i % 4 === p).join('\n') + '\n'); console.log(out.length);
