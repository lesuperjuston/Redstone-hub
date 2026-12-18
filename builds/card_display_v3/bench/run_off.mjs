import { load } from './bench.mjs';
const c = await load('t2b_offset7'); const r = []; let w = 0;
for (let n = 0; n < 16; n++) { w = Math.max(w, c.run(() => c.setFill('in', n), ['out'])); r.push(c.level('out')); }
console.log('offset7 out n=0..15:', r.join(' '), 'worst', w, 'gt');
