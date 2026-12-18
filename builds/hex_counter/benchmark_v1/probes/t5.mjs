import { load } from '../../harness.mjs';
const h = await load(new URL('../../asm/v1.schem', import.meta.url).pathname);
['add','sub','dbl','half','rst'].forEach(o=>h.lever('in_'+o,0)); h.settle();
const S=(x,y,z)=>h.sim.signalAt(h.sim.at(x,y,z));
const idle=(n)=>{for(let i=0;i<n;i++) h.sim.tick(2);};
function pr(op,log){ const ev={}, prev={}; h.lever('in_'+op,1);
  for(let t=0;t<300;t++){ if(t===3) h.lever('in_'+op,0);
    if(log && t<70) for(const [d,x0] of [['L',64],['H',124]]){ const v={db:S(x0,2,52),wr:S(x0+1,2,53),q:S(x0+1,2,55)};
      for(const k in v){const kk=d+k; if(prev[kk]!==undefined&&prev[kk]!==v[k])(ev[kk]??=[]).push(t+':'+v[k]); prev[kk]=v[k];}}
    h.sim.tick(2);} return ev; }
const setN=(n)=>{h.fill('n',n); h.settle(); idle(300);};
const ops=(process.env.OPS??'sub,dbl,half').split(',');
for(const op of ops){ setN(15); pr('rst'); pr('add'); pr('add'); setN(+(process.env.N??5));
  const ev=pr(op,true); console.log(op, JSON.stringify(ev), 'Q', h.level('hH.Q'), h.level('hL.Q')); }
