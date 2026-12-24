// Exercise standalone playback without contacting the simulation server.
const fs=require('fs'),vm=require('vm'),assert=require('assert')
const base=__dirname+'/N_pairs100_verified/'
const html=fs.readFileSync(base+'review.html','utf8')
const els={}
function el(k){return els[k]??={style:{},dataset:{},getContext:()=>new Proxy({},{get:()=>()=>{}})}}
const ctx={window:{location:{hash:'#57'}},document:{getElementById:el},performance,console,atob,setInterval:()=>{},fetch:()=>{throw Error('network')},Uint8Array,Response,Blob,DecompressionStream}
const js=html.split('<script>window.RECORD=')[1].split('</script><script type="module">')
el('adas').checked=true;el('layer').value='4'
vm.runInNewContext('window.RECORD='+js[0]+';'+js[1].split('</script>')[0].replace('run().catch(fail)','window.ready=run()')+';window.getArchive=()=>archive',ctx)
;(async()=>{
 await ctx.window.ready
 const r=ctx.window.RECORD
 assert.equal(r.frames.length,100)
 assert.equal((els.grid.innerHTML.match(/data-j=/g)||[]).length,100)
 assert(els.detail.textContent.includes('#57 '))
 assert.equal((els.totals.innerHTML.match(/<tr>/g)||[]).length,8)
 assert.equal((els.focus.innerHTML.match(/data-j=/g)||[]).length,5)
 let n=0,cases=0
 for(let j=1;j<=100;j++){
  await ctx.review(j,15)
  if(j===82)assert(els.statetree.innerHTML.includes('G+C ตามผิดคน'))
  const data=ctx.window.getArchive()
  for(const k of [0,1,2,3,4,5,6,7]){els.layer.value=k;els.layer.onchange()}
  for(const i of [0,357,600]) {
   els.seek.oninput({target:{value:String(i)}})
   const counts=Array.from(els.budget.innerHTML.matchAll(/(\d+) \/ 90/g),m=>Number(m[1]))
   assert.deepEqual(counts,['P','AG','AC','GC','A','G','C','N'].map(k=>data[k].tree.slice(0,i+1).filter(p=>p[1]<.899999999||p[1]>1.500000001).length))
  }
  assert(els.detail.textContent.includes('seed '+r.plan[j-1].seed))
  for(const s of ['cross','tree','twin']){
   assert.equal((els['v'+s].innerHTML.match(/<tr>/g)||[]).length,8)
   for(const k of ['P','AG','AC','GC','A','G','C','N']){
    const frames=data[k][s]
    assert.equal(frames.length,601)
    for(let i=0;i<601;i+=4){assert.equal(atob(frames[i][17].cells).length,400);n++}
    cases++
   }
  }
 }
 assert.equal(n,362400)
 assert(Buffer.from(els.csv.href.split(',')[1],'base64').equals(fs.readFileSync(base+'results.csv')))
 console.log('Replay OK',cases,'trials,',n,'grids, CSV exact')
})().catch(e=>{console.error(e);process.exitCode=1})



