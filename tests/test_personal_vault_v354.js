'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const html=fs.readFileSync('openrf/static/index.html','utf8');
const ids=['personal-vault-panel','vault-refresh','vault-create','vault-unlock','vault-lock','vault-passphrase','vault-confirmation','vault-status'];
const nodes=Object.fromEntries(ids.map(id=>[id,{value:'',disabled:false,textContent:'',listeners:{},addEventListener(k,f){this.listeners[k]=f;}}]));
for(const id of ids)assert(html.includes(`id="${id}"`));
let consent=false,state='missing',calls=[],timer=null;
const context={document:{getElementById:id=>nodes[id],addEventListener(){}},window:{confirm:()=>consent,addEventListener(){}},setTimeout:f=>{timer=f;return 1;},clearTimeout:()=>{timer=null;},OpenRFCore:{jsonRequest:async(path,method,body,options)=>{
 assert.equal(path,'/api/vault');assert.equal(options.noStore,true);calls.push({method,body:body?{...body}:null});
 if(method==='POST') {assert.equal(body.confirmed,true);assert.equal(nodes['vault-passphrase'].value,'');assert.equal(nodes['vault-confirmation'].value,'');state=body.action==='unlock'?'unlocked':'locked';}
 return {state,crypto_available:true,content_enabled:true,session_seconds:state==='unlocked'?300:0,retry_seconds:0};
}}};
vm.runInNewContext(fs.readFileSync('openrf/static/app-settings.js','utf8'),context);
const click=id=>nodes[id].listeners.click();
(async()=>{
 assert.equal(calls.length,0);assert(nodes['vault-create'].disabled);await click('vault-refresh');assert(!nodes['vault-create'].disabled);
 const set=()=>{nodes['vault-passphrase'].value='disposable test passphrase';nodes['vault-confirmation'].value='disposable test passphrase';};
 set();await click('vault-create');assert.equal(calls.length,1);assert.equal(nodes['vault-passphrase'].value,'');
 consent=true;set();await click('vault-create');assert.equal(calls.at(-1).body.action,'create');assert(!nodes['vault-unlock'].disabled);
 set();await click('vault-unlock');assert.equal(calls.at(-1).body.action,'unlock');assert(!nodes['vault-lock'].disabled);assert.match(nodes['vault-status'].textContent,/Re-enter passphrase/);
 await click('vault-lock');assert.equal(calls.at(-1).body.action,'lock');assert.equal(calls.at(-1).body.passphrase,undefined);
 set();await click('vault-unlock');timer();assert(nodes['vault-lock'].disabled);assert.match(nodes['vault-status'].textContent,/expired/);
 console.log('PASS: vault confirmation, password clearing, local status and timeout display');
})().catch(e=>{console.error(e);process.exitCode=1;});
