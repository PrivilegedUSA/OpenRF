'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const html=fs.readFileSync('openrf/static/index.html','utf8');
const nodes={};let pixels=null, calls=[],pending=null;
for(const id of ['status','canvas','view','file','consent','summary','pixel','x','y','palette','scale','ports','read','preview','clear','port']){
  assert(html.includes(`id="thermal-${id}"`));
  nodes['thermal-'+id]={value:'',checked:false,hidden:true,files:[],events:{},addEventListener(k,f){this.events[k]=f;},get valueAsNumber(){return this.value===''?NaN:Number(this.value);}};
}
const el=k=>nodes['thermal-'+k];
el('canvas').getContext=()=>({createImageData:(w,h)=>({data:new Uint8ClampedArray(w*h*4)}),putImageData:i=>{pixels=i.data;}});
const result={protocol:'openrf.thermal.serial.v1',source:'HISTORICAL_IMPORT',unit:'C',width:2,height:2,pixels:[0,10,null,20],minimum:0,maximum:20,mean:10,valid_pixels:3,hardware_id:'demo',captured_at_utc:null,received_at_utc:'2026-01-01',freshness:'HISTORICAL_IMPORT',age_seconds:null};
vm.runInNewContext(fs.readFileSync('openrf/static/thermal.js','utf8'),{document:{getElementById:id=>nodes[id]},OpenRFCore:{jsonRequest:(...args)=>{calls.push(args);return pending||Promise.resolve(result);}}});
(async()=>{
  assert.equal(calls.length,0);await el('preview').events.click();assert.equal(calls.length,0);
  el('file').files=[{size:100,text:async()=>'{"fixture":true}'}];el('consent').checked=true;await el('preview').events.click();
  assert.equal(calls[0][0],'/api/hardware/thermal/preview');assert.equal(calls[0][2].confirm,true);assert.equal(el('view').hidden,false);assert(el('summary').textContent.includes('HISTORICAL IMPORT'));assert.equal(el('consent').checked,false);assert.deepEqual([...pixels.slice(8,12)],[75,75,75,255]);
  el('x').value=0;el('y').value=1;el('y').events.input();assert(el('pixel').textContent.includes('missing'));
  el('palette').value='gray';el('palette').events.change();assert.deepEqual([...pixels.slice(4,8)],[128,128,128,255]);
  let resolve;pending=new Promise(r=>{resolve=r;});el('port').value='ttyUSB0';el('consent').checked=true;const read=el('read').events.click();el('clear').events.click();resolve(result);await read;assert.equal(el('view').hidden,true);assert.equal(el('status').textContent,'No frame loaded.');
  console.log('PASS thermal historical preview, consent, palette, missing pixel and stale response suppression');
})().catch(e=>{console.error(e);process.exitCode=1;});
