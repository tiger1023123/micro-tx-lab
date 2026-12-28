// 網頁互動：分頁、進出場圖解、逐筆交易、比較／組合、成本調整。資料來自 trades.json、charts.json。
{
const $=(s,r=document)=>r.querySelector(s), $$=(s,r=document)=>[...r.querySelectorAll(s)];
const esc=s=>String(s).replace(/[&<>"']/g,c=>'&#'+c.charCodeAt(0)+';'), n0=v=>Math.round(v).toLocaleString('en-US');
const money=v=>`<b class="${v>0?'g':'r'}">${v>0?'賺':'賠'} ${n0(Math.abs(v))}</b>`;
const day=t=>`${t.slice(0,4)}/${t.slice(4,6)}/${t.slice(6,8)}`, clock=t=>`${t.slice(8,10)}:${t.slice(10,12)}`, sl=d=>d.replaceAll('-','/');
const CAP=300000, state={tab:'W',view:'T',cs:'S24',lang:'tv',mk:'',tf:'A',sort:'rank',pick:['S19','S20'],fee:30,slip:2,lots:1,margin:+$('#pF').dataset.margin,A:'S24',B:'S25',mode:'to'};
const files={}, load=f=>files[f]??=fetch(f,{cache:'no-cache'}).then(r=>{if(!r.ok)throw 0;return r.json()}).catch(()=>{delete files[f];throw new Error('資料沒有載入成功，請重新整理網頁再試一次。')});
const fail=(el,e)=>{el.innerHTML=`<p class="r">${esc(e.message)}</p>`};

// 分頁
const GRP={W:'W',F:'W',M:'W',C:'W',S:'S',P:'S',R:'S'},old=id=>!!$('#c-'+id)?.closest('#pR');
const show=k=>{state.tab=k;const t=GRP[k];$$('nav button').forEach(b=>{const on=b.dataset.k===(t||k);b.classList.toggle('on',on);b.setAttribute('aria-pressed',on)});$('#sub').hidden=!t;$('#tick').hidden=k!=='W';$$('#sub button').forEach(b=>{b.hidden=b.dataset.g!==t;const on=b.dataset.t===k;b.classList.toggle('on',on);b.setAttribute('aria-pressed',on)});$$('main>section').forEach(s=>s.hidden=s.id!=='p'+k);if(k==='C')compare();if(k==='F')costs();if(k==='M')combo();if(k==='P')codes();if(k==='T'||k==='U')market(k==='T'?'tw':'us')};

// 成績計算（以每筆平倉後的資金計算）
function calc(t){let e=CAP,pk=CAP,dd=0,ddp=0,w=0,l=0,win=0;const y={},c=[[0,CAP]];
 for(const q of t){const v=q[5];e+=v;pk=Math.max(pk,e);dd=Math.max(dd,pk-e);ddp=Math.max(ddp,(pk-e)/pk);v>0?(w+=v,win++):l-=v;const k=q[1].slice(0,4);y[k]=(y[k]||0)+v;c.push([+new Date(+k,q[1].slice(4,6)-1,+q[1].slice(6,8)),e])}
 return{net:e-CAP,n:t.length,win:t.length?win/t.length:0,pf:l?w/l:0,dd,ddp,y,c}}
const bars=y=>{const k=Object.keys(y).sort(),m=Math.max(...k.map(a=>Math.abs(y[a])),1);return`<div class="yr">${k.map(a=>`<span>${a}</span><i class="${y[a]>0?'up':'dn'}" style="--w:${Math.abs(y[a])/m*50}%"></i><span class="${y[a]>0?'g':'r'}">${y[a]>0?'+':'−'}${n0(Math.abs(y[a]))}</span>`).join('')}</div>`};

// K線圖解
function candle(x){
 const W=innerWidth<600?350:640,H=W<600?270:330,L=6,R=50,T=16,B=26,N=x.bars.length,cw=(W-L-R)/N,X=i=>L+(i+.5)*cw;
 const vals=x.bars.flatMap(b=>[b[2],b[3]]).concat([x.en,x.ex],x.sl?[x.sl]:[]);let lo=Math.min(...vals),hi=Math.max(...vals);const pad=(hi-lo)*.08||1;lo-=pad;hi+=pad;
 const Y=v=>T+(hi-v)/(hi-lo)*(H-T-B),inY=v=>v!=null&&v>=lo&&v<=hi;
 let s=[0,1,2,3].map(i=>{const v=lo+(hi-lo)*(i+.5)/4;return`<line class="grid" x1="${L}" x2="${W-R}" y1="${Y(v)}" y2="${Y(v)}"/><text x="${W-R+6}" y="${Y(v)+4}">${n0(v)}</text>`}).join('');
 s+=`<rect class="hold" x="${X(x.a)-cw/2}" y="${T}" width="${Math.max(cw,(x.b-x.a+1)*cw)}" height="${H-T-B}"/>`;
 s+=x.bars.map((b,i)=>{const u=b[4]>=b[1],y=Y(Math.max(b[1],b[4]));return`<g class="${u?'up':'dn'}"><line x1="${X(i)}" x2="${X(i)}" y1="${Y(b[2])}" y2="${Y(b[3])}"/><rect x="${X(i)-cw*.35}" y="${y}" width="${cw*.7}" height="${Math.max(1,Math.abs(Y(b[1])-Y(b[4])))}"/></g>`}).join('');
 const names=Object.keys(x.lines);
 names.forEach((k,j)=>{let p='',pen=0;x.lines[k].forEach((v,i)=>{if(inY(v)){p+=(pen?'L':'M')+X(i).toFixed(1)+' '+Y(v).toFixed(1);pen=1}else pen=0});if(p)s+=`<path class="s${j+1}" d="${p}"/>`});
 if(x.sl)s+=`<line class="stop" x1="${X(x.a)}" x2="${X(x.b)}" y1="${Y(x.sl)}" y2="${Y(x.sl)}"/>`;
 const mark=(i,v,t,up)=>{const y=Y(v),ty=up?Math.min(H-B-4,y+26):Math.max(T+10,y-16);return`<circle class="pt" cx="${X(i)}" cy="${y}" r="5"/><text class="lab" text-anchor="${i>N*.8?'end':i<N*.2?'start':'middle'}" x="${X(i)}" y="${ty}">${t}</text>`};
 const near=x.b-x.a<N*.12;
 s+=mark(x.a,x.en,x.s>0?'買進':'放空',near?x.en<=x.ex:x.s>0)+mark(x.b,x.ex,x.s>0?'賣出':'回補',near?x.ex<x.en:x.s<0);
 s+=`<line class="cur" y1="${T}" y2="${H-B}" visibility="hidden"/><text x="${L}" y="${H-7}">${esc(x.bars[0][0].slice(5))}</text><text text-anchor="end" x="${W-R}" y="${H-7}">${esc(x.bars[N-1][0].slice(5))}</text>`;
 const el=document.createElement('figure');
 el.innerHTML=`<figcaption><b>${x.k}</b>：${x.s>0?'做多':'做空'}，${money(x.v)} 元</figcaption><svg class="k" viewBox="0 0 ${W} ${H}" role="img" aria-label="${x.k}的K線圖">${s}</svg><div class="tip" aria-live="polite"></div>
<p class="leg">${names.map((k,j)=>`<span><i class="l${j+1}"></i>${esc(k)}</span>`).join('')}${x.sl?'<span><i class="ls"></i>進場時的停損價</span>':''}<span><i class="lh"></i>持有期間</span></p>
<ol><li>${esc(x.t0)} 以 ${n0(x.en)} 點${x.s>0?'買進':'放空'}${x.sl?`，停損設在 ${n0(x.sl)} 點`:''}。</li><li>${esc(x.t1)} 以 ${n0(x.ex)} 點${x.s>0?'賣出':'回補'}，原因：${WHY[x.why]||esc(x.why)}。</li><li>扣掉成本後${x.v>0?'賺':'賠'} ${n0(Math.abs(x.v))} 元。</li></ol>`;
 const svg=$('svg',el),tip=$('.tip',el),cur=$('.cur',el),idle='手指或滑鼠移到圖上，可看每根K棒的價格。';tip.textContent=idle;
 const mv=e=>{const r=svg.getBoundingClientRect(),i=Math.max(0,Math.min(N-1,Math.floor(((e.clientX-r.left)/r.width*W-L)/cw))),b=x.bars[i];cur.setAttribute('x1',X(i));cur.setAttribute('x2',X(i));cur.setAttribute('visibility','visible');tip.textContent=`${b[0]}　開 ${n0(b[1])}　高 ${n0(b[2])}　低 ${n0(b[3])}　收 ${n0(b[4])}`};
 svg.addEventListener('pointermove',mv);svg.addEventListener('pointerdown',mv);svg.addEventListener('pointerleave',()=>{cur.setAttribute('visibility','hidden');tip.textContent=idle});
 return el}
const WHY={'停損':'碰到停損價','移動停損':'碰到移動停損價','停利':'達到停利目標','訊號':'出現出場訊號','收盤':'收盤前平倉','未平倉':'還沒出場，用最後價格結算'};

// 逐筆交易
function trades(el,s){let page=0,yr='';const P=20;
 const draw=()=>{const all=s.t.filter(q=>!yr||q[1].startsWith(yr)).reverse(),m=Math.max(1,Math.ceil(all.length/P));page=Math.min(page,m-1);
 $('.box',el).innerHTML=`<table class="tr"><thead><tr><th>進場</th><th>出場</th><th>損益（元）</th></tr></thead><tbody>${all.slice(page*P,page*P+P).map(q=>`<tr><td><b>${q[2]>0?'做多':'做空'}</b> ${n0(q[3])}<small>${day(q[0])} ${clock(q[0])}</small></td><td>${n0(q[4])}<small>${day(q[1])} ${clock(q[1])}</small></td><td>${money(q[5])}<small>${esc(q[7])}${q[6]>2?'・有換月':''}</small></td></tr>`).join('')}</tbody></table><div class="pg"><button data-d="-1" ${page?'':'disabled'}>較新</button><span>第 ${page+1}／${m} 頁，共 ${n0(all.length)} 筆</span><button data-d="1" ${page<m-1?'':'disabled'}>較舊</button></div>`;
 $$('.pg button',el).forEach(b=>b.onclick=()=>{page+=+b.dataset.d;draw()})};
 const ys=[...new Set(s.t.map(q=>q[1].slice(0,4)))].reverse();
 el.innerHTML=`<label>只看年份 <select aria-label="只看年份"><option value="">全部</option>${ys.map(y=>`<option>${y}</option>`).join('')}</select></label><p><small>最新的在最上面。價格是當時的真實點位，損益已扣成本。</small></p><div class="box"></div>`;
 $('select',el).onchange=e=>{yr=e.target.value;page=0;draw()};draw()}

document.addEventListener('toggle',async e=>{const d=e.target;if(!d.open||!d.dataset?.lazy||d.dataset.done)return;d.dataset.done=1;const el=$('.lz',d),id=d.dataset.id;el.innerHTML='<p>載入中…</p>';
 try{if(d.dataset.lazy==='chart'){const x=(await load('charts.json')).filter(c=>c.id===id);el.innerHTML=x.length?'<p><small>挑的是最接近「平均賺」和「平均賠」的真實交易，不是特別挑漂亮的。綠K是漲，紅K是跌。</small></p>':'<p>這個策略沒有適合畫圖的交易。</p>';x.forEach(c=>el.append(candle(c)))}
 else trades(el,(await load('trades.json')).find(s=>s.id===id))}catch(err){delete d.dataset.done;fail(el,err)}},true);

const strat=async()=>(await load('trades.json')).filter(s=>s.t&&!old(s.id));

// 比較
function lines(set){const W=innerWidth<600?350:640,H=W<600?200:230,L=6,R=46,T=12,B=24,all=set.flatMap(s=>s.r.c.slice(1)),x0=Math.min(...all.map(p=>p[0])),x1=Math.max(...all.map(p=>p[0])),ys=all.map(p=>p[1]).concat(CAP),lo=Math.min(...ys),hi=Math.max(...ys),X=t=>L+(t-x0)/(x1-x0||1)*(W-L-R),Y=v=>T+(hi-v)/(hi-lo||1)*(H-T-B);
 let s=[0,1,2,3].map(i=>{const v=lo+(hi-lo)*i/3;return`<line class="grid" x1="${L}" x2="${W-R}" y1="${Y(v)}" y2="${Y(v)}"/><text x="${W-R+6}" y="${Y(v)+4}">${Math.round(v/1e4)}萬</text>`}).join('');
 const a=new Date(x0).getFullYear()+1,z=new Date(x1).getFullYear(),st=Math.ceil((z-a+1)/(W<600?5:7));for(let y=a;y<=z;y+=st)s+=`<text text-anchor="middle" x="${X(+new Date(y,0,1))}" y="${H-6}">${y}</text>`;
 s+=`<line class="stop" x1="${L}" x2="${W-R}" y1="${Y(CAP)}" y2="${Y(CAP)}"/>`+set.map(q=>`<path class="${q.c}" d="M${L} ${Y(CAP)}${q.r.c.slice(1).map(p=>'L'+X(p[0]).toFixed(1)+' '+Y(p[1]).toFixed(1)).join('')}"/>`).join('')+`<line class="cur" y1="${T}" y2="${H-B}" visibility="hidden"/>`;
 const el=document.createElement('figure');el.innerHTML=`<svg class="k" viewBox="0 0 ${W} ${H}" role="img" aria-label="資金走勢">${s}</svg><div class="tip"></div>`;
 const svg=$('svg',el),tip=$('.tip',el),cur=$('.cur',el),idle='虛線是本金 30 萬。移到圖上可看當時的資金。';tip.textContent=idle;
 const mv=e=>{const r=svg.getBoundingClientRect(),px=Math.max(L,Math.min(W-R,(e.clientX-r.left)/r.width*W)),t=x0+(px-L)/(W-L-R)*(x1-x0),D=new Date(t);cur.setAttribute('x1',px);cur.setAttribute('x2',px);cur.setAttribute('visibility','visible');tip.textContent=`${D.getFullYear()}/${D.getMonth()+1}/${D.getDate()}　`+set.map(q=>{let v=CAP;for(const p of q.r.c){if(p[0]>t)break;v=p[1]}return`${q.n} ${n0(v)}`}).join('　')};
 svg.addEventListener('pointermove',mv);svg.addEventListener('pointerdown',mv);svg.addEventListener('pointerleave',()=>{cur.setAttribute('visibility','hidden');tip.textContent=idle});return el}
async function compare(){const box=$('#cmp');try{const S=await strat();ROLL=(await load('trades.json')).find(s=>s.id==='_roll');state.pick=state.pick.filter(i=>S.some(s=>s.id===i));
 $('#chips').innerHTML=S.map(s=>`<button data-id="${s.id}" aria-pressed="${state.pick.includes(s.id)}" class="${state.pick.includes(s.id)?'on':''}" ${state.pick.length>2&&!state.pick.includes(s.id)?'disabled':''}>${esc(s.name)}<small>${s.tf}</small></button>`).join('');
 $$('#chips button').forEach(b=>b.onclick=()=>{const i=b.dataset.id;state.pick=state.pick.includes(i)?state.pick.filter(x=>x!==i):[...state.pick,i];compare()});
 const P=state.pick.map(i=>S.find(s=>s.id===i));if(P.length<2){box.innerHTML='<p>請再選策略，至少要 2 個才能比較。</p>';return}
 const a=P.map(s=>s.start).sort().at(-1),z=P.map(s=>s.end).sort()[0],k=a.replaceAll('-',''),cut=P.map(s=>s.t.filter(q=>q[0].slice(0,8)>=k)),dd=P.every(isD),R=cut.map((t,i)=>mark(calc(t),[[t,isD(P[i])]],dd,a)),all=mark(calc(sortT(cut.flat())),cut.map((t,i)=>[t,isD(P[i])]),dd,a);
 const worst=r=>{const e=Object.entries(r.y).sort((p,q)=>p[1]-q[1])[0];return e?`${e[0]}<br>${money(e[1])}`:'—'},row=(t,f)=>`<tr><th>${t}</th>${R.map(r=>`<td>${f(r)}</td>`).join('')}</tr>`;
 const sum=R.reduce((q,r)=>q+r.dd,0),ratio=r=>r.dd?r.net/r.dd:0,best=Math.max(...R.map(ratio)),edge=best>0?ratio(all)/best:9;
 box.innerHTML=`<p>共同期間：<b>${sl(a)}～${sl(z)}</b></p><h3>成績比較</h3><table class="cm"><thead><tr><th></th>${P.map((s,i)=>`<th><i class="l${i+1}"></i>${esc(s.name)}</th>`).join('')}</tr></thead><tbody>${row('淨損益',r=>money(r.net))}${row('交易次數',r=>n0(r.n))}${row('勝率',r=>(r.win*100).toFixed(1)+'%')}${row('獲利因子',r=>r.pf.toFixed(2))}${row('最大回撤',r=>`${n0(r.dd)}<br>${(r.ddp*100).toFixed(0)}%`)}${row('最差一年',worst)}</tbody></table><div id="cl"></div>
${P.length>2?`<h3>同時做這 ${P.length} 個，會怎樣？</h3><table><tr><th>合計淨損益</th><td>${money(all.net)} 元</td></tr><tr><th>合計最大回撤</th><td>${n0(all.dd)} 元（${(all.ddp*100).toFixed(0)}%）</td></tr><tr><th>各自最大回撤相加</th><td>${n0(sum)} 元</td></tr><tr><th>賺的錢是回撤的幾倍</th><td>組合 ${ratio(all).toFixed(1)} 倍；單獨做最好的是 ${best.toFixed(1)} 倍</td></tr></table>
<p><b>${all.net<=0?'這個組合扣掉成本後賠錢。':edge>1.1?'組合比單獨做划算：承受同樣的回撤，賺得比較多。':edge>.9?'組合和單獨做最好的那一個差不多，沒有明顯比較划算。':'組合沒有比較划算：單獨做表現最好的那一個，賺賠比例更好。'}</b></p><div id="al"></div>${bars(all.y)}
<p><small>每個策略各做 1 口，本金都算 30 萬。最多會同時持有 ${P.length} 口，保證金要準備 ${P.length} 口的份。最大回撤用每天日盤收盤價估算，有把持有中的帳面虧損算進去。</small></p>
`:`<p><button id="go">把「${esc(P[0].name)}」和「${esc(P[1].name)}」做成組合策略</button></p>`}
<details class="in"><summary>進出場條件</summary>${P.map((s,i)=>`<h4><i class="l${i+1}"></i>${esc(s.name)}（${s.tf}）</h4><table>${s.rule.map(q=>`<tr><th>${esc(q[0])}</th><td>${esc(q[1])}</td></tr>`).join('')}</table>`).join('')}</details>`;
 $('#cl').append(lines(P.map((s,i)=>({n:s.name,c:'s'+(i+1),r:R[i]}))));if(P.length>2)$('#al').append(lines([{n:'組合',c:'s0',r:all}]));else $('#go').onclick=()=>{state.A=P[0].id;state.B=P[1].id;state.mode='';show('M');scrollTo(0,0)}}catch(e){fail(box,e)}}

// 成本調整
async function costs(){const box=$('#cost');try{const S=await strat(),f=state.fee,p=state.slip,N=state.lots,M=state.margin;$('#fee').value=f;$('#slip').value=p;$('#feev').textContent=f+' 元';$('#slipv').textContent=p+' 點';
 $('#lots').value=N;$('#lotsv').textContent=N+' 口';if(document.activeElement!==$('#margin'))$('#margin').value=M;
 const need=N*M,left=CAP-need,mt=+$('#pF').dataset.maint,pts=Math.floor((CAP-N*mt)/(N*10));
 $('#need').innerHTML=need>CAP?`<b class="r">本金 30 萬不夠：做 ${N} 口要 ${n0(need)} 元保證金。</b>`:`做 ${N} 口，要押 <b>${n0(need)} 元</b>保證金，占本金 ${(need/CAP*100).toFixed(0)}%。剩下 ${n0(left)} 元用來承受虧損。<br>一進場就看錯的話，行情反向約 <b>${n0(pts)} 點</b>，就會被追繳保證金。`;
 const rows=S.map(s=>{let a=0,b=0,w=0,l=0;const nt=s.t.map(q=>{const v=q[5]+q[6]*(50-f-p*10);a+=q[5];b+=v;v>0?w+=v:l-=v;return[...q.slice(0,5),v]});const dd=Math.max(0,s.dd+calc(nt).dd-calc(s.t).dd);return{s,a,b,dd,max:Math.floor(CAP/(M+dd)),pf:l?w/l:0}}).sort((x,y)=>y.b-x.b),up=rows.filter(r=>r.a<=0&&r.b>0),dn=rows.filter(r=>r.a>0&&r.b<=0);
 const nm=x=>x.map(r=>r.s.name).join('、');
 const keepOpen=$('#cost details')?.open;box.innerHTML=`${up.length?`<p class="g"><b>改成這樣，由賠變賺：${nm(up)}</b></p>`:''}${dn.length?`<p class="r"><b>改成這樣，由賺變賠：${nm(dn)}</b></p>`:''}<details class="in" ${keepOpen?'open':''}><summary>每個策略建議最多幾口</summary><table class="cm"><thead><tr><th>策略</th><th>${N} 口損益</th><th>${N} 口最大回撤</th><th>建議最多</th></tr></thead><tbody>${rows.map(r=>`<tr><td><b>${esc(r.s.name)}</b><small>${r.s.tf}</small></td><td>${money(r.b*N)}<small>獲利因子 ${r.pf.toFixed(2)}</small></td><td>${n0(r.dd*N)}<small>本金的 ${(r.dd*N/CAP*100).toFixed(0)}%</small></td><td>${r.b<=0?'<b>不建議</b><small>賠錢</small>':`<b class="${N>r.max?'r':''}">${r.max} 口</b>${N>r.max?'<small>口數太多</small>':''}`}</td></tr>`).join('')}</tbody></table></details>`}catch(e){fail(box,e)}}

// 組合策略：兩個策略合成一個。價格先扣掉換月價差，才能跨換月計算
let ROLL;
const isD=s=>s.tf==='日K';
const cumR={};
function adjust(k){ // 時間 → 到那時為止的換月價差總和。k='d' 日K、's' 分鐘K
 const c=cumR[k]??=(()=>{let t=0;return ROLL[k].map(r=>[r[0],t+=r[1]])})();
 return t=>{let l=0,h=c.length;while(l<h){const m=l+h>>1;c[m][0]<=t?l=m+1:h=m}return l?c[l-1][1]:0}}
const late=t=>t.slice(0,8)+'2359';
function prep(s,both){ // 每筆 → {a,b:時間, s:方向, en,ex:調整後價格, p,z:真實價格, q:原始紀錄}
 const f=adjust(both?'d':'s'),adj=t=>f(isD(s)?late(t):t);
 return s.t.map(q=>({a:q[0],b:q[1],s:q[2],en:q[3]-adj(q[0]),ex:q[4]-adj(q[1]),p:q[3],z:q[4],d:isD(s),q}))}
const days={};
function dayset(k){return days[k]??=(()=>{const f=adjust(k),a=ROLL[k==='d'?'cd':'cs'];return{t:a.map(x=>x[0]+'1345'),c:a.map(x=>x[1]-f(k==='d'?late(x[0]):x[0]+'1345'))}})()}
// 用每天收盤價重算資金與最大回撤（含持有中的帳面損益）。list=[[交易, 是不是日K價格], …]
function mark(r,list,both,from){const k=both?'d':'s',D=dayset(k),f=adjust(k),n=D.t.length,E=new Float64Array(n),U=new Float64Array(n);
 const at=t=>{let l=0,h=n-1;while(l<h){const m=l+h>>1;D.t[m]>=t?h=m:l=m+1}return l};
 for(const [t,isDay] of list)for(const q of t){const i0=at(q[0]),i1=at(q[1]),en=q[3]-f(isDay?late(q[0]):q[0]);for(let i=i0;i<i1;i++)U[i]+=(D.c[i]-en)*q[2]*10-110;E[i1]+=q[5]}
 let e=CAP,pk=CAP,dd=0,ddp=0;const c=[[0,CAP]],s0=at(from.replaceAll('-','')+'0000');for(let i=s0;i<n;i++){e+=E[i];const v=e+U[i];pk=Math.max(pk,v);dd=Math.max(dd,pk-v);ddp=Math.max(ddp,(pk-v)/pk);if((i-s0)%4===0||i===n-1){const x=D.t[i];c.push([+new Date(+x.slice(0,4),x.slice(4,6)-1,+x.slice(6,8)),v])}}
 return Object.assign(r,{dd:Math.max(dd,r.dd),ddp:Math.max(ddp,r.ddp),c})}
const rolls=(a,b,both)=>(both?ROLL.d:ROLL.s).reduce((n,r)=>n+(r[0]>a&&r[0]<=b),0);
const filt=(X,Y)=>{let j=0;const o=[];for(const x of X){while(j<Y.length&&Y[j].b<=x.a)j++;const y=Y[j];if(y&&y.a<=x.a&&y.s===x.s)o.push(x.q)}return o};
function both(X,Y,dd){const o=[];let i=0,j=0;while(i<X.length&&j<Y.length){const x=X[i],y=Y[j],a=x.a>y.a?x:y,b=x.b<y.b?x:y;if(x.s===y.s&&a.a<b.b){const k=2+2*rolls(a.a,b.b,dd),v=(b.ex-a.en)*x.s*10-k*50-(a.p+b.z)*2e-4*(k/2);const q=[a.a,b.b,x.s,a.p,b.z,v,k,b.q[7]];q.d=a.d;o.push(q)}x.b<=y.b?i++:j++}return o}
const sortT=t=>t.sort((p,q)=>p[1]<q[1]?-1:p[1]>q[1]?1:0);
function modes(A,B,from=''){const dd=isD(A)&&isD(B),st=[A.start,B.start,from].sort().at(-1),k=st.replaceAll('-',''),X=prep(A,dd).filter(x=>x.a.slice(0,8)>=k),Y=prep(B,dd).filter(x=>x.a.slice(0,8)>=k);
 const a=X.map(x=>x.q),b=Y.map(x=>x.q),da=isD(A),db=isD(B),L={a:[[a,da]],b:[[b,db]],to:[[a,da],[b,db]],fa:[[filt(X,Y),da]],fb:[[filt(Y,X),db]]},r={st};
 // 同方向：每筆進場價可能來自日K或分鐘K，所以分開標記
 const w=both(X,Y,dd);L.bo=dd?[[w,true]]:da||db?[[w.filter(q=>q.d),true],[w.filter(q=>!q.d),false]]:[[w,false]];
 for(const k in L)r[k]=mark(calc(sortT(L[k].flatMap(x=>x[0]))),L[k],dd,st);
 return r}
const exBest=r=>r.net-Math.max(0,...Object.values(r.y));
const TXT=(A,B)=>({a:[`只做策略一`,''],b:[`只做策略二`,''],
 fa:[`策略一進出場，策略二看方向`,[`等「${A.name}」出現進場訊號。`,`看「${B.name}」當時手上的部位：同方向才進場；相反或空手就跳過這筆。`,`進場後完全照「${A.name}」的規則停損、出場。`]],
 fb:[`策略二進出場，策略一看方向`,[`等「${B.name}」出現進場訊號。`,`看「${A.name}」當時手上的部位：同方向才進場；相反或空手就跳過這筆。`,`進場後完全照「${B.name}」的規則停損、出場。`]],
 bo:['兩個同方向才持有',[`「${A.name}」和「${B.name}」手上都是多單（或都是空單）時，才進場 1 口。`,'其中一個先出場，就立刻跟著出場。','其他時間空手。']],
 to:['兩個各做各的',[`「${A.name}」做 1 口，「${B.name}」也做 1 口，互不影響。`,'最多會同時有 2 口，也可能一多一空互相抵銷。']]});
const ORDER=['fa','fb','bo','to'],SEG=[['2020','2022'],['2023','2024'],['2025','9999']];
const score=r=>r.dd?exBest(r)/r.dd:0;
async function combo(){const box=$('#mix');try{const raw=await load('trades.json'),S=raw.filter(s=>s.t&&!old(s.id));ROLL=raw.find(s=>s.id==='_roll');
 for(const [id,k] of [['#ma','A'],['#mb','B']]){const e=$(id);e.innerHTML=S.map(s=>`<option value="${s.id}">${esc(s.name)}（${s.tf}）</option>`).join('');e.value=state[k];e.onchange=()=>{state[k]=e.value;state.mode='';combo()}}
 const A=S.find(s=>s.id===state.A),B=S.find(s=>s.id===state.B);if(!A||!B||A===B){box.innerHTML='<p>請選兩個不同的策略。</p>';return}
 const m=modes(A,B),T=TXT(A,B),R={};for(const k of ['a','b',...ORDER])R[k]=m[k];
 const single=Math.max(score(R.a),score(R.b)),ok=ORDER.filter(k=>R[k].n>=60&&exBest(R[k])>0).sort((x,y)=>score(R[y])-score(R[x])),top=ok[0]&&score(R[ok[0]])>single*1.1?ok[0]:null;
 if(!ORDER.includes(state.mode))state.mode=top||'fa';const c=state.mode,r=R[c],z=[A.end,B.end].sort()[0];
 const line=k=>{const q=R[k];return`<tr class="${k===c?'sel':''}"><td>${ORDER.includes(k)?`<button class="lk" data-m="${k}" aria-pressed="${k===c}">${T[k][0]}</button>`:T[k][0]}${k===top?'<small>建議先看</small>':''}</td><td>${money(q.net)}<small>${n0(q.n)} 次</small></td><td>${q.n?money(exBest(q)):'—'}</td><td>${n0(q.dd)}</td></tr>`};
 box.innerHTML=`<p>共同期間：<b>${sl(m.st)}～${sl(z)}</b></p><p><b>${top?`建議先看「${T[top][0]}」：扣掉最賺的一年後，承受同樣的回撤，賺得比單獨做多。`:'這兩個策略不管怎麼合，都沒有明顯比單獨做好，建議換一組。'}</b></p><p><small>按藍字可以看那種做法的規則和成績。</small></p>
<table class="cm mx"><thead><tr><th>做法</th><th>淨損益</th><th>扣掉最賺的一年</th><th>最大回撤</th></tr></thead><tbody>${['a','b',...ORDER].map(line).join('')}</tbody></table>
<h3>${T[c][0]}</h3><ol>${T[c][1].map(x=>`<li>${x}</li>`).join('')}</ol>${r.n?`<table><tr><th>淨損益</th><td>${money(r.net)} 元</td></tr><tr><th>交易次數／勝率</th><td>${n0(r.n)} 次／${(r.win*100).toFixed(1)}%</td></tr><tr><th>獲利因子</th><td>${r.pf.toFixed(2)}</td></tr><tr><th>最大回撤</th><td>${n0(r.dd)} 元（${(r.ddp*100).toFixed(0)}%）</td></tr><tr><th>最少保證金</th><td>${n0(state.margin*(c==='to'?2:1))} 元（${c==='to'?2:1} 口）</td></tr></table>${r.n<60?'<p class="r"><b>交易次數太少，成績參考價值不高。</b></p>':''}<div id="ml"></div>${bars(r.y)}`:'<p>這種做法沒有任何交易。</p>'}
<details class="in"><summary>兩個策略的原始規則</summary>${[A,B].map(s=>`<h4>${esc(s.name)}（${s.tf}）</h4><table>${s.rule.map(q=>`<tr><th>${esc(q[0])}</th><td>${esc(q[1])}</td></tr>`).join('')}</table>`).join('')}</details>`;
 if(r.n)$('#ml').append(lines([{n:'組合',c:'s0',r}]));
 $$('.lk',box).forEach(b=>b.onclick=()=>{state.mode=b.dataset.m;combo()});
 if(!$('#best').dataset.done){$('#best').dataset.done=1;setTimeout(()=>best(S),30)}}catch(e){fail(box,e)}}
function scan(S){const out=[];let n=0;for(let i=0;i<S.length;i++)for(let j=i+1;j<S.length;j++){const m=modes(S[i],S[j],'2020-03-02');for(const k of ORDER){n++;const r=m[k];if(r.n<100||exBest(r)<=0)continue;const seg=SEG.every(([a,b])=>Object.entries(r.y).reduce((q,[y,v])=>q+(y>=a&&y<=b?v:0),0)>0);if(seg)out.push({A:S[i],B:S[j],k,r})}}
 return{n,out:out.sort((x,y)=>score(y.r)-score(x.r))}}
function best(S){const {n,out}=scan(S),seen={},pick=out.filter(o=>{const pr=o.A.id+o.B.id;if(seen[pr])return false;seen[pr]=1;for(const x of [o.A.id,o.B.id])if((seen[x]||0)>=2)return false;seen[o.A.id]=(seen[o.A.id]||0)+1;seen[o.B.id]=(seen[o.B.id]||0)+1;return true}).slice(0,5);
 $('#best').innerHTML=pick.length?`<p>我把 21 選 2 的每種做法都算過，共 ${n0(n)} 種。下面這些三段期間都賺，扣掉最賺的一年也還是賺。</p>`.replace('21 選 2',`${S.length} 選 2`)+pick.map((o,i)=>`<button class="bc" data-i="${i}"><b>${TXT(o.A,o.B)[o.k][0]}</b><span>策略一：${esc(o.A.name)}<br>策略二：${esc(o.B.name)}<br>${money(o.r.net)}，扣掉最賺的一年 ${money(exBest(o.r))}<br>最大回撤 ${n0(o.r.dd)}，${n0(o.r.n)} 次</span></button>`).join('')+`<p><small>都從 2020 年 3 月起算。一次測 ${n0(n)} 種，一定會有幾種只是運氣好，請當成研究起點，不要直接用真錢。</small></p>`:'<p>目前沒有組合通過這些條件。</p>';
 $$('.bc').forEach(b=>b.onclick=()=>{const o=pick[b.dataset.i];state.A=o.A.id;state.B=o.B.id;state.mode=o.k;combo();$('#mix').scrollIntoView({behavior:'smooth'})})}
self.__scan=async()=>{const raw=await load('trades.json');ROLL=raw.find(s=>s.id==='_roll');return scan(raw.filter(s=>s.t))};
$('#fee').oninput=e=>{state.fee=+e.target.value;costs()};$('#slip').oninput=e=>{state.slip=+e.target.value;costs()};$('#lots').oninput=e=>{state.lots=+e.target.value;costs()};$('#margin').oninput=e=>{const v=+e.target.value;if(v>=1000){state.margin=v;costs()}};$('#reset').onclick=()=>{Object.assign(state,{fee:30,slip:2,lots:1,margin:+$('#pF').dataset.margin});$('#margin').value=state.margin;costs()};

// 全市場：關注、搜尋、篩選。每檔的欄位順序見 universe.py 的 pack()
const WDEF={tw:['0050','0056','2330','2317','2454','2382'],us:['AAPL','NVDA','MSFT','GOOG','META','TSLA','ANT']},UI={tw:{q:'',v:'',o:'v',n:20},us:{q:'',v:'',o:'v',n:20}};
const watch=mk=>{try{const a=JSON.parse(localStorage.getItem('watch_'+mk));if(Array.isArray(a))return a}catch{}return state['w_'+mk]||WDEF[mk]},setWatch=(mk,a)=>{state['w_'+mk]=a;try{localStorage.setItem('watch_'+mk,JSON.stringify(a))}catch{}};
const dec=v=>v.toLocaleString('en-US',{maximumFractionDigits:2});
const side=(s,mk)=>s==null?9:mk==='us'?s:s>=2?1:s<0?-1:0,TAG={tw:s=>s==null?'不評':s>=2?'偏多':s===1?'略偏多':s===0?'中性':'偏弱',us:s=>s==null?'新上市':s>0?'向上':s<0?'向下':'盤整'};
const HIST={2:'過去同樣判斷的股票，20 天後平均比其他股票多賺 1.6%，56% 贏過一半的股票。',1:'過去同樣判斷的股票，20 天後平均比其他股票多賺 0.8%，55% 贏過一半的股票。',0:'過去同樣判斷的股票，表現和其他股票差不多，沒有優勢。','-1':'過去同樣判斷的股票，20 天後平均比其他股票少賺 0.6%。'};
function stk(r,mk){const Q=r.q,lp=Q?Q[0]:r[2],lc=Q?Q[1]:r[3], [c,nm,px,ch,sc,hi,m20,m60,i5,f5,vr,brk,inv,lo,up,,,rs]=r,v=side(sc,mk),cls=v===1||(mk==='tw'&&sc===1)?'up':v===-1?'dn':'mid',on=watch(mk).includes(c),tw=mk==='tw',nw=!tw&&sc==null,ma=px>Math.max(m20,m60)?1:px<Math.min(m20,m60)?-1:0;
 const net=(n,x)=>x==null?'':`${n}${x>0?'買超':x<0?'賣超':'沒有買賣'}${x?` ${Math.abs(x)}%`:''}`;
 const T=nw?[[0,'位置',`離上市後最高價 ${Math.abs(hi)}%。在月線 ${dec(m20)} ${px>m20?'之上':'之下'}，上市還不久，${m60==null?'沒有季線':'資料還不夠'}`,'新上市']]:[[hi>-5?1:hi<-30?-1:0,'位置',`離一年最高價 ${Math.abs(hi)}%。在月線 ${dec(m20)}、季線 ${dec(m60)} ${ma>0?'之上':ma<0?'之下':'之間'}`,hi>-5?'近高點':hi<-30?'離很遠':'中間']];
 if(tw&&i5!=null)T.push([i5>2?1:f5<0&&i5<=0?-1:0,'三大法人',`5 天占成交量：${net('投信',i5)}，${net('外資',f5)}`,i5>2?'投信買':f5<0&&i5<=0?'都沒買':'普通']);
 T.push([brk?1:0,'成交量',`今天是 20 天平均的 ${vr} 倍${brk?'。最近放量創一年新高':''}`,brk?'放量新高':vr>=1.5?'量大':vr<=.6?'量小':'正常']);
 if(!tw&&rs!=null)T.push([rs>=80?1:rs<20?-1:0,'強弱',`最近半年漲幅贏過 ${rs}% 的美股`,rs>=80?'強':rs<20?'弱':'中等']);
 const L=nw?['<p>上市還不到半年，資料不夠，先只列現況，不判斷趨勢。</p>']:[];if(tw)L.push(sc==null?`<p>${c[0]==='0'?'ETF 沒有測過，只列現況。':'成交太少或資料不夠，只列現況。'}</p>`:`<p>${HIST[sc>=2?2:sc<0?-1:sc]}</p>`);
 if(Q&&Q[0]!==px)L.push(`<p>上面是 ${esc(Q[2])} 的報價。判斷和這裡的數字，用 ${esc(r[16].slice(5).replace('-','/'))} 收盤價 ${dec(px)} 算。</p>`);
 if(inv!=null)L.push(`<div><span>什麼時候判斷就不算數</span><b>收盤${sc>0?'跌破':'站上'} ${dec(inv)}</b></div>`);
 if(lo!=null)L.push(`<div><span>放 20 天，8 成機會落在</span><b>${dec(px*(1+lo/100))}～${dec(px*(1+up/100))}</b><small>${lo}%～+${up}%</small></div>`.replace('-','−'));
 return`<details class="stk ${cls}"><summary><span class="nm"><b>${esc(nm)}</b><small>${esc(c)}${Q?`<i>${esc(Q[2])}</i>`:''}</small></span><span class="px"><b class="num">${dec(lp)}</b><small class="${lc>0?'g':lc<0?'r':''}">${lc>0?'+':lc<0?'−':''}${Math.abs(lc).toFixed(2)}%</small></span><strong${mk==='tw'&&sc===1?' class="sm"':''}>${TAG[mk](sc)}</strong></summary><ul class="why">${T.map(t=>`<li class="${t[0]>0?'up':t[0]<0?'dn':'mid'}"><span>${t[3]}</span><div><b>${t[1]}</b><p>${t[2]}</p></div></li>`).join('')}</ul><div class="odds">${L.join('')}</div><button class="star" data-star="${esc(c)}">${on?'從關注移除':'加到關注'}</button></details>`}
async function market(mk){const W=$(`[data-watch="${mk}"]`),L=$(`[data-list="${mk}"]`),F=$(`[data-find="${mk}"]`),N=$(`[data-cnt="${mk}"]`),u=UI[mk];try{const J=await load('all.json'),A=J[mk],q=J.q;if(q)A.forEach(r=>{const z=q[mk][r[0]];if(z)r.q=[z[0],z[1],q.L[z[2]]]});const cg=r=>r.q?r.q[1]:r[3];
 const stars=box=>$$('[data-star]',box).forEach(b=>b.onclick=()=>{const c=b.dataset.star,a=watch(mk);setWatch(mk,a.includes(c)?a.filter(x=>x!==c):[...a,c]);dw();dl()});
 const dw=()=>{const M=new Map(A.map(r=>[r[0],r])),R=watch(mk).map(c=>M.get(c)).filter(Boolean);W.innerHTML=R.length?R.map(r=>stk(r,mk)).join(''):'<p>還沒有關注的股票。在下面搜尋，點開後按「加到關注」。</p>';stars(W)};
 const dl=()=>{const q=u.q.trim().toUpperCase();let R=A.filter(r=>(!q||r[0].toUpperCase().startsWith(q)||r[1].toUpperCase().includes(q))&&(u.v===''||side(r[4],mk)===+u.v));if(u.o!=='v')R=[...R].sort((a,b)=>u.o==='u'?cg(b)-cg(a):cg(a)-cg(b));if(q)R=[...R].sort((a,b)=>(b[0].toUpperCase()===q)-(a[0].toUpperCase()===q));
  N.textContent=R.length?`找到 ${n0(R.length)} 檔，點一檔看原因。`:'找不到，換個代號或名稱試試。';L.innerHTML=R.slice(0,u.n).map(r=>stk(r,mk)).join('')+(R.length>u.n?'<button class="more1">再看 20 檔</button>':'');stars(L);const m=$('.more1',L);if(m)m.onclick=()=>{u.n+=20;dl()};$$('.seg button',F).forEach(b=>{const on=b.dataset.v===u.v;b.classList.toggle('on',on);b.setAttribute('aria-pressed',on)})};
 $('input',F).oninput=e=>{u.q=e.target.value;u.n=20;dl()};$('select',F).onchange=e=>{u.o=e.target.value;u.n=20;dl()};$$('.seg button',F).forEach(b=>b.onclick=()=>{u.v=b.dataset.v;u.n=20;dl()});dw();dl()}catch(e){fail(W,e)}}

// 策略清單：精選／全部
const list=()=>{const all=state.view==='A',o=all?state.sort:'rank',C=$$('#list>.card');$$('#view button').forEach(b=>{const on=b.dataset.v===state.view;b.classList.toggle('on',on);b.setAttribute('aria-pressed',on)});$('#filter').hidden=!all;$('#sort').value=o;$('#tf').value=state.tf;
 C.sort((a,b)=>(o==='dd'||o==='rank'?1:-1)*(a.dataset[o]-b.dataset[o])).forEach(c=>{c.hidden=all?!(state.tf==='A'||c.dataset.tf===state.tf):+c.dataset.rank>4;$('#list').append(c)});
 const n=C.filter(c=>!c.hidden),w=n.filter(c=>+c.dataset.net>0).length;$('#count').textContent=all?`${n.length} 個策略，${w} 個賺、${n.length-w} 個賠。`:'點一下看怎麼進出場。金額是台指期 1 口、扣掉成本後的總損益（元）。'};
$$('#view button').forEach(b=>b.onclick=()=>{state.view=b.dataset.v;list()});$('#tf').onchange=e=>{state.tf=e.target.value;list()};$('#sort').onchange=e=>{state.sort=e.target.value;list()};
const go=k=>{show(k);scrollTo(0,0)};
// 程式碼：選策略、選語言、複製
const HOW={tv:['打開 TradingView 的微台圖表（TAIFEX:TMF1!），%都能跑。這個策略原本設計給 <b>@</b>。','按下方的「Pine 編輯器」，把原本的內容全部刪掉，貼上程式碼。','按「新增至圖表」，就會看到進出場箭頭和回測結果。','想收到提醒：按鬧鐘圖示，條件選這個策略，訊息欄填 <code>{{strategy.order.alert_message}}</code>。'],
 py:['電腦要先安裝 Python，再執行 <code>pip install pandas pyarrow</code>。','把程式碼貼到記事本，存成 <code>#.py</code>。','執行 <code>python #.py</code>，會自動下載真實行情，算出成績，並存下每一筆交易。']};
const nmOf=i=>$('#c-'+i+' .who b').textContent;
const copyIt=async src=>{let ok=false;try{await navigator.clipboard.writeText(src);ok=true}catch{const a=document.createElement('textarea');a.value=src;a.style.cssText='position:fixed;opacity:0';document.body.append(a);a.select();try{ok=document.execCommand('copy')}catch{}a.remove()}
  if(!ok){const r=document.createRange();r.selectNodeContents($('#src'));const g=getSelection();g.removeAllRanges();g.addRange(r)}$('#copied').innerHTML=ok?`<b>已複製，共 ${n0(src.split('\n').length)} 行。</b>`:'<b>這裡不能自動複製。下面的程式碼已經全選，請按 Ctrl+C（手機請長按再選「複製」）。</b>'};
const stockCode=(box,id,l,mk,src)=>{const tw=mk==='tw',how=l==='tv'?[`打開 TradingView 的${tw?'台股':'美股'}圖表，例如 <b>${tw?'TWSE:2330':'NASDAQ:AAPL'}</b>，週期切到 <b>1 天</b>。`,HOW.tv[1],HOW.tv[2],HOW.tv[3]]:[HOW.py[0],HOW.py[1],HOW.py[2],'想換股票，就改檔案上方 <code>SYMBOL</code> 後面的代號。'];
 box.innerHTML=`<p><button class="pri" id="copy">複製${tw?'台股':'美股'}版 ${l==='tv'?'TradingView':'Python'} 程式碼</button></p><p id="copied" role="status"></p><h3>怎麼用</h3><ol>${how.map(t=>`<li>${t.replaceAll('#.py',nmOf(id).replaceAll(' ','_')+'.py')}</li>`).join('')}</ol><p class="note">股票版只做多，每次用全部資金。${l==='tv'?'用模擬器和真實行情比對過進場日期，還沒有在 TradingView 上實際跑過。TradingView 預設沒有還原配息，成績會和網站不同，可以在圖表打開「調整股息」。':'算出來的成績和網站相同。'}</p><h3>程式碼內容</h3><pre id="src" tabindex="0"></pre>`;$('#src').textContent=src;$('#copy').onclick=()=>copyIt(src)};
async function codes(){const box=$('#codebox'),id=state.cs,l=state.lang,cs=$('#cs');if(![...cs.options].some(o=>o.value===id)&&$('#c-'+id))cs.add(new Option(nmOf(id)+'（待研究）',id));cs.value=id;$$('#lang button').forEach(b=>{const on=b.dataset.l===l;b.classList.toggle('on',on);b.setAttribute('aria-pressed',on)});
 try{const x=(await load('codes.json'))[id],mk=state.mk;$$('#mk button').forEach(b=>{const on=b.dataset.m===mk;b.classList.toggle('on',on);b.setAttribute('aria-pressed',on)});if(state.cs!==id||state.lang!==l)return;const src=x?.[mk?l+'_'+mk:l];if(mk&&!src){box.innerHTML='<p>這個策略要看盤中時間，沒有股票版本。請切回台指期。</p>';return}if(!src){box.innerHTML='<p>這個策略還沒有 TradingView 版本，請先看 Python。</p>';return}
 const tf=$('#c-'+id).dataset.tf,k=x.chk,early=tf==='5'||tf==='15';
 const chk=l==='py'?'可以單獨執行，用原本設計的週期時，成績和網站相同。想換K線，就改檔案裡 <code>TF = </code> 後面的數字。':k?`${+id.slice(1)<28?'2026/12/28 已經在 TradingView 實際跑過，沒有錯誤。':'還沒有在 TradingView 上實際跑過。'}<br>用模擬器和真實行情逐筆比對：用原本設計的週期，網站 ${n0(k.n)} 筆，其中 ${n0(k.same)} 筆的進場時間和方向相同（${(Math.floor(k.same/k.n*1000)/10).toFixed(1)}%）。`+(early?`損益：網站 ${n0(k.site)} 元，這個版本約 ${n0(k.net)} 元。`:''):'這個版本還沒有逐筆比對過，請先核對箭頭位置。';
 if(mk){stockCode(box,id,l,mk,src);return}
 box.innerHTML=`<p><button class="pri" id="copy">複製 ${l==='tv'?'TradingView':'Python'} 程式碼</button></p><p id="copied" role="status"></p><p class="verdict">${esc(x.best)}。<button class="lk" id="seeTf">看每種K線的成績</button></p><h3>怎麼用</h3><ol>${HOW[l].map(t=>`<li>${t.replaceAll('#.py',nmOf(id).replaceAll(' ','_')+'.py').replace('%都能跑',early||id==='S23'||id==='S27'?'5～60 分鐘都能跑（日K 看不到盤中時間，不會有訊號）':'任何週期都能跑').replace('<b>@</b>',`<b>${tf==='D'?'1 天':tf+' 分鐘'}</b>`)}</li>`).join('')}</ol><h3>和網站一樣嗎？</h3><p>${chk}${l==='tv'&&x.diff?'<br>'+esc(x.diff):''}</p><h3>程式碼內容</h3><pre id="src" tabindex="0"></pre>`;
 $('#src').textContent=src;$('#seeTf').onclick=()=>openCard(id);$('#copy').onclick=()=>copyIt(src)}catch(e){fail(box,e)}}
$('#cs').onchange=e=>{state.cs=e.target.value;codes()};$$('#mk button').forEach(b=>b.onclick=()=>{state.mk=b.dataset.m;codes()});$$('#lang button').forEach(b=>b.onclick=()=>{state.lang=b.dataset.l;codes()});

// 填現價，重新判斷趨勢；清空就還原
const F1=$('#vy li'),orig={t:$('#vt').innerHTML,w:$('#vw').textContent,c:$('#vw').className,s:$('#vs').innerHTML,h:F1.innerHTML,k:F1.className};
const tryNow=()=>{const p=+$('#now').value,d=$('#try').dataset,c=+d.c,a=+d.ma20,b=+d.ma60,ok=p>1000,v=p>Math.max(a,b)?1:p<Math.min(a,b)?-1:0,k=v>0?'up':v<0?'dn':'mid';
 $('#vt').innerHTML=ok?`用你填的 ${n0(p)} 重新判斷`:orig.t;$('#vw').textContent=ok?(v>0?'趨勢偏多':v<0?'趨勢偏空':'盤整'):orig.w;$('#vw').className=ok?k:orig.c;
 $('#vs').innerHTML=!ok?orig.s:Math.abs(p-c)>c*.12?'和上個日盤收盤差超過 12%，請確認價格有沒有打錯。':`比上個日盤收盤${p>=c?'漲':'跌'} ${n0(Math.abs(p-c))} 點，在月線、季線${v>0?'之上':v<0?'之下':'之間'}`;
 F1.className=ok?k:orig.k;F1.innerHTML=ok?`<span>${v>0?'偏多':v<0?'偏空':'中性'}</span><div><b>趨勢</b><p>現在 ${n0(p)}。月線 ${n0(a)}，季線 ${n0(b)}</p></div>`:orig.h};
$('#now').oninput=e=>{state.now=e.target.value;tryNow()};

// 更新按鈕：請排程立刻重抓行情、重算、更新這個網頁
const TASK='trig_01QAzfwoLgR3Uw7AvvaURNUC',CONN='Claude Code Remote',BUILT=+$('.upd').dataset.built*1000,sleep=t=>new Promise(r=>setTimeout(r,t));
const say=(t,busy)=>{$$('[data-msg]').forEach(e=>e.textContent=t);$$('[data-upd]').forEach(b=>{b.disabled=!!busy;b.textContent=busy?'更新中':'更新'})};
const keep=v=>{try{v?localStorage.setItem('upd',v):localStorage.removeItem('upd')}catch{}},kept=()=>{try{return+localStorage.getItem('upd')||0}catch{return 0}};
const ERR={server_not_connected:'這裡連不到排程功能。請在電腦或手機的 claude.ai 打開這個網站再按一次。',consent_required:'需要你先按「允許」，才能從這裡啟動更新。請再按一次。',approval_required:'需要你先按「允許」，才能從這裡啟動更新。請再按一次。',not_granted:'需要你先按「允許」，才能從這裡啟動更新。請再按一次。',needs_reauth:'排程功能要重新登入，請到 claude.ai 的連接器設定處理。',rate_limited:'按太多次了，請過幾分鐘再試。'};
let running=false;
async function follow(mcp,t0){running=true;while(Date.now()-t0<10*60e3){const s=Math.round((Date.now()-t0)/1000);say(`更新中，已經 ${Math.floor(s/60)} 分 ${s%60} 秒。通常要 2～4 分鐘，完成後網頁會自己換成新的。`,true);
  if(s>45&&s%20<5&&mcp){try{const r=await mcp.callTool(CONN,'list_triggers',{limit:50},{cache:false});let p=r.payload;if(typeof p==='string')p=JSON.parse(p);const q=(p?.data||[]).find(x=>x.id===TASK)?.last_run;
   if(q&&Date.parse(q.fired_at)>t0-60e3&&q.finished_at){keep();running=false;say(/SUCCEEDED/.test(q.status)?'更新完成。如果畫面沒有變，請重新整理網頁。':'這次更新失敗了，網站還是舊資料。請再按一次。');return}}catch{}}
  await sleep(5000)}keep();running=false;say('等了 10 分鐘還沒完成。請重新整理網頁看看，或再按一次。')}
async function update(){if(running)return;running=true;say('正在啟動更新…',true);try{const mcp=await window.claude?.use?.('mcp');if(!mcp)throw{code:'server_not_connected'};await mcp.callTool(CONN,'fire_trigger',{trigger_id:TASK});const t=Date.now();keep(t);follow(mcp,t)}catch(e){running=false;say(ERR[e?.code]||'沒有啟動成功，網站還是舊資料。請等一下再按一次。')}}
$$('[data-upd]').forEach(b=>b.onclick=update);
{const t=kept();if(t&&BUILT>t){keep();say('更新完成，這是剛剛重算的結果。')}else if(t&&Date.now()-t<10*60e3){say('更新中…',true);(async()=>follow(await window.claude?.use?.('mcp'),t))()}else if(t)keep()}
$$('nav button').forEach(b=>b.onclick=()=>go(b.dataset.k));$$('[data-go]').forEach(b=>b.onclick=()=>go(b.dataset.go));$$('[data-code]').forEach(b=>b.onclick=()=>{state.cs=b.dataset.code;go('P')});$$('#sub button').forEach(b=>b.onclick=()=>go(b.dataset.t));
const openCard=i=>{const c=$('#c-'+i);if(old(i)){go('R');c.open=true;c.scrollIntoView();return}if(c.hidden){state.view='A';state.tf='A';list()}go('S');c.open=true;c.scrollIntoView()};$$('[data-open]').forEach(b=>b.onclick=()=>openCard(b.dataset.open));
const hot=window.claude?.hot, start=d=>{if(d?.view)Object.assign(state,d);list();if(state.now){$('#now').value=state.now;tryNow()}show($('#p'+state.tab)?state.tab:'W')};
hot?.snapshot?.(()=>state);hot?.ready?hot.ready(start):start(hot?.data);
}
