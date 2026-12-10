'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const html=fs.readFileSync('openrf/static/index.html','utf8');
assert(html.includes('/static/satellite-readiness.js?v='));
class Node{constructor(){this.children=[];this.events={};this.textContent='';}append(...items){this.children.push(...items);}replaceChildren(){this.children=[];}addEventListener(k,fn){this.events[k]=fn;}}
const nodes=new Map();for(const name of ['panel','refresh','clear','status','results']){const id=`satellite-readiness-${name}`;assert(html.includes(`id="${id}"`));nodes.set(id,new Node());}
const get=name=>nodes.get(`satellite-readiness-${name}`);
let calls=0,resolve;
const report={kind:'SATELLITE_PASSIVE_READINESS',schema_version:1,read_only:true,opens_serial_ports:false,contacts_provider:false,performs_transmission:false,service_status:'not_configured',monitored_sos_supported:false,environment:'wsl',inspected_at_utc:'test',serial_endpoints:[{port:'ttyUSB0',state:'visible_unverified',identity_verified:false}],capabilities:[{label:'Satellite text',state:'not_implemented',prerequisites:'Supported modem'}]};
vm.runInNewContext(fs.readFileSync('openrf/static/satellite-readiness.js','utf8'),{document:{getElementById:id=>nodes.get(id),createElement:()=>new Node()},OpenRFCore:{request(path,options){calls++;assert.equal(path,'/api/satellite/readiness');assert.equal(options.cache,'no-store');return new Promise(r=>resolve=r);}}});
(async()=>{
 assert.equal(calls,0);
 let pending=get('refresh').events.click();assert.equal(calls,1);
 await get('refresh').events.click();assert.equal(calls,1);
 resolve({ok:true,json:async()=>report});await pending;
 assert(get('status').textContent.includes('No hardware identity'));
 assert(get('results').children.some(row=>row.children[0].textContent==='Satellite text · PLANNED'));
 pending=get('refresh').events.click();get('clear').events.click();resolve({ok:true,json:async()=>report});await pending;
 assert.equal(get('results').children.length,0);assert.equal(get('status').textContent,'Report cleared.');
 pending=get('refresh').events.click();resolve({ok:true,json:async()=>({...report,performs_transmission:true})});await pending;
 assert.equal(get('results').children.length,0);assert(get('status').textContent.includes('unavailable'));
 console.log('PASS satellite readiness: explicit local refresh, planned status, clear and malformed response');
})().catch(e=>{console.error(e);process.exitCode=1;});
