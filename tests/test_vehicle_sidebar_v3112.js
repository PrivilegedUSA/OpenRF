'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const html=fs.readFileSync('openrf/static/index.html','utf8'),app=fs.readFileSync('openrf/static/app.js','utf8');
const pages=vm.runInNewContext(app.match(/const VALID_PAGES = (.*);/)[1]);
for(const m of html.matchAll(/<button class="nav-btn[^"\n]*" data-page="([^"]+)"/g)) assert(pages.has(m[1]),m[1]);
for(const p of ['vehicle','animal-tracking']){assert(pages.has(p));assert(html.includes(`id="page-${p}"`));assert(new RegExp(`data-page="${p}"[^>]*><span[^>]*><svg[^>]*currentColor`).test(html));}
const source=fs.readFileSync('openrf/static/application-shell-workspace.mjs','utf8');
const trace=[],make=()=>({hidden:true,classList:{contains:()=>false,toggle(){}}}),nodes=new Map();
const get=id=>{if(!nodes.has(id))nodes.set(id,make());return nodes.get(id);};
const nav=['map','vehicle','animal-tracking'].map(p=>({dataset:{page:p},classList:{toggle:(name,active)=>trace.push([p,active])}}));
const ctx={VALID_PAGES:pages,state:{navFollowId:null},$:get,OpenRFCore:{emitPageLifecycle:(_,p)=>trace.push(p)},closeMapFeatureInfo(){},closeHeaderMessageMenu(){},rememberPage:p=>trace.push('remember:'+p),revealSelectedSidebarPage(){},document:{body:make(),querySelectorAll:s=>s==='.nav-btn'?nav:[]},window:{scrollTo(){}},startMap(){throw Error('Vehicle must not start Map');}};
vm.createContext(ctx);vm.runInContext(source.slice(source.indexOf('function showPage('),source.indexOf('// Source function: refresh')),ctx);ctx.showPage('vehicle');assert(trace.includes('remember:vehicle'));assert(trace.includes('vehicle'));assert(trace.some(x=>Array.isArray(x)&&x[0]==='vehicle'&&x[1]));assert(trace.some(x=>Array.isArray(x)&&x[0]==='map'&&!x[1]));assert.equal(get('page-title').textContent,'Vehicle Diagnostics');
console.log('PASS all sidebar page IDs registered; theme icons and actual Vehicle Diagnostics navigation');
