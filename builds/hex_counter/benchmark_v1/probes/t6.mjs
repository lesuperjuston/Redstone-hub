import { readFileSync } from 'node:fs';
import { load } from '../../harness.mjs';
const h = await load(new URL('../../asm/v1.schem', import.meta.url).pathname);
['add','sub','dbl','half','rst'].forEach(o=>h.lever('in_'+o,0)); h.settle();
for (const line of readFileSync(new URL('endpoints.txt', import.meta.url),'utf8').trim().split('\n')) { const [n,x,y,z]=line.split(' '); const X=+x,Y=+y,Z=+z;
  console.log(n, [-3,-2,-1].map(dy=>h.sim.name(h.sim.at(X,Y+dy,Z))+'='+h.sim.signalAt(h.sim.at(X,Y+dy,Z))).join(' ')); }
