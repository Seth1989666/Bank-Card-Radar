'use strict';
(()=>{
const by=id=>document.getElementById(id);
const API=String(window.RADAR_PUSH_API||'').replace(/\/$/,'');
const tokenKey='bank-card-radar-push-token-v1';
const status=text=>{by('push-status').textContent=text};
let token=null, active=false,busy=false;
try{token=localStorage.getItem(tokenKey)}catch{}
const supported=()=>('serviceWorker' in navigator)&&('PushManager'in window)&&('Notification'in window);
function buttons(){by('push-enable').disabled=busy||!API||!supported();by('push-test').disabled=busy||!active;by('push-cancel').disabled=busy||!token||!API;by('push-enable').textContent=active?'保存选卡并续订':'开启每日网页提醒'}
const authHeaders=()=>({'Authorization':'Bearer '+token,'Content-Type':'application/json'});
async function call(path,method='GET',body=null){
 const res=await fetch(API+path,{method,headers:token?authHeaders():{},body:body?JSON.stringify(body):undefined,credentials:'omit',cache:'no-store'});
 const d=await res.json();if(!res.ok)throw Error(d.error||'service_error');return d;
}
function message(e){const errors={pilot_full:'试运行名额已满，请先使用个人 AI 提醒。',invalid_or_unconsented:'请检查卡种和订阅同意。',subscription_conflict:'此设备存在旧订阅，需取消原订阅后重试。',test_already_attempted_today:'今天已经尝试发送测试通知；请查看系统通知。',service_not_configured:'推送服务尚未上线。',not_subscribed:'订阅已失效，请重新开启。'};return errors[e.message]||'操作未确认，请检查网络和通知权限后重试。'}
const keyBytes=s=>Uint8Array.from(atob(s.replace(/-/g,'+').replace(/_/g,'/')+'='.repeat((4-s.length%4)%4)),c=>c.charCodeAt(0));
const newToken=()=>Array.from(crypto.getRandomValues(new Uint8Array(32)),x=>x.toString(16).padStart(2,'0')).join('');
const getProfile=()=>({cards:p.cards.map(c=>({bank:c.bank,type:c.type,product:c.product||''})),province:p.province||'',categories:p.categories||[],watch_opening:p.watch_opening||[]});
async function refresh(){
 if(!API){status('网页推送服务正在配置，暂未开放订阅。可使用个人 AI 提醒，选卡功能不受影响。');buttons();return}
 if(!supported()){status('当前浏览器不支持网页推送。iPhone/iPad 请先添加到主屏幕后打开；也可使用个人 AI 提醒。');buttons();return}
 if(token){try{const d=await call('/subscription');active=d.active;status(active?'网页订阅已开启，切换卡种后需点击“保存选卡并续订”。':'尚未订阅或订阅已过期。')}catch(e){active=false;status('暂不能确认订阅状态，稍后重试。')}}
 else status('尚未订阅。每天只推新权益或即将到期的权益；无变化不打扰。');
 buttons();
}
by('push-enable').onclick=async()=>{
 if(!API||!supported()||busy)return;
 if(!p.cards.length){status('请先添加至少一张卡。');return}
 if(!by('push-consent').checked){status('请阅读并勾选订阅说明。');return}
 if(by('ai-chosen').checked){status('你已选择个人 AI 提醒，请先确认关闭该提醒，避免重复。');return}
 busy=true;buttons();try{
  const perm=await Notification.requestPermission();
  if(perm!=='granted'){status('通知权限未开启，没有上传订阅资料。');return}
  const config=await call('/config');
  const reg=await navigator.serviceWorker.register('./sw.js',{scope:'./'});
  await navigator.serviceWorker.ready;
  let s=await reg.pushManager.getSubscription();
  const key=keyBytes(config.publicKey);
  if(!s)s=await reg.pushManager.subscribe({userVisibleOnly:true,applicationServerKey:key});
  if(!token){token=newToken();localStorage.setItem(tokenKey,token)}
  const result=await call('/subscription','POST',{consent:true,profile:getProfile(),subscription:s.toJSON()});
  if(!result.active)throw Error('status');
  active=true;status('网页订阅已开启！有效期 90 天，可随时续订、测试或取消。');
 }catch(e){status(message(e))}finally{busy=false;buttons()}
};
by('push-test').onclick=async()=>{if(!active||busy)return;busy=true;buttons();try{const r=await call('/test','POST',{});status(r.accepted?'推送服务已接受测试消息，请检查本机通知（是否显示以设备为准）。':'尚未确认测试送达。')}catch(e){status(message(e))}finally{busy=false;buttons()}};
async function cancel(){
 if(!token||!API)return false;
 try{await call('/subscription','DELETE');const reg=await navigator.serviceWorker.getRegistration('./');const sub=await reg?.pushManager.getSubscription();if(sub)await sub.unsubscribe();localStorage.removeItem(tokenKey);token=null;active=false;status('已取消订阅，服务端记录已删除。');buttons();return true}catch(e){status('未确认删除订阅，请稍后重试。');return false}
}
by('push-cancel').onclick=async()=>{if(busy)return;busy=true;buttons();await cancel();busy=false;buttons()};
const oldClear=by('clear').onclick;by('clear').onclick=async()=>{if(token&&!await cancel()){status('请先成功取消网页订阅，再清空配置。');return}oldClear()};
const aiText=()=>['请为我设置一个每天北京时间上午10点的银行卡权益雷达提醒任务。','我的卡片（仅产品名称）：'+p.cards.map(c=>c.bank+' '+c.type+(c.product?' '+c.product:'')).join('；'),'地区：'+(p.province||'只关注全国活动'),'场景：'+((p.categories||[]).join('、')||'不限'),'关注开卡礼：'+((p.watch_opening||[]).join('、')||'否'),'每天读取公开权益目录 https://seth1989666.github.io/Bank-Card-Radar/data/feed.json 与 https://github.com/Seth1989666/Bank-Card-Radar/blob/main/offers.json ，按本地卡片、地区、场景匹配。只发新发现、实质变更或3日内结束且当日已核验、官方明确适用的活动，避免重复；不明确时查官方原文、标明待核实，支付前本人确认资格和库存。无匹配静默。请注明核验时间、门槛、有效期、官方链接。不请求卡号、账单、手机号、验证码或账号，不自动报名、领券、办卡、交易。请实际创建任务并让我确认通知权限；不支持定时任务就如实告诉我。'].join('\n');
by('ai-copy').onclick=async()=>{if(!p.cards.length){by('ai-status').textContent='请先添加至少一张卡。';return}if(active){by('ai-status').textContent='建议先取消网页订阅，避免两个渠道重复提醒。';return}const text=aiText();by('ai-prompt').value=text;by('ai-prompt').hidden=false;by('ai-chosen').checked=true;try{await navigator.clipboard.writeText(text);by('ai-status').textContent='已复制专属提醒指令。请打开自己的 AI、粘贴并确认创建任务。';}catch{by('ai-prompt').focus();by('ai-prompt').select();by('ai-status').textContent='请复制下方专属指令，交给自己的 AI。'}};
refresh();
})();
