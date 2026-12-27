import {test} from 'node:test';
import assert from 'node:assert/strict';
import webpush from 'web-push';
import {createECDH,randomBytes} from 'node:crypto';
import {profile,endpointOK,subscription,seal,open,hash,matches,dailyCandidates,requestDetails,sendPush} from '../src/core.mjs';
const conf={cards:[{bank:'中信银行',type:'信用卡',product:'示例卡'}],province:'上海',categories:[],watch_opening:[]};
const row={id:'test',bank:'中信银行',type:'信用卡',title:'示例活动',products:['示例卡'],start:'2026-12-01',end:'2027-01-01',checked_at:'2026-12-28T09:00:00+08:00',region:'全国',category:['购物'],threshold:'示例门槛',benefit:'示例权益',conditions:'资格待核'};
const day='2026-12-28';
test('minimum profile only, reject private numbers',()=>{assert.deepEqual(profile({...conf,name:'不可保存'}),conf);assert.throws(()=>profile({...conf,cards:[{...conf.cards[0],product:'1234 5678'}]}));});
test('only official notification endpoints, prevent SSRF',()=>{assert(endpointOK('https://fcm.googleapis.com/fcm/send/test'));assert(!endpointOK('https://fcm.googleapis.com.evil.com/fcm/send/test'));assert(!endpointOK('https://127.0.0.1/test'));assert(!endpointOK('https://evil@fcm.googleapis.com/fcm/send/test'));});
test('AES-GCM encryption authenticated, no plaintext profile',async ()=>{const key=randomBytes(32).toString('base64url'),id=await hash('token');const enc=await seal(conf,key,id);assert(!enc.includes('中信'));assert.deepEqual(await open(enc,key,id),conf);await assert.rejects(open(enc,key,'other'));});
test('fresh exact product, no stale or unknown card match',()=>{assert(matches(row,conf,day));assert(!matches({...row,checked_at:'2026-12-27T09:00:00+08:00'},conf,day));assert(!matches({...row,region:'北京'},conf,day));assert(!matches(row,{...conf,cards:[{...conf.cards[0],product:''}]},day));assert(!matches({...row,invited:true},conf,day));});
test('opening only on explicit watch',()=>{assert(!matches({...row,kind:'opening_offer'},conf,day));assert(matches({...row,kind:'opening_offer'},{...conf,watch_opening:['中信银行']},day));});
test('daily new and expiry de-dup, change triggers',async ()=>{const a=await dailyCandidates([row],conf,day,[]);assert.equal(a.items.length,1);assert.equal((await dailyCandidates([row],conf,day,a.seen)).items.length,0);const later={...row,checked_at:'2026-12-30T09:00:00+08:00'};const b=await dailyCandidates([later],conf,'2026-12-30',a.seen);assert.equal(b.items.length,1);assert.equal((await dailyCandidates([later],conf,'2026-12-30',b.seen)).items.length,0);assert.equal((await dailyCandidates([{...row,benefit:'新权益'}],conf,day,a.seen)).items.length,1);});
test('real Web Push encryption and VAPID, only mock network no real subscriber',async ()=>{const e=createECDH('prime256v1');e.generateKeys();const s={endpoint:'https://fcm.googleapis.com/fcm/send/synthetic-test',keys:{p256dh:e.getPublicKey().toString('base64url'),auth:randomBytes(16).toString('base64url')}};assert.deepEqual(subscription(s),s);const k=webpush.generateVAPIDKeys(),env={VAPID_SUBJECT:'https://seth1989666.github.io/Bank-Card-Radar/',VAPID_PUBLIC_KEY:k.publicKey,VAPID_PRIVATE_KEY:k.privateKey};const p={title:'test',body:'demo',url:env.VAPID_SUBJECT};const req=requestDetails(s,p,env);assert(req.headers.Authorization||req.headers.authorization);assert(!req.body.toString().includes('demo'));const r=await sendPush(s,p,env,async(u,opts)=>{assert.equal(u,s.endpoint);assert.equal(opts.redirect,'error');assert.equal(opts.method,'POST');return new Response(null,{status:201})});assert(r.ok);});
test('withheld, ambiguous and withdrawn rules never push',()=>{
 for(const change of [{review_required:true},{status:'needs_recheck'},{main:true},{network:'银联'},{card_requirement:'受邀'},{excluded_product_ids:['test-id']}]){
   assert.equal(matches({...row,...change},conf,day),false);
 }
});
test('one notification per duplicate event per run',async()=>{
 assert.equal((await dailyCandidates([row,row],conf,day,[])).items.length,1);
});
