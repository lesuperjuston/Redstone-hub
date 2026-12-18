import { load } from '../../harness.mjs';
const h = await load(new URL('../../asm/v1.schem', import.meta.url).pathname);
['add','sub','dbl','half','rst'].forEach(o=>h.lever('in_'+o,0)); h.settle();
const val = () => h.level('hH.Q') * 16 + h.level('hL.Q');
function press(ops, extra=[]) { ops.forEach(o=>h.lever('in_'+o,1)); let tv=-1, prev=val(), blkOn=-1, blkOff=-1;
  for (let t=0;t<330;t++){ if(t===3) ops.forEach(o=>h.lever('in_'+o,0)); for(const [at,o,v] of extra) if(at===t) h.lever('in_'+o,v);
    const v=val(); if(v!==prev){tv=t;prev=v;} const b=h.level('blk'); if(b>0&&blkOn<0) blkOn=t; if(b===0&&blkOn>=0&&blkOff<0) blkOff=t; h.sim.tick(2);} 
  return {v:val(), tv, blkOn, blkOff}; }
const setN=(n)=>{h.fill('n',n); h.settle();};
setN(9); console.log('rst', JSON.stringify(press(['rst'])));
console.log('add9', JSON.stringify(press(['add'])));
for (const op of ['add','sub','dbl','half']) { setN(9); press(['rst']); press(['add']); press(['add']); setN(3); console.log('rst+'+op, 'from', val(), JSON.stringify(press(['rst', op]))); }
setN(1); press(['rst']); console.log('settle-ignore', JSON.stringify(press(['add'], [[60,'add',1],[63,'add',0],[150,'rst',1],[153,'rst',0],[240,'sub',1],[243,'sub',0],[255,'rst',1],[258,'rst',0]])));
