'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const names=['panel','results','comparison','status','kind','query','sort','load','prev','next','retention','prune'];
const node=()=>({children:[],textContent:'',value:'',checked:false,disabled:false,listeners:{},setAttribute(){},append(...items){this.children.push(...items);},replaceChildren(...items){this.children=items;},addEventListener(type,fn){this.listeners[type]=fn;}});
const nodes=Object.fromEntries(names.map(n=>['network-history-'+n,node()]));
const el=id=>nodes['network-history-'+id];el('sort').value='newest';el('kind').value='ping';el('query').value='<img>';el('retention').value='7';
const requests=[];let allow=false;
const data={total:2,matched:2,limit:200,page:1,page_size:20,records:[1,2].map(id=>({id,kind:'ping',saved_at_utc:'2026-01-01',report:{status:'reply_observed',target:'<img>',packet_loss_percent:25,latency_ms:{average:id}}}))};
const context={document:{getElementById:id=>nodes[id],createElement:node},OpenRFCore:{request:async(path,opts)=>{requests.push([path,opts]);return {ok:true,json:async()=>data};}},URLSearchParams,confirm:()=>allow};
vm.runInNewContext(fs.readFileSync('openrf/static/network_history.js','utf8'),context);
const flush=()=>new Promise(resolve=>setImmediate(resolve));
(async()=>{
 assert.equal(requests.length,0);el('load').listeners.click();await flush();assert.equal(requests.length,1);assert(requests[0][0].includes('q=%3Cimg%3E'));assert.equal(el('results').children.length,2);assert.equal(el('comparison').children.length,1);assert(el('comparison').children[0].children.some(n=>n.max===100&&n.value===25));assert(el('results').children[0].children.some(n=>n.textContent==='<img>'));assert.equal(el('next').disabled,true);
 el('prune').listeners.click();await flush();assert.equal(requests.length,1);allow=true;el('prune').listeners.click();await flush();assert.deepEqual(JSON.parse(requests[1][1].body),{older_than_days:7,confirmed:true});assert.equal(requests.length,3);
 const scripts=[['network_diagnostics.js','network-diagnostic-','kind','ping','127.0.0.1'],['wireless_channels.js','wireless-channel-','mode','scan',''],['field_network.js','network-inventory-','','','']];
 for(const [file,prefix,select,value,target] of scripts){const table={};const keys=['panel','kind','target','consent','run','clear','status','results','mode','save','refresh'];for(const k of keys)table[prefix+k]=node();const get=k=>table[prefix+k];if(select)get(select).value=value;get('target').value=target;const calls=[];vm.runInNewContext(fs.readFileSync('openrf/static/'+file,'utf8'),{document:{getElementById:id=>table[id],createElement:node},OpenRFCore:{request:async(path,opts)=>{calls.push(opts);return {ok:false,json:async()=>({})};}}});get('save').checked=true;get('consent').checked=true;await get(file==='field_network.js'?'refresh':'run').listeners.click();assert.equal(JSON.parse(calls[0].body).save_history,true);assert.equal(get('save').checked,false);}
 console.log('PASS: opt-in history, page comparisons, literal text and confirmed retention');
})().catch(e=>{console.error(e);process.exitCode=1;});
