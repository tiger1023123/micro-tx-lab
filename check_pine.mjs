import fs from 'fs'; import {PineTS} from 'pinets';
const {tf,code,ref}=JSON.parse(fs.readFileSync('_case.json')),step=tf==='D'?864e5:tf*6e4,f=t=>new Date(t+8*36e5).toISOString().slice(0,16).replace('T',' ');
const c=JSON.parse(fs.readFileSync('_bars.json')).map(x=>({openTime:x[0],closeTime:x[0]+step-1,open:x[1],high:x[2],low:x[3],close:x[4],volume:x[5]}));
const pt=new PineTS(c,'TMF1!',String(tf));pt.setMaxLoops(1e7);await pt.ready();pt._syminfo={mintick:1,pointvalue:1,timezone:'Asia/Taipei',ticker:'TMF1!',prefix:'TAIFEX',currency:'TWD'};
const s=(await pt.run(code.replace('slippage=2','slippage=0'))).strategy,t=s.closedtrades.concat(s.opentrades),mine=new Set(t.map(q=>f(q.entry_time)+(q.entry_id==='多'?1:-1)));
console.log(JSON.stringify({n:ref.length,tv:t.length,same:ref.filter(q=>mine.has(q[0]+q[1])).length,net:Math.round(s.closedtrades.reduce((a,q)=>a+(q.exit_price-q.entry_price)*(q.entry_id==='多'?1:-1)*10-116,0)),site:Math.round(ref.reduce((a,q)=>a+q[2],0))}));
