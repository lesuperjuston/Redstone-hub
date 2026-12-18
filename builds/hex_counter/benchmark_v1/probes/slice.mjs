import { readFileSync } from 'node:fs';
import { Sim, packPos } from '../../../../src/sim.js';
import { loadSchematic } from '../../../../src/formats.js';
const sim = new Sim(await loadSchematic(readFileSync(process.argv[2])));
const [x0,x1,z0,z1,y0,y1]=process.argv.slice(3).map(Number);
const ab={torch:'T',dust:' d ',block:' # ',air:' . ',redstone_wire:' d ',repeater:'R',comparator:'C',redstone_torch:' T ',redstone_wall_torch:'W',lever:' L '};
for(let y=y1;y>=y0;y--){console.log('y='+y+'   x '+x0+'..'+x1);
 for(let z=z0;z<=z1;z++){let s=String(z).padStart(4)+' ';
  for(let x=x0;x<=x1;x++){const p=packPos(x,y,z);const k=sim.kind(p);const pr=sim.props(p)||{};
   let c=ab[k]; if(c===undefined)c=' # '; if(k==='repeater'||k==='comparator'||k==='redstone_wall_torch'||k==='torch')c=c+(pr.facing||'?')[0]+(pr.powered==='true'||pr.lit==='true'?'*':' ');
   else if(k==='redstone_torch')c=pr.lit==='false'?' t ':' T ';
   s+=c;}
  console.log(s);}}
