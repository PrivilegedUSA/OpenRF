'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
function node(){return {children:[],listeners:{},textContent:'',value:'',disabled:false,append(...els){this.children.push(...els);},replaceChildren(...els){this.children=els;},querySelectorAll(){return this.children.flatMap(c=>[...(c.type==='button'?[c]:[]),...c.querySelectorAll()]);},addEventListener(k,f){this.listeners[k]=f;}};}
const ids=['automation-inbox-panel','inbox-list','inbox-status','inbox-refresh','inbox-create','inbox-rule','inbox-test','inbox-title','inbox-message','inbox-severity'];
const nodes=Object.fromEntries(ids.map(id=>[id,node()]));
let consent=false,rows=[],calls=[];
const context={document:{getElementById:id=>nodes[id],createElement:node},window:{confirm:()=>consent},OpenRFCore:{jsonRequest:async(path,method,body)=>{
 calls.push({path,method,body});
 if(path==='/api/automation/rules')return {execution:'preview_only',rules:[{id:2,name:'<rule>'}]};
 assert.equal(path,'/api/automation/notifications');
 if(method==='POST'){
  if(body.action==='create_notice'||body.action==='test_rule')rows=[{id:1,source:body.action==='test_rule'?'rule_test':'operator',severity:body.severity,title:'<img>',message:'<script>',created_at_utc:'2026-12-09',acknowledged_at_utc:null}];
  if(body.action==='acknowledge')rows[0].acknowledged_at_utc='2026-12-09';
  if(body.action==='delete')rows=[];
 }
 return {delivery:'local_inbox_only',notifications:rows,limit:128,unacknowledged:rows.filter(x=>!x.acknowledged_at_utc).length};
}}};
vm.runInNewContext(fs.readFileSync('openrf/static/app-settings.js','utf8'),context);
const tick=()=>new Promise(r=>setImmediate(r));
(async()=>{
 assert(nodes['inbox-create'].disabled);
 await nodes['inbox-refresh'].listeners.click();
 assert(!nodes['inbox-create'].disabled);assert(nodes['inbox-test'].disabled);
 nodes['inbox-rule'].value='2';nodes['inbox-rule'].listeners.change();assert(!nodes['inbox-test'].disabled);
 nodes['inbox-severity'].value='warning';
 nodes['inbox-test'].listeners.click();await tick();assert.equal(calls.length,2);
 consent=true;nodes['inbox-test'].listeners.click();await tick();
 assert.equal(calls.at(-1).body.action,'test_rule');assert.equal(calls.at(-1).body.id,2);
 assert.match(nodes['inbox-list'].children[0].children[0].textContent,/SIMULATED TEST.*<img>/);
 assert.equal(nodes['inbox-list'].children[0].children[1].textContent,'<script>');
 nodes['inbox-list'].querySelectorAll('button')[0].listeners.click();await tick();assert.equal(calls.at(-1).body.action,'acknowledge');
 nodes['inbox-list'].querySelectorAll('button')[0].listeners.click();await tick();assert.equal(calls.at(-1).body.action,'delete');
 nodes['inbox-title'].value='Reminder';nodes['inbox-message'].value='Check';nodes['inbox-create'].listeners.click();await tick();assert.equal(calls.at(-1).body.action,'create_notice');assert.match(nodes['inbox-list'].children[0].children[0].textContent,/OPERATOR NOTICE/);
 rows=[{id:5,source:'scheduled_storage',severity:'warning',title:'Low storage capacity',message:'OS reading',created_at_utc:'2026-12-09',acknowledged_at_utc:null}];
 await nodes['inbox-refresh'].listeners.click();assert.match(nodes['inbox-list'].children[0].children[0].textContent,/SCHEDULED LOCAL STORAGE CHECK/);
 console.log('PASS: notification inbox explicit delivery, safe text, acknowledgment and deletion');
})().catch(e=>{console.error(e);process.exitCode=1;});
