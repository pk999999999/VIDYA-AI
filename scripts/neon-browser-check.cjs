const { chromium } = require(process.argv[2] || 'playwright');
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs');
fs.mkdirSync('tmp', { recursive: true });
// Self-contained 3-second PCM fixture: no downloaded media or extra Python package.
const samples = 24000, wav = Buffer.alloc(44 + samples * 2);
wav.write('RIFF'); wav.writeUInt32LE(wav.length - 8, 4); wav.write('WAVEfmt ', 8);
wav.writeUInt32LE(16, 16); wav.writeUInt16LE(1, 20); wav.writeUInt16LE(1, 22);
wav.writeUInt32LE(8000, 24); wav.writeUInt32LE(16000, 28); wav.writeUInt16LE(2, 32); wav.writeUInt16LE(16, 34);
wav.write('data', 36); wav.writeUInt32LE(samples * 2, 40);
for (let i = 0; i < samples; i++) wav.writeInt16LE(Math.round(2000 * Math.sin(2 * Math.PI * 440 * i / 8000)), 44 + i * 2);
fs.writeFileSync('tmp/qa-audio.wav', wav);
const password = crypto.randomBytes(20).toString('base64url') + 'Aa1!';
const email = `signalcut-qa-${Date.now()}@example.invalid`;
const secondEmail = `signalcut-qa-other-${Date.now()}@example.invalid`;
fs.writeFileSync('tmp/qa-accounts.json',JSON.stringify({email,secondEmail,password}));
async function request(page,path,method='GET',body) {
  return page.evaluate(async ({path,method,body})=>{
    const r=await fetch(path,{method,headers:{...await SignalCutCloud.authorization(),'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body)});
    return {status:r.status,body:await r.json()};
  },{path,method,body});
}
async function signup(page,address) {
  await page.goto('http://127.0.0.1:8000');
  await page.locator('#auth-dialog').waitFor();
  await page.locator('#auth-toggle').click();
  await page.locator('#auth-name').fill('SignalCut QA');
  await page.locator('#auth-email').fill(address);
  await page.locator('#auth-password').fill(password);
  await page.locator('#auth-submit').click();
  await page.waitForFunction(()=>!document.querySelector('#auth-dialog') && document.querySelector('#cards')?.textContent.includes('fresh start'),{},{timeout:45000});
}
(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true});
  const context=await browser.newContext({viewport:{width:1440,height:1000}});
  const page=await context.newPage(); const errors=[];page.on('pageerror',e=>errors.push(e.message));
  try {
    await signup(page,email);console.log('PASS signup and protected library');
    await page.locator('#demo').click();await page.waitForFunction(()=>document.querySelectorAll('.card').length===7);
    await page.reload();await page.waitForFunction(()=>document.querySelectorAll('.card').length===7);console.log('PASS persistent session and Postgres library');
    await page.locator('[data-view="search"]').click();await page.locator('#query').fill('free trials');await page.locator('#search-form button').click();
    await page.waitForFunction(()=>document.querySelectorAll('#search-results .moment').length>0);assert.match(await page.locator('#search-results').innerText(),/I disagree/);
    await page.locator('[data-view="plan"]').click();await page.waitForFunction(()=>document.querySelector('#plan-summary').textContent.includes('05:00'));
    console.log('PASS search disagreement and five-minute budget');
    await page.locator('#add-open').click();await page.locator('[name="title"]').fill('QA uploaded media');await page.locator('[name="minutes"]').fill('1');
    await page.locator('[name="transcript"]').fill('[00:00] Onboarding activation reaches the first useful task.');await page.locator('[name="private"]').uncheck();
    await page.locator('#save-recording').click();await page.waitForFunction(()=>!document.querySelector('#add-dialog').open);
    await page.locator('[data-view="library"]').click();
    await page.locator('.card').filter({hasText:'QA uploaded media'}).locator('[data-open]').click();
    await page.locator('#media-file').setInputFiles('tmp/qa-audio.wav');await page.locator('[data-upload]').click();
    await page.waitForFunction(()=>document.querySelector('#recording-player')?.readyState>=1,{},{timeout:45000});
    assert((await page.locator('#recording-player').evaluate(v=>v.duration))>2);console.log('PASS private bucket upload, signed playback');
    await page.locator('[data-seek="0"]').click();
    await page.waitForFunction(()=>{const v=document.querySelector('#recording-player');return v && !v.paused && v.currentTime>0;});
    console.log('PASS timestamp playback control');
    await page.locator('[data-draft]').click();await page.locator('#draft-dialog').waitFor({state:'visible'});assert.match(await page.locator('#draft-text').inputValue(),/Onboarding activation/);await page.locator('[data-close="draft-dialog"]').click();await page.locator('[data-close="detail-dialog"]').click();
    const all=(await request(page,'/api/recordings')).body.recordings;
    const attached=all.find(r=>r.title==='QA uploaded media');
    const otherContext=await browser.newContext();const other=await otherContext.newPage();await signup(other,secondEmail);
    assert.equal((await request(other,'/api/recordings')).body.recordings.length,0);
    for(const [path,method] of [[`/api/recordings/${attached.id}/media`,'GET'],[`/api/recordings/${attached.id}/draft`,'GET'],[`/api/recordings/${attached.id}`,'DELETE']])assert.equal((await request(other,path,method)).status,404);
    console.log('PASS two-account isolation for list, media, draft and deletion');
    await otherContext.close();
    const sibling=await context.newPage();await sibling.goto('http://127.0.0.1:8000');await sibling.waitForFunction(()=>document.querySelector('#sync-status')?.textContent==='Live sync connected',{},{timeout:45000});
    const added=await request(page,'/api/recordings','POST',{title:'Realtime proof',duration:60,transcript:'[00:00] Activation onboarding.',private:true});
    await sibling.waitForFunction(()=>document.querySelector('#cards').textContent.includes('Realtime proof'),{},{timeout:20000});console.log('PASS live cross-tab synchronization');
    await request(page,`/api/recordings/${added.body.id}`,'DELETE');
    await sibling.close();
    await page.screenshot({path:'tmp/neon-dashboard-desktop.png',fullPage:true});await page.setViewportSize({width:390,height:844});await page.screenshot({path:'tmp/neon-dashboard-mobile.png',fullPage:true});
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    await request(page,`/api/recordings/${attached.id}`,'DELETE');
    await page.locator('#sign-out').click();await page.locator('#auth-dialog').waitFor();
    assert.equal((await page.request.get('http://127.0.0.1:8000/api/recordings')).status(),401);
    await page.locator('#auth-email').fill(email);await page.locator('#auth-password').fill('WrongPassword123!');await page.locator('#auth-submit').click();await page.waitForFunction(()=>document.querySelector('#auth-error').textContent.length>0);
    await page.locator('#auth-password').fill(password);await page.locator('#auth-submit').click();await page.waitForFunction(()=>!document.querySelector('#auth-dialog')&&document.querySelectorAll('.card').length===7,{},{timeout:45000});
    console.log('PASS sign-out, anonymous denial, wrong-password feedback, sign-in');
    assert.deepEqual(errors,[]);console.log('PASS no browser JavaScript errors');
    fs.writeFileSync('tmp/neon-browser-result.json',JSON.stringify({passed:true,email,secondEmail}));
  } catch(e) { await page.screenshot({path:'tmp/neon-browser-failure.png',fullPage:true});console.error('FAIL',e.message);if(await page.locator('#auth-error').count()) console.error('Auth feedback:',await page.locator('#auth-error').textContent());process.exitCode=1; }
  finally{await browser.close();}
})();
