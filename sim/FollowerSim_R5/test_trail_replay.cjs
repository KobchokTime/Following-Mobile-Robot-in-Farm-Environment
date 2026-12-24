const fs=require('fs'),vm=require('vm'),assert=require('assert')
const base=__dirname+'/identityPNO100/'
const html=fs.readFileSync(base+'review.html','utf8')
const els={}
function el(k){return els[k]??={style:{},dataset:{},querySelector:t=>el(k+t),getContext:()=>new Proxy({},{get:()=>()=>{}})}}
const ctx={window:{location:{hash:'#34'}},document:{getElementById:el},performance,console,atob,setInterval:()=>{},fetch:()=>{throw Error('network')}}
const js=html.split('<script>window.RECORD=')[1].split('</script><script type="module">')
el('adas').checked=true;el('layer').value='O'
vm.runInNewContext('window.RECORD='+js[0]+';'+js[1].split('</script>')[0].replace('run().catch(fail)','window.ready=run()'),ctx)
;(async()=>{
 await ctx.window.ready
 const r=ctx.window.RECORD
 assert.equal(r.frames.length,100)
 assert.equal((els.grid.innerHTML.match(/data-j=/g)||[]).length,300)
 assert(els['tree.state'].textContent.includes('O ตามผิดคน'))
 for(const key of ['stall','edge','trunk','switch34','zero','recovered','hold','overlap','gain'])await els[key].onclick()
 let n=0,cases=0,crumbs=0,arcs=0
 for(let j=1;j<=100;j++){
  await ctx.review(j,15)
  for(const k of 'PNO'){els.layer.value=k;els.layer.onchange()}
  for(const i of [0,357,600]) {
   els.seek.oninput({target:{value:String(i)}})
   const counts=Array.from(els.budget.innerHTML.matchAll(/(\d+) \/ 90/g),m=>Number(m[1]))
   assert.deepEqual(counts,Array.from(r.frames[j-1],x=>x.tree.slice(0,i+1).filter(p=>p[1]<.899999999||p[1]>1.500000001).length))
  }
  assert(els.detail.textContent.includes('seed '+r.plan[j-1].seed))
  for(const s of ['cross','tree','twin']){
   let v=els[s+'.values'].innerHTML
   for(let k of ['H+P','N','O'])assert(v.includes(k+' · '))
   assert(v.includes('HOLD ไกล'+[r.P,r.N,r.history].map(rows=>'<b>'+rows[j-1][s][8].toFixed(2)+' s</b>').join('')))
   for(const k of [0,1,2]){
    const frames=r.frames[j-1][k][s]
    assert.equal(frames.length,601)
    for(let i=0;i<601;i+=4){
      const h=frames[i][17]
      assert.equal(atob(h.cells).length,400);n++
      if(k===2){if(h.crumb)crumbs++;if(h.curve)arcs++}
    }
    cases++
   }
  }
 }
 assert.equal(n,135900);assert(crumbs&&arcs)
 assert(Buffer.from(els.csv.href.split(',')[1],'base64').equals(fs.readFileSync(base+'results.csv')))
 console.log('Replay OK',cases,'trials,',n,'grids,',crumbs,'crumbs',arcs,'arcs, CSV exact')
})().catch(e=>{console.error(e);process.exitCode=1})
