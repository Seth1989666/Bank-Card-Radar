/** Public data and private preferences are joined only in the browser. */
export const KEY = 'bank-card-radar-local-v2';
export const days = (from, to) => (Date.parse(to)-Date.parse(from))/86400000;
export const unique = list => [...new Set(list.filter(Boolean))];
export const norm = value => String(value ?? '').normalize('NFKC').toLowerCase().replace(/\s+/g,'');
export const dayCN = (d = new Date()) => new Intl.DateTimeFormat('sv-SE', {
  timeZone:'Asia/Shanghai', year:'numeric', month:'2-digit', day:'2-digit'
}).format(d);
export const dateTime = value => new Intl.DateTimeFormat('sv-SE', {
  timeZone:'Asia/Shanghai', year:'numeric', month:'2-digit', day:'2-digit',
  hour:'2-digit', minute:'2-digit', hourCycle:'h23'
}).format(new Date(value));
export const states = {verified_today:'已核验', upcoming:'未开始', needs_recheck:'待核验', expired:'已过期'};
export function status(o, day = dayCN()) {
  if (o.end < day) return 'expired';
  if (o.review_required || !o.checked_at || dayCN(new Date(o.checked_at)) !== day ||
      o.status === 'needs_recheck') return 'needs_recheck';
  return o.start > day ? 'upcoming' : 'verified_today';
}
export function profile(saved) {
  const result = {province:'', city:'', categories:[], cards:[], claimed:[], ineligible:[],
    registered:[], watch_opening:[], saved:[], platforms:[]};
  if (!saved || !Array.isArray(saved.cards)) return result;
  for (const [key, val] of Object.entries(result)) {
    if (Array.isArray(val)) result[key] = (Array.isArray(saved[key]) ? saved[key] : []).filter(x =>
      key === 'cards' ? x && typeof x.bank === 'string' && ['信用卡','借记卡'].includes(x.type) : typeof x==='string');
    else if (typeof saved[key] === 'string') result[key] = saved[key];
  }
  return result;
}
export function catalogIndex(catalog) {
  const banks = new Map(), byId = new Map(), names = new Map(), counts = new Map();
  for (const b of catalog.banks) {
    banks.set(b.id,b);
    for(const s of [b.name,...b.aliases]) banks.set(s,b);
  }
  for(const c of catalog.products) {
    const b = banks.get(c.bank_id);
    byId.set(c.id,c);
    counts.set(b.id,(counts.get(b.id) || 0)+1);
    for (const n of [c.name,...c.aliases]) {
      const k = [b.id,c.type,norm(n)].join('/');
      names.set(k,names.has(k) && names.get(k) !== c ? null : c);
    }
  }
  function resolve(c) {
    const b = banks.get(c.bank);
    if (!b) return null;
    const product = c.product_id ? byId.get(c.product_id) : names.get([b.id,c.type,norm(c.product)].join('/'));
    return product && product.bank_id===b.id && product.type===c.type ? product : null;
  }
  return {banks,byId,counts,resolve};
}
export const channels = o => unique([...(o.payments||[]),...(o.platforms||[])]);
export function areaMatches(o, province, city) {
  const areas = [province,city].filter(Boolean);
  return !(o.exclude||[]).some(x=>areas.includes(x)) &&
    (o.region==='全国' || areas.includes(o.region) || (o.region==='指定城市' && o.cities?.length)) &&
    (!o.cities?.length || o.cities.some(x=>areas.includes(x)));
}
export function match(o,p,index) {
  if(p.claimed.includes(o.id) || p.ineligible.includes(o.id)) return false;
  if (p.categories.length && !o.category.some(c=>p.categories.includes(c))) return false;
  if (p.platforms.length && !channels(o).some(c=>p.platforms.includes(c))) return false;
  if(o.region==='境外' ? !p.categories.includes('跨境') : !areaMatches(o,p.province,p.city)) return false;
  if (o.kind==='opening_offer') return p.watch_opening.includes(o.bank);
  return p.cards.some(c=>{
    const bank = index.banks.get(c.bank)?.name || c.bank;
    if (o.bank!=='不限银行卡' && o.bank!==bank && index.banks.get(o.bank)?.name!==bank) return false;
    if (o.eligible_banks?.length && !o.eligible_banks.includes(bank)) return false;
    if (o.type!=='任意银行卡' && c.type!==o.type) return false;
    if (o.issuer && o.issuer!=='不限' && c.issuer!==o.issuer) return false;
    if (o.invited && c.invited!==true || o.main && c.main!==true) return false;
    const card=index.resolve(c);
    if (o.excluded_product_ids?.length && (!card || o.excluded_product_ids.includes(card.id))) return false;
    if (o.card_requirement || (o.network && card?.network!==o.network)) return false;
    if (!o.products.length && !o.product_ids?.length) return true;
    if (!card) return false;
    if (o.product_ids?.length) return o.product_ids.includes(card.id);
    return o.products.some(product => index.resolve({bank,type:c.type,product})?.id === card.id);
  });
}
export function filterOffers(offers, f, p, index, day=dayCN()) {
  const terms = f.q.trim().split(/\s+/).map(norm);
  const pool = offers.filter(o=>{
    const state = status(o,day);
    if (f.status ? state!==f.status : state==='expired') return false;
    if (f.mine && !match(o,p,index)) return false;
    if (f.tab==='saved' && !p.saved.includes(o.id)) return false;
    if (f.tab==='expiring' && !(o.start<=day && days(day,o.end)>=0 && days(day,o.end)<=7)) return false;
    if (f.tab==='new' && !(o.start<=day && days(o.start,day)<14)) return false;
    if (f.tab==='year' && o.start.slice(0,4)===o.end.slice(0,4)) return false;
    if (f.bank && o.bank!==f.bank && !(o.bank==='不限银行卡' && (!o.eligible_banks?.length || o.eligible_banks.includes(f.bank)))) return false;
    if (f.type && o.type!=='任意银行卡' && o.type!==f.type) return false;
    if (f.payment && !o.payments?.includes(f.payment)) return false;
    if (f.platform && !o.platforms?.includes(f.platform)) return false;
    if (f.category && !o.category.includes(f.category)) return false;
    if (f.deal && o.deal_type!==f.deal) return false;
    if (f.area) {
      const [province,city] = f.area.split('/');
      if (['全国','境外'].includes(province) ? o.region!==province || o.cities?.length : !areaMatches(o,province,city)) return false;
    }
    const bank=index.banks.get(o.bank);
    const words=norm([o.bank,...bank?.aliases||[],o.title,o.benefit,o.threshold,o.channel,o.type,o.issuer,
      o.region,...o.cities||[],o.action,o.deal_type,...o.category,...channels(o),...o.products,...o.eligible_banks||[]].join(' '));
    return terms.every(t=>words.includes(t));
  });
  const rank = Object.keys(states);
  // Prefer the last day, then everyday offers that do not depend on a specific card or invitation.
  const priority = o => o.end===day ? 0 : o.products.length || o.card_requirement || o.invited ? 3 :
      o.action==='直接支付' && !o.network && !o.main ? 1 : 2;
  pool.sort((a,b) => {
    const diff = rank.indexOf(status(a,day))-rank.indexOf(status(b,day));
    if (diff) return diff;
    if (f.status==='expired') return b.end.localeCompare(a.end);
    if (f.sort==='end' || f.tab==='expiring') return a.end.localeCompare(b.end);
    if (f.sort==='start' || f.tab==='new') return b.start.localeCompare(a.start);
    if (f.sort==='checked') return Date.parse(b.checked_at)-Date.parse(a.checked_at);
    return priority(a)-priority(b) || b.start.localeCompare(a.start) || a.end.localeCompare(b.end);
  });
  if (!f.sort && f.tab==='all' && !f.status && !f.mine && !f.q) {
    // Diversify the first row without ever promoting stale rules over verified ones.
    const first=[],banks=new Set();
    for (const o of pool) {
      if (status(o,day)!=='verified_today' || banks.has(o.bank) || first.length===3) continue;
      first.push(o);banks.add(o.bank);
    }
    return [...first,...pool.filter(o=>!first.includes(o))];
  }
  return pool;
}
