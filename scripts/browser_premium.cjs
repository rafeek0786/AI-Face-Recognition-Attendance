// Real local Demo workflow only. Never open private registry/camera during this audit.
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'../frontend/node_modules/playwright');
const assert=require('node:assert/strict'),fs=require('node:fs/promises'),path=require('node:path');
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_EXECUTABLE||undefined});
 const page=await browser.newPage({viewport:{width:1440,height:1000},acceptDownloads:false,reducedMotion:'reduce'});
 const errors=[],mutations=[];page.on('pageerror',e=>errors.push(e.message));page.on('request',r=>{if(r.method()!=='GET')mutations.push(new URL(r.url()).pathname)});
 const shots=path.resolve(__dirname,'../docs/screenshots');await fs.mkdir(shots,{recursive:true});
 const state=()=>page.evaluate(async()=>await(await fetch('/api/state')).json());
 try{
  await page.goto('http://127.0.0.1:8603');await page.getByRole('button',{name:'Record demo check-in',exact:true}).waitFor();
  await page.getByText('A demonstration. No camera.',{exact:true}).waitFor();
  const initial=await state();assert.equal(initial.mode,'demo');assert.equal(initial.summary.total,0);assert.equal(initial.profiles.length,2);
  await page.getByRole('button',{name:'Record demo check-in',exact:true}).click();
  await page.getByText(/Synthetic check-in recorded/).first().waitFor();
  const recorded=await state();assert.equal(recorded.summary.total,1);assert.equal(recorded.summary.today,1);
  await page.getByRole('button',{name:'Record demo check-in',exact:true}).click();
  await page.getByText(/Already recorded/).first().waitFor();assert.equal((await state()).summary.total,1);
  await page.evaluate(()=>window.scrollTo({top:0,behavior:'instant'}));await page.screenshot({path:path.join(shots,'premium-desk-desktop.png')});
  await page.getByRole('link',{name:'Attendance records',exact:true}).click();await page.locator('tbody').getByText('Synthetic demo',{exact:true}).first().waitFor();
  const exported=page.waitForEvent('download');await page.getByRole('button',{name:'Export CSV',exact:true}).click();assert.equal((await exported).suggestedFilename(),'presence-attendance.csv');
  const csv=await page.request.get('http://127.0.0.1:8603/api/export.csv');assert(csv.ok());assert((await csv.text()).includes('synthetic_demo'));assert((await csv.text()).includes('DEMO-A'));
  await page.evaluate(()=>window.scrollTo({top:0,behavior:'instant'}));await page.screenshot({path:path.join(shots,'premium-history-desktop.png'),fullPage:true});
  const day=recorded.calendar[0].utc_day;
  await page.getByRole('button',{name:'Previous month',exact:true}).click();await page.getByRole('button',{name:'Next month',exact:true}).click();
  await page.getByRole('button',{name:new RegExp('^'+day+', 1 recorded entr')}).waitFor();
  await page.getByRole('button',{name:new RegExp('^'+day+', 1 recorded entr')}).click();
  const [emptyResponse]=await Promise.all([page.waitForResponse(response=>{const url=new URL(response.url());return url.pathname==='/api/history'&&url.searchParams.get('source')==='webcam'&&response.status()===200}),page.getByRole('combobox',{name:/^Source/}).selectOption('webcam')]);assert.equal((await emptyResponse.json()).total,0);await page.getByRole('heading',{name:'A clear start.',exact:true}).waitFor();assert(await page.getByRole('button',{name:'Export CSV',exact:true}).isDisabled());
  await page.getByRole('combobox',{name:/^Source/}).selectOption('synthetic_demo');await page.locator('tbody').getByText('Synthetic demo',{exact:true}).waitFor();
  await page.getByRole('textbox',{name:'Search attendance',exact:true}).fill('no-such-synthetic-profile');await page.getByRole('heading',{name:'A clear start.',exact:true}).waitFor();
  await page.getByRole('textbox',{name:'Search attendance',exact:true}).fill('');await page.locator('tbody').getByText('Synthetic demo',{exact:true}).waitFor();assert(await page.getByRole('button',{name:'Next page',exact:true}).isDisabled());
  await page.getByRole('button',{name:'Register with consent',exact:true}).click();let dialog=page.getByRole('dialog');await dialog.waitFor();await page.getByRole('button',{name:'Review private workspace consent'}).click();dialog=page.getByRole('dialog');
  const open=dialog.getByRole('button',{name:'Open private workspace',exact:true});assert(await open.isDisabled());await dialog.getByRole('checkbox').check();assert(await open.isEnabled());await dialog.getByRole('checkbox').uncheck();assert(await open.isDisabled());await page.screenshot({path:path.join(shots,'premium-consent-desktop.png')});await page.keyboard.press('Escape');
  await page.setViewportSize({width:390,height:844});await page.evaluate(()=>window.scrollTo({top:0,behavior:'instant'}));await page.screenshot({path:path.join(shots,'premium-desk-mobile.png')});assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'Mobile page must reflow');
  for(const label of ['Attendance desk','People directory','Attendance records']){await page.getByRole('link',{name:label,exact:true}).click();assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'Mobile '+label+' must reflow');}
  await page.setViewportSize({width:720,height:450});assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'720px equivalent200% reflow must fit');
  await page.getByRole('button',{name:'Privacy & consent',exact:true}).click();await page.getByRole('dialog').waitFor();await page.keyboard.press('Escape');
  await page.setViewportSize({width:1440,height:1000});await page.getByRole('textbox',{name:'Search profiles'}).fill('DEMO-B');await page.getByRole('button',{name:'Profile & privacy',exact:true}).click();dialog=page.getByRole('dialog');await dialog.waitFor();
  const forget=dialog.getByRole('button',{name:'Forget DEMO-B',exact:true});assert(await forget.isDisabled());await dialog.getByRole('textbox').fill('wrong');assert(await forget.isDisabled());await dialog.getByRole('textbox').fill('DEMO-B');assert(await forget.isEnabled());await page.screenshot({path:path.join(shots,'premium-privacy-desktop.png')});await forget.click();await dialog.waitFor({state:'hidden'});
  const final=await state();assert.equal(final.mode,'demo');assert.equal(final.profiles.length,1);assert.equal(final.summary.total,1);assert.equal(final.profiles[0].code,'DEMO-A');
  await page.getByRole('textbox',{name:'Search profiles'}).fill('');await page.getByRole('link',{name:'Skip to workspace',exact:true}).focus();await page.keyboard.press('Enter');await page.waitForFunction(()=>document.activeElement===document.getElementById('main'));assert(await page.locator('#main').evaluate(node=>node===document.activeElement),'Skip link must focus main');
  const contrast=await page.evaluate(()=>{const lum=color=>color.match(/[\d.]+/g).slice(0,3).map(Number).map(v=>{v/=255;return v<=.04045?v/12.92:((v+.055)/1.055)**2.4}).reduce((a,v,i)=>a+v*[.2126,.7152,.0722][i],0);return ['.welcome p','.small','.rail-bottom p','.eyebrow'].map(selector=>{const node=document.querySelector(selector);let el=node,bg='rgb(250,245,255)';while(el){const c=getComputedStyle(el).backgroundColor;if(c!=='rgba(0, 0, 0, 0)'){bg=c;break}el=el.parentElement}const a=lum(getComputedStyle(node).color),b=lum(bg);return {selector,ratio:(Math.max(a,b)+.05)/(Math.min(a,b)+.05)}})});assert(contrast.every(row=>row.ratio>=4.5),JSON.stringify(contrast));console.log('Sampled actual text contrast:',JSON.stringify(contrast));
  assert.deepEqual(errors,[]);assert(mutations.every(url=>url==='/api/demo/check-in'||url==='/api/profiles/DEMO-B'));console.log(JSON.stringify({status:'passed',mode:'isolated synthetic Demo',records:1,screenshots:5,private_registry_opened:false,physical_camera_opened:false,native_file_save:'not tested; actual event/filename and API CSV bytes checked'}));
 }catch(e){const folder=path.resolve(__dirname,'../test-results');await fs.mkdir(folder,{recursive:true});await page.screenshot({path:path.join(folder,'premium-failure.png'),fullPage:true});console.error(JSON.stringify({body:(await page.locator('body').innerText()).slice(0,7000),errors}));throw e}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
