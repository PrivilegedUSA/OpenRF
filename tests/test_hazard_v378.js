'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const html=fs.readFileSync('openrf/static/index.html','utf8'), nodes={};
for(const id of ['status','view','file','consent','summary','values','quality','kind','ports','read','preview','clear','port']){
  assert(html.includes(`id="hazard-${id}"`));
  nodes[id]={value:'',checked:false,hidden:true,files:[],events:{},addEventListener(k,f){this.events[k]=f;}};
}
const result={protocol:'openrf.hazard.serial.v1',source:'HISTORICAL_IMPORT',kind:'radiation',measurements:{counts:0,window_seconds:60,dose_rate_usv_h:null},counts_per_minute:0,safety_assessment:false,hardware_id:'demo',captured_at_utc:null,received_at_utc:'2026-01-01',freshness:'HISTORICAL_IMPORT',age_seconds:null};
let calls=[],pending=null,response=result;
vm.runInNewContext(fs.readFileSync('openrf/static/hazard.js','utf8'),{document:{getElementById:id=>nodes[id.replace('hazard-','')]},OpenRFCore:{jsonRequest:(...args)=>{calls.push(args);return pending||Promise.resolve(response);}}});
(async()=>{
  assert.equal(calls.length,0);await nodes.read.events.click();assert.equal(calls.length,0);
  nodes.file.files=[{size:100,text:async()=>'{}'}];nodes.consent.checked=true;await nodes.preview.events.click();
  assert.equal(calls[0][0],'/api/hardware/hazard/preview');assert.equal(calls[0][2].confirm,true);assert.equal(nodes.consent.checked,false);assert.equal(nodes.view.hidden,false);
  assert(nodes.summary.textContent.includes('HISTORICAL IMPORT'));assert(nodes.values.textContent.includes('0 CPM'));assert(nodes.values.textContent.includes('not reported'));assert(nodes.quality.textContent.includes('Not a safety assessment'));
  response={...result,kind:'lightning',measurements:{event:'no_event_reported',distance_km:null}};
  nodes.consent.checked=true;await nodes.preview.events.click();assert(nodes.values.textContent.includes('not an all-clear'));
  response={...result,safety_assessment:true};nodes.consent.checked=true;await nodes.preview.events.click();assert.equal(nodes.view.hidden,true);
  let resolve;pending=new Promise(r=>{resolve=r;});nodes.port.value='ttyUSB0';nodes.kind.value='radiation';nodes.consent.checked=true;const read=nodes.read.events.click();assert.equal(calls.at(-1)[2].kind,'radiation');nodes.clear.events.click();resolve(result);await read;assert.equal(nodes.view.hidden,true);assert.equal(nodes.status.textContent,'No snapshot loaded.');
  console.log('PASS hazard consent, zero/missing values, not an all-clear, invalid response and clear race');
})().catch(e=>{console.error(e);process.exitCode=1;});
