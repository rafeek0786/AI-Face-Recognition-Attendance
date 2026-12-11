const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');const assert=require('node:assert/strict');const fs=require('node:fs/promises');const path=require('node:path');
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_EXECUTABLE||undefined});const page=await browser.newPage({viewport:{width:1440,height:1000},acceptDownloads:false});const errors=[];page.on('pageerror',e=>errors.push(e.message));
 const shots=path.resolve(__dirname,'../docs/screenshots');await fs.mkdir(shots,{recursive:true});
 try{
  await page.goto('http://127.0.0.1:8503');await page.getByRole('heading',{name:/Recognize responsibly/}).waitFor();
  await page.getByText(/not genuine face recognition results/).waitFor();
  assert.equal(await page.getByText(/not genuine face recognition results/).evaluate(el=>getComputedStyle(el).color),'rgb(101, 87, 118)');
  await page.getByRole('button',{name:'Record synthetic attendance',exact:true}).click();await page.getByText(/Synthetic attendance recorded. No face recognition was performed./).waitFor();
  await page.getByRole('button',{name:'Record synthetic attendance',exact:true}).click();await page.getByText('Already recorded today. Duplicate attendance prevented.',{exact:true}).waitFor();
  await page.screenshot({path:path.join(shots,'desk-desktop.png')});
  await page.getByRole('tab',{name:'Register with consent',exact:true}).click();await page.getByText(/Actual biometric enrollment is disabled/).waitFor();
  await page.getByRole('tab',{name:'History & export',exact:true}).click();await page.locator('[data-testid="stDataFrame"]').first().waitFor();await page.getByText(/1 matching record ·/).waitFor();
  const pending=page.waitForEvent('download');await page.getByRole('button',{name:'Download attendance CSV',exact:true}).click();const download=await pending;const response=await page.request.get(download.url());assert(response.ok());const csv=await response.text();assert(csv.includes('synthetic_demo'));assert(csv.includes('DEMO-A'));assert.equal(csv.trim().split('\n').length,2);
  await page.screenshot({path:path.join(shots,'history-desktop.png')});
  await page.setViewportSize({width:390,height:844});await page.getByRole('tab',{name:'Attendance desk',exact:true}).click();await page.evaluate(()=>{for(const e of document.querySelectorAll('*'))if(e.scrollTop)e.scrollTop=0;window.scrollTo(0,0)});await page.screenshot({path:path.join(shots,'desk-mobile.png')});
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));assert.deepEqual(errors,[]);
  console.log(JSON.stringify({status:'passed',checks:['explicit-synthetic-provenance','event-record-and-duplicate-prevention','real-enrollment-disabled-in-demo','actual-source-labelled-csv-response','mobile-reflow','no-page-errors'],screenshots:3,physical_webcam:'not tested; consented local hardware verification required',native_file_save:'HTTP response checked only'}));
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
