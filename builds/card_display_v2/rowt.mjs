import { readFileSync } from 'node:fs';
import { Sim, packPos as pp } from '../../src/sim.js';
import { loadSchematic } from '../../src/formats.js';
const L = JSON.parse(readFileSync('./stageA.json'));
const sim = new Sim(await loadSchematic(readFileSync('./stageA.schem')));
const P = (x, y, z) => pp(x, y - L.YMIN, z + L.ZOFF);
const levers = (k) => L.planes.map((pz) => P(10, L.YB - 1, pz[k]));
sim.settle(); sim.runUntilStable(3000);
let cur=-1; const worst=Array(7).fill(0);
for (const k of [0,15,1,14,8,2,13,4,0,8]) {
  if (cur>=0) levers(cur).forEach(p=>sim.press(p)); levers(k).forEach(p=>sim.press(p)); cur=k;
  const t0=sim.t; const last=Array(7).fill(t0); let prev=null;
  const st=()=>Array.from({length:7},(_,r)=>Array.from({length:10},(_,x)=>sim.props(P(x,L.Y0+2*r,-2)).lit).join());
  prev=st();
  while(!sim.stable){sim.tick(); const c=st(); c.forEach((v,r)=>{if(v!==prev[r]) last[r]=sim.t;}); prev=c;}
  last.forEach((t,r)=>worst[r]=Math.max(worst[r],t-t0));
}
console.log('per-row worst gt', worst);
