const {chromium}=require('playwright'),assert=require('node:assert/strict')
;(async()=>{
 const b=await chromium.launch({channel:'chrome',headless:true})
 try{
 const p=await b.newPage({viewport:{width:1580,height:1110}})
 const errors=[]
 p.on('pageerror',e=>{errors.push(e);console.error(e)})
 await p.goto(process.argv[2]||'http://127.0.0.1:8930/#3')
 await p.waitForSelector('#listP tbody tr',{timeout:30000})
 assert.equal(await p.locator('.cell').count(),12)
 assert.equal(await p.locator('#cards article').count(),4)
 console.log(await p.locator('#insight').innerText())
 await p.screenshot({path:'identityPNOP100_final/compare.png',fullPage:true})
 await p.click('#listP tr[data-id]');await p.click('#brake')
 await p.click('.scene[data-s="cross"]')
 assert.ok((await p.locator('#insight').innerText()).includes('ตัดหน้า'))
 await p.click('.scene[data-s="twin"]')
 assert.ok((await p.locator('#insight').innerText()).includes('เสื้อ'))
 await p.click('.scene[data-s="tree"]')
 const t=await p.locator('#time').innerText()
 await p.click('#play');await p.waitForTimeout(650);await p.click('#play')
 assert.notEqual(await p.locator('#time').innerText(),t)
 await p.selectOption('#round','2')
 await p.waitForFunction(()=>document.querySelector('#insight').textContent.includes('#2 '))
 await p.click('#jump');await p.click('#adas');await p.click('#next')
 console.log(await p.locator('#status').innerText(),await p.locator('#insight').innerText())
 if(await p.isVisible('#overlap')){
  await p.click('#overlap')
  await p.waitForFunction(()=>document.querySelector('#modeP').textContent.includes('ทับซ้อน'))
  assert.equal(await p.innerText('#time'),'22.6 s')
  await p.click('#recovery')
  await p.waitForFunction(()=>document.querySelector('#modeP').textContent.includes('ถอย'))
  assert.ok((await p.innerText('#exP')).includes('กำลังถอย'))
  console.log(await p.innerText('#modeP'),await p.innerText('#time'))
 }
 if(await p.isEnabled('#live')){
  await p.click('#live')
  await p.waitForFunction(()=>document.querySelector('#insight').textContent.includes('สด'))
  console.log(await p.innerText('#nowtreeP'))
 }
 assert.equal(errors.length,0)
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
