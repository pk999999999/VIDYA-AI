const {chromium}=require(process.argv[2]||'playwright');
const {readFileSync}=require('node:fs');
(async()=>{const b=await chromium.launch({channel:'chrome',headless:true});const p=await b.newPage();const qa=JSON.parse(readFileSync('tmp/qa-accounts.json','utf8'));
p.on('response',async r=>{if(r.url().includes('/auth/')){let d;try{d=await r.json()}catch{} console.log(new URL(r.url()).pathname,r.status(),d?{keys:Object.keys(d),error:d.error?.message||d.message||null}:{});}});
await p.goto('http://127.0.0.1:8000');await p.locator('#auth-dialog').waitFor();await p.locator('#auth-email').fill(qa.email);await p.locator('#auth-password').fill(qa.password);await p.locator('#auth-submit').click();await p.waitForTimeout(7000);console.log('UI:',await p.locator('#cards').innerText());await b.close();})();
