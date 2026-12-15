'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const nodes=new Map(),handlers={},sources=new Map(),layers=[],fits=[];
const get=id=>{if(!nodes.has(id))nodes.set(id,{addEventListener(){},disabled:false,innerHTML:'',textContent:''});return nodes.get(id);};
let ready=true;const idle=new Set();
const map={isStyleLoaded:()=>ready,once(event,fn){assert.equal(event,'idle');idle.add(fn);},getSource:id=>sources.get(id),addSource(id,config){sources.set(id,{data:config.data,setData(data){this.data=data;}});},addLayer(l){layers.push(l);},fitBounds(b){fits.push(b);},on(){},off(){}};
const window={OpenRFMapReadOnly:()=>map};const document={getElementById:get,addEventListener:(n,cb)=>handlers[n]=cb};
vm.runInNewContext(fs.readFileSync('openrf/static/offline-trails.js','utf8'),{window,document,OpenRFCore:{escapeString:String,jsonRequest:async()=>({trails:[]})}});
const r={name:'Shared trail',distance_m:100,bounds:[-120,38,-119,39],segments:[[[-120,38],[-119.5,38.5]],[[-119.4,38.6],[-119,39]]]};
assert.equal(window.OpenRFOfflineTrails.previewShared(r),true);assert.equal(fits.length,1);assert.equal(layers.length,2);
const source=sources.get('openrf-imported-trail-data');assert.equal(source.data.features[0].geometry.type,'MultiLineString');assert.equal(source.data.features[0].geometry.coordinates.length,2);assert.match(get('offline-trail-status').textContent,/No GPS or guidance started/);assert.equal(get('offline-trail-clear-map').disabled,false);
assert.equal(window.OpenRFOfflineTrails.canPreview({...r,bounds:[-170,38,170,39]}),false);handlers['openrf:community-shown']();assert.equal(source.data.features.length,0);assert.equal(get('offline-trail-clear-map').disabled,true);
// A shared preview must wait for the style, then fit once without starting guidance.
ready=false;assert.equal(window.OpenRFOfflineTrails.previewShared(r),true);assert.equal(fits.length,1);assert.equal(idle.size,1);
ready=true;for(const fn of [...idle]){idle.delete(fn);fn({type:'idle'});}assert.equal(fits.length,2);assert.equal(source.data.features[0].geometry.type,'MultiLineString');
handlers['openrf:community-shown']();assert.equal(source.data.features.length,0);
// Leaving Community preview before the style is ready must not resurrect it.
ready=false;window.OpenRFOfflineTrails.previewShared(r);handlers['openrf:community-shown']();ready=true;for(const fn of [...idle]){idle.delete(fn);fn({type:'idle'});}assert.equal(fits.length,2);assert.equal(source.data.features.length,0);
console.log('PASS shared route uses existing map overlay, segment gaps, fit, delayed style and clear');
