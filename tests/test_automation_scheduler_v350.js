'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
function node(){return {children:[],listeners:{},textContent:'',value:'',disabled:false,append(...els){this.children.push(...els);},replaceChildren(...els){this.children=els;},addEventListener(k,f){this.listeners[k]=f;}};}
const ids=['automation-schedule-panel','schedule-status','schedule-result','schedule-history','schedule-refresh','schedule-interval','schedule-threshold','schedule-save','schedule-start','schedule-start-notifications','schedule-pause','schedule-delete'];
const nodes=Object.fromEntries(ids.map(id=>[id,node()]));
let consent=false,schedule=null,armed=false,notify=false,calls=[];
const context={document:{getElementById:id=>nodes[id],createElement:node},window:{confirm:()=>consent},OpenRFCore:{jsonRequest:async(path,method,body)=>{
 assert.equal(path,'/api/automation/schedule');calls.push({method,body});
 if(method==='POST'){
  assert.equal(body.confirmed,true);
  if(body.action==='configure'){schedule={interval_seconds:body.interval_seconds,threshold_percent:body.threshold_percent};armed=false;}
  if(body.action==='arm'||body.action==='arm_notifications'){armed=true;notify=body.action==='arm_notifications';Object.assign(schedule,{last_checked_utc:'<timestamp>',last_percent:9.9,last_state:'matched'});}
  if(body.action==='pause'){armed=false;notify=false;}
  if(body.action==='delete'){schedule=null;armed=false;}
 }
 return {execution:'storage_checks_only',automatic_notifications:notify,notification_safety:{last_outcome:notify?"delivered":"checks_only",cooldown_remaining_seconds:900,episode_notified:notify},history_limit:128,history:[{checked_utc:'<historical>',available_percent:null,threshold_percent:10,interval_seconds:60,state:'unknown',warnings_authorized:1,outcome:'unknown'}],schedule,armed,checking:false,next_check_seconds:armed?60:null};
}}};
vm.runInNewContext(fs.readFileSync('openrf/static/app-settings.js','utf8'),context);
const tick=()=>new Promise(r=>setImmediate(r));
(async()=>{
 assert(nodes['schedule-save'].disabled);await nodes['schedule-refresh'].listeners.click();assert(!nodes['schedule-save'].disabled);assert(nodes['schedule-start'].disabled);assert.match(nodes['schedule-history'].children[1].children[0].textContent,/<historical>.*Unknown/);assert.match(nodes['schedule-history'].children[1].children[1].textContent,/No valid reading.*Warnings authorized/);
 nodes['schedule-interval'].value='60';nodes['schedule-threshold'].value='10';nodes['schedule-save'].listeners.click();await tick();assert.equal(calls.length,1);
 consent=true;nodes['schedule-save'].listeners.click();await tick();assert.equal(calls.at(-1).body.action,'configure');assert(!nodes['schedule-start'].disabled);
 nodes['schedule-start'].listeners.click();await tick();assert.equal(calls.at(-1).body.action,'arm');assert(!nodes['schedule-pause'].disabled);assert.match(nodes['schedule-result'].children[1].textContent,/LAST SAVED CHECK.*<timestamp>.*Threshold matched/);
 nodes['schedule-pause'].listeners.click();await tick();assert.equal(calls.at(-1).body.action,'pause');assert.match(nodes['schedule-status'].textContent,/Paused/);
 consent=false;nodes['schedule-start-notifications'].listeners.click();await tick();assert.equal(calls.at(-1).body.action,'pause');
 consent=true;nodes['schedule-start-notifications'].listeners.click();await tick();assert.equal(calls.at(-1).body.action,'arm_notifications');assert.match(nodes['schedule-status'].textContent,/warnings authorized/);assert.match(nodes['schedule-result'].children[2].textContent,/Warning saved/);assert(nodes['schedule-start-notifications'].disabled);
 nodes['schedule-pause'].listeners.click();await tick();
 nodes['schedule-delete'].listeners.click();await tick();assert.equal(calls.at(-1).body.action,'delete');assert(nodes['schedule-start'].disabled);
 console.log('PASS: scheduled storage controls, explicit consent and historical result labeling');
})().catch(e=>{console.error(e);process.exitCode=1;});
