'use strict';
self.addEventListener('push',event=>{
  let d={};try{d=event.data?.json()||{}}catch{}
  const title=typeof d.title==='string'?d.title.slice(0,60):'银行卡权益雷达';
  const body=typeof d.body==='string'?d.body.slice(0,160):'有新的权益雷达消息，打开查看。';
  event.waitUntil(self.registration.showNotification(title,{body,icon:new URL('icon.svg',self.registration.scope).href,data:{url:self.registration.scope},tag:'bank-card-radar'}));
});
self.addEventListener('notificationclick',event=>{
  event.notification.close();
  event.waitUntil((async()=>{const url=self.registration.scope;const windows=await self.clients.matchAll({type:'window',includeUncontrolled:true});const w=windows.find(x=>x.url.startsWith(url));if(w){await w.focus();return}await self.clients.openWindow(url)})());
});
