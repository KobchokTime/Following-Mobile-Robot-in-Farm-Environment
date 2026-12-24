const $=id=>document.getElementById(id),labels={B:'R−I',S:'S',C:'S−C',O:'S−O',G:'S−G'},names={B:'ฐานเดิม',S:'เปิดครบ 3 ส่วน',C:'ปิด Camera Bypass',O:'ปิด Occlusion Tracking',G:'ปิด Adaptive Gap'}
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
#cards{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:12px}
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
@media(max-width:1100px){#cards{grid-template-columns:repeat(5,255px);overflow:auto}#rail{min-width:150px}}

a{color:#6fe4cc;text-decoration:none;font-size:12px}
#board{display:grid;grid-template-columns:minmax(120px, .65fr) repeat(5,minmax(180px,1fr));gap:4px;margin:5px 0 9px;overflow:auto}
.bhead{display:flex;align-items:center;justify-content:space-between;padding:3px 9px;color:#afc1d6;font-weight:bold}
.bhead b{font-size:17px}.bhead:last-child,.hot{color:#64ebc4}
.scene{font-size:13px;text-align:left;padding:4px 9px;display:flex;flex-direction:column;justify-content:center}
.cell{background:#101d2a;border-radius:5px;border:1px solid #24384b;display:grid;grid-template-columns:40% 60%;padding:4px 7px;cursor:pointer;align-items:center}
.cell.selected{border-color:#377a76;background:#102b31}
.cell canvas{height:45px;background:#09141f;cursor:pointer}
.cell div{padding-left:8px;min-width:0}
.cell b{font-size:14px}.cell small{display:block;font-size:11px;white-space:nowrap}
article:last-child{border-color:#2a8b71}#insight{font-size:13px}
article .info{gap:5px;font-size:11px}
body{max-width:1820px;padding:12px 1.6vw}
#cards{gap:8px}td,th{padding:3px}
@media(max-width:1240px){.cell{grid-template-columns:35% 65%}.cell small{font-size:10px}.top,.bottom{padding:7px}.metrics b{font-size:14px}}
`
let index=0,review=null,num=0,playing=false,token=0,lastTime,first=true,shown=0
const filters={},focus={},keyBy={},cm=x=>(100*x).toFixed(2),fmt=x=>x.toFixed(2)
let scene='tree',loading=false,active=0
const sceneNames={cross:'คนเดินตัดหน้า',twin:'เสื้อคล้ายกัน',tree:'คนเดินหลังต้นไม้'}
const frameSet=()=>Object.fromEntries(arms.map(a=>[a,(review||series)[a].series[scene]]))
const scores=(z,a,s)=>z.models[a][s]
function build(){
 $('app').innerHTML=`<style>${css}#cards{gap:7px;grid-template-columns:repeat(5,minmax(218px,1fr));overflow:auto}#board{grid-template-columns:minmax(110px,.60fr) repeat(5,minmax(186px,1fr))}.mode{font-size:12px}.top .row{display:block}.top,.bottom{padding:7px}article{min-width:0}article:nth-child(n+3){border-color:#248876}.bhead{font-size:13px}.bhead small{font-size:11px}.cell{grid-template-columns:36% 64%;padding:4px 5px;font-size:12px}.cell small,.info{font-size:11px}.pills{min-height:68px;align-content:start;gap:3px}.pills button{font-size:11px}td,th{padding:3px;font-size:11px}.metrics b{font-size:15px}#insight{font-size:12px}#rail{height:38px}.ctrl h2{font-size:19px}.mode{min-height:20px}.cell canvas{min-width:0}.ctrl small{font-size:12px}.bhead b{color:#97e5d0}#cards .info{gap:3px}#cards .metrics{font-size:11px}
</style><header><div><em>FOLLOWER SIM &nbsp; / &nbsp; MONTE CARLO · 3 × 100 &nbsp; / &nbsp; 05 MODELS</em><h1>S Ablation · ปิดทีละฟังก์ชัน</h1></div><div id="status"></div></header>
 <div id="progress"><div></div></div>
 <div class="row"><small>กราฟแสดงระยะตามเวลา · แถบเขียว 0.9–1.5 ม. · ตัวเลขผ่านสะสมเฉพาะรอบที่จบ · เลือกแถวเพื่อขยายแผนที่</small><a id="csv" href="results.csv">ดาวน์โหลด CSV ↗</a></div>
 <div id="board"></div><nav><button id="live">● สด</button><select id="round" aria-label="เลือกรอบ"></select>
 <button id="back">−0.1 s</button><button id="play">▶ เล่น</button><button id="next">+0.1 s</button><select id="speed" aria-label="ความเร็ว"><option>0.25</option><option>0.5</option><option selected>1</option><option>2</option><option>4</option></select>×
 <div id="rail"><div id="bands"></div><input aria-label="เวลา" id="seek" type="range" min="0" max="300" value="0"></div><output id="time"></output>
 <select id="arm" title="รุ่นสำหรับค้นหาจังหวะและรอบที่ผ่าน" aria-label="รุ่นสำหรับดูเหตุการณ์"><option value="S">S</option><option value="C">S−C</option><option value="O">S−O</option><option value="G">S−G</option><option value="B">R−I</option></select><button id="occluded">ช่วงถูกบัง</button><button id="events">จังหวะสำคัญ</button><button id="jump">จุดหยุดถัดไป</button><button id="recovery" title="ดูวิถีถอยของรุ่นที่เลือก">ดูทางถอย</button><button id="wrong" style="color:#ffaf97" hidden>ดูจุดสลับคน</button><button id="overlap" style="color:#ff9f96" hidden>ดูจุดทับซ้อน</button></nav>
 <div id="deltas" style="display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:6px 0;font-size:12px"></div>
 <details><summary>ผลเปรียบเทียบสะสมและเกณฑ์ผ่าน</summary><div id="stats" style="overflow:auto"></div><small>ผ่านเมื่ออยู่ในช่วง 0.9–1.5 เมตรอย่างน้อย 85% ของเฟรม RMSE ไม่เกิน 0.26 เมตร ระบุเป้าหมายถูกอย่างน้อย 85% และถูกคนเมื่อจบ โดยไม่สลับไปตามคนอื่น ไม่สัมผัสและไม่ทับซ้อน มีข้อมูลจากการรวมเซนเซอร์ · ผ่านแนวต้นหมายถึงตำแหน่งสุดท้ายเลยแกนต้นมากกว่า 55 ซม. · สีม่วงสดในแถบเวลาแสดงคำสั่งถอยแก้ค้าง</small></details>
 <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap"><div style="flex:1" id="insight"></div><button style="color:#66e6bf" id="success">ดูรอบผ่านต้นไม้</button></div>
 <div id="fork" hidden style="font-size:12px;margin:6px 0;color:#b6d1e1">คำสั่งแรกที่ต่างจาก S · <span id="forkButtons"></span></div>
 <div class="legend"><span style="color:#57e7b4">━ เลือกแล้ว</span><span style="color:#ff7570">━ ชิดเกินไป</span><span style="color:#ffa64b">━ ระยะเผื่อ</span><span style="color:#779ec5">━ ยังไม่ตรวจต่อ</span><span style="color:#8dd5ff">• LiDAR</span><span style="color:#d39bff">• ความจำสิ่งกีดขวาง</span><label><input id="adas" type="checkbox" checked> ADAS</label><label><input id="brake" type="checkbox" checked> เส้นประเบรกของทางที่ชี้</label><small>แถบเวลาเรียง R−I / S / S−C / S−O / S−G จากบนลงล่าง</small></div>
 <main id="cards">${arms.map(a=>`<article><div class="top"><div class="row"><div class="ctrl"><h2>${labels[a]}</h2><small>${names[a]}</small></div><div id="mode${a}" class="mode"></div></div><div class="metrics" id="metrics${a}"></div></div>
 <canvas id="map${a}" width="1020" height="610"></canvas><div class="info" id="info${a}"></div>
 <div class="bottom"><div class="pills" id="pills${a}"></div><div class="explain" id="ex${a}"></div><div class="list" id="list${a}"></div></div></article>`).join('')}</main>
 <footer>เลือกเหตุผลเพื่อกรอง แล้วคลิกเส้นบนแผนที่หรือแถวในตารางเพื่อดูรายละเอียด • v เป็น m/s และ ω เป็น rad/s • ระยะในตารางเป็น ซม. • เส้นที่ทับกันและคำสั่งหมุนอยู่กับที่แยกดูได้จากเลขทาง
 <details><summary>วิธีอ่านและข้อจำกัด</summary>เส้นประสีฟ้าแสดงแนวอ้อมล่วงหน้า เส้นเหลืองคือขอบมุมกล้อง เส้นม่วงคือแนวคาดตำแหน่งขณะถูกบัง จุดที่อยู่นอกแผนที่แสดงที่ขอบ PLAN คือความเร็วก่อนตรวจเบรก แสดงทุกคู่ความเร็วที่ตัววางทางสร้างจริงในรอบนั้น เส้นทึบแสดงวิถีจุดกึ่งกลางหุ่นล่วงหน้า 1.1 วินาที เส้นประแสดงทางเบรก ระยะเผื่อวัดจากขอบสี่เหลี่ยมของหุ่นถึงจุดสแกน ตลอดทั้งสองวิถี รวมตำแหน่งเริ่มต้น ค่าติดลบแปลว่าต่ำกว่าเกณฑ์ ตัวเลขระยะถึงต้นใช้เรขาคณิตจริงในซิมเพื่อเทียบเท่านั้น ช่องว่างจากเป้าหมายคือค่าในบันทึกทดลอง ซ้อน ADAS จากบันทึกก่อนหน้าที่ใกล้สุด 5 Hz การตัดสินใจ 10 Hz ทุกส่วนใช้เวลาจำลองร่วมกัน กดเล่นเพื่อดูที่ความเร็วจริง 1×<br>S−C, S−O และ S−G ประมวลผล YOLOv8n และการติดตามใหม่ในซิม ใช้บันทึกเดิมของ R−I และ S โดยจับคู่ seed และเวลา ค้างนับเมื่อ HOLD + blocked ต่อเนื่อง ≥ 1 วินาทีขณะห่างเป้าเกิน 1.5 ม. และใกล้ต้นไม่เกิน 30 ซม. การผ่านฉากใช้เกณฑ์รวมเดิม ช่องผลสะสมแสดงจำนวนผ่าน ระยะอยู่ในช่วงเป้าหมายเฉลี่ย และ RMSE เฉลี่ยต่อรอบ</details></footer>`
 $('board').innerHTML='<div class="bhead">3 SCENES</div>'+arms.map(a=>'<div class="bhead"><b>'+labels[a]+'</b> '+names[a]+'<small id="total'+a+'"></small></div>').join('')+scenes.map(s=>'<button class="scene" data-s="'+s+'">'+sceneNames[s]+'<small>'+s.toUpperCase()+'</small></button>'+arms.map(a=>'<div class="cell" data-s="'+s+'"><canvas id="curve'+s+a+'" width="230" height="84"></canvas><div><b id="now'+s+a+'"></b><small id="acc'+s+a+'"></small><small id="met'+s+a+'"></small></div></div>').join('')).join('')
 $('board').onclick=e=>{const row=e.target.closest('[data-s]');if(row){scene=row.dataset.s;for(const a of arms)filters[a]='';render()}}
 if(window.PACK){$('csv').href='data:text/csv;base64,'+PACK.csv;$('csv').download='S-ablation.csv'}
 $('round').onchange=e=>openRound(+e.target.value)
 $('live').onclick=()=>{if(!S.condition)return;token++;stop();review=null;num=0;window.reviewing=false;loading=false;paintR()}
 $('seek').oninput=e=>seek(+e.target.value)
 $('back').onclick=()=>seek(index-1);$('next').onclick=()=>seek(index+1)
 $('arm').onchange=()=>{totals();render()}
 $('deltas').onclick=async e=>{
  const b=e.target.closest('[data-compare]')
  if(!b)return
  const a=b.dataset.compare
  $('arm').value=a;totals()
  const hits=historyRows.filter(z=>z.models[a].tree.passed!==z.models.S.tree.passed)
  const target=hits.find(z=>z.condition.round>num)||hits[0]
  if(target){scene='tree';await openRound(target.condition.round)}
 }
 $('success').onclick=async()=>{
  const good=historyRows.filter(z=>z.models[$('arm').value].tree.passed)
  const row=good.find(z=>z.condition.round>num)||good[0]
  if(!row)return
  scene='tree'
  await openRound(row.condition.round)
 }
 $('occluded').onclick=()=>{
  if(!review)return
  scene='tree'
  const fs=review[$('arm').value].series.tree
  const xs=fs.map((f,i)=>f.hud?.hidden&&!fs[i-1]?.hud?.hidden?i:-1).filter(i=>i>=0)
  seek(xs.find(i=>i>index)??xs[0]??index)
 }
 $('forkButtons').onclick=e=>{
  const b=e.target.closest('[data-first]')
  if(!review||!b||b.disabled)return
  $('arm').value=b.dataset.arm;totals()
  for(const a of arms){filters[a]='';focus[a]=null}
  seek(+b.dataset.first)
 }
 $('events').onclick=()=>{
  if(!review)return
  scene='tree'
  const modes=q=>q.hud?.hidden?'hidden':q.q?.adapt?'adapt':q.q?.camera?'camera':q.p?.reverse?'back':q.q?.exit?'exit':q.q?.early?'early':q.q?.lead?'lead':q.q?.curve?'curve':q.q?.catch?'catch':q.p&&q.q?.lag>.22?'coast':''
  const xs=review[$('arm').value].series.tree.map((q,i,list)=>modes(q)&&(!i||modes(q)!==modes(list[i-1]))?i:-1).filter(j=>j>=0)
  seek(xs.find(i=>i>index)??xs[0]??index)
 }
 $('jump').onclick=()=>{const xs=stops();seek(xs.find(j=>j>index)??xs[0]??0)}
 $('wrong').onclick=async()=>{
  const cases=historyRows.flatMap(z=>arms.filter(a=>z.models[a].tree.wrong).map(a=>[z.condition.round,a,z.models[a].tree.first_wrong]))
  const hits=cases.filter(x=>x[1]===$('arm').value)
  const hit=hits.find(x=>x[0]>num)||hits[0]||cases.find(x=>x[0]>num)||cases[0]
  if(!hit)return
  const [n,a,t]=hit
  scene='tree';$('arm').value=a;totals()
  await openRound(n)
  if(review&&num===n)seek(Math.round(10*t))
 }
 $('overlap').onclick=async()=>{
  scene='tree'
  const row=historyRows.find(z=>z.models[$('arm').value].tree.min_gap_m<0)
  if(row){await openRound(row.condition.round);if(review)seek(review[$('arm').value].series.tree.findIndex(q=>q.clear<=0))}
 }
 $('recovery').onclick=async()=>{
  scene='tree'
  if(!review||!review[$('arm').value].series.tree.some(q=>q.p?.probe)){
   const row=historyRows.find(z=>z.models[$('arm').value].tree.plan_counts.reverse_ticks)||historyRows.find(z=>z.models[$('arm').value].tree.plan_counts.recovery_probes)
   if(row)await openRound(row.condition.round)
  }
  if(!review)return
  const fs=review[$('arm').value].series.tree
  const xs=fs.map((q,i)=>q.p?.reverse&&!fs[i-1]?.p?.reverse?i:-1).filter(i=>i>=0)
  const j=xs.find(i=>i>index)??xs[0]??fs.findIndex(q=>q.p?.probe)
  if(j>=0){seek(j);choose($('arm').value,fs[j].opts.length-1)}
 }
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
 if(!n||n>S.done)return
 stop();let k=++token;loading=true;window.reviewing=true
 try{
 let rows
 if(window.PACK){
  const bytes=Uint8Array.from(atob(PACK.data[n]),x=>x.charCodeAt(0))
  rows=await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).json()
 }else{
  const [before,after]=await Promise.all([api('base/'+n),api('review/'+n)])
  rows={...before,...after}
 }
 if(k!==token)return
 review=rows;num=n
 for(let a of arms){filters[a]='';focus[a]=null}
 const retreat=review.S.series.tree.findIndex(q=>q.p?.reverse)
 const wrong=arms.map(a=>historyRows[n-1].models[a].tree.first_wrong).filter(t=>t!=null)
 const overlap=review.S.series.tree.findIndex(q=>q.clear<=0)
 index=scene==='tree'&&wrong.length?Math.round(Math.min(...wrong)*10):scene==='tree'&&overlap>=0?overlap:scene==='tree'&&retreat>=0?retreat:(stops()[0]??Math.round(historyRows[n-1].condition.event*10))
 loading=false;paintR()
 }catch(e){loading=false;fail(e)}
}
function totals(){
 const summary=[],arm=$('arm').value
 $('deltas').innerHTML='<span>ฉากต้นไม้เทียบ S · กดดูรอบที่ผลผ่านต่างกัน</span>'+['B',...fresh].map(a=>{
  let diff=0,won=0,lost=0
  for(const h of historyRows){
   const x=h.models[a].tree,y=h.models.S.tree
   won+=+(x.passed&&!y.passed);lost+=+(!x.passed&&y.passed);diff+=x.coverage-y.coverage
  }
  const delta=diff/Math.max(1,historyRows.length)
  return '<button style="font-size:12px;padding:3px 9px" data-compare="'+a+'" '+(!won&&!lost?'disabled':'')+'>'+labels[a]+' · ผ่านเพิ่ม '+won+' เสีย '+lost+' · ระยะในช่วง '+(delta>0?'+':'')+fmt(delta)+' จุด %</button>'
 }).join('')
 $('wrong').hidden=!historyRows.some(z=>arms.some(a=>z.models[a].tree.wrong))
 $('overlap').hidden=!historyRows.some(z=>z.models[arm].tree.min_gap_m<0)
 const successes=historyRows.filter(z=>z.models[arm].tree.passed).length
 $('success').disabled=!successes
 $('success').textContent='ดูรอบ '+labels[arm]+' ผ่านฉากต้นไม้ ('+successes+') ›'
 $('recovery').disabled=!historyRows.some(z=>z.models[arm].tree.plan_counts.recovery_probes)
 for(const a of arms){
  let total=0
  for(const s of scenes){
   const rows=historyRows.map(z=>scores(z,a,s)),cnt=rows.length
   const sum=k=>rows.reduce((v,z)=>v+Number(z[k]),0)
   total+=sum('passed')
   $('acc'+s+a).textContent='ผ่าน '+sum('passed')+'/'+cnt+' · '+(s==='tree'?'ค้าง '+sum('stalled'):'สลับ ID '+sum('switches'))
   $('met'+s+a).textContent=cnt?'ในช่วง '+(sum('coverage')/cnt).toFixed(1)+'% · '+(sum('rmse')/cnt).toFixed(2)+' m':'กำลังวัด'
  }
  $('total'+a).textContent=(fresh.includes(a)?'รันใหม่':'ผลเดิม')+' · '+total+'/'+(3*S.done)
  const tree=historyRows.map(z=>scores(z,a,'tree'))
  const n=tree.length||1,sum=k=>tree.reduce((v,z)=>v+Number(z[k]),0)
  summary.push('<tr><td>'+labels[a]+'</td><td>'+total+'/'+(3*S.done)+'</td><td>'+sum('past')+'</td><td>'+sum('stalled')+'</td><td>'+fmt(sum('coverage')/n)+'%</td><td>'+fmt(sum('rmse')/n)+' m</td><td>'+fmt(sum('correct_pct')/n)+'%</td><td>'+sum('switches')+'</td><td>'+sum('passed')+'</td></tr>')
 }
 $('stats').innerHTML='<table style="max-width:1080px"><thead><tr><th>รุ่น</th><th>ผ่านรวม</th><th>เลยแนวต้น</th><th>ค้าง</th><th>ในช่วง · ต้นไม้</th><th>RMSE · ต้นไม้</th><th>ID ถูก · ต้นไม้</th><th>สลับ ID · ต้นไม้</th><th>ผ่าน · ต้นไม้</th></tr></thead><tbody>'+summary.join('')+'</tbody></table>'
}
function board(data){
 const group=document.querySelectorAll('[data-s]')
 if(active!==scene){
  for(const e of group)e.classList.toggle(e.tagName==='BUTTON'?'active':'selected',e.dataset.s===scene)
  active=scene
 }
 for(const s of scenes)for(const a of arms){
  const frames=data[a].series[s],q=frames[index],el=$('now'+s+a),ctx=$('curve'+s+a).getContext('2d')
  ctx.clearRect(0,0,230,84)
  if(!q||!data.C.series[s].length){el.textContent='…';continue}
  el.textContent=fmt(q.gap)+' m · '+(q.p?.reverse?'BACK':q.state)
  el.style.color=q.p?.reverse?'#d09efa':q.state==='HOLD'||q.state==='LOST'?'#ffad86':'#c9ebff'
  const y=v=>82-26*Math.min(3.12,v)
  ctx.fillStyle='#164337';ctx.fillRect(0,y(1.5),230,16)
  ctx.strokeStyle=el.style.color;ctx.beginPath();ctx.lineWidth=2.7
  for(let j=0;j<=index;j++)ctx.lineTo(j*229/300,y(frames[j].gap))
  ctx.stroke();ctx.fillStyle='#85e4ca';ctx.fillRect(index*229/300,0,2,84)
 }
}
window.paintR=function(){
 if(first){build();first=false}
 if(shown!==S.done||!shown){
  $('round').innerHTML='<option value="0" disabled>ย้อนหลัง</option>'+historyRows.map(z=>'<option value="'+z.condition.round+'">#'+String(z.condition.round).padStart(3,'0')+' · '+arms.map(a=>scenes.filter(s=>z.models[a][s].passed).length).join(' / ')+'</option>').join('')
  totals();shown=S.done
 }
 $('round').value=num
 $('live').disabled=!S.condition
 $('status').innerHTML='<b>'+S.done+'/100</b> รอบ · '+(S.done*9)+'/900 การทดลอง<br><small>'+(S.condition?'กำลังรัน 3 รุ่นย่อย #'+S.condition.round+' · '+(S.index/20).toFixed(1)+' s':'รันครบแล้ว · เล่นพร้อมกันที่ 10 Hz')+'</small>'
 $('progress').firstChild.style.width=S.done+'%'
 for(let id of ['back','next','play','jump','events','seek','speed'])$(id).disabled=!review
 if(loading)return
 if(!review){
  let requested=+location.hash.slice(1)
  if(!token&&requested&&requested<=S.done)return openRound(requested)
  if(!S.condition)return openRound(historyRows.find(z=>fresh.some(a=>z.models[a].tree.passed))?.condition.round||Math.min(2,S.done))
  index=Math.max(0,series.C.series.tree.length-1)
 }else if(S.condition&&index===window.lastDrawn&&window.drawnNum===num)return
 render()
}
function render(){
 $('occluded').disabled=!review?.[$('arm').value].series.tree.some(q=>q.hud?.hidden)
 const data=frameSet(),sum=historyRows[num-1]
 $('fork').hidden=!review
 if(review && $('fork').dataset.key!==num+scene){
  $('fork').dataset.key=num+scene
  $('forkButtons').innerHTML=['B',...fresh].map(a=>{
   const j=data[a].findIndex((q,i)=>q.cmd.some((v,k)=>Math.abs(v-data.S[i].cmd[k])>1e-6))
   return '<button style="padding:2px 7px;font-size:12px" data-arm="'+a+'" data-first="'+j+'" '+(j<0?'disabled':'')+'>'+labels[a]+' · '+(j<0?'เหมือนกัน':(j/10).toFixed(1)+' s')+'</button>'
  }).join(' ')
 }
 window.lastDrawn=index;window.drawnNum=num
 $('time').textContent=(index/10).toFixed(1)+' s'
 $('seek').value=index
 board(review||series)
 const condition=sum?.condition||S.condition
 const why=sum?arms.map(a=>{
   const z=scores(sum,a,scene)
   return labels[a]+' <b style="color:'+(z.passed?'#68e2bc':'#ffb378')+'">'+(z.passed?'ผ่าน':z.reasons.join(' + '))+'</b>'+(scene==='tree'?' · '+z.coverage.toFixed(1)+'%'+(z.stalled?' · ค้าง':''):'')
 }).join(' &nbsp; | &nbsp; '):'● สด · เลือกแถวด้านบนเพื่อดู ADAS ของฉากนั้น'
 $('insight').innerHTML=sceneNames[scene]+' <b>#'+condition.round+'</b> · Seed <b>'+condition.seed+'</b> · '+condition.rough+' mm &nbsp; | &nbsp; '+why
 if(!data.C.length){
  for(const a of arms){
   $('map'+a).getContext('2d').clearRect(0,0,1020,610)
   for(const k of ['mode','metrics','pills','info','ex','list'])$(k+a).textContent=''
  }
  return
 }
 const key=scene+'/'+(num||S.condition.round)+'/'+data.C.length
 if($('bands').dataset.key!==key){
  $('bands').dataset.key=key
  $('bands').innerHTML=arms.map(a=>{
   let parts=[],last=''
   data[a].slice(0,data.C.length).forEach((q,i)=>{let color=q.p?.reverse?'#d589ff':q.action==='blocked'?'#fa726e':q.action==='confirm'?'#ffc36a':q.opts?'#42b996':q.state==='HOLD'?'#9477c7':'#2d4254'
    if(color!==last){if(last)parts.push(last+' '+i/3+'%');parts.push(color+' '+i/3+'%');last=color}})
   return '<div style="background:linear-gradient(to right,'+parts.join(',')+','+last+' '+data.C.length/3+'%,#182531 0)"></div>'}).join('')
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
 const opts=q.opts||[],counts={},key=scene+'/'+(num||S.condition.round)+'/'+index
 if(keyBy[a]!==key){keyBy[a]=key;focus[a]=null}
 for(const o of opts)counts[o[4]]=(counts[o[4]]||0)+1
 const mode=$('mode'+a)
 const why=q.action==='blocked'?(q.start<q.need?'ชิดตั้งแต่จุดเริ่ม':opts.every(o=>o[3]<0)?'ติดตอนวิ่ง / เบรก':counts.restart?'เผื่อออกตัวไม่พอ':'ติดข้อจำกัดคำสั่ง'):actions[q.action]
 mode.textContent=q.tree&&q.clear<=0?'ทับซ้อน · '+cm(-q.clear)+' cm':(q.p?.reverse?'ถอย':q.state)+' · '+(why||q.tracking)
 mode.style.color=q.action==='blocked'?'#ff837b':q.state==='HOLD'?'#ffd369':'#59e5be'
 $('metrics'+a).innerHTML=[['ห่างเป้า',fmt(q.gap)+' m'],q.clear==null?['ตำแหน่ง X',fmt(q.pose[0])+' m']:['ห่างต้น',cm(q.clear)+' cm'],['เร็วจริง',fmt(q.speed)+' m/s']].map(([l,v])=>'<div>'+l+'<b>'+v+'</b></div>').join('')
 $('info'+a).innerHTML='<span style="color:'+(q.id==='D'?'#ff917c':'inherit')+'">ID '+(q.id==='D'?'D ตามผิดคน':q.id)+' · '+q.tracking+'</span><span>v / ω &nbsp; <b>'+q.cmd.map(fmt).join(' / ')+'</b></span><span>ทางเลือก <b>'+opts.length+'</b></span>'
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
 if(q.p)ex.innerHTML+='<small style="color:#67d9bf">'+[q.p.radius?'รัศมี '+fmt(q.p.radius)+' m':'',q.p.cap+1e-6<q.p.request?'ชะลอ '+fmt(q.p.request)+' → '+fmt(q.p.cap)+' m/s':'',q.p.probe?(q.p.reverse?'กำลังถอย':'ตรวจทางถอย'):''].filter(Boolean).join(' · ')+'</small>'
 if(q.q&&(q.p||q.q.catch))ex.innerHTML+='<small style="color:#ffce82">'+[q.q.catch?'เร่งตามหลังพ้นต้น':'',q.q.exit?'วางทางออก':'',q.p?'เผื่อเวลา '+Math.round(q.q.lag*1000)+' ms · เบรก '+fmt(q.q.decel)+' m/s²':''].filter(Boolean).join(' · ')+'</small>'
 if(q.q?.early||q.q?.lead||q.q?.curve)ex.innerHTML+='<small style="color:#82caff">'+[q.q.early?'เริ่มอ้อมล่วงหน้า':'',q.q.lead?'คาดตำแหน่ง +'+fmt(q.q.horizon)+' s':'',q.q.curve?'ปรับความเร็ว '+fmt(q.q.before)+' → '+fmt(q.q.smooth)+' m/s ก่อนเบรก':''].filter(Boolean).join(' · ')+'</small>'
 if(q.hud?.hidden)ex.innerHTML+='<small style="color:#e7a1fc">ถูกบัง '+fmt(q.hud.occluded_s)+' s · รอยืนยันตำแหน่งจากเซนเซอร์</small>'
 if(q.q?.camera)ex.innerHTML+='<small style="color:#eaca80">ประเมินมุมกล้อง · '+q.q.outside+' วิถีเกิน 0.60 rad'+(id>=0&&opts[id]?' · มุมสูงสุดของวิถีนี้ '+fmt(opts[id][10]*180/Math.PI)+'°':'')+'</small>'
 if(q.q?.adapt)ex.innerHTML+='<small style="color:#88e8ca">คืนระยะ · เหลือ '+fmt(q.q.debt)+' m ถึงเป้า · ขอเพิ่ม '+fmt(q.q.added)+' m/s</small>'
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
 if(q.tree){const trunk=local(q.tree)
 dot(trunk,q.tree[2]*185,q.clear<=0?'#9b363e':'#543f2b')
 ctx.strokeStyle='#dfa963';ctx.lineWidth=1.5;ctx.stroke()
 tag('TREE',X(trunk[1])-14,Y(trunk[0])+4,'#ffd598')}
 const person=local(q.target),guest=local(q.guest)
 dot(person,10,'#57e7b4');dot(guest,9,'#eb8dab')
 if(Y(person[0])<14||Math.abs(person[1])>1.29){
  const k=Math.min(1.15/Math.max(.001,person[0]),1.23/Math.abs(person[1]))
  const u=X(person[1]*k),v=Y(person[0]*k)
  tag('T ↑',u-10,v,'#6de9ce')
 }
 if($('adas').checked){
  const hud=q.hud
  if((q.q?.camera||hud.hidden)){
   for(const side of [-1,1])line([[.204,0],[1.36,side*1.156*Math.tan(35*Math.PI/180)]],'#e4be6b',1.3,[5,5])
   if(hud.hidden){
    const [x,y]=hud.hidden,k=Math.min(1,1.09/Math.max(.01,x),1.22/Math.max(.01,Math.abs(y)))
    line([[.204,0],hud.hidden],'#dd9afb',2.5,[3,4]);dot([x*k,y*k],4,'#dd9afb')
    tag('HIDDEN '+fmt(hud.occluded_s)+'s',354,23,'#dd9afb')
   }else tag('FOV ±35°',401,23,'#e4be6b')
  }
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
 if($('adas').checked&&q.q){
  if(q.q.early){line([[0,0],q.q.entry],'#81c9ff',2,[5,5]);tag('EARLY',12,44,'#81c9ff')}
  if(q.q.lead){
   const [fx,fy]=q.q.intercept,k=Math.min(1,1.12/Math.max(.01,fx),1.22/Math.max(.01,Math.abs(fy)))
   line([[0,0],q.q.intercept,q.q.expected],'#70aaff',2,[3,5]);dot([k*fx,k*fy],4,'#70aaff')
   tag('LEAD +'+fmt(q.q.horizon)+'s',12,61,'#81c9ff')
  }
  if(q.q.curve)tag('PLAN '+fmt(q.q.smooth)+' m/s',12,78,'#81c9ff')
 }
 if(q.q?.exit&&$('adas').checked)line([[0,0],...q.q.route],'#ffca6c',2.6,[6,4])
 if(!q.p?.reverse&&q.q?.catch)tag('CATCH-UP',405,23,'#6cfbd7')
 if(!q.p?.reverse&&q.q?.exit)tag('EXIT ROUTE',399,40,'#ffca6c')
 if(q.p?.reverse)tag('REVERSE',414,23,'#d589ff')
 if(q.opts)tag('Δ best '+cm(Math.max(...q.opts.map(o=>o[3])))+' cm',377,292,'#d4e0ed')
}
