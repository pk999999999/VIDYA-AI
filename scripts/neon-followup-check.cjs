const {chromium}=require('playwright');const assert=require('node:assert/strict');const fs=require('node:fs');
(async()=>{const b=await chromium.launch({channel:'chrome',headless:true});const c=await b.newContext({viewport:{width:1440,height:1000}});const p=await c.newPage();const qa=JSON.parse(fs.readFileSync('tmp/qa-accounts.json','utf8'));
try{
await p.goto('http://127.0.0.1:8000');await p.locator('#auth-dialog').waitFor();await p.locator('#auth-email').fill(qa.email);await p.locator('#auth-password').fill(qa.password);await p.locator('#auth-submit').click();await p.waitForFunction(()=>document.querySelectorAll('.card').length===7);
await p.locator('[data-view="search"]').click();await p.waitForFunction(()=>document.querySelector('#ai-result').textContent.includes('no enabled models'));
assert(await p.locator('#ai-answer').isDisabled());console.log('PASS no-credit AI state, no fabricated answer');
const config=await p.evaluate(async()=>await (await fetch('/api/config')).json());
const anon=await p.request.post(config.function_url+'/live',{data:{}});assert.equal(anon.status(),401);
const evil=await p.request.post(config.function_url+'/live',{headers:{Origin:'https://evil.example'},data:{}});assert.equal(evil.status(),403);console.log('PASS deployed Function authorization and origin restrictions');
await p.locator('[data-view="library"]').click();const other=await c.newPage();await other.goto('http://127.0.0.1:8000');await other.waitForFunction(()=>document.querySelector('#sync-status').textContent==='Live sync connected');
const id=await p.evaluate(async()=>{const r=await fetch('/api/recordings',{method:'POST',headers:{...await SignalCutCloud.authorization(),'Content-Type':'application/json'},body:JSON.stringify({title:'QA edit proof',duration:60,transcript:'[00:00] Onboarding activation initial passage.',private:false})});return (await r.json()).id;});
await other.waitForFunction(()=>document.querySelector('#cards').textContent.includes('QA edit proof'));
await p.waitForTimeout(65000);
const status=await p.evaluate(async id=>{const r=await fetch(`/api/recordings/${id}/transcript`,{method:'PUT',headers:{...await SignalCutCloud.authorization(),'Content-Type':'application/json'},body:JSON.stringify({transcript:'[00:01] Onboarding activation refreshed after renewal.'})});return r.status;},id);assert.equal(status,200);
await other.waitForFunction(()=>document.querySelector('#cards').textContent.includes('refreshed after renewal'),{},{timeout:20000});console.log('PASS live edits after sealed-query renewal');
await p.evaluate(async id=>fetch(`/api/recordings/${id}`,{method:'DELETE',headers:await SignalCutCloud.authorization()}),id);
await other.waitForFunction(()=>document.querySelectorAll('.card').length===7);await other.evaluate(()=>scrollTo(0,0));await other.screenshot({path:'tmp/final-desktop.png',fullPage:true});await other.setViewportSize({width:390,height:844});await other.evaluate(()=>scrollTo(0,0));await other.screenshot({path:'tmp/final-mobile.png',fullPage:true});assert(await other.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
await p.goto('http://127.0.0.1:8000/?reset=1&token=invalid-test-token');await p.locator('#auth-dialog').waitFor();assert.match(await p.locator('#auth-dialog h2').innerText(),/Reset/);console.log('PASS reset-password screen and responsive layout');
}finally{await b.close();}})().catch(e=>{console.error(e.message);process.exitCode=1;});
