import { readFileSync } from 'node:fs';
import { Sim, packPos, unpackPos } from '../../../../src/sim.js';
import { loadSchematic } from '../../../../src/formats.js';
const sim = new Sim(await loadSchematic(readFileSync(new URL('../../asm/v1.schem', import.meta.url).pathname)));
sim.runUntilStable(3000);
const cnt = new Map();
for (let i=0;i<200;i++){ sim.tick(); for (const [p] of sim.pending) cnt.set(p,(cnt.get(p)||0)+1); }
const top=[...cnt].sort((a,b)=>b[1]-a[1]).slice(0,10);
for (const [p,c] of top) { const x=p; console.log(c, sim.kind(p), JSON.stringify(sim.props(p)), unpackPos(p)); }
