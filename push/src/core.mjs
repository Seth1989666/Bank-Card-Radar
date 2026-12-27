import webpush from 'web-push';
export const normal=s=>String(s||'').normalize('NFKC').toLowerCase().replace(/\s+/g,'');
export const today=(d=new Date())=>new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Shanghai',year:'numeric',month:'2-digit',day:'2-digit'}).format(d);
const clean=s=>typeof s==='string'&&s.length<=60&&s.normalize('NFKC').replace(/\D/g,'').length<7&&!s.includes('@')&&!/[\x00-\x1f]/.test(s);
const bankset = new Set(["中国邮政储蓄银行","中国农业银行","中信银行","中国工商银行","中国建设银行","中国银行","招商银行","交通银行","上海浦东发展银行","杭州银行","北京农村商业银行","华夏银行","渤海银行","中国光大银行","中国民生银行","平安银行","广发银行","恒丰银行","浙商银行","北京银行","宁波银行","兴业银行"]);
const categorySet=new Set(['餐饮','娱乐','购物','商超','网购','出行','跨境','积分','年费','开卡','旅游','生活缴费']);
const provinceSet=new Set(['北京','上海','天津','重庆','河北','山西','辽宁','吉林','黑龙江','江苏','浙江','安徽','福建','江西','山东','河南','湖北','湖南','广东','海南','四川','贵州','云南','陕西','甘肃','青海','内蒙古','广西','西藏','宁夏','新疆']);
export function profile(p){
 if(!p||!Array.isArray(p.cards)||p.cards.length<1||p.cards.length>20)throw Error('cards');
 const cards=p.cards.map(c=>{if(!c||!bankset.has(c.bank)||!['信用卡','借记卡'].includes(c.type)||!clean(c.product||''))throw Error('card');return {bank:c.bank,type:c.type,product:String(c.product||'').trim().normalize('NFKC')};});
 if(p.province&&!provinceSet.has(p.province))throw Error('region');
 if(!Array.isArray(p.categories)||p.categories.some(c=>!categorySet.has(c)))throw Error('categories');
 if(p.watch_opening&&!Array.isArray(p.watch_opening))throw Error('opening');
 const watch_opening=[...new Set((p.watch_opening||[]).filter(c=>bankset.has(c)))];
 return {cards,province:p.province||'',categories:[...new Set(p.categories)],watch_opening};
}
export function endpointOK(s){
 try{
  const u=new URL(s);if(u.protocol!=='https:'||u.username||u.password||u.port||u.hash||s.length>2048)return false;
  if(u.hostname==='fcm.googleapis.com')return /^\/(fcm\/send|wp)\/.+/.test(u.pathname);
  if(u.hostname==='updates.push.services.mozilla.com')return /^\/wpush\/v[12]\/.+/.test(u.pathname);
  if(u.hostname==='web.push.apple.com')return u.pathname.length>1;
  // Microsoft Web Push uses a designated Windows notification hostname.
  if(/^[a-z0-9-]+\.notify\.windows\.com$/.test(u.hostname))return u.pathname.length>1;
  return false;
 }catch{return false}
}
export function subscription(s){
 if(!s||!endpointOK(s.endpoint))throw Error('endpoint');
 const a=s.keys?.auth,b=s.keys?.p256dh;
 if(!/^[A-Za-z0-9_-]{22}$/.test(a||'')||!/^B[A-Za-z0-9_-]{86}$/.test(b||''))throw Error('keys');
 return {endpoint:s.endpoint,keys:{auth:a,p256dh:b}};
}
export async function hash(v){return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(v))),x=>x.toString(16).padStart(2,'0')).join('')}
const b64=b=>Buffer.from(b).toString('base64url');
const unb64=s=>Buffer.from(s,'base64url');
async function dataKey(secret){const k=unb64(secret||'');if(k.length!==32)throw Error('invalid server key');return crypto.subtle.importKey('raw',k,'AES-GCM',false,['encrypt','decrypt']);}
export async function seal(value,secret,id){const iv=crypto.getRandomValues(new Uint8Array(12)),key=await dataKey(secret);const body=await crypto.subtle.encrypt({name:'AES-GCM',iv,additionalData:new TextEncoder().encode(id)},key,new TextEncoder().encode(JSON.stringify(value)));return b64(iv)+'.'+b64(body)}
export async function open(envelope,secret,id){const [a,b]=envelope.split('.');const body=await crypto.subtle.decrypt({name:'AES-GCM',iv:unb64(a),additionalData:new TextEncoder().encode(id)},await dataKey(secret),unb64(b));return JSON.parse(new TextDecoder().decode(body))}
export function matches(o,p,d){
 if(!o||o.review_required||o.excluded_product_ids?.length||o.card_requirement||o.network||o.cities?.length||o.main||o.invited||(o.status&&o.status!=="verified_today")||!o.checked_at||!o.start||!o.end||o.start>d||o.end<d||today(new Date(o.checked_at))!==d)return false;
 if(o.region!=='全国'&&o.region!==p.province&&!(o.region==='境外'&&p.categories.includes('跨境')))return false;
 if((o.exclude||[]).includes(p.province)||p.categories.length&&!p.categories.some(c=>(o.category||[]).includes(c)))return false;
 if(o.kind==='opening_offer')return p.watch_opening.includes(o.bank);
 return p.cards.some(c=>(o.bank==='不限银行卡'||c.bank===o.bank)&&(!o.eligible_banks?.length||o.eligible_banks.includes(c.bank))&&(o.type==='任意银行卡'||c.type===o.type)&&(!o.products?.length||!!c.product&&o.products.some(v=>normal(v)===normal(c.product)))&&(!o.issuer||o.issuer==='不限')&&!o.invited);
}
export async function dailyCandidates(offers,p,d,seen){
 const prev=new Set(seen),next=[];
 for(const o of offers){
  if(!matches(o,p,d))continue;
  // Never assume a new coupon is free or an invited/unknown card is eligible.
  const fingerprint=(await hash(JSON.stringify([o.id,o.title,o.start,o.end,o.products,o.threshold,o.benefit,o.conditions,o.channel,o.quota,o.region,o.exclude,o.action,o.issuer]))).slice(0,16);
  const k=o.id+':'+fingerprint;
  const near=(Date.parse(o.end)-Date.parse(d))/86400000<=3;
  const reason=(!prev.has(k))?'new':near&&!prev.has(k+':expiring')?'expiring':'';
  if(reason&&!next.some(x=>x.k===k)){next.push({o,k,near,reason});}
 }
 next.sort((a,b)=>a.o.end.localeCompare(b.o.end)||a.k.localeCompare(b.k));
 const limited=next.slice(0,10);
 const save=[...prev];for(const x of limited){save.push(x.k);if(x.near)save.push(x.k+':expiring')}
 return {items:limited.map(x=>x.o),seen:[...new Set(save)].slice(-400)};
}
export function requestDetails(sub,body,env){
 return webpush.generateRequestDetails(sub,JSON.stringify(body),{TTL:3600,urgency:'normal',contentEncoding:'aes128gcm',vapidDetails:{subject:env.VAPID_SUBJECT,publicKey:env.VAPID_PUBLIC_KEY,privateKey:env.VAPID_PRIVATE_KEY}});
}
export async function sendPush(sub,body,env,fetcher=fetch){
 const r=requestDetails(subscription(sub),body,env);
 return await fetcher(r.endpoint,{method:'POST',headers:r.headers,body:r.body,redirect:'error',signal:AbortSignal.timeout(12000)});
}
