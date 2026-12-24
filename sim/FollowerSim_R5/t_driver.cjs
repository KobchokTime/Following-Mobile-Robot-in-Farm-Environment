// Isolated Chrome with a live WebGL renderer for the local trial, no persistent profile.
const {chromium}=require('playwright')
;(async()=>{
 const b=await chromium.launch({channel:'chrome',headless:false})
 const page=await b.newPage({viewport:null})
 page.on('pageerror',e=>console.error(e.message))
 try {
   await page.goto('http://127.0.0.1:8938/')
   await page.waitForFunction(()=>document.querySelector('#status b')?.textContent==='100/100'||document.querySelector('body > p')?.textContent.includes('หยุด'),null,{timeout:0,polling:2000})
   if(await page.locator('body > p').count())throw Error(await page.locator('body > p').first().innerText())
   console.log(await page.locator('#status').innerText())
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
