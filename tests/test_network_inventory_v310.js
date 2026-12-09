'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const ids=['network-inventory-panel','network-inventory-refresh','network-inventory-clear','network-inventory-status','network-inventory-results'];
const node=()=>({children:[],textContent:'',disabled:false,listeners:{},append(...items){this.children.push(...items);},replaceChildren(...items){this.children=items;},addEventListener(type,fn){this.listeners[type]=fn;}});
const nodes=Object.fromEntries(ids.map(id=>[id,node()]));
const html=fs.readFileSync('openrf/static/index.html','utf8');
for(const id of ids)assert(html.includes(`id="${id}"`));
let pending=[],requests=[];
const report={kind:'PASSIVE_NETWORK_SNAPSHOT',read_only:true,external_requests:false,connectivity_verified:false,platform:'wsl_hint',observed_at_utc:'2026-12-08T00:00:00Z',inventory_status:'available',address_status:'tool_unavailable',interfaces:[{name:'<img>',kind:'other',operstate:'up',carrier:null,address_reported:false,addresses:[]}],route_status:{4:'tool_unavailable',6:'tool_unavailable'},default_routes:[],resolver_status:'unavailable',resolver_addresses:[]};
vm.runInNewContext(fs.readFileSync('openrf/static/field_network.js','utf8'),{document:{getElementById:id=>nodes[id],createElement:node},OpenRFCore:{request:(path,options)=>{requests.push([path,options]);return new Promise(resolve=>pending.push(resolve));}}});
(async()=>{
 assert.equal(requests.length,0);
 const button=nodes['network-inventory-refresh'],clear=nodes['network-inventory-clear'],results=nodes['network-inventory-results'];
 let work=button.listeners.click();assert.equal(button.disabled,true);clear.listeners.click();pending.shift()({ok:true,json:async()=>report});await work;assert.equal(results.children.length,0);
 work=button.listeners.click();pending.shift()({ok:true,json:async()=>report});await work;
 assert.equal(requests[0][0],'/api/network/inventory');assert.equal(requests[0][1].cache,'no-store');assert(results.children[1].children[0].textContent.includes('<img>'));assert(results.children[1].children[1].textContent.includes('unavailable'));assert(nodes['network-inventory-status'].textContent.includes('connectivity not tested'));
 work=button.listeners.click();pending.shift()({ok:false});await work;assert.equal(results.children.length,0);assert.equal(button.disabled,false);
 console.log('PASS: network inventory consent, cancellation, safe rendering and error state');
})().catch(err=>{console.error(err);process.exitCode=1;});
