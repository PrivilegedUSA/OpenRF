'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
if(!vm.SourceTextModule){const r=require('node:child_process').spawnSync(process.execPath,['--experimental-vm-modules',__filename],{stdio:'inherit'});if(r.error)throw r.error;process.exit(r.status??1);}
const nodes=new Map(),handlers=new Map();
class Node{constructor(){this.children=[];this.value='';this.disabled=true;}addEventListener(t,fn){handlers.set(this.id+':'+t,fn);}replaceChildren(...n){this.children=n;}add(n){this.children.push(n);}}
const $=id=>{if(!nodes.has(id)){const n=new Node();n.id=id;nodes.set(id,n);}return nodes.get(id);};
const catalog=JSON.parse(fs.readFileSync('openrf/resources/area-region-presets.json','utf8'));
let draft=null,requests=[],failed=false;
const context=vm.createContext({$,Option:class{constructor(text,value){this.text=text;this.value=value;}},state:{},runAction:fn=>fn(),cancelAreaChoosing:()=>{},areaModeStatus:()=>{},areaFormBounds:b=>{draft=[...b];},draftNumbers:()=>draft,updateAreaEstimate:()=>{},refreshAreaPlans:async()=>{},refreshTerrainTiles:async()=>{},flash:()=>{},api:async(url,method,body)=>{requests.push({url,method,body});if(url==='/api/maps/region-presets'){if(failed)throw Error('private details');return catalog;}if(url==='/api/maps/areas')return {area:{id:'test',name:body.name}};throw Error(url);}});
(async()=>{
 const m=new vm.SourceTextModule(fs.readFileSync('openrf/static/events-offline.mjs','utf8'),{context});await m.link(()=>{throw Error('unexpected import');});await m.evaluate();m.namespace.bindTerrainAndAreaControls();
 const click=id=>handlers.get(id+':click')();const change=(id,value)=>{$(id).value=value;return handlers.get(id+':change')({target:$(id)});};
 assert.equal(requests.length,0);await click('area-preset-load');assert.equal($('area-preset-state').children.length,52);
 change('area-preset-state','06');change('area-preset-region','06005');assert.equal($('area-preset-apply').disabled,false);click('area-preset-apply');assert.equal($('area-plan-name').value,'Amador County');assert.equal(requests.length,1);
 await click('area-plan-save');assert.equal(requests.at(-1).body.preset_id,'06005');draft[0]+=.01;await click('area-plan-save');assert.equal('preset_id' in requests.at(-1).body,false);
 change('area-preset-state','02');assert.equal($('area-preset-apply').disabled,true);assert($('area-preset-region').children.some(n=>n.value==='02-E'));
 failed=true;await click('area-preset-load');assert.match($('area-preset-status').textContent,/unavailable/);assert.doesNotMatch($('area-preset-status').textContent,/private details/);
 console.log('PASS offline region presets, draft-only apply, provenance and custom bounds');
})().catch(e=>{console.error(e);process.exitCode=1;});
