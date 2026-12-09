'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const ids=['panel','mode','consent','run','clear','status','results'].map(i=>'wireless-channel-'+i);
const node=()=>({children:[],textContent:'',value:'',checked:false,disabled:false,listeners:{},setAttribute(){},append(...items){this.children.push(...items);},replaceChildren(...items){this.children=items;},addEventListener(type,fn){this.listeners[type]=fn;}});
const nodes=Object.fromEntries(ids.map(id=>[id,node()]));const el=id=>nodes['wireless-channel-'+id];
const html=fs.readFileSync('openrf/static/index.html','utf8');for(const id of ids)assert(html.includes(`id="${id}"`));
let pending=[],requests=[];el('mode').value='scan';
vm.runInNewContext(fs.readFileSync('openrf/static/wireless_channels.js','utf8'),{document:{getElementById:id=>nodes[id],createElement:node},OpenRFCore:{request:(path,options)=>{requests.push([path,options]);return new Promise(resolve=>pending.push(resolve));}}});
const report={kind:'WIRELESS_CHANNEL_SNAPSHOT',mode:'scan',history_saved:false,status:'reported',interface:'<img>',channels:[{band:'2.4 GHz',channel:1,frequency_mhz:2412,access_points:2,nearby_center_count:1}],utilization:{status:'not_requested'}};
(async()=>{
 await el('run').listeners.click();assert.equal(requests.length,0);
 el('consent').checked=true;let work=el('run').listeners.click();assert.equal(el('consent').checked,false);assert.equal(el('run').disabled,true);assert.deepEqual(JSON.parse(requests[0][1].body),{mode:'scan',authorized:true});
 el('clear').listeners.click();pending.shift()({ok:true,json:async()=>report});await work;assert.equal(el('results').children.length,0);
 el('consent').checked=true;work=el('run').listeners.click();pending.shift()({ok:true,json:async()=>report});await work;assert(el('status').textContent.includes('<img>'));assert.equal(el('results').children[0].children[2].value,2);assert(el('results').children.at(-1).children[1].textContent.includes('Not measured'));
 el('mode').value='utilization';el('mode').listeners.change();el('consent').checked=true;work=el('run').listeners.click();pending.shift()({ok:true,json:async()=>({...report,mode:'utilization',status:'measured',channels:[],utilization:{status:'measured',frequency_mhz:2412,busy_percent:25,busy_delta_ms:250,active_delta_ms:1000}})});await work;assert(el('results').children[0].children[1].textContent.includes('25%'));
 console.log('PASS: channel chart, consent, stale result rejection and measured utilization separation');
})().catch(err=>{console.error(err);process.exitCode=1;});
