'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const read = name => fs.readFileSync('openrf/static/'+name,'utf8');
const calls=[];
let reply;
const context=vm.createContext({fetch:async (url,options)=>{calls.push([url,options]);return reply;}});
vm.runInContext(read('frontend-core.js'),context);
const core=context.OpenRFCore;
const comparable=value=>JSON.parse(JSON.stringify(value));
const response=(status,data)=>({ok:status>=200&&status<300,status,json:async()=>data});
(async()=>{
  assert.equal(core.escapeHTML(`<img src=x onerror="x">&'`),'&lt;img src=x onerror=&quot;x&quot;&gt;&amp;&#39;');
  assert.equal(core.escapeHTML(null),''); assert.equal(core.escapeHTML(undefined),'');
  assert.equal(core.escapeString(null),'null'); assert.equal(core.escapeString(undefined),'undefined');
  assert.equal(core.escapeHTML(0),'0'); assert.equal(core.format(0,' dBm'),'0 dBm');
  assert.equal(core.format(null),'—'); assert.equal(core.format(''),'—'); assert.equal(core.stamp(null),'Not available');
  assert(Object.isFrozen(core));
  reply=response(200,{value:1});
  assert.deepEqual(await core.jsonRequest('/api/test'),{value:1});
  assert.deepEqual(comparable(calls.pop()),['/api/test',{method:'GET',headers:{}}]);
  await core.jsonRequest('/api/test','POST',null);
  assert.deepEqual(comparable(calls.pop()),['/api/test',{method:'POST',headers:{'Content-Type':'application/json'},body:'null'}]);
  await core.jsonRequest('/api/test','DELETE',undefined,{noStore:true});
  assert.deepEqual(comparable(calls.pop()),['/api/test',{method:'DELETE',cache:'no-store'}]);
  reply=response(409,{error:'Not authorized'});
  await assert.rejects(core.jsonRequest('/api/test'),/Not authorized/);
  reply=response(429,{});
  await assert.rejects(core.jsonRequest('/api/test'),/Request failed \(429\)/);
  await assert.rejects(core.jsonRequest('/api/test','GET',undefined,{errorStyle:'http'}),/HTTP 429/);
  reply={ok:false,status:503,json:async()=>{throw new SyntaxError('invalid JSON')}};
  await assert.rejects(core.jsonRequest('/api/test'),/invalid JSON/);
  await assert.rejects(core.jsonRequest('/api/test','GET',undefined,{errorStyle:'http',tolerateInvalidJSON:true}),/HTTP 503/);
  // Preserve the caller's request object and the raw response identity.
  const rawOptions={method:'POST',headers:{'X-OpenRF-Wifi-Consent':'connect'},body:new Uint8Array([1,2]),signal:{aborted:false},keepalive:true};
  reply={ok:true,status:200};
  assert.equal(await core.request('/api/raw',rawOptions),reply);
  assert.equal(calls.pop()[1],rawOptions);
  await core.request('/api/raw');
  assert.equal(calls.pop()[1],undefined);
  let parsed=false;
  reply={ok:false,status:404,json:async()=>{parsed=true;throw new Error('bad')}};
  await assert.rejects(core.requestJSON('/api/test',{}, {statusFirst:true,fallbackError:s=>`Local check failed (${s})`}),/Local check failed \(404\)/);
  assert.equal(parsed,false);
  await assert.rejects(core.requestJSON('/api/test',{}, {parseError:'Unreadable response'}),/Unreadable response/);
  reply=response(400,null);
  await assert.rejects(core.requestJSON('/api/test',{}, {optionalError:true}),/Request failed \(400\)/);
  reply=response(400,{error:'Specific error'});
  await assert.rejects(core.requestJSON('/api/test',{}, {fallbackError:s=>`Custom ${s}`}),/Specific error/);
  // New first-party transports must go through the shared seam. Vendor code is separate.
  for (const file of fs.readdirSync('openrf/static').filter(f=>/\.m?js$/.test(f)&&f!=='frontend-core.js')) {
    assert(!/\bfetch\s*\(/.test(read(file)),`Direct fetch outside frontend core: ${file}`);
    assert(!read(file).includes("'&':'&amp;'"),`Duplicate escaping table: ${file}`);
  }
  // Exercise the original app wrapper, not a rewritten test-only version.
  const app=read('app.js');
  const api=app.slice(app.indexOf('async function api('),app.indexOf('function flash('));
  vm.runInContext(api,context);
  reply=response(200,{});
  await context.api('/api/navigation/geocode?q=local&online=1');
  assert.deepEqual(comparable(calls.pop()),['/api/navigation/geocode?q=local&online=1',{method:'GET',headers:{'X-OpenRF-Address-Consent':'yes'}}]);
  await context.api('/api/navigation/geocode?q=local');
  assert.deepEqual(comparable(calls.pop()),['/api/navigation/geocode?q=local',{method:'GET',headers:{}}]);
  await context.api('/api/test','POST',{confirm:true});
  assert.deepEqual(comparable(calls.pop()),['/api/test',{method:'POST',headers:{'Content-Type':'application/json'},body:'{"confirm":true}'}]);
  // The extracted script is safe to load before app state exists.
  // The actual native hardware module and inert evaluation are tested in test_native_workspaces.js.
  assert(read('hardware-workspace.mjs').includes('export { renderCaptures,'));
  const html=read('index.html');
  const scripts=[...html.matchAll(/<script defer src="\/static\/([^"?]+)(?:\?[^" ]+)?"/g)].map(m=>m[1]);
  assert.equal(scripts[0],'startup-guard.js');
  assert.equal(scripts[1],'frontend-core.js');
  assert(html.indexOf('/static/navigation-runtime.js?')<html.indexOf('/static/app.js?'));
  assert(read('navigation-workspaces.mjs').includes('./hardware-workspace.mjs?'));
  for(const name of ['app.js','surveillance.js','field-breadcrumbs.js','offline-trails.js','emergency.js','emergency-library.js'])assert(scripts.indexOf(name)>0);
  console.log('PASS shared escaping, request profiles, consent forwarding, script order and hardware declarations');
})().catch(error=>{console.error(error);process.exitCode=1;});
