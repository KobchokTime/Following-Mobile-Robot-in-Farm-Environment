const $=id=>document.getElementById(id), labels={P:'H+P',N:'N',O:'O'}, names={P:'Path Memory',N:'Curve planning',O:'Trajectory optimization'}
const codes={
 chosen:['เลือกแล้ว','#57e7b4','ผ่านเกณฑ์และถูกเลือก'],
 confirm:['รอยืนยัน','#ffd369','รอสแกนที่ผ่านอีกครั้ง ห่างกัน 0.06–0.14 วินาที'],
 rank:['ยังไม่ตรวจต่อ','#6d94bc','ผ่านระยะเบื้องต้น แต่พบทางอันดับดีกว่าก่อน'],
 gap:['ชิดเกินไป','#ff7570','ระยะต่ำสุดระหว่างวิ่งหรือเบรกต่ำกว่า 8.3 ซม.'],
 reserve:['ระยะเผื่อไม่พอ','#ffa64b','ผ่าน 8.3 ซม. แต่ขาดระยะเผื่อจากความเร็ว การหมุน หรือการเข้าใกล้'],
 restart:['ออกตัวไม่ได้','#d39bff','หลังหยุดต้องเหลือระยะสำรองอย่างน้อย 1 ซม.'],
 turn:['หมุนผิดเงื่อนไข','#f688bc','หมุนอยู่กับที่สวนทาง เกินมุมที่ขอ หรือไม่มีคำขอเลี้ยว'],
 zero:['ไม่มีการเคลื่อนที่','#adbad1','ความเร็วและอัตราหมุนต่ำกว่าเกณฑ์'],
 limit:['ถูกจำกัดความเร็ว','#fd91d6','หลังจำกัดความเร็ว ทางนี้ไม่เคลื่อนที่หรือหมุนผิดเงื่อนไข'],
 recheck:['ตรวจซ้ำไม่ผ่าน','#f8cb88','หลังปรับความเร็ว ระยะเผื่อติดลบ']
}
const actions={go:'ไปต่อ',release:'ออกตัว',blocked:'ไม่มีทางผ่าน',confirm:'รอยืนยัน'}
const css=`
*{box-sizing:border-box}
:root{color-scheme:dark;--fg:#ebf3fc;--mut:#96adbf;--teal:#59e5be;--line:#263747;--red:#ff837b}
body{margin:0 auto;max-width:1760px;padding:18px 2.3vw;background:#080e15;color:var(--fg);font:14px/1.5 'Segoe UI',Tahoma,sans-serif}
header,nav,.row,.info,.legend,.pills,.ctrl{display:flex;align-items:center;gap:9px;flex-wrap:wrap}
header,.row{justify-content:space-between}
h1,h2,p{margin:0}h1{font-size:clamp(21px,2vw,32px);letter-spacing:-.5px}h2{font:700 23px Consolas}
em,small,footer,.legend{font-size:12px;color:var(--mut);font-style:normal}
em{color:var(--teal);letter-spacing:2px;font:600 11px Consolas}
b,output{font-family:Consolas,monospace;font-variant-numeric:tabular-nums}
button,select{padding:5px 10px;border-radius:6px;border:1px solid #334a61;color:var(--fg);background:#152332;font:inherit;cursor:pointer}
button:hover,select:hover,button.active{border-color:var(--teal);color:var(--teal)}
button:disabled{opacity:.45;cursor:default}
#live,#status,output{color:var(--teal)}#status{text-align:right}
#progress{height:3px;background:var(--line);margin:11px 0}#progress div{height:100%;background:var(--teal)}
#cards{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}
article{background:#101a25;border:1px solid var(--line);border-radius:12px;overflow:hidden}
.top{padding:10px 13px}.mode{font-weight:600}.metrics{display:grid;grid-template-columns:repeat(3,1fr);gap:4px;margin-top:7px;font-size:12px;color:var(--mut)}
.metrics b{display:block;font-size:17px;color:var(--fg)}
canvas{width:100%;display:block;background:#0a131d;cursor:crosshair}
.info{padding:6px 11px;background:#142232;justify-content:space-between;font-size:12px}
.bottom{padding:10px 12px}.pills{gap:5px;min-height:56px;align-content:flex-start}
.pills button{font-size:12px;padding:3px 6px;background:#0d1721;color:var(--ink);border-color:#304052}
.pills button[aria-pressed=true]{border-color:var(--ink);background:#203144}
.explain{padding:8px 0 7px;min-height:86px;font-size:13px}.explain small{display:block;margin-top:3px}
.list{max-height:207px;overflow:auto;scrollbar-width:thin;border-top:1px solid var(--line)}
table{border-spacing:0;width:100%;font-size:12px;text-align:right}
th{position:sticky;top:0;background:#172636;color:#a9bed2;font-weight:500}
td,th{padding:4px 5px;white-space:nowrap}td{font:13px Consolas}
td:last-child,th:last-child{text-align:left;font:12px 'Segoe UI',Tahoma}tbody tr{cursor:pointer}
tr.on,tr:hover{background:#263a4e}tbody tr:focus{outline:1px solid var(--teal)}
.legend{margin:7px 0 10px;gap:14px}input{accent-color:var(--teal)}
#rail{position:relative;margin:7px 8px 6px 0;flex:1;min-width:190px;height:31px}
#seek{position:absolute;width:calc(100% + 14px);margin:0;left:-7px;bottom:0;height:31px;appearance:none;cursor:pointer;background:transparent}
#seek::-webkit-slider-thumb{appearance:none;height:31px;width:5px;background:white;box-shadow:0 0 2px black}
#bands{display:grid;gap:3px;height:100%;padding:2px 0}#bands div{border-radius:2px}
#status b{font-size:18px}output{font-size:19px}footer{padding:12px 0}summary{cursor:pointer;color:#c8ddef}
#insight{border-left:3px solid #48879d;padding:6px 12px;background:#101c29;margin:6px 0}
@media(max-width:970px){#cards{gap:5px}.top,.bottom{padding:6px}.info{gap:2px}.metrics b{font-size:14px}td,th{padding:3px}body{padding:10px}}
@media(max-width:740px){#cards{grid-template-columns:repeat(3,315px);overflow:auto}#rail{min-width:150px}}
`
let index=0,review=null,num=0,playing=false,token=0,lastTime,first=true,shown=0
const filters={},focus={},keyBy={},cm=x=>(100*x).toFixed(2),fmt=x=>x.toFixed(2)
const frameSet=()=>review||series
function build(){
 $('app').innerHTML=`<style>${css}</style><header><div><em>FOLLOWER SIM &nbsp; / &nbsp; TREE OCCLUSION &nbsp; / &nbsp; 03 MODELS</em><h1>เส้นทางหลบต้นไม้และเหตุผลที่หยุด</h1></div><div id="status"></div></header>
 <div id="progress"><div></div></div>
 <nav><button id="live">● สด</button><select id="round" aria-label="เลือกรอบ"></select>
 <button id="back">−0.1 s</button><button id="play">▶ เล่น</button><button id="next">+0.1 s</button><select id="speed" aria-label="ความเร็ว"><option>0.25</option><option>0.5</option><option selected>1</option><option>2</option><option>4</option></select>×
 <div id="rail"><div id="bands"></div><input aria-label="เวลา" id="seek" type="range" min="0" max="300" value="0"></div><output id="time"></output>
 <button id="jump">จุดหยุดถัดไป</button></nav>
 <div id="insight"></div>
 <details id="summary" style="margin:6px 0"><summary>วิเคราะห์ช่วงค้างจากบันทึกฉากต้นไม้ 100 รอบต่อรุ่น</summary><div id="report"></div></details>
 <div class="legend"><span style="color:#57e7b4">━ เลือกแล้ว</span><span style="color:#ff7570">━ ชิดเกินไป</span><span style="color:#ffa64b">━ ระยะเผื่อ</span><span style="color:#779ec5">━ ยังไม่ตรวจต่อ</span><span style="color:#8dd5ff">• LiDAR</span><span style="color:#d39bff">• ความจำสิ่งกีดขวาง</span><label><input id="adas" type="checkbox" checked> ADAS</label><label><input id="brake" type="checkbox" checked> เส้นประเบรกของทางที่ชี้</label><small>แถบเวลาเรียง H+P / N / O จากบนลงล่าง</small></div>
 <main id="cards">${arms.map(a=>`<article><div class="top"><div class="row"><div class="ctrl"><h2>${labels[a]}</h2><small>${names[a]}</small></div><div id="mode${a}" class="mode"></div></div><div class="metrics" id="metrics${a}"></div></div>
 <canvas id="map${a}" width="1020" height="610"></canvas><div class="info" id="info${a}"></div>
 <div class="bottom"><div class="pills" id="pills${a}"></div><div class="explain" id="ex${a}"></div><div class="list" id="list${a}"></div></div></article>`).join('')}</main>
 <footer>เลือกเหตุผลเพื่อกรอง แล้วคลิกเส้นบนแผนที่หรือแถวในตารางเพื่อดูรายละเอียด • v เป็น m/s และ ω เป็น rad/s • ระยะในตารางเป็น ซม. • เส้นที่ทับกันและคำสั่งหมุนอยู่กับที่แยกดูได้จากเลขทาง
 <details><summary>วิธีอ่านและข้อจำกัด</summary>แสดงทุกคู่ความเร็วที่ตัววางทางสร้างจริงในรอบนั้น เส้นทึบแสดงวิถีจุดกึ่งกลางหุ่นล่วงหน้า 1.1 วินาที เส้นประแสดงทางเบรก ระยะเผื่อวัดจากขอบสี่เหลี่ยมของหุ่นถึงจุดสแกน ตลอดทั้งสองวิถี รวมตำแหน่งเริ่มต้น ค่าติดลบแปลว่าต่ำกว่าเกณฑ์ ตัวเลขระยะถึงต้นใช้เรขาคณิตจริงในซิมเพื่อเทียบเท่านั้น ช่องว่างจากเป้าหมายคือค่าในบันทึกทดลอง ซ้อน ADAS จากบันทึกก่อนหน้าที่ใกล้สุด 5 Hz การตัดสินใจ 10 Hz ทุกส่วนใช้เวลาจำลองร่วมกัน กดเล่นเพื่อดูที่ความเร็วจริง 1×<br>ข้อมูลจาก YOLO ที่เก็บไว้และการจำลองซ้ำของเซนเซอร์ การติดตาม และการเคลื่อนที่ กรองเฉพาะฉากต้นไม้ ไม่มีการสั่งงานฮาร์ดแวร์</details></footer>`
 const evidence=window.EVIDENCE
 if(!evidence)$('summary').hidden=true
 else{
  const lines=arms.map(a=>{
   const x=evidence.reference[a],d=evidence.verified[a]
   return '<tr><td>'+labels[a]+'</td><td>'+x.stalled+'/100</td><td>'+x.past+'/100</td><td>'+d.entry_initial+'</td><td>'+d.entry_motion+'</td><td>'+(x.stalled-d.entry_geometry)+'</td><td>'+x.held.toFixed(2)+' s</td><td>'+(100*x.correct/x.held).toFixed(1)+'%</td><td>'+(100*d.initial/d.stuck).toFixed(1)+'%</td></tr>'
  })
  $('report').innerHTML='<div style="overflow:auto"><table style="max-width:1100px"><thead><tr><th>รุ่น</th><th>ค้าง</th><th>ผ่านแนวต้น</th><th>เริ่มชิด</th><th>วิ่ง / เบรก</th><th>ข้อจำกัดอื่น</th><th>ค้างรวม</th><th>ID ถูกช่วงค้าง</th><th>จุดเริ่มชิดช่วงค้าง</th></tr></thead><tbody>'+lines.join('')+'</tbody></table></div><small>ค้าง = HOLD ถูกปิดทางต่อเนื่อง ≥ 1 วินาที ขณะห่างเป้าเกิน 1.5 ม. และใกล้ต้นไม่เกิน 30 ซม. สามคอลัมน์สาเหตุนับจังหวะแรกของการค้างครั้งแรกต่อรอบ คอลัมน์สุดท้ายนับทุกจังหวะตัดสินใจระหว่างค้าง ผ่านแนวต้นนับตำแหน่งสุดท้ายที่เลยต้นเกิน 55 ซม. รอบเดียวกันอาจเคยค้างแล้วผ่านได้<br>O มักเสียระยะขณะวิ่งหรือเบรก เมื่อหยุดชิดเกินไป ทุกวิถีถูกตรวจตั้งแต่ตำแหน่งเดิม จึงออกตัวไม่ได้แม้จะเห็นเป้าหมายอยู่ เลือกรอบ #57 ที่ 15.4 วินาทีเพื่อดูตัวอย่าง</small>'
 }
 $('round').onchange=e=>openRound(+e.target.value)
 $('live').onclick=()=>{if(!S.condition)return;token++;stop();review=null;num=0;window.reviewing=false;paintArcs()}
 $('seek').oninput=e=>seek(+e.target.value)
 $('back').onclick=()=>seek(index-1);$('next').onclick=()=>seek(index+1)
 $('jump').onclick=()=>{const xs=stops();seek(xs.find(j=>j>index)??xs[0]??0)}
 $('play').onclick=()=>{if(playing)return stop();if(index>=300)index=0;playing=true;$('play').textContent='Ⅱ พัก';lastTime=performance.now();requestAnimationFrame(tick)}
 for(let name of ['adas','brake'])$(name).onchange=render
 for(const a of arms){
  $('map'+a).onclick=e=>pickPath(a,e)
  $('pills'+a).onclick=e=>{const btn=e.target.closest('button');if(btn){filters[a]=btn.dataset.code;focus[a]=null;card(a)}}
  $('list'+a).onclick=e=>{const tr=e.target.closest('tr[data-id]');if(tr)choose(a,+tr.dataset.id)}
  $('list'+a).onkeydown=e=>{if(e.key==='Enter')e.target.click()}
 }
}
function stop(){playing=false;$('play').textContent='▶ เล่น'}
function tick(now){
 if(!playing)return
 const step=100/+$('speed').value,delta=Math.floor((now-lastTime)/step)
 if(delta){index=Math.min(300,index+delta);lastTime+=step*delta;render()}
 if(index<300)requestAnimationFrame(tick);else stop()
}
function seek(t){stop();index=Math.max(0,Math.min(t,300));render()}
function stops(){
 let set=new Set()
 for(let a of arms)frameSet()[a].forEach((q,i,v)=>{if(q.action==='blocked'&&v[i-1]?.action!=='blocked')set.add(i)})
 return [...set].sort((a,b)=>a-b)
}
async function openRound(n){
 if(!n)return
 stop();let k=++token
 let d
 if(window.PACK){
  const bytes=Uint8Array.from(atob(PACK.data[n]),x=>x.charCodeAt(0))
  d=await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).json()
 }else d=await api('review/'+n)
 if(k!==token)return
 review=d.series;num=n;window.reviewing=true
 for(let a of arms){filters[a]='';focus[a]=null}
 index=n===57?154:(stops()[0]??Math.max(0,...arms.map(a=>review[a].findIndex(q=>q.opts))))
 paintArcs()
}
window.paintArcs=function(){
 if(first){build();first=false}
 if(!review&&!S.condition&&historyRows.length){openRound(historyRows.some(x=>x.num===+location.hash.slice(1))?+location.hash.slice(1):57);return}
 if(shown!==S.done||!shown){
  $('round').innerHTML='<option value="0" disabled>รอบย้อนหลัง</option>'+[...historyRows].sort((a,b)=>a.num-b.num).map(z=>'<option value="'+z.num+'">#'+String(z.num).padStart(3,'0')+' · '+arms.map(a=>z.events[a].peak_s.toFixed(1)).join(' / ')+' s</option>').join('')
  shown=S.done
 }
 $('round').value=num
 $('live').disabled=!S.condition
 $('status').innerHTML='<b>'+S.done+'/100</b> รอบตรวจตรงแล้ว<br><small>'+(S.condition?'กำลังคำนวณ #'+S.condition.round+' · '+(S.index/20).toFixed(1)+' s':'เล่นย้อนหลังพร้อมกัน 3 รุ่น · 10 Hz')+'</small>'
 $('progress').firstChild.style.width=S.done+'%'
 for(let id of ['back','next','play','jump','seek','speed'])$(id).disabled=!review
 if(!review){
  if(!token&&historyRows.some(x=>x.num===+location.hash.slice(1)))return openRound(+location.hash.slice(1))
  index=Math.max(0,series.P.length-1)
 }
 render()
}
function render(){
 const data=frameSet(),sum=historyRows.find(s=>s.num===num)
 $('time').textContent=(index/10).toFixed(1)+' s'
 $('seek').value=index
 $('insight').innerHTML=sum?'รอบ <b>#'+num+'</b> · Seed <b>'+sum.seed+'</b> &nbsp; | &nbsp; หยุดค้างใกล้ต้นนานสุด &nbsp; '+arms.map(a=>labels[a]+' <b>'+sum.events[a].peak_s.toFixed(2)+' s</b>').join(' &nbsp; · &nbsp; '):'● สด #'+S.condition.round+' · Seed '+S.condition.seed+' · เลือกรอบที่ตรวจแล้วเพื่อเลื่อนเวลา'
 if(sum?.source)$('insight').append(' · ใช้บันทึกการจับคู่และระยะจากรอบเดิม')
 if(!data.P.length){
  for(const a of arms){
   $('map'+a).getContext('2d').clearRect(0,0,1020,610)
   for(const k of ['mode','metrics','pills','info','ex','list'])$(k+a).textContent=''
  }
  return
 }
 const key=(num||S.condition.round)+'/'+data.P.length
 if($('bands').dataset.key!==key){
  $('bands').dataset.key=key
  $('bands').innerHTML=arms.map(a=>{
   let parts=[],last=''
   data[a].forEach((q,i)=>{let color=q.action==='blocked'?'#fa726e':q.action==='confirm'?'#ffc36a':q.opts?'#42b996':q.state==='HOLD'?'#9477c7':'#2d4254'
    if(color!==last){if(last)parts.push(last+' '+i/3+'%');parts.push(color+' '+i/3+'%');last=color}})
   return '<div style="background:linear-gradient(to right,'+parts.join(',')+','+last+' '+data[a].length/3+'%,#182531 0)"></div>'}).join('')
 }
 for(const a of arms)card(a)
}
function choose(a,i){
 focus[a]=i;filters[a]='';card(a);const box=$('list'+a),row=box.querySelector('.on')
 if(row)box.scrollTop+=row.getBoundingClientRect().top-box.getBoundingClientRect().top-64
}
function card(a){
 const q=frameSet()[a][index]
 if(!q)return
 const opts=q.opts||[],counts={},key=(num||S.condition.round)+'/'+index
 if(keyBy[a]!==key){keyBy[a]=key;focus[a]=null}
 for(const o of opts)counts[o[4]]=(counts[o[4]]||0)+1
 const mode=$('mode'+a)
 const why=q.action==='blocked'?(q.start<q.need?'ชิดตั้งแต่จุดเริ่ม':opts.every(o=>o[3]<0)?'ติดตอนวิ่ง / เบรก':counts.restart?'เผื่อออกตัวไม่พอ':'ติดข้อจำกัดคำสั่ง'):actions[q.action]
 mode.textContent=q.state+' · '+(why||q.tracking)
 mode.style.color=q.action==='blocked'?'#ff837b':q.state==='HOLD'?'#ffd369':'#59e5be'
 $('metrics'+a).innerHTML=[['ห่างเป้า',fmt(q.gap)+' m'],['ห่างต้น',cm(q.clear)+' cm'],['เร็วจริง',fmt(q.speed)+' m/s']].map(([l,v])=>'<div>'+l+'<b>'+v+'</b></div>').join('')
 $('info'+a).innerHTML='<span>ID '+q.id+' · '+q.tracking+'</span><span>v / ω &nbsp; <b>'+q.cmd.map(fmt).join(' / ')+'</b></span><span>ทางเลือก <b>'+opts.length+'</b></span>'
 let filter=filters[a]||''
 if(!counts[filter])filter=''
 const pills=$('pills'+a)
 pills.innerHTML=opts.length?['',...Object.keys(codes).filter(k=>counts[k])].map(k=>'<button data-code="'+k+'" aria-pressed="'+(filter===k)+'" style="--ink:'+(codes[k]?.[1]||'#e5eef7')+'">'+(codes[k]?.[0]||'ทั้งหมด')+' <b>'+(counts[k]||opts.length)+'</b></button>').join(''):'<small>ไม่มีการสร้างชุดทางเลือกในจังหวะนี้</small>'
 let ids=opts.map((_,i)=>i).filter(i=>!filter||opts[i][4]===filter)
 ids.sort((i,j)=>(opts[i][5]||1e4)-(opts[j][5]||1e4)||opts[j][3]-opts[i][3])
 const id=ids.includes(focus[a])?focus[a]:ids[0],o=opts[id]
 const ex=$('ex'+a)
 if(o){
  const [v,w,g,h,k,rank,u,b,r,pure,angle]=o
  const changed=u!=null?' · หลังจำกัด '+fmt(u)+' / '+fmt(b)+(r!=null?' เหลือ '+cm(r)+' ซม.':''):''
  ex.innerHTML='<strong style="color:'+codes[k][1]+'">#'+(id+1)+' '+codes[k][0]+'</strong> · '+codes[k][2]+'<small>เริ่ม '+cm(q.start)+' / ต้องการ '+cm(q.need)+' ซม. · เผื่อต่ำสุด '+cm(h)+' ซม.'+changed+(pure!=null?' · ตัดจุดจำลองออก เหลือ '+cm(pure)+' ซม.':'')+(rank?' · อันดับ '+rank:'')+'</small>'
  if(q.action==='blocked'&&q.start<q.need)ex.innerHTML+='<small style="color:#ffad9b">ทุกทางเริ่มจากจุดที่ขาดระยะ '+cm(q.need-q.start)+' ซม.</small>'
 }else ex.textContent=q.tracking==='search'?'กำลังค้นหาเป้าหมาย ไม่มีผลตรวจวิถีหลบในเฟรมนี้':'คำสั่งจากตัวควบคุมในเฟรมนี้ไม่มีรายการวิถีให้ตรวจ'
 $('list'+a).innerHTML=ids.length?'<table><thead><tr><th>#</th><th>v</th><th>ω</th><th>ใกล้สุด</th><th>เผื่อ</th><th>ผล</th></tr></thead><tbody>'+ids.map(i=>{
  const [v,w,g,h,k]=opts[i];return '<tr tabindex="0" class="'+(i===id?'on':'')+'" data-id="'+i+'"><td>'+(i+1)+'</td><td>'+v.toFixed(3)+'</td><td>'+w.toFixed(3)+'</td><td>'+cm(g)+'</td><td>'+cm(h)+'</td><td style="color:'+codes[k][1]+'">'+codes[k][0]+'</td></tr>'
 }).join('')+'</tbody></table>':''
 draw(a,q,ids,id)
}
function path(q,v,w,brake=false){
 let [l,r,,decel,risk]=q.params,x=0,y=0,h=0,pts=[[0,0,0]]
 const rate=decel*(1-.12*risk),ramp=(old,val,step)=>old+Math.min(step,Math.max(-step,Math.min(.85,Math.max(-.85,val))-old))
 for(let j=0;j<(brake?Math.max(22,q.reaction+Math.ceil(.85/(.05*rate))):22);j++){
  let step=.05
  if(brake&&j>=q.reaction){v=w=0;step*=rate}
  const nl=ramp(l,v-.211*w,step),nr=ramp(r,v+.211*w,step)
  const dh=.025*(r-l+nr-nl)/.422,d=.0125*(l+r+nl+nr)
  x+=d*Math.cos(h+dh/2);y+=d*Math.sin(h+dh/2);h+=dh;l=nl;r=nr
  pts.push([x,y,h])
 }
 return pts
}
const trails={}
function pickPath(a,e){
 const box=e.target.getBoundingClientRect(),x=(e.clientX-box.left)*510/box.width,y=(e.clientY-box.top)*305/box.height
 let dist=12,best=-1
 for(const [i,points] of trails[a]||[])for(const [u,v] of points){
  const d=Math.hypot(x-u,y-v)
  if(d<dist){dist=d;best=i}
 }
 if(best>=0)choose(a,best)
}
function draw(a,q,ids,id){
 const ctx=$('map'+a).getContext('2d')
 ctx.setTransform(2,0,0,2,0,0);ctx.clearRect(0,0,510,305)
 const X=y=>255-185*y,Y=x=>235-185*x
 const [x,y,h]=q.pose,ca=Math.cos(h),sa=Math.sin(h)
 const local=([u,v])=>[(u-x)*ca+(v-y)*sa,(v-y)*ca-(u-x)*sa]
 function line(pts,c,width=1,dash=[]){
  ctx.strokeStyle=c;ctx.lineWidth=width;ctx.setLineDash(dash);ctx.beginPath()
  for(const [u,v] of pts)ctx.lineTo(X(v),Y(u))
  ctx.stroke();ctx.setLineDash([])
 }
 function dot([u,v],r,c){ctx.fillStyle=c;ctx.beginPath();ctx.arc(X(v),Y(u),r,0,Math.PI*2);ctx.fill()}
 function tag(text,x,y,color){ctx.fillStyle=color;ctx.font='bold 12px Consolas';ctx.fillText(text,x,y)}
 for(let i=-6;i<=6;i++){
  line([[-.5,i/4],[1.4,i/4]],i===0?'#2a4358':'#162532')
  line([[i/4,-1.4],[i/4,1.4]],'#162532')
 }
 const trunk=local(q.tree)
 dot(trunk,q.tree[2]*185,'#543f2b')
 ctx.strokeStyle='#dfa963';ctx.lineWidth=1.5;ctx.stroke()
 tag('TREE',X(trunk[1])-14,Y(trunk[0])+4,'#ffd598')
 const person=local(q.target),guest=local(q.guest)
 dot(person,10,'#57e7b4');dot(guest,9,'#eb8dab')
 if(Y(person[0])<14||Math.abs(person[1])>1.29){
  const k=Math.min(1.15/Math.max(.001,person[0]),1.23/Math.abs(person[1]))
  const u=X(person[1]*k),v=Y(person[0]*k)
  tag('T ↑',u-10,v,'#6de9ce')
 }
 if($('adas').checked){
  const hud=q.hud
  if(hud.trail)line(hud.trail,'#7999e1',2,[2,4])
  if(hud.alt)line([[0,0],...hud.alt],'#776f53',1.3,[5,5])
  if(hud.path)line([[0,0],...hud.path],'#63bcc2',2,[6,4])
  for(const [i,p] of (q.scan||[]).entries())dot(p,1.7,i>=q.scan.length-q.virtual?'#d39bff':'#8dd5ff')
 }
 ctx.fillStyle='#1e3647';ctx.fillRect(X(.24),Y(.25),.48*185,.50*185)
 ctx.strokeStyle='#90b1c8';ctx.lineWidth=1;ctx.strokeRect(X(.24),Y(.25),.48*185,.50*185)
 for(let s of [-.21,.21])for(let f of [-.15,.15]){
  ctx.fillStyle='#59758c';ctx.fillRect(X(s)-5,Y(f)-13,10,26)
 }
 if(q.opts){
  ctx.strokeStyle=q.start<q.need?'#ff837b':'#558390';ctx.setLineDash([3,4])
  ctx.strokeRect(X(.24+q.need),Y(.25+q.need),(.48+2*q.need)*185,(.5+2*q.need)*185);ctx.setLineDash([])
 }
 trails[a]=[]
 function route(i,lit){
  const o=q.opts[i],color=codes[o[4]][1],pts=path(q,o[0],o[1])
  trails[a].push([i,pts.map(([u,v])=>[X(v),Y(u)])])
  const [ex,ey,ang]=pts.at(-1)
  ctx.globalAlpha=lit?1:.54
  line(pts,color,lit?3:1.25);dot([ex,ey],lit?4:1.7,color)
  if(lit||o[0]<.015)line([[ex,ey],[ex+.12*Math.cos(ang),ey+.12*Math.sin(ang)]],color,lit?2.3:1,[3,2])
  ctx.globalAlpha=1
  if(lit){
   if($('brake').checked)line(path(q,o[0],o[1],true),'#edf7ff',1.7,[5,4])
   if(o[6]!=null&&o[4]==='chosen')line(path(q,o[6],o[7]),'#57e7b4',3.5)
   tag('#'+(i+1),X(ey)+8,Y(ex)-6,color)
  }
 }
 for(let i of ids)if(i!==id)route(i,false)
 if(ids.includes(q.pick)&&id!==q.pick&&q.action!=='confirm')line(path(q,...q.cmd),'#57e7b4',3)
 if(id!=null)route(id,true)
 dot([0,0],3,'#fff')
 tag('FRONT ↑',12,20,'#8aaabd');tag('0.25 m',12,292,'#8aaabd')
 line([[-.23,1.31],[-.23,1.06]],'#8aaabd',2)
 if(q.opts)tag('Δ best '+cm(Math.max(...q.opts.map(o=>o[3])))+' cm',377,292,'#d4e0ed')
}

