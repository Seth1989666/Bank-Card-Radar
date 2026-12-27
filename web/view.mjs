// Only static icon paths are used. All data, including localStorage, is escaped.
import {dateTime,status,states,days,dayCN,channels,unique} from './model.mjs';
export const esc = text => String(text??'').replace(/[&<>"']/g, c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
export function external(url,title) {
  try {
    const parsed = new URL(url);
    if (parsed.protocol==='https:' && !parsed.username && !parsed.password)
      return '<a href="'+esc(parsed.href)+'" target="_blank" rel="noopener noreferrer">'+esc(title)+' '+icon('external')+'</a>';
  } catch { /* malformed links are never navigable */ }
  return '暂无公开链接';
}
const paths={
 search:'M20 20l-5-5 M17 10.5a6.5 6.5 0 1 1-13 0 6.5 6.5 0 0 1 13 0',
 bell:'M5 10a7 7 0 0 1 14 0v4l2 3H3l2-3ZM10 20q2 2 4 0M12 2v1',
 calendar:'M5 5h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V7q0-2 2-2M7 3v4m10-4v4M3 10h18M8 15h2m4 0h2',
 flash:'M14 2 4 14h7l-1 8 10-13h-7Z',
 clock:'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0M12 7v5l3 2',
 save:'M5 5q0-2 2-2h10q2 0 2 2v16l-7-4-7 4Z',
 undo:'M3 10a9 9 0 1 1 2 8M3 4v6h6',
 external:'M6 18 18 6M7 6h11v11',
 plus:'M12 4v16M4 12h16',close:'M6 6l12 12M18 6 6 18',
 sliders:'M4 7h4m4 0h8M4 17h8m4 0h4M8 7a2 2 0 1 0 4 0 2 2 0 0 0-4 0m4 10a2 2 0 1 0 4 0 2 2 0 0 0-4 0',
 check:'M5 12l5 5L20 7',
 arrow:'M5 12h14m-6-6 6 6-6 6',
 shield:'M12 2 4 5v6c0 6 5 9 8 11 3-2 8-5 8-11V5ZM8 12l3 3 5-6',
 map:'M19 10q0 5-7 12-7-7-7-12a7 7 0 1 1 14 0M10 10a2 2 0 1 0 4 0 2 2 0 0 0-4 0',
 path:'M6 17h11a3 3 0 0 0 0-6H7a3 3 0 0 1 0-6h10m-3-3 3 3-3 3M6 17a2 2 0 1 1-4 0 2 2 0 0 1 4 0'
};
export const icon=name=>'<svg class="ico" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round"><path d="'+paths[name]+'"/></svg>';
const emblems={
 '上海浦东发展银行':['浦发银行','#154179','M12 2 3 7v10l9 5 9-5V7ZM3 7l9 5 9-5M12 12v10M3 12l9 5 9-5'],
 '兴业银行':['兴业银行','#165baf','M3 6h18M6 10h15l-4 4H7l-4 4h15'],
 '中国邮政储蓄银行':['邮储银行','#008857','M2 10h21L12 21h-2l6-8H5m1-6h15m-12-3h8M4 16h6M2 19h5'],
 '中国农业银行':['农业银行','#008976','M12 21a9 9 0 1 1 .1 0M12 21V7m-4 3 4 4 4-4m-9 4 5 4 5-4M12 6v2'],
 '中信银行':['中信银行','#d52436','M5 19Q-2 11 9 3L7 16 17 8l-2 13q11-8 4-16M4 19l13-10m2-4L7 15'],
 '中国银行':['中国银行','#bc1538','M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0M8 9h8v6H8ZM12 3v6m0 6v6'],
 '中国工商银行':['工商银行','#d92933','M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0M8 8h8m-4 0v8m-4 0h8M3 12h5m8 0h5'],
 '中国建设银行':['建设银行','#1162ae','M17 5H9a7 7 0 0 0 0 14h8l4-5H9a2 2 0 1 1 0-4h8l3-4ZM12 12h9'],
 '交通银行':['交通银行','#164aa4','M12 2 2 12l10 10 10-10ZM7 12l5-5 5 5M12 8v10'],
 '招商银行':['招商银行','#d92333','M3 17V7l5 5 4-8 4 8 5-5v10ZM6 20h12M7 15h10']
};
export function brand(name) {
 const [short,color,d]=emblems[name]||[name,'#4763c8','M2 9 12 3l10 6ZM5 12v6m5-6v6m4-6v6m5-6v6M3 21h18'];
 return '<span class="brand"><svg viewBox="0 0 24 24" aria-hidden="true" stroke="'+color+'" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" fill="none"><path d="'+d+'"/></svg>'+esc(short)+'</span>';
}
const offerTime = o=> esc(o.start.replaceAll('-','.'))+' – '+esc(o.end.replaceAll('-','.'));
const area = o=>[o.cities?.length?o.cities.length+' 个指定城市':o.region,o.exclude.length?'不含'+o.exclude.join('、'):'',o.issuer!=='不限'?o.issuer+'发卡':''].filter(Boolean).join(' · ');
const cardLabel = o=>unique([o.type,...o.products,o.network,o.card_requirement,o.main?'主卡':'',o.invited?'受邀':'']).join(' · ');
const stateBadge=s=>'<span class="badge '+s+'">'+(s==='verified_today'?icon('shield'):'')+states[s]+'</span>';
export function offerCard(o,p) {
 const s=status(o), id=esc(o.id), saved=p.saved.includes(o.id);
 const remaining=days(dayCN(),o.end);
 const soon=s==='verified_today'&&remaining<=7;
 const price=o.short_benefit||o.benefit;
 const label=esc(cardLabel(o));
 const amount=esc(price).replace(/(\d+(?:\.\d+)?%?)/g,'<b>$1</b>');
 return `<article class="deal ${s}">
    <div class="between">
      <div class="row issuer">${brand(o.bank)}<span>${label}</span></div>
      <button class="bookmark" data-save="${id}" aria-label="${saved?'取消收藏':'收藏'}${esc(o.title)}" aria-pressed="${saved}">${icon('save')}</button>
    </div>
    <h2><button data-open="${id}">${esc(o.title)}</button></h2>
    <div class="price ${price.length>14?'long':''}"><strong>${amount}</strong><span>${esc(o.threshold)}</span></div>
    <div class="line">${icon('path')}<span>${esc(o.channel)}</span></div>
    <div class="line">${icon('calendar')}<span>${offerTime(o)}</span>${soon?'<em>'+(remaining?'剩 '+remaining+' 天':'今日结束')+'</em>':''}</div>
    <div class="line">${icon('map')}<span>${esc(area(o))}</span><span class="tags">${esc(channels(o).slice(0,2).join(' · '))}</span></div>
    <div class="card-bottom">
      <div class="between meta">${stateBadge(s)}<span>${s==='verified_today'?'今日 '+dateTime(o.checked_at).slice(11):'上次核验 '+dateTime(o.checked_at)}</span></div>
      <div class="between links">${external(o.url,'官方规则')}<button class="link" data-open="${id}">查看详情 ${icon('arrow')}</button></div>
    </div>
  </article>`;
}
export function details(o,p) {
 const s=status(o);
 const rows=[['适用卡片',o.bank+' · '+cardLabel(o)],['消费门槛',o.threshold],['领取方式',o.action+' · '+o.channel],
 ['活动时间',offerTime(o)],['适用范围',area(o)],['参与城市',o.cities?.join('、')],['适用银行',o.eligible_banks?.join('、')],
 ['参与平台',channels(o).join('、')],['次数及名额',o.quota],['限制条件',o.conditions],['申请截止',o.application_end],
 ['兑换说明',o.redemption_note],['个人资格',o.eligibility],['最近核验',dateTime(o.checked_at)+'（北京时间）']];
 return `<div class="between">${stateBadge(s)}<button aria-label="关闭" data-close>${icon('close')}</button></div>
   <h2 id="detail-title">${esc(o.title)}</h2><p class="benefit">${esc(o.benefit)}</p>
   ${s==='verified_today'?'':'<p class="caution">'+esc(s==='expired'?'活动已结束，仅供查阅。':s==='upcoming'?'活动尚未开始。':'当前规则待复核，不能视为可享优惠。')+'</p>'}
   <dl>${rows.filter(([,v])=>v).map(([k,v])=>'<dt>'+k+'</dt><dd>'+esc(v)+'</dd>').join('')}</dl>
   <div class="row actions">${external(o.url,(o.publisher||o.bank)+'官方规则')}
   ${['报名','领券'].includes(o.action)?'<button class="outline" data-mark="registered">'+(p.registered.includes(o.id)?'撤销已登记':'已'+o.action)+'</button>':''}
   <button class="outline" data-mark="claimed">${p.claimed.includes(o.id)?'撤销已使用':'已使用'}</button>
   <button class="quiet" data-mark="ineligible">${p.ineligible.includes(o.id)?'恢复匹配':'不符合条件'}</button></div>
   <p class="small">标记仅在本机生效。已使用和不符合条件的活动将从我的匹配中隐藏。</p>`;
}
