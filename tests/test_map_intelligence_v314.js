'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
class Element{
  constructor(){this.checked=false;this.value='';this.files=[];this.children=[];this.style={};this.events={};this.classList={add(){}};}
  append(...nodes){this.children.push(...nodes);}replaceChildren(...nodes){this.children=nodes;}
  addEventListener(name,fn){this.events[name]=fn;}setAttribute(name,value){this[name]=value;}
  fire(name){return this.events[name]?.({stopPropagation(){}});}
  set innerHTML(_){throw Error('unsafe HTML');}
}
const elements=new Map(),get=id=>{if(!elements.has(id))elements.set(id,new Element());return elements.get(id);},$=id=>get('intelligence-'+id);
const doc=Object.assign(new Element(),{getElementById:id=>id==='intelligence-inventory'?null:get(id),createElement:()=>new Element()});
const calls=[],markers=[];let redraw=0,confirmed=true;
const point={callsign:'<b>TEST</b>',name:'Fixture',longitude:0,latitude:0,output_mhz:146.94,input_mhz:null,tone:'',mode:'FM'};
const result={state:'cached',records:[point],freshness:'stale',source_age_days:100,source:'Test fixture',source_date:'2020-01-01',imported_at:'2020-01-02T00:00:00Z'};
const win={confirm:()=>confirmed,OpenRFJournalMapBridge:{redraw:()=>redraw++,canOpen:()=>true},OpenRFMapFeatureInfo:{close(){},snapButton(){return new Element();}},maplibregl:{Marker:class{
  constructor({element}){this.button=element;markers.push(this);}setLngLat(v){this.coords=v;return this;}addTo(){return this;}remove(){this.removed=true;}
}}};
const core={jsonRequest:async(...args)=>{calls.push(args);return result;}};
vm.runInNewContext(fs.readFileSync('openrf/static/map-intelligence.js','utf8'),{document:doc,window:win,OpenRFCore:core});
(async()=>{
  assert.equal($('visible').checked,false);await doc.fire('openrf:map-shown');assert.match($('status').textContent,/stale/);const map={};win.OpenRFMapIntelligence.vector(map);assert.equal(markers.length,0);
  $('visible').checked=true;$('visible').fire('change');win.OpenRFMapIntelligence.vector(map);assert.equal(markers.length,1);assert.deepEqual(Array.from(markers[0].coords),[0,0]);win.OpenRFMapIntelligence.vector(map);assert.equal(markers.length,1);
  markers[0].button.fire('click');assert.equal($('detail').hidden,false);assert.match($('detail').children[0].children[0].textContent,/<b>TEST<\/b>/);
  const parent=new Element();win.OpenRFMapIntelligence.raster(parent,{center:[0,0],zoom:2},800,600,()=>[512,512]);assert.equal(markers[0].removed,true);assert.equal(parent.children.length,1);assert.equal(parent.children[0].style.left,'400px');
  $('visible').checked=false;$('visible').fire('change');assert.equal($('detail').hidden,true);const hidden=new Element();win.OpenRFMapIntelligence.raster(hidden,{center:[0,0],zoom:2},800,600,()=>[512,512]);assert.equal(hidden.children.length,0);
  $('file').files=[{size:40,text:async()=> 'csv'}];$('source').value='Attribution';await $('import').fire('click');assert.equal(calls.length,1);$('rights').checked=true;confirmed=false;await $('import').fire('click');assert.equal(calls.length,1);confirmed=true;await $('import').fire('click');assert.equal(calls[1][1],'POST');assert.equal(calls[1][2].rights_confirmed,true);assert.equal(calls[1][2].replace_confirmed,true);assert.equal($('visible').checked,true);assert(redraw>=4);console.log('PASS repeater layer opt-in, safe details, vector/raster, explicit import consent');
})().catch(e=>{console.error(e);process.exitCode=1;});
