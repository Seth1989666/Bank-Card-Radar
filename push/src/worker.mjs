import {profile,subscription,hash,seal,open,today,dailyCandidates,sendPush} from './core.mjs';
const DAY=86400000, payloadLimit=12000;
function response(env,data,code=200){return new Response(JSON.stringify(data),{status:code,headers:{'content-type':'application/json; charset=utf-8','access-control-allow-origin':env.SITE_ORIGIN,'access-control-allow-headers':'authorization,content-type','access-control-allow-methods':'GET,POST,DELETE,OPTIONS','vary':'Origin','cache-control':'no-store','x-content-type-options':'nosniff'}})}
const tokenOf=req=>/^Bearer ([a-f0-9]{64})$/.exec(req.headers.get('authorization')||'')?.[1];
async function rowFor(env,id){return env.DB.prepare('SELECT * FROM subscriptions WHERE id=?').bind(id).first()}
async function remove(env,id){await env.DB.prepare('DELETE FROM subscriptions WHERE id=?').bind(id).run()}
async function readJson(req){
 if(Number(req.headers.get('content-length')||0)>payloadLimit)throw Error('large');
 const reader=req.body?.getReader();if(!reader)throw Error('empty');
 let chunks=[],total=0;while(true){const r=await reader.read();if(r.done)break;total+=r.value.length;if(total>payloadLimit){await reader.cancel();throw Error('large')}chunks.push(r.value)}
 return JSON.parse(Buffer.concat(chunks).toString('utf8'));
}
async function api(req,env){
 if(req.headers.get('origin')!==env.SITE_ORIGIN)return response(env,{error:'origin'},403);
 const path=new URL(req.url).pathname,method=req.method;
 if(method==='OPTIONS')return new Response(null,{status:204,headers:{'access-control-allow-origin':env.SITE_ORIGIN,'access-control-allow-headers':'authorization,content-type','access-control-allow-methods':'GET,POST,DELETE,OPTIONS','vary':'Origin','cache-control':'no-store'}});
 if(path==='/config'&&method==='GET'){
  if(!env.VAPID_PUBLIC_KEY||!env.VAPID_PRIVATE_KEY||!env.DATA_KEY)return response(env,{error:'service_not_configured'},503);
  return response(env,{publicKey:env.VAPID_PUBLIC_KEY,notice:'25 device pilot; renew after 90 days'});
 }
 const token=tokenOf(req);if(!token)return response(env,{error:'unauthorized'},401);
 const id=await hash(token),old=await rowFor(env,id);
 if(path==='/subscription'&&method==='GET')return response(env,{active:!!old&&old.expires_at>new Date().toISOString(),expires:old?.expires_at||null});
 if(path==='/subscription'&&method==='DELETE'){await remove(env,id);return response(env,{deleted:true})}
 if(path==='/subscription'&&method==='POST'){
  let p,s;try{const b=await readJson(req);if(b.consent!==true)throw Error('consent');p=profile(b.profile);s=subscription(b.subscription)}catch{return response(env,{error:'invalid_or_unconsented'},400)}
  if(!env.VAPID_PRIVATE_KEY||!env.DATA_KEY)return response(env,{error:'service_not_configured'},503);
  const envelope=await seal({profile:p,subscription:s},env.DATA_KEY,id),endpoint=await hash(s.endpoint),now=new Date(),expires=new Date(now.getTime()+90*DAY).toISOString();
  try{
   if(old)await env.DB.prepare('UPDATE subscriptions SET endpoint_hash=?,envelope=?,expires_at=? WHERE id=?').bind(endpoint,envelope,expires,id).run();
   else{
    const r=await env.DB.prepare('INSERT INTO subscriptions (id,endpoint_hash,envelope,created_at,expires_at) SELECT ?,?,?,?,? WHERE (SELECT COUNT(*) FROM subscriptions)< ?').bind(id,endpoint,envelope,now.toISOString(),expires,Math.min(25,Number(env.PILOT_LIMIT||25))).run();
    if(!r.meta.changes)return response(env,{error:'pilot_full'},429);
   }
  }catch{return response(env,{error:'subscription_conflict'},409)}
  return response(env,{active:true,expires});
 }
 if(path==='/test'&&method==='POST'){
  if(!old||old.expires_at<=new Date().toISOString())return response(env,{error:'not_subscribed'},404);
  const d=today();const claimed=await env.DB.prepare('UPDATE subscriptions SET last_test=? WHERE id=? AND (last_test IS NULL OR last_test<>?)').bind(d,id,d).run();
  if(!claimed.meta.changes)return response(env,{error:'test_already_attempted_today'},429);
  const {subscription:s}=await open(old.envelope,env.DATA_KEY,id);
  const r=await sendPush(s,{title:'权益雷达 · 测试通知',body:'这是一条由你主动触发的测试通知。',url:env.SITE_URL},env);
  if(r.status===404||r.status===410)await remove(env,id);
  return response(env,{accepted:r.ok},r.ok?200:502);
 }
 return response(env,{error:'not_found'},404);
}
export async function runDaily(env){
 const now=new Date().toISOString(),d=today();
 await env.DB.prepare('DELETE FROM subscriptions WHERE expires_at<=?').bind(now).run();
 const r=await fetch(env.OFFER_URL,{redirect:'error',signal:AbortSignal.timeout(12000)});
 if(!r.ok)throw Error('public feed unavailable');const data=await r.json();const offers=Array.isArray(data)?data:data.offers;if(!Array.isArray(offers))throw Error('public feed invalid');
 const rows=(await env.DB.prepare('SELECT * FROM subscriptions LIMIT 25').all()).results||[];
 let accepted=0,eligible=0,failed=0;
 for(const row of rows){
  if(row.last_attempt===d)continue;
  try {
   const {profile:p,subscription:s}=await open(row.envelope,env.DATA_KEY,row.id);
   const {items,seen}=await dailyCandidates(offers,p,d,JSON.parse(row.seen));
   if(!items.length)continue;eligible++;
   // Reserve one attempt per Beijing day (even uncertain provider outcome).
   const lock=await env.DB.prepare('UPDATE subscriptions SET last_attempt=? WHERE id=? AND (last_attempt IS NULL OR last_attempt<>?)').bind(d,row.id,d).run();
   if(!lock.meta.changes)continue;
   const result=await sendPush(s,{title:'银行卡权益雷达',body:'有 '+items.length+' 条新增或即将到期的匹配权益，打开查看公开规则。资格与名额需核对。',url:env.SITE_URL},env);
   if(result.status===404||result.status===410){await remove(env,row.id);continue}
   if(result.ok){await env.DB.prepare('UPDATE subscriptions SET seen=? WHERE id=?').bind(JSON.stringify(seen),row.id).run();accepted++}else failed++;
  }catch{failed++}
 }
 // Aggregate only; never log token, subscription endpoint, keys or profile.
 console.log(JSON.stringify({date:d,subscribers:rows.length,eligible,accepted,failed}));
}
export default {async fetch(req,env){try{return await api(req,env)}catch{return response(env,{error:'unavailable'},503)}},scheduled(_event,env,ctx){ctx.waitUntil(runDaily(env))}};
