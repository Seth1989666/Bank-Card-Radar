import {KEY,dayCN,dateTime,unique,norm,states,status,profile,catalogIndex,match,filterOffers} from './model.mjs';
import {regions} from './regions.mjs';
import {esc,external,brand,icon,offerCard,details} from './view.mjs';
import {setupAlerts} from '../push-ui.js';
const $=id=>document.getElementById(id);
const html=(id,value)=>{$(id).innerHTML=value};
const txt=(id,value)=>{$(id).textContent=value};
const warn=value=>{txt('warning',value);$('warning').hidden=false};
let toastTimer;
function toast(value) {
  txt('toast',value);$('toast').hidden=false;
  clearTimeout(toastTimer);toastTimer=setTimeout(()=>$('toast').hidden=true,2600);
}
const option=(value,label=value)=>'<option value="'+esc(value)+'">'+esc(label)+'</option>';
const options=(prompt,values)=>option('',prompt)+unique(values).map(v=>option(v)).join('');
const toggle=(arr,v)=>arr.includes(v)?arr.filter(x=>x!==v):[...arr,v];
const fetchJSON=async file=>{
  const r=await fetch('data/'+file+'.json',{cache:'no-cache',credentials:'omit'});
  if(!r.ok) throw Error('数据读取失败');
  return r.json();
};
document.querySelectorAll('i[data-icon]').forEach(el=>el.outerHTML=icon(el.dataset.icon));
let p=profile(),feed,offers=[],scan,cd={banks:[],products:[],guides:[]},index=catalogIndex(cd),page='',detail;
try { p=profile(JSON.parse(localStorage.getItem(KEY))); }
catch {warn('无法读取原配置。当前仍可浏览，若浏览器禁用了本地存储，关闭后将丢失本次选择。')}
function placeSwitch() {
  const control=document.querySelector('.switch');
  if(matchMedia('(max-width:660px)').matches)$('reset').before(control);
  else document.querySelector('.tools').append(control);
}
placeSwitch();
matchMedia('(max-width:660px)').addEventListener('change',placeSwitch);
const payments=['微信支付','支付宝','云闪付'];
const platforms=['淘宝','京东','拼多多','得物','美团'];
let limit=18;
const filters={q:'',tab:'all',status:'',mine:false,sort:''};
function save() {
  try {localStorage.setItem(KEY,JSON.stringify(p))}
  catch {warn('本地保存失败，选择只在当前页面有效。')}
  $('ai-prompt').value='';$('ai-prompt').hidden=true;txt('ai-status','');
  updateCards();
  if(page==='discover') showOffers();
  if(page==='mine') showMatches();
  if(page==='catalog') showCatalog();
}
const empty=(heading,message,action='')=>'<div class="empty"><h3>'+heading+'</h3><p>'+message+'</p>'+action+'</div>';
function showOffers(reset=true) {
  if(!feed)return;
  if(reset) limit=18;
  const list=filterOffers(offers,filters,p,index);
  const n=list.filter(o=>status(o)==='verified_today').length;
  const hints={expiring:'7 天内结束',new:'近 14 天开始',year:'活动期跨年',saved:'仅本机收藏'};
  txt('count','共 '+list.length+' 条'+(filters.status?'':' · 今日已核验 '+n+' 条')+(hints[filters.tab]?' · '+hints[filters.tab]:''));
  $('tabs').querySelectorAll('button').forEach(b=>{
    b.classList.toggle('active',b.dataset.tab===filters.tab);b.setAttribute('aria-pressed',b.classList.contains('active'));
  });
  const marks=Object.keys(fields).filter(k=>filters[k]).length;
  $('filter-toggle').innerHTML=icon('sliders')+'筛选'+(marks?' ('+marks+')':'');
  $('mine-only').checked=filters.mine;
  const blank=filters.mine&&!p.cards.length ? empty('还没有选择银行卡','从官方卡库添加卡片，仅在本机匹配。','<a class="button primary" href="#catalog">去选卡</a>') :
    empty('没有符合条件的优惠',filters.tab==='saved'?'点击优惠右上角的书签收藏，过期活动请切换核验状态。':'可换一个筛选条件，或到数据覆盖查看已收录的银行和平台。','<button class="outline" data-reset>查看全部优惠</button>');
  html('results',list.length?list.slice(0,limit).map(o=>offerCard(o,p)).join(''):blank);
  $('more').hidden=list.length<=limit;
}
let fields={};
function initSearch() {
  fields={bank:['全部银行',offers.map(o=>o.bank)],type:['卡片类型',['信用卡','借记卡']],
    payment:['支付平台',[...payments,...offers.flatMap(o=>o.payments||[])]],
    platform:['电商平台',[...platforms,...offers.flatMap(o=>o.platforms||[])]],area:['城市地区',[]],
    category:['消费场景',offers.flatMap(o=>o.category)],deal:['活动类型',offers.map(o=>o.deal_type)]};
  html('filter-list',Object.entries(fields).map(([id,[label,values]])=>
    '<select id="f-'+id+'" aria-label="'+label+'">'+options(label,values)+'</select>').join(''));
  $('f-area').innerHTML+=option('全国','仅全国活动')+option('境外')+Object.entries(regions).map(([r,cities])=>
    cities?'<optgroup label="'+r+'">'+option(r,r+'全省区')+cities.split(' ').map(c=>option(r+'/'+c,c)).join('')+'</optgroup>':option(r)).join('');
  html('status',option('','核验状态')+Object.entries(states).map(([s,t])=>option(s,t)).join(''));
  for(const id of [...Object.keys(fields),'status','sort']){
    const select=$(fields[id]?'f-'+id:id);
    select.onchange=()=>{filters[id]=select.value;select.classList.toggle('selected',!!select.value);showOffers()};
  }
  $('hot').innerHTML='<span>热门搜索</span>'+['微信支付','支付宝','云闪付','美团','加油'].map(q=>'<button>'+q+'</button>').join('');
  $('hot').onclick=e=>{if(e.target.tagName==='BUTTON'){reset();$('query').value=filters.q=e.target.textContent;showOffers()}};
  $('query').oninput=()=>{filters.q=$('query').value;showOffers()};
  $('search').onsubmit=e=>{e.preventDefault();$('query').blur();showOffers();document.querySelector('.tools').scrollIntoView({block:'start'})};
  $('tabs').onclick=e=>{const b=e.target.closest('[data-tab]');if(b){filters.tab=b.dataset.tab;showOffers()}};
  $('mine-only').onchange=()=>{filters.mine=$('mine-only').checked;showOffers()};
  $('filter-toggle').onclick=()=>{$('filter-toggle').setAttribute('aria-expanded',$('filter-list').classList.toggle('open'))};
  $('reset').onclick=reset;
  $('more').onclick=()=>{limit+=18;showOffers(false)};
}
function reset(){
  for(const k in filters)filters[k]='';
  filters.tab='all';filters.mine=false;
  $('discover').querySelectorAll('select').forEach(s=>{s.value='';s.classList.remove('selected')});
  $('query').value='';showOffers();
}
function openDetail(id) {
  detail=offers.find(o=>o.id===id);if(!detail)return;
  html('detail-body',details(detail,p));$('detail').showModal();$('detail').scrollTop=0;
}
document.addEventListener('click',e=>{
  const b=e.target.closest('button');
  if(e.target===$('detail'))$('detail').close();
  if(!b)return;
  const d=b.dataset;
  if('reset'in d)reset();
  if(d.open)openDetail(d.open);
  if('close'in d)$('detail').close();
  if(d.save){p.saved=toggle(p.saved,d.save);save();toast(p.saved.includes(d.save)?'已收藏到本机':'已取消收藏')}
  if(d.mark){p[d.mark]=toggle(p[d.mark],detail.id);save();$('detail').close();toast('已更新本机标记')}
});
let mode='cards',catalogLimit=24;
const productCard=c=>({bank:index.banks.get(c.bank_id).name,type:c.type,product:c.name,product_id:c.id});
function showCatalog(reset=true) {
  if(reset)catalogLimit=24;
  const cards=mode==='cards', terms=$('catalog-search').value.trim().split(/\s+/).map(norm);
  const offersByBank=new Set(offers.filter(o=>status(o)==='verified_today').map(o=>o.bank));
  const bank=$('bank').value,type=$('card-type').value,group=$('bank-group').value;
  for(const b of $('catalog-tabs').children)b.classList.toggle('active',b.dataset.mode===mode);
  $('bank-group').hidden=cards;$('bank').hidden=$('card-type').hidden=!cards;
  $('catalog-search').placeholder=cards?'搜索银行、卡名或别名':'搜索银行或简称';
  const list=(cards?cd.products:cd.banks).filter(c=>{
    const b=cards?index.banks.get(c.bank_id):c;
    if(cards?(bank&&b.id!==bank||type&&type!==c.type):group&&group!==b.group)return false;
    const words=norm([b.name,b.id,b.legal_name,...b.aliases,...(cards?[c.name,c.network,c.level,...c.aliases]:[])].join(' '));
    return terms.every(t=>words.includes(t));
  });
  if(!cards)list.sort((a,b)=>Number(index.counts.has(b.id))-Number(index.counts.has(a.id)));
  txt('catalog-count','找到 '+list.length+(cards?' 个卡种':' 家银行')+' · 已选 '+p.cards.length+' 张');
  const selected=new Set(p.cards.map(c=>index.resolve(c)?.id));
  html('catalog-list',list.slice(0,catalogLimit).map(c=>{
    const b=cards?index.banks.get(c.bank_id):c;
    const n=index.counts.get(b.id)||0;
    const meta=cards?[b.name,c.type,c.network||'卡组织未注明',c.level||'等级未注明',c.issuance,c.source_as_of&&('资料日期 '+c.source_as_of),c.checked_at?.slice(0,10)]:
      [b.group,n+' 个已收录卡种',offersByBank.has(b.name)?'有今日核验活动':'暂无今日核验活动'];
    return '<div class="catalog-item"><div><strong>'+esc(c.name)+'</strong><div class="small">'+esc(meta.filter(Boolean).join(' · '))+
      ' '+external(c.url,cards?'官网产品':'登记来源')+'</div></div>'+
      (cards?'<button class="'+(selected.has(c.id)?'outline':'tint')+'" data-add="'+esc(c.id)+'" '+(selected.has(c.id)?'disabled>已添加':'>＋ 添加')+'</button>':
       n?'<button class="tint" data-bank="'+esc(b.id)+'">选卡</button>':'<span class="small">待收录</span>')+'</div>';
  }).join('')||empty('暂未收录','可切换到银行目录核对，也可在下方反馈。'));
  $('catalog-more').hidden=list.length<=catalogLimit;
}
function initCatalog(){
  txt('catalog-meta','登记 '+cd.banks.length+' 家银行，其中 '+index.counts.size+' 家收录 '+cd.products.length+' 个官网卡种。'+
    (cd.registry?'登记时点 '+cd.registry.as_of+'，含历史卡种，不代表当前仍发卡。':''));
  html('bank',option('','所有银行')+cd.banks.filter(b=>index.counts.has(b.id)).map(b=>option(b.id,b.name)).join(''));
  html('bank-group',options('各类银行',cd.banks.map(b=>b.group)));
  for(const id of ['bank','bank-group','card-type','catalog-search'])$(id).oninput=()=>showCatalog();
  $('catalog-tabs').onclick=e=>{if(e.target.dataset.mode){mode=e.target.dataset.mode;showCatalog()}};
  $('catalog-reset').onclick=()=>{for(const id of ['bank','bank-group','card-type','catalog-search'])$(id).value='';showCatalog()};
  $('catalog-more').onclick=()=>{catalogLimit+=24;showCatalog(false)};
  $('catalog-list').onclick=e=>{
    const d=e.target.dataset;
    if(d.bank){mode='cards';$('catalog-search').value=$('card-type').value='';$('bank').value=d.bank;showCatalog();$('catalog').scrollIntoView();return}
    if(!d.add||p.cards.some(c=>index.resolve(c)?.id===d.add))return;
    const c=productCard(index.byId.get(d.add));
    p.cards.push(c);
    if($('newcard').checked)p.watch_opening=unique([...p.watch_opening,c.bank]);
    save();toast('已添加 '+c.product+'，可继续选卡');
  };
}
function updateCards() {
  txt('card-count',p.cards.length||'');
  txt('ai-summary',p.cards.length?'已选 '+p.cards.length+' 张卡，复制前请核对关注条件。':'先添加一张卡，即可生成个人提醒指令。');
  html('cards',p.cards.map((c,i)=>{
    const card=index.resolve(c);
    const main=typeof c.main==='boolean'?String(c.main):'';
    const choose=(key,items,value,title)=>'<select data-card="'+i+'" data-field="'+key+'" aria-label="'+esc(c.bank+' '+title)+'">'+
      items.map(([v,t])=>'<option value="'+esc(v)+'" '+(value===v?'selected':'')+'>'+esc(t)+'</option>').join('')+'</select>';
    const controls=c.type==='信用卡'?'<div class="row per-card">'+
      choose('main',[['','主附卡未选'],['true','主卡'],['false','附属卡']],main,'主附卡')+
      choose('issuer',[['','发卡地未选'],...Object.keys(regions).map(x=>[x,x])],c.issuer||'','发卡地')+'</div>':'';
    return '<div class="catalog-item"><div>'+brand(c.bank)+' · '+esc(c.type)+'<div class="small">'+
      (card?esc(card.name):'原配置保留 · 仅匹配无特定卡种限制的活动，具体卡种需在卡库重选')+'</div>'+controls+'</div>'+
      '<button class="quiet" data-remove="'+i+'">移除</button></div>';
  }).join('')||'<p>还没有选择银行卡，可以在卡库中搜索并添加多张卡。</p>');
  $('newcard').checked=p.watch_opening.length>0;
}
function showMatches() {
  const list=filterOffers(offers,{mine:true,tab:'all',q:''},p,index);
  txt('my-count','匹配优惠 · '+list.length+' 条');
  html('matches',list.map(o=>offerCard(o,p)).join('')||empty('暂无匹配优惠',p.cards.length?'仅匹配公开适用范围。指定卡种、发卡地或受邀资格未确认的活动不会自动匹配。':'添加后即可查看本机匹配结果。','<a class="button outline" href="#discover">浏览全部优惠</a>'));
  const hidden=offers.filter(o=>p.claimed.includes(o.id)||p.ineligible.includes(o.id));
  html('hidden-list',hidden.length?'<h3>已隐藏 · 打开详情可恢复</h3>'+hidden.map(o=>'<button class="quiet" data-open="'+esc(o.id)+'">'+esc(o.title)+'</button>').join(''):'');
}
function privateProfile(){
  // Share only whitelisted card fields. A legacy custom name never leaves this browser.
  return {...p,cards:p.cards.map(c=>{
    const card=index.resolve(c);
    const out=card?productCard(card):{bank:index.banks.get(c.bank)?.name,type:c.type};
    if(typeof c.main==='boolean')out.main=c.main;
    if(typeof c.invited==='boolean')out.invited=c.invited;
    if(Object.hasOwn(regions,c.issuer))out.issuer=c.issuer;
    return out;
  }).filter(c=>c.bank)};
}
function initProfile() {
  for(const [id,values] of [['categories',['餐饮','娱乐','购物','商超','网购','出行','跨境','积分','年费','开卡',...offers.flatMap(o=>o.category)]],
    ['platforms',[...payments,...platforms,...offers.flatMap(o=>[...o.payments||[],...o.platforms||[]])]]]){
    html(id,unique([...values,...p[id]]).map(v=>'<label><input type="checkbox" value="'+esc(v)+'" '+(p[id].includes(v)?'checked':'')+'><span>'+esc(v)+'</span></label>').join(''));
    $(id).onchange=e=>{p[id]=toggle(p[id],e.target.value);save()};
  }
  html('province',options('全国活动',Object.keys(regions)));$('province').value=p.province;
  function cityOptions(){
    const cities=(regions[p.province]||'').split(' ').filter(Boolean);
    html('city',options('不限城市',[...cities,p.city]));$('city').value=p.city;$('city').hidden=!cities.length&&!p.city;
  }
  cityOptions();
  $('province').onchange=()=>{p.province=$('province').value;p.city='';cityOptions();save()};
  $('city').onchange=()=>{p.city=$('city').value;save()};
  $('newcard').onchange=()=>{
    if(!p.cards.length){toast('请先选卡');$('newcard').checked=false;return}
    p.watch_opening=$('newcard').checked?unique(p.cards.map(c=>c.bank)):[];save();
  };
  $('cards').onchange=e=>{
    const {card,field}=e.target.dataset;
    if(!['main','issuer'].includes(field))return;
    const value=e.target.value;
    if(!value)delete p.cards[card][field];
    else p.cards[card][field]=field==='main'?value==='true':value;
    save();
  };
  $('cards').onclick=e=>{
    if(!('remove'in e.target.dataset))return;
    p.cards.splice(Number(e.target.dataset.remove),1);
    p.watch_opening=p.watch_opening.filter(bank=>p.cards.some(c=>c.bank===bank));save();
  };
  $('see-mine').onclick=()=>{reset();filters.mine=true;location.hash='discover'};
  $('export').onclick=()=>{
    const {saved,platforms,...out}=privateProfile();
    // Formal names remain usable with v2 clients. IDs stay in storage and the v3 AI prompt.
    out.cards=out.cards.map(({product_id,...card})=>card);
    if(platforms.length)out.platforms=platforms;
    const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(out,null,2)],{type:'application/json'}));
    a.download='profile.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
  };
  updateCards();
  const cancel=setupAlerts(privateProfile);
  $('clear').onclick=async()=>{
    if(!confirm('删除本机选卡、关注条件、收藏和标记？如已开启网页订阅，将一并取消。个人 AI 任务需在对应 AI 中单独删除。'))return;
    if(!await cancel()){location.hash='alerts';toast('请先成功取消网页订阅');return}
    try{localStorage.removeItem(KEY);location.reload()}catch{warn('浏览器拒绝删除，请检查站点存储权限。')}
  };
}
let pendingScan;
function coverage(){
  if(scan===undefined && !pendingScan){
    pendingScan=fetchJSON('scan').catch(()=>null).then(data=>{
      scan=data;
      if(page==='coverage')coverage();
    });
  }
  const banks=new Set(offers.filter(o=>status(o)==='verified_today').map(o=>o.bank).filter(b=>b!=='不限银行卡'));
  const credit=cd.products.filter(c=>c.type==='信用卡').length;
  const stat=Object.entries(states).map(([k,v])=>v+' '+offers.filter(o=>status(o)===k).length+' 条').join(' · ');
  const row=(label,value)=>'<div class="catalog-item"><span>'+label+'</span><strong>'+esc(value)+'</strong></div>';
  let out='<div class="panel"><h2>中国大陆银行与卡种</h2>'+
    row('登记银行',cd.banks.length+' 家')+row('有官网卡种',index.counts.size+' 家')+
    row('已收录卡种','信用卡 '+credit+' · 借记卡 '+(cd.products.length-credit))+
    row('今日有已核验活动的银行',banks.size+' 家')+
    '<p>'+esc(stat)+'</p><p class="small">'+(cd.registry?external(cd.registry.url,'监管机构名单')+' 截至 '+esc(cd.registry.as_of)+'。':'')+
    '登记不代表存续或发卡，收录产品不保证仍可申请。港澳台、海外和开户指南尚未开放。</p></div>'+
    '<div class="panel"><h2>公开规则与扫描线索</h2><p>权益目录生成于 '+dateTime(feed.generated_at)+'。核验当日结束后，未复核活动自动转为待核验。活动日期结束后转入已过期。扫描不会延长核验有效期。</p>';
  if(!scan){html('coverage-info',out+'<p>'+(scan===undefined?'正在读取扫描记录…':'暂无可读扫描记录。')+'</p></div>');return}
  const c=scan.coverage;
  const leads=scan.leads.filter(l=>!l.related_offers?.length&&!offers.some(o=>o.url===l.url));
  out+='<p>最近扫描 '+dateTime(scan.generated_at)+'，尝试 '+c.attempted+' 个入口，读取 '+c.read+' 个，未确认 '+c.failed_or_unverified+' 个。抓取只限公开页面，不通过登录或验证码访问专属券。</p>'+
    '<p class="small">下表显示直接读取成功数 / 尝试数。合作方提及仅代表银行等公开页面出现相关信息，未计入平台直连。</p>'+
    (scan.channels||[]).map(s=>row(esc(s.channel),s.read+' / '+s.attempted+'  · 合作方提及 '+s.partner_hits)).join('')+
    '<details><summary>来源记录 · '+scan.sources.length+' 个</summary>'+scan.sources.map(s=>row(external(s.url,s.bank),s.status==='read'?'已读取':'未确认 · '+s.status)).join('')+'</details>'+
    '<details><summary>待核验线索 · '+leads.length+' 条</summary><p class="small">只提供公开页面索引，未核实有效期、门槛和领取资格。不会计入优惠或发出提醒。</p>'+
    leads.map(l=>row(external(l.url,l.title),l.bank_or_publisher)).join('')+'</details>'+
    '<p><a href="data/scan.json">完整扫描日志</a> · <a href="data/catalog.json">卡种目录</a> · <a href="data/review.json">每日复核清单</a></p></div>';
  html('coverage-info',out);
}
function route() {
  $('toast').hidden=true;
  if(!feed)return;
  const key=location.hash.slice(1);
  page=['mine','catalog','coverage','alerts'].includes(key)?key:'discover';
  for(const s of document.querySelectorAll('main > section')) s.hidden=s.id!==page;
  for(const a of document.querySelectorAll('header a:not(.logo)')) {
    if(a.hash==='#'+page)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current');
  }
  document.title='银行卡权益雷达 · '+document.querySelector('header [aria-current]').textContent.trim().replace(/\d+$/,'');
  if(page==='discover')showOffers();
  if(page==='catalog')showCatalog();
  if(page==='mine')showMatches();
  if(page==='coverage')coverage();
  if($('detail').open)$('detail').close();
  window.scrollTo(0,0);
}
async function boot(){
  const snapshot=$('public-feed')?.content.textContent;
  const catalogTask=fetchJSON('catalog').catch(()=>null);
  feed=snapshot?JSON.parse(snapshot):await fetchJSON('feed');
  offers=feed.offers;
  initSearch();
  if(!location.hash || location.hash==='#discover'){
    page='discover';
    document.querySelector('nav a').setAttribute('aria-current','page');
    showOffers();
  }else{
    txt('count','正在读取银行卡库…');
  }
  const catalog=await catalogTask;
  if(catalog){cd=catalog;index=catalogIndex(cd)}
  else warn('银行卡库暂时不可用，限定卡种暂停匹配。可继续浏览公开权益，稍后刷新重试。');
  initCatalog();initProfile();
  window.addEventListener('hashchange',route);
  if(page==='discover' && (!location.hash || location.hash==='#discover'))showOffers(false);
  else route();
  let day=dayCN(),last=Date.now();
  async function tick(){
    if(document.hidden)return;
    const changed=dayCN()!==day;
    if(!changed && Date.now()-last<30*60*1000)return;
    day=dayCN();last=Date.now();
    if(changed)route();
    // Check the public snapshot after a day boundary or a long-lived tab.
    // Never send private filter values. Re-render only when the feed changed.
    try{
      const next=await fetchJSON('feed');
      if(Date.parse(next.generated_at)>Date.parse(feed.generated_at)){
        feed=next;offers=feed.offers;
        scan=undefined;pendingScan=null;
        if(page==='discover')showOffers(false);
        if(page==='mine')showMatches();
        if(page==='coverage')coverage();
        if(page==='catalog')showCatalog(false);
        if($('detail').open)$('detail').close();
        toast('公开权益已更新');
      }
    }catch{warn('暂时无法更新。仍显示上次公开数据，跨日活动会转为待核验。')}
  }
  setInterval(tick,60000);
  document.addEventListener('visibilitychange',tick);
  if(dayCN(new Date(feed.generated_at))!==day){last=0;tick()}
}
boot().catch(e=>{console.error(e);warn('数据加载异常，请刷新重试。不会将未读取的活动标为已核验。');txt('count','数据未完整载入')});
