'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
class Element {
  constructor(){this.value='';this.checked=false;this.children=[];this.listeners={};this.style={};this.classList={add(){}};}
  append(...nodes){this.children.push(...nodes);}replaceChildren(...nodes){this.children=nodes;}
  addEventListener(name,fn){this.listeners[name]=fn;}setAttribute(name,value){this[name]=value;}
  fire(name){return this.listeners[name]?.({preventDefault(){},stopPropagation(){}});}
  focus(){this.focused=true;}click(){this.clicked=true;}remove(){this.removed=true;}
  set innerHTML(v){throw Error('Unsafe HTML sink');}
}
const nodes=new Map(),get=id=>{if(!nodes.has(id))nodes.set(id,new Element());return nodes.get(id);},$=name=>get('journal-'+name);
const doc=Object.assign(new Element(),{getElementById:get,createElement:()=>new Element(),body:new Element()});
let calls=[],pending=null,open=0,redraw=0,download,removed=0,markerList=[];
const point={id:7,title:'<img src=x onerror=alert(1)>',category:'Radio',location:{source:'manual',latitude:0,longitude:0}},entry={...point,note:'saved',tags:[],revision:1,created_at_utc:'2026-01-01T00:00:00Z'};
const win=Object.assign(new Element(),{confirm:()=>true,OpenRFJournalMapBridge:{redraw:()=>redraw++,canOpen:()=>true,open:()=>open++},maplibregl:{Marker:class{
  constructor(options){this.button=options.element;markerList.push(this);}setLngLat(value){this.coordinates=value;return this;}addTo(map){this.map=map;return this;}remove(){removed++;}
}}});
const core={jsonRequest:async(path,method,body)=>{calls.push([path,method,body]);if(path==='/api/journal/map')return pending?new Promise(r=>pending=r):{points:[point],truncated:true};if(path.startsWith('/api/journal/entry?'))return{entry};return{entries:[entry],page:1,has_more:false};},request:async(path,opts)=>{download=[path,JSON.parse(opts.body)];return{ok:true,blob:async()=>({type:'application/zip'})};}};
const URL={createObjectURL:()=> 'blob:fixture',revokeObjectURL:()=>{}};
vm.runInNewContext(fs.readFileSync('openrf/static/field-journal.js','utf8'),{document:doc,window:win,OpenRFCore:core,URLSearchParams,URL,Date,setTimeout:fn=>fn()});
const tick=()=>new Promise(r=>setImmediate(r));
(async()=>{
  doc.fire('openrf:map-shown');assert.equal(calls.length,0); // layer defaults off
  $('map-visible').checked=true;await $('map-visible').fire('change');assert.equal(calls[0][0],'/api/journal/map');assert.match($('map-status').textContent,/newest 500/);
  const map={};win.OpenRFJournalMap.vector(map);assert.equal(markerList.length,1);assert.deepEqual(Array.from(markerList[0].coordinates),[0,0]);assert.match(markerList[0].button.title,/<img/);
  win.OpenRFJournalMap.vector(map);assert.equal(markerList.length,1); // no duplicate markers
  markerList[0].button.fire('click');await tick();assert.equal(open,1);assert.equal($('title').value,point.title);
  const parent=new Element();win.OpenRFJournalMap.raster(parent,{center:[0,0],zoom:2},800,600,()=>[512,512]);assert.equal(removed,1);assert.equal(parent.children.length,1);assert.equal(parent.children[0].style.left,'400px');
  $('map-visible').checked=false;await $('map-visible').fire('change');const hidden=new Element();win.OpenRFJournalMap.raster(hidden,{center:[0,0],zoom:2},800,600,()=>[512,512]);assert.equal(hidden.children.length,0);
  pending=true;$('map-visible').checked=true;const late=$('map-visible').fire('change');$('map-visible').checked=false;await $('map-visible').fire('change');pending({points:[point],truncated:false});await late;assert.match($('map-status').textContent,/Off/);
  $('filter-located').value='yes';$('filter-located').fire('change');await tick();assert.equal(new URLSearchParams(calls.at(-1)[0].split('?')[1]).get('located'),'yes');
  await $('export').fire('click');assert.equal(download[0],'/api/journal/export');assert.equal(download[1].filters.located,'yes');assert.equal(download[1].include_location,false);assert.equal(download[1].include_links,false);assert.equal(download[1].include_media,false);assert.equal(doc.body.children.at(-1).download,'openrf-field-journal.zip');
  $('export-media').checked=true;await $('export').fire('click');assert.equal(download[1].include_media,true);
  assert(redraw>=4);console.log('PASS journal opt-in vector/raster layer, exact entry opening, late response cancellation, presence filters and explicit export defaults');
})().catch(e=>{console.error(e);process.exitCode=1;});
