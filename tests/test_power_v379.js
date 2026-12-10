'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const html=fs.readFileSync('openrf/static/index.html','utf8'), nodes={};
function node(){return {value:'',checked:false,hidden:true,files:[],children:[],textContent:'',events:{},addEventListener(k,f){this.events[k]=f;},replaceChildren(){this.children=[];},append(p){this.children.push(p);}};}
for(const id of ['status','view','file','consent','summary','values','estimates','quality','reserve','ports','read','preview','clear','port']){assert(html.includes(`id="power-monitor-${id}"`));nodes[id]=node();}
nodes.reserve.value='20';
const result={protocol:'openrf.power.serial.v1',source:'HISTORICAL_IMPORT',hardware_id:'demo',captured_at_utc:null,received_at_utc:'2026-01-01',freshness:'HISTORICAL_IMPORT',age_seconds:null,measurements:{battery_percent:60,remaining_wh:60,full_wh:100,battery_voltage_v:12,battery_power_w:-10,usb_input_w:0,solar_input_w:null,usb_output_w:5,battery_temperature_c:22},ports:{usb_input:'inactive',solar_input:'unsupported',usb_output:'active'},reserve_percent:20,estimates:{available_above_reserve_wh:40,hours_to_reserve:4,hours_to_full:null,reserve_status:'above'},control_authorized:false,reserve_enforced:false};
let calls=[],pending=null,response=result;
vm.runInNewContext(fs.readFileSync('openrf/static/power-monitor.js','utf8'),{document:{getElementById:id=>nodes[id.replace('power-monitor-','')],createElement:node},OpenRFCore:{jsonRequest:(...args)=>{calls.push(args);return pending||Promise.resolve(response);}}});
(async()=>{
 assert.equal(calls.length,0);await nodes.read.events.click();assert.equal(calls.length,0);
 nodes.file.files=[{size:100,text:async()=>'{}'}];nodes.consent.checked=true;await nodes.preview.events.click();
 assert.equal(calls[0][0],'/api/hardware/power/preview');assert.equal(calls[0][2].reserve_percent,20);assert.equal(nodes.consent.checked,false);assert.equal(nodes.view.hidden,false);
 assert(nodes.summary.textContent.includes('HISTORICAL IMPORT'));assert(nodes.values.children.some(p=>p.textContent.includes('USB input: 0 W')));assert(nodes.values.children.some(p=>p.textContent.includes('Solar input: not reported')));assert(nodes.values.children.some(p=>p.textContent.includes('USB output: 5 W')));assert(nodes.estimates.textContent.includes('4 h'));assert(nodes.estimates.textContent.includes('reserve not enforced'));
 nodes.reserve.value='101';nodes.consent.checked=true;await nodes.preview.events.click();assert.equal(calls.length,1);
 nodes.reserve.value='30';nodes.reserve.events.change();assert.equal(nodes.view.hidden,true);
 response={...result,control_authorized:true};await nodes.preview.events.click();assert.equal(nodes.view.hidden,true);
 let resolve;pending=new Promise(r=>{resolve=r;});nodes.port.value='ttyUSB0';nodes.consent.checked=true;const read=nodes.read.events.click();assert.equal(calls.at(-1)[2].reserve_percent,30);nodes.clear.events.click();resolve(result);await read;assert.equal(nodes.view.hidden,true);assert.equal(nodes.status.textContent,'No snapshot loaded.');
 console.log('PASS power consent, separate input/output, reserve estimates, invalid values and clear race');
})().catch(e=>{console.error(e);process.exitCode=1;});
