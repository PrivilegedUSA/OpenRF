'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const ids=['personal-vault-panel','vault-refresh','vault-create','vault-unlock','vault-lock','vault-passphrase','vault-confirmation','vault-status','vault-recovery-controls','vault-backup','vault-backup-file','vault-restore','vault-new-passphrase','vault-new-repeat','vault-rotate'];
const nodes=Object.fromEntries(ids.map(id=>[id,{value:'',disabled:false,textContent:'',files:[],listeners:{},addEventListener(k,f){this.listeners[k]=f;}}]));
const html=fs.readFileSync('openrf/static/index.html','utf8');for(const id of ids)assert(html.includes(`id="${id}"`));
let state='missing',consent=true,calls=[],downloads=[],hiddenCallback;
const raw=Buffer.alloc(100,42),encode=b=>Buffer.from(b).toString('base64');
const doc={hidden:false,getElementById:k=>nodes[k],addEventListener(k,f){if(k==='visibilitychange')hiddenCallback=f;},createElement(){return {click(){downloads.push(this.download);}};}};
const context={document:doc,window:{confirm:()=>consent,addEventListener(){}},setTimeout:()=>1,clearTimeout(){},Blob,URL:{createObjectURL:()=> 'blob:sample',revokeObjectURL(){}},atob,btoa,OpenRFCore:{jsonRequest:async(path,method,body,options)=>{
 assert.equal(path,'/api/vault');assert.equal(options.noStore,true);calls.push(body?{...body}:null);
 const base=()=>({state,crypto_available:true,content_enabled:true,session_seconds:state==='unlocked'?300:0,retry_seconds:0});
 if(method==='GET')return base();assert.equal(nodes['vault-passphrase'].value,'');assert.equal(nodes['vault-new-passphrase'].value,'');
 if(body.action==='restore'){assert.equal(body.backup,encode(raw));state='locked';return {...base(),restored:true};}
 if(body.action==='unlock')state='unlocked';
 if(body.action==='rotate'){assert.equal(body.new_passphrase,'new disposable password');state='locked';return {...base(),rotated:true};}
 if(body.action==='backup'){state='locked';return {...base(),backup:encode(raw)};}
 return base();
}}};
vm.runInNewContext(fs.readFileSync('openrf/static/app-settings.js','utf8'),context);
const click=k=>nodes[k].listeners.click(),password=()=>{nodes['vault-passphrase'].value='old disposable password';};
(async()=>{
 await click('vault-refresh');assert(!nodes['vault-restore'].disabled);assert(nodes['vault-backup'].disabled);
 password();nodes['vault-backup-file'].files=[{size:raw.length,arrayBuffer:async()=>Uint8Array.from(raw).buffer}];consent=false;await click('vault-restore');assert.equal(calls.length,1);
 password();consent=true;await click('vault-restore');assert(nodes['vault-restore'].disabled);assert(nodes['vault-backup'].disabled);
 password();await click('vault-unlock');assert(!nodes['vault-backup'].disabled);password();await click('vault-backup');assert.deepEqual(downloads,['openrf-vault-backup.orfv']);assert(nodes['vault-backup'].disabled);
 password();await click('vault-unlock');password();nodes['vault-new-passphrase'].value='new disposable password';nodes['vault-new-repeat'].value='different password';await click('vault-rotate');assert.equal(calls.at(-1).action,'unlock');
 password();nodes['vault-new-passphrase'].value=nodes['vault-new-repeat'].value='new disposable password';await click('vault-rotate');assert.equal(calls.at(-1).action,'rotate');assert(nodes['vault-rotate'].disabled);
 password();nodes['vault-new-passphrase'].value='draft';doc.hidden=true;hiddenCallback();assert.equal(nodes['vault-new-passphrase'].value,'');assert.equal(nodes['vault-passphrase'].value,'');
 console.log('PASS: vault backup download, missing-only restore, passphrase change and credential concealment');
})().catch(e=>{console.error(e);process.exitCode=1;});
