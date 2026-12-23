import { load } from '../builds/hex_counter/harness.mjs';
const h = await load(new URL((process.env.SCH||'m')+'.schem', import.meta.url).pathname);
const OPS=['add','sub','dbl','half'];
const ks = Object.keys(h.meta.probes).filter(k => /^(a|s|d|g|f|c|k|sink)\./.test(k) || /^h[LH]\.(Q|db|q)$/.test(k));
OPS.forEach(o=>h.lever('in_'+o,0)); h.lever('in_rst',0); h.settle();
let seed=3; const rnd=(m)=>((seed=(seed*1103515245+12345)&0x7fffffff)>>16)%m;
const worst={};
for(let i=0;i<30;i++){ const n=rnd(16), op=OPS[rnd(4)]; h.fill('n',n); h.settle();
  const last={}; let prev=ks.map(h.level);
  h.lever('in_'+op,1);
  for(let t=1;t<=150;t++){ if(t===3) h.lever('in_'+op,0); h.sim.tick(2); const c=ks.map(h.level); c.forEach((v,j)=>{ if(v!==prev[j]) last[ks[j]]=t; }); prev=c; }
  for(const [k,t] of Object.entries(last)) worst[k]=Math.max(worst[k]||0,t);
  h.settle(); }
console.log(Object.entries(worst).sort((a,b)=>b[1]-a[1]).map(([k,t])=>k+'='+t).join(' '));
