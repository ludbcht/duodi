// Duodi hors ligne : le réseau d'abord, la dernière version connue sinon.
const C='duodi-1',BASE=['./','manifest.webmanifest','icones/192.png','icones/512.png'];
self.addEventListener('install',e=>{e.waitUntil(caches.open(C).then(c=>c.addAll(BASE)).then(()=>self.skipWaiting()))});
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(n=>n.startsWith('duodi-')&&n!=C).map(n=>caches.delete(n)))).then(()=>self.clients.claim())));
const range=async c=>{const k=(await c.keys()).filter(r=>/\/(actus|histoires)\//.test(r.url)).sort((a,b)=>a.url.slice(-15)<b.url.slice(-15)?-1:1);for(const r of k.slice(0,-16))await c.delete(r)};
self.addEventListener('fetch',e=>{const r=e.request,u=new URL(r.url);if(r.method!='GET'||u.origin!=location.origin)return;const page=r.mode=='navigate'&&/\/(index\.html)?$/.test(u.pathname),cle=page?'./':r,donnee=/\/(actus|histoires)\/.+\.json$/.test(u.pathname);if(!page&&!donnee&&!/\/(icones\/|manifest)/.test(u.pathname))return;
 e.respondWith((async()=>{const c=await caches.open(C),net=fetch(r,{cache:'no-cache'}).then(async x=>{if(x.ok){await c.put(cle,x.clone());if(donnee)await range(c)}return x});net.catch(()=>{});const deja=await c.match(cle);if(!deja)return net.catch(()=>new Response('',{status:504}));
  return Promise.race([net.then(x=>x.ok||x.status==404?x:deja),new Promise(o=>setTimeout(()=>o(deja),4000))]).catch(()=>deja)})())});
