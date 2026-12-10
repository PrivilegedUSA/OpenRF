'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
class Node{constructor(){this.events={};this.value='';this.checked=false;this.disabled=false;this.textContent='';}addEventListener(k,f){this.events[k]=f;}replaceChildren(...children){this.children=children;}}
const html=fs.readFileSync('openrf/static/index.html','utf8'),nodes=new Map();
for(const n of ['panel','entry','peer','key','input','output','consent','status','list','archive','prepare','preview','import','clear']){assert(html.includes(`id="ecosystem-sensor-${n}"`));nodes.set('ecosystem-sensor-'+n,new Node());}
const get=n=>nodes.get('ecosystem-sensor-'+n),calls=[];let resolve;
const result={kind:'OPENRF_MANUAL_SENSOR_RESULT',schema_version:1,local_only:true,historical:true,encrypted:false,trust_granted:false,transmitted:false,live:false,hardware_verified:false};
const record={source_kind:'RTL433_RECEIVER_REPORTED',observed_at_utc:'2025-01-01T00:00:00Z',measurements:{temperature_c:20.5,humidity_pct:55,pressure_hpa:null,wind_speed_mps:null,wind_gust_mps:null,wind_direction_deg:null,rain_interval_mm:null,rain_rate_mm_h:null,uv_index:null,solar_wm2:null}};
vm.runInNewContext(fs.readFileSync('openrf/static/app-settings.js','utf8'),{document:{getElementById:id=>nodes.get(id),createElement:()=>new Node()},OpenRFCore:{jsonRequest(path,method,body,opts){assert.equal(path,'/api/device/peer-sensor');assert.equal(method,'POST');assert(opts.noStore);calls.push(JSON.parse(JSON.stringify(body)));return new Promise(r=>resolve=r);}}});
const peer='e59bf45f-ccf3-4a12-b143-7aeb27ef21fd';
function consent(){get('key').value='ab'.repeat(32);get('consent').checked=true;get('consent').events.change();}
function received(){get('peer').value=peer;get('input').value='test envelope';get('input').events.input();consent();}
const preview={...result,status:'preview',sender:peer,source_id:4,record,already_imported:false};
(async()=>{
  await get('prepare').events.click();assert.equal(calls.length,0);
  let p=get('list').events.click();resolve({...result,status:'listed',readings:[{source_id:4,digest:'c'.repeat(64),record}]});await p;
  get('entry').value='4';get('entry').events.change();assert.match(get('output').value,/20.5/);get('peer').value=peer;consent();p=get('prepare').events.click();assert.equal(calls.at(-1).source_id,4);assert.equal(calls.at(-1).digest,'c'.repeat(64));assert.equal(get('key').value,'');resolve({...result,status:'prepared',envelope:'test envelope'});await p;assert.equal(get('output').value,'test envelope');
  received();await get('import').events.click();assert.equal(calls.length,2);p=get('preview').events.click();resolve(preview);await p;assert.match(get('output').value,/20.5/);assert(get('import').disabled);consent();assert(!get('import').disabled);get('input').value='changed';get('input').events.input();consent();assert(get('import').disabled);await get('import').events.click();assert.equal(calls.length,3);
  received();p=get('preview').events.click();resolve(preview);await p;consent();p=get('import').events.click();assert.equal(calls.at(-1).envelope,'test envelope');resolve({...result,status:'imported',source_id:4});await p;assert.match(get('status').textContent,/Not a local weather reading/);assert.equal(get('input').value,'');
  p=get('archive').events.click();resolve({...result,status:'archive',capacity:128,reports:[{sender:peer,source_id:4,imported_utc:'2025-01-01T00:00:00Z',record}]});await p;assert.match(get('status').textContent,/1 \/ 128/);assert.match(get('output').value,/20.5/);
  received();p=get('preview').events.click();resolve({...preview,already_imported:true});await p;consent();assert(get('import').disabled);
  received();p=get('preview').events.click();resolve({...preview,live:true});await p;assert.equal(get('output').value,'');
  received();p=get('preview').events.click();get('clear').events.click();resolve(preview);await p;assert.equal(get('output').value,'');assert(get('import').disabled);
  console.log('PASS historical sensor exchange, selection digest, preview binding, explicit archive, stale and forged responses');
})().catch(e=>{console.error(e);process.exitCode=1;});
