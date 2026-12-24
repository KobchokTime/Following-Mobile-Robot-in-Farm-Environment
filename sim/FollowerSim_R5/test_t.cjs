const {chromium}=require('playwright'),assert=require('node:assert/strict')
;(async()=>{
 const b=await chromium.launch({channel:'chrome',headless:true})
 try{
 const p=await b.newPage({viewport:{width:1580,height:1110}})
 const errors=[]
 p.on('pageerror',e=>{errors.push(e);console.error(e)})
 await p.goto(process.argv[2]||'http://127.0.0.1:8938/#3')
 await p.waitForSelector('#listT tbody tr',{timeout:30000})
 assert.equal(await p.locator('.cell').count(),9)
 assert.equal(await p.locator('#cards article').count(),3)
 console.log(await p.locator('#insight').innerText())
 if(await p.isEnabled('#forkButtons [data-first]:first-child')){
  await p.click('#forkButtons [data-first]:first-child')
  console.log(await p.innerText('#exT'))
 }
 await p.screenshot({path:'identityRICT100/compare.png',fullPage:true})
 await p.click('#listT tr[data-id]');await p.click('#brake')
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
 if(await p.isEnabled('#success')){
  await p.click('#success')
  await p.waitForFunction(()=>document.querySelector('#insight').textContent.includes('T ผ่าน'))
  await p.selectOption('#round','2')
  await p.waitForFunction(()=>document.querySelector('#insight').textContent.includes('#2 '))
 }
 if(await p.isEnabled('#occluded')){
  await p.click('#occluded')
  await p.waitForFunction(()=>document.querySelector('#exT').textContent.includes('รอยืนยัน'))
  console.log(await p.innerText('#time'),await p.innerText('#exT'))
 }
 if(await p.isEnabled('#pathEvent')){
  await p.click('#pathEvent')
  assert.match(await p.innerText('#exT'),/เส้นทางคาดการณ์/)
 }
 if(await p.isEnabled('#catchEvent')){
  await p.click('#catchEvent')
  console.log(await p.innerText('#time'),await p.innerText('#exT'))
 }
 await p.click('#jump');await p.click('#adas');await p.click('#next')
 console.log(await p.locator('#status').innerText(),await p.locator('#insight').innerText())
 if(await p.isVisible('#overlap')){
  await p.click('#overlap')
  await p.waitForFunction(()=>document.querySelector('#modeT').textContent.includes('ทับซ้อน'))
 }
 await p.click('#events')
 if(await p.isEnabled('#recovery')){
  await p.click('#recovery')
  await p.waitForFunction(()=>document.querySelector('#exT').textContent.includes('ถอย'))
  console.log(await p.innerText('#modeT'),await p.innerText('#time'))
 }
 if(await p.isVisible('#wrong')){
  await p.click('#wrong')
  await p.waitForFunction(()=>document.querySelector('#infoT').textContent.includes('ตามผิดคน'))
  console.log(await p.innerText('#infoT'),await p.innerText('#time'))
 }
 if(await p.isEnabled('#live')){
  await p.click('#live')
  await p.waitForFunction(()=>document.querySelector('#insight').textContent.includes('สด'))
  console.log(await p.innerText('#nowtreeT'))
 }
 assert.equal(errors.length,0)
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
