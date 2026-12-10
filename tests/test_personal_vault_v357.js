'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const ids=['personal-vault-panel','vault-refresh','vault-create','vault-unlock','vault-lock','vault-passphrase','vault-confirmation','vault-status'];
const nodes=Object.fromEntries(ids.map(id=>[id,{value:'',disabled:false,textContent:'',listeners:{},addEventListener(k,f){this.listeners[k]=f;}}]));
let resolve,hidden;
const document={hidden:false,getElementById:id=>nodes[id],addEventListener(k,f){if(k==='visibilitychange')hidden=f;}};
const context={document,window:{confirm:()=>true,addEventListener(){}},setTimeout:()=>1,clearTimeout(){},OpenRFCore:{jsonRequest:()=>new Promise(r=>{resolve=r;})}};
vm.runInNewContext(fs.readFileSync('openrf/static/app-settings.js','utf8'),context);
const click=id=>nodes[id].listeners.click();
const state=s=>({state:s,crypto_available:true,content_enabled:true,session_seconds:300,retry_seconds:0});
(async()=>{
 let p=click('vault-refresh');resolve(state('locked'));await p;
 nodes['vault-passphrase'].value='disposable test passphrase';
 p=click('vault-unlock');document.hidden=true;hidden();resolve(state('unlocked'));await p;
 assert(nodes['vault-lock'].disabled);assert(nodes['vault-unlock'].disabled);assert.equal(nodes['vault-passphrase'].value,'');assert.match(nodes['vault-status'].textContent,/Refresh/);
 document.hidden=false;p=click('vault-refresh');resolve(state('unlocked'));await p;assert(!nodes['vault-lock'].disabled);
 console.log('PASS: discard delayed verification status after page concealment');
})().catch(e=>{console.error(e);process.exitCode=1;});
