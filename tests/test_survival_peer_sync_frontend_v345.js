'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync('openrf/static/survival-library.js','utf8'),html=fs.readFileSync('openrf/static/index.html','utf8');
for(const id of ['export','file','compare','status','results'])assert(html.includes(`id="survival-library-peer-${id}"`));
const nodes=new Map(),$=id=>{if(!nodes.has(id))nodes.set(id,{children:[],events:{},files:[],replaceChildren(){this.children=[];},append(...items){this.children.push(...items);},addEventListener(event,fn){this.events[event]=fn;}});return nodes.get(id);};
let calls=[],confirmed=false;const manifest={format:'openrf-peer-files-v1',files:[{file:'<img>.txt',size:4,sha256:'a'.repeat(64)}]};
const ctx={$,peerBusy:false,shareSelected:new Map([['<img>.txt',{file:'<img>.txt',revision:'fixture'}]]),confirm:()=>confirmed,renderShareSelection(){},document:{createElement:()=>({click(){}})},URL:{createObjectURL:()=> 'blob:test',revokeObjectURL(){}},Blob, setTimeout(){},api:async(path,body)=>{calls.push([path,body]);return path==='/peer/export'?manifest:{notice:'Read-only comparison',files:[{file:'<img>.txt',state:'checksum_conflict'}]};}};
vm.createContext(ctx);vm.runInContext(source.slice(source.indexOf("  $('peer-export').addEventListener"),source.indexOf("  document.addEventListener('openrf:emergency-shown',browseDownloads)")),ctx);
(async()=>{
 await $('peer-export').events.click();assert.equal(calls.length,0);
 confirmed=true;await $('peer-export').events.click();assert.equal(calls[0][0],'/peer/export');assert.equal(calls[0][1].files[0].revision,'fixture');assert.match($('peer-status').textContent,/1 of 1 files hashed/);
 $('peer-file').files=[{size:99,text:async()=>JSON.stringify(manifest)}];await $('peer-compare').events.click();assert.equal(calls[1][0],'/peer/compare');assert.equal($('peer-results').children[0].textContent,'<img>.txt — checksum conflict');assert.equal(ctx.peerBusy,false);
 $('peer-file').files=[{size:512*1024+1}];await $('peer-compare').events.click();assert.equal(calls.length,2);assert.match($('peer-status').textContent,/512 KiB/);
 console.log('PASS peer manifest explicit consent, local compare, inert filenames and import cap');
})().catch(e=>{console.error(e);process.exitCode=1;});
