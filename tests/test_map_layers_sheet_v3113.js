'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const root='openrf/static/';
const runtime=fs.readFileSync(root+'navigation-runtime.js','utf8'), html=fs.readFileSync(root+'index.html','utf8');
const css=fs.readFileSync(root+'app.css','utf8');
function extract(a,b){const start=runtime.indexOf(a),end=runtime.indexOf(b,start);assert(start>=0&&end>start);return runtime.slice(start,end);}
let rect={};const w={innerWidth:1280,innerHeight:800}, values={};
const popup={id:'map-survey-panel',style:{setProperty(k,v){values[k]=parseInt(v,10);}}};
const ctx={window:w,$:()=>({querySelector:()=>({getBoundingClientRect:()=>rect})})};vm.createContext(ctx);
vm.runInContext(extract('function alignBottomMapPopup(popup){','function alignMapSettingsPopup(){'),ctx);
function layout(r,screenW,screenH,id){rect=r;w.innerWidth=screenW;w.innerHeight=screenH;popup.id=id;ctx.alignBottomMapPopup(popup);return Object.fromEntries(Object.entries(values).map(([k,v])=>[k.split('-').at(-1),v]));}
const tablet={left:250,right:1260,top:65,bottom:785,width:1010,height:720};
const compact=layout(tablet,1280,800,'map-survey-panel');assert.equal(compact.width,900);assert(compact.left>=tablet.left+8);assert(compact.left+compact.width<=tablet.right-56);assert.equal(compact.top,125);assert.equal(compact.height,608);
const gear=layout(tablet,1280,800,'settings-popup');assert.equal(gear.width,360);assert.equal(gear.top,compact.top);assert.equal(gear.height,compact.height);
const desktop=layout({left:250,right:1900,top:80,bottom:1050,width:1650,height:970},1920,1080,'map-survey-panel');assert.equal(desktop.width,900);assert(desktop.left>600);
const phone=layout({left:10,right:380,top:90,bottom:650,width:370,height:560},390,700,'map-survey-panel');assert(phone.left>=18);assert(phone.left+phone.width<=324);assert(phone.width<370);
const sheet={hidden:false,scrollTop:120,contains:t=>t===target,querySelector:()=>({offsetHeight:100}),getBoundingClientRect:()=>({top:50})};const target={getBoundingClientRect:()=>({top:420})};const scrollCtx={$:()=>sheet};vm.createContext(scrollCtx);vm.runInContext(extract('function scrollMapLayerSection(target) {','function setMapSurveyOpen(open) {'),scrollCtx);scrollCtx.scrollMapLayerSection(target);assert.equal(sheet.scrollTop,374);sheet.hidden=true;scrollCtx.scrollMapLayerSection(target);assert.equal(sheet.scrollTop,374);
const jumps=[...html.matchAll(/data-layer-jump="([^"]+)"/g)].map(m=>m[1]);assert.equal(jumps.length,10);assert(jumps.includes("map-layer-group-team"));assert.equal(new Set(jumps).size,jumps.length);for(const id of jumps)assert.equal((html.match(new RegExp(`id="${id}"`,'g'))||[]).length,1);
for(const id of ['animal-map-visible','journal-map-visible','camera-download-national','coverage-download-manager','map-scan-wifi','animal-map-zone-capture','map-survey-close'])assert.equal((html.match(new RegExp(`id="${id}"`,'g'))||[]).length,1);
assert(css.includes('container-type:inline-size'));assert(css.includes('repeat(auto-fit,minmax(min(100%,180px),1fr))'));
console.log('PASS responsive Layers bounds, independent popup sizing, category jumps and existing controls');
