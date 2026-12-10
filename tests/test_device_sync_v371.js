'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
class Node{constructor(){this.events={};this.value='';this.checked=false;this.disabled=false;this.textContent='';}addEventListener(k,f){this.events[k]=f;}replaceChildren(...children){this.children=children;}}
const html=fs.readFileSync('openrf/static/index.html','utf8'),nodes=new Map();
for(const n of ['panel','entry','peer','key','input','output','consent','status','list','prepare','preview','import','clear']){assert(html.includes(`id="ecosystem-sync-${n}"`));nodes.set('ecosystem-sync-'+n,new Node());}
const get=n=>nodes.get('ecosystem-sync-'+n),calls=[];let resolve;
const result={kind:'OPENRF_MANUAL_JOURNAL_SYNC_RESULT',schema_version:1,local_only:true,encrypted:false,trust_granted:false,transmitted:false};
vm.runInNewContext(fs.readFileSync('openrf/static/app-settings.js','utf8'),{document:{getElementById:id=>nodes.get(id),createElement:()=>new Node()},OpenRFCore:{jsonRequest(path,method,body,opts){assert.equal(path,'/api/device/peer-journal');assert.equal(method,'POST');assert(opts.noStore);calls.push(JSON.parse(JSON.stringify(body)));return new Promise(r=>resolve=r);}}});
const peer='e59bf45f-ccf3-4a12-b143-7aeb27ef21fd';
function consent(){get('key').value='ab'.repeat(32);get('consent').checked=true;get('consent').events.change();}
function received(){get('peer').value=peer;get('input').value='test envelope';get('input').events.input();consent();}
const preview={...result,status:'preview',sender:peer,source_id:4,revision:2,record:{title:'Test',note:'Hello',category:'General'},already_imported:false};
(async()=>{
  await get('prepare').events.click();assert.equal(calls.length,0);
  let p=get('list').events.click();resolve({...result,status:'listed',entries:[{id:4,revision:2,title:'Test'}]});await p;
  get('entry').value='4';get('entry').events.change();get('peer').value=peer;consent();p=get('prepare').events.click();assert.equal(calls.at(-1).source_id,4);assert.equal(calls.at(-1).revision,2);assert.equal(get('key').value,'');resolve({...result,status:'prepared',envelope:'test envelope'});await p;assert.equal(get('output').value,'test envelope');
  received();await get('import').events.click();assert.equal(calls.length,2);p=get('preview').events.click();resolve(preview);await p;assert.match(get('output').value,/Hello/);assert(get('import').disabled);consent();assert(!get('import').disabled);get('input').value='changed';get('input').events.input();consent();assert(get('import').disabled);await get('import').events.click();assert.equal(calls.length,3);
  received();p=get('preview').events.click();resolve(preview);await p;consent();p=get('import').events.click();assert.equal(calls.at(-1).envelope,'test envelope');resolve({...result,status:'imported',local_id:9});await p;assert.match(get('status').textContent,/#9/);assert.equal(get('input').value,'');
  received();p=get('preview').events.click();resolve({...preview,already_imported:true});await p;consent();assert(get('import').disabled);
  received();p=get('preview').events.click();resolve({...preview,trust_granted:true});await p;assert.equal(get('output').value,'');
  received();p=get('preview').events.click();get('clear').events.click();resolve(preview);await p;assert.equal(get('output').value,'');assert(get('import').disabled);
  console.log('PASS selective journal export, preview binding, duplicate refusal, consent and delayed response');
})().catch(e=>{console.error(e);process.exitCode=1;});
