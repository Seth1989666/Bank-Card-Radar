// Run in a fresh Playwright context, never in a visitor's signed-in browser.
// Usage: node scripts/browser-smoke.cjs URL [screenshot-directory]
const {chromium}=require('playwright-core');
const assert=require('node:assert/strict');
const base=process.argv[2] || 'http://127.0.0.1:8392/';
const dest=process.argv[3];
const key='bank-card-radar-local-v2';
async function run(browser,width,height){
 const page=await browser.newPage({viewport:{width,height},locale:'zh-CN',timezoneId:'Asia/Shanghai'});
 page.setDefaultTimeout(9000);
 const errors=[],sent=[];
 page.on('pageerror',e=>errors.push(String(e)));
 page.on('request',r=>{if(r.method()!=='GET'||!r.url().startsWith(base))sent.push(r.method()+' '+r.url())});
 const $=x=>page.locator(x);
 const go=async key=>{
   await $('header a[href="#'+key+'"]:not(.logo)').click();
   await $('#'+key).waitFor({state:'visible'});
 };
 const fit=async()=>{
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'page overflow '+width);
 };
 const snap=async name=>{if(dest)await page.screenshot({path:dest+'/'+name+'-'+width+'.png'})};
 try{
 await page.goto(base,{waitUntil:'networkidle'});
 await $('#results article').first().waitFor();
 await fit();
 assert.equal(await page.evaluate(k=>localStorage.getItem(k),key),null);
 assert(await $('#results .links a').first().getAttribute('href').then(url=>url.startsWith('https://')));
 assert.equal(await $('#warning').isVisible(),false);
 console.log(width,await $('#count').innerText(),await $('#results h2').first().innerText());
 await snap('home');
 await $('#results .links button').first().click();
 await $('#detail[open]').waitFor();
 assert.match(await $('#detail').innerText(),/消费门槛[\s\S]*领取方式[\s\S]*最近核验/);
 await fit(); await snap('detail');await page.keyboard.press('Escape');
 await $('#query').fill('邮储');
 assert(await $('#results article').count()>0);
 assert((await $('#results .brand').allTextContents()).every(t=>t.includes('邮储')));
 await $('#query').fill('支付宝');assert.match(await $('#results').innerText(),/支付宝/);
 await $('#reset').click();
 if(width<=960)await $('#filter-toggle').click();
 for(const [id,v] of [['payment','云闪付'],['platform','京东'],['type','借记卡'],['area','浙江/杭州'],['category','餐饮'],['bank','中信银行']]){
   await $('#f-'+id).selectOption(v);
   assert(await $('#results article').count()>0,id);
   await $('#f-'+id).selectOption('');
 }
 await $('#f-area').selectOption('广东/深圳');await $('#query').fill('中石油');
 assert.equal(await $('#results article').count(),0);
 await $('#reset').click();
 for(const s of ['verified_today','upcoming','needs_recheck','expired']){
   await $('#status').selectOption(s);
   const total=await $('#results article').count();
   console.log(width,s,total);
   if(s==='expired')assert(total>0);
   assert.equal(await $('#results article.'+s).count(),total);
 }
 await $('#reset').click();
 for(const t of ['year','expiring','new','all']){
   await $('[data-tab="'+t+'"]').click();await fit();
 }
 await $('#results [data-save]').first().click();await $('[data-tab="saved"]').click();
 assert.equal(await $('#results article').count(),1);
 await $('#reset').click();await go('catalog'); await fit();
 await $('[data-mode="banks"]').click();await $('#catalog-search').fill('北京农商');
 assert.match(await $('#catalog-list').innerText(),/北京/);
 await $('[data-mode="cards"]').click();
 for(const search of ['绿卡通','农行美团卡','浦发银行京东PLUS联名信用卡']){
   await $('#catalog-search').fill(search);
   await $('#catalog-list [data-add]:enabled').first().click();
 }
 await $('#catalog-search').fill('任意输入不是卡种');
 assert.equal(await $('#catalog-list [data-add]').count(),0);
 assert.equal(await $('#card-count').innerText(),'3');
 await go('mine');await fit();
 await $('#cards select[data-field="main"]').last().selectOption('true');
 assert.equal(await $('#cards select[data-field="main"]').last().inputValue(),'true');
 await snap('mine');
 assert.match(await $('#matches').innerText(),/邮储银行/);
 await $('#province').selectOption('浙江');await $('#city').selectOption('杭州');
 await $('#platforms label').filter({hasText:'微信支付'}).first().click();
 assert.match(await $('#matches').innerText(),/微信/);
 await page.reload({waitUntil:'networkidle'});
 assert.equal(await $('#cards .catalog-item').count(),3);
 assert.equal(await $('#city').inputValue(),'杭州');
 await $('#see-mine').click();await $('#discover').waitFor({state:'visible'});
 assert(await $('#mine-only').isChecked());
 const matched=await $('#results article').count();assert(matched>0);
 await $('#results .links button').first().click();
 await $('[data-mark="claimed"]').click();
 assert.equal(await $('#results article').count(),matched-1);
 await go('alerts');await fit();await snap('alerts');
 assert.equal(await $('#push-actions').isVisible(),false);
 assert.match(await $('#push-status').innerText(),/暂未开放/);
 await $('#ai-copy').click();
 assert.match(await $('#ai-prompt').inputValue(),/杭州[\s\S]*云闪付|杭州[\s\S]*静默/);
 await go('coverage');await $('#coverage-info details').first().waitFor();await fit();await snap('coverage');
 assert.match(await $('#coverage-info').innerText(),/合作方提及/);
 await go('mine');page.once('dialog',d=>d.accept());
 await $('#clear').click();
 await page.waitForFunction(k=>localStorage.getItem(k)===null,key);await page.waitForLoadState('networkidle');
 const old={province:'浙江',categories:[],cards:[{bank:'中国邮政储蓄银行',type:'借记卡',product:'旧配置手输名字'},{bank:'上海浦东发展银行',type:'信用卡',product:'并非官方联名卡'}],claimed:[],ineligible:[],registered:[],watch_opening:[]};
 await page.evaluate(([key,data])=>localStorage.setItem(key,JSON.stringify(data)),[key,old]);
 await page.reload({waitUntil:'networkidle'});
 assert.equal(await $('#cards .catalog-item').count(),2);
 assert.doesNotMatch(await $('#matches').innerText(),/京东PLUS/);
 assert.match(await $('#matches').innerText(),/邮储银行/);
 assert.deepEqual(await page.evaluate(k=>JSON.parse(localStorage.getItem(k)),key),old);
 await go('alerts');await $('#ai-copy').click();assert.doesNotMatch(await $('#ai-prompt').inputValue(),/旧配置|并非官方/);
 assert.deepEqual(errors,[]);assert.deepEqual(sent,[]);
 console.log(width,'all browser checks passed');
 }catch(e){console.error('Browser checks failed',page.url(),errors,await $('#warning').textContent(),sent);throw e}
 finally{await page.close()}
}
(async()=>{
 const browser=await chromium.launch({channel:'chrome',headless:true});
 try{for(const dims of [[1400,1000],[390,844],[320,740]])await run(browser,...dims)}
 finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
