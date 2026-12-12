'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const core=require('../openrf/static/frontend-core.js');
const {preferences:p}=core;
const local=new Map(), session=new Map(), calls=[];
function storage(scope,data){return {getItem(key){calls.push(['read',scope,key]);return data.get(key)??null;},setItem(key,value){calls.push(['write',scope,key,value]);data.set(key,value);}};}
const browser={localStorage:storage('local',local),sessionStorage:storage('session',session),performance:{getEntriesByType:type=>{assert.equal(type,'navigation');return [{type:'reload'}];}}};
assert.equal(p.read(browser,'local','same'),null);
p.write(browser,'local','same','satellite');p.write(browser,'session','same','map');
assert.equal(p.read(browser,'local','same'),'satellite');assert.equal(p.read(browser,'session','same'),'map');
assert.deepEqual(calls,[['read','local','same'],['write','local','same','satellite'],['write','session','same','map'],['read','local','same'],['read','session','same']]);
assert.equal(p.isReload(browser),true);
for(const type of ['navigate','back_forward','prerender'])assert.equal(p.isReload({performance:{getEntriesByType:()=>[{type}]}}),false);
assert.equal(p.isReload({}),false);assert.equal(p.isReload({get performance(){throw Error('blocked');}}),false);
assert.equal(p.read({},'local','missing'),undefined);assert.equal(p.write({},'session','missing','value'),undefined);
const blocked={get localStorage(){throw Error('blocked getter');},sessionStorage:{getItem(){throw Error('blocked method');},setItem(){throw Error('quota');}}};
assert.throws(()=>p.read(blocked,'local','x'),/blocked getter/);
assert.throws(()=>p.read(blocked,'session','x'),/blocked method/);
assert.throws(()=>p.write(blocked,'session','x','y'),/quota/);
assert.throws(()=>p.write(browser,'other','x','y'),/Invalid preference scope/);
const files=['app.js','events-destination.mjs','events-route.mjs','destination-search-workspace.mjs','navigation-alerts-workspace.mjs','road-planning-workspace.mjs','tab-session.js','browser-workspace.js','cellular-map.js','mesh.js','meshcore.js','reticulum.js','overview-layout.js','appearance.js'];
let reads=0,writes=0; const consumers=[];
for(const f of fs.readdirSync('openrf/static').filter(f=>/\.m?js$/.test(f)&&f!=='frontend-core.js')){const text=fs.readFileSync('openrf/static/'+f,'utf8');assert.doesNotMatch(text,/\b(?:localStorage|sessionStorage)\??\.(?:getItem|setItem)\(/,f);const r=(text.match(/OpenRFCore\.preferences\.read\(/g)||[]).length,w=(text.match(/OpenRFCore\.preferences\.write\(/g)||[]).length; if(f==='navigation-runtime.js'){const canonical=fs.readdirSync('openrf/static').filter(n=>n.endsWith('.mjs')).map(n=>fs.readFileSync('openrf/static/'+n,'utf8')).join('\n');assert.equal(r,(canonical.match(/OpenRFCore\.preferences\.read\(/g)||[]).length);assert.equal(w,(canonical.match(/OpenRFCore\.preferences\.write\(/g)||[]).length);continue;} reads+=r; writes+=w;if(r+w)consumers.push(f);}
assert.deepEqual(consumers.sort(),files.sort());assert.equal(reads+writes,36);assert.equal(reads,19);assert.equal(writes,17);
console.log('PASS shared preference scope isolation, reload detection, missing/blocked storage, quota failure and 36 preference call sites');
