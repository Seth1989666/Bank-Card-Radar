import {test} from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {readFileSync} from 'node:fs';
import {createECDH,randomBytes} from 'node:crypto';
import webpush from 'web-push';
import worker from '../src/worker.mjs';
function setup(){
 const db=new DatabaseSync(':memory:');db.exec(readFileSync(new URL('../schema.sql',import.meta.url),'utf8'));
 const DB={prepare:sql=>({bind:(...args)=>({first:async()=>db.prepare(sql).get(...args),run:async()=>({meta:{changes:Number(db.prepare(sql).run(...args).changes)}}),all:async()=>({results:db.prepare(sql).all(...args)})}),all:async()=>({results:db.prepare(sql).all()}),run:async()=>({meta:{changes:Number(db.prepare(sql).run().changes)}})})};
 const kp=webpush.generateVAPIDKeys(),env={DB,SITE_ORIGIN:'https://seth1989666.github.io',SITE_URL:'https://seth1989666.github.io/Bank-Card-Radar/',VAPID_SUBJECT:'https://seth1989666.github.io/Bank-Card-Radar/',VAPID_PUBLIC_KEY:kp.publicKey,VAPID_PRIVATE_KEY:kp.privateKey,DATA_KEY:randomBytes(32).toString('base64url'),PILOT_LIMIT:'1'};
 const token=randomBytes(32).toString('hex'),e=createECDH('prime256v1');e.generateKeys();
 const data={consent:true,profile:{cards:[{bank:'中信银行',type:'信用卡',product:'合成测试卡'}],province:'上海',categories:[],watch_opening:[],name:'不应保存'},subscription:{endpoint:'https://fcm.googleapis.com/fcm/send/fake-only-not-sent',keys:{p256dh:e.getPublicKey().toString('base64url'),auth:randomBytes(16).toString('base64url')}}};
 const req=(path,method='GET',body,auth=token,origin=env.SITE_ORIGIN)=>worker.fetch(new Request('https://synthetic-worker.test'+path,{method,headers:{origin,authorization:'Bearer '+auth,'content-type':'application/json'},body:body?JSON.stringify(body):undefined}),env);
 return {db,env,token,data,req};
}
test('consent, encrypted minimal data, status, capacity, cancellation',async()=>{
 const {db,token,data,req}=setup();
 assert.equal((await req('/config')).status,200);
 assert.equal((await req('/subscription','POST',{...data,consent:false})).status,400);
 assert.equal((await req('/subscription','POST',data,token,'https://untrusted.example')).status,403);
 assert.equal((await req('/subscription','POST',data)).status,200);
 const records=db.prepare('SELECT * FROM subscriptions').all();assert.equal(records.length,1);assert(!JSON.stringify(records).includes('合成测试卡'));assert(!JSON.stringify(records).includes('fcm.googleapis.com'));assert(!JSON.stringify(records).includes(token));
 assert((await (await req('/subscription')).json()).active);
 const another=randomBytes(32).toString('hex');assert.equal((await req('/subscription','POST',data,another)).status,429);
 assert.equal((await req('/subscription','POST',data)).status,200);
 assert.equal((await req('/subscription','DELETE')).status,200);assert.equal(db.prepare('SELECT COUNT(*) AS n FROM subscriptions').get().n,0);
 assert.equal((await (await req('/subscription')).json()).active,false);
});
