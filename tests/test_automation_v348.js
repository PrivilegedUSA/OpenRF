'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
function node(){return {children:[],listeners:{},textContent:'',value:'',disabled:false,
  append(...els){this.children.push(...els);},replaceChildren(...els){this.children=els;},
  querySelectorAll(){return this.children.flatMap(c=>[...(c.type==='button'?[c]:[]),...c.querySelectorAll()]);},
  addEventListener(k,f){this.listeners[k]=f;}};}
const ids=['automation-rules-panel','automation-refresh','automation-name','automation-event','automation-message','automation-create','automation-list','automation-preview-event','automation-preview','automation-matches','automation-status','automation-threshold','automation-preview-value'];
const nodes=Object.fromEntries(ids.map(id=>[id,node()]));
const calls=[];let consent=false;let rule={id:1,name:'<img src=x>',event_type:'device.battery_low',message:'<b>Check power</b>',enabled:false,threshold_percent:20};
const context={document:{getElementById:id=>nodes[id],createElement:node},window:{confirm:()=>consent,prompt:()=> '15'},OpenRFCore:{jsonRequest:async(path,method,body)=>{
  calls.push({path,method,body});assert.equal(path,'/api/automation/rules');
  if(body?.action==='preview')return {execution:'preview_only',event:{evidence:'SIMULATED'},actions_executed:0,matches:rule.enabled&&body.value_percent<=rule.threshold_percent?[rule]:[],conditions:[{id:1,name:rule.name,state:body.value_percent===undefined?'unknown':body.value_percent<=rule.threshold_percent?'matched':'not_matched'}]};
  if(body?.action==='set_threshold')rule={...rule,enabled:false,threshold_percent:body.threshold_percent};
  if(body?.action==='set_enabled')rule={...rule,enabled:body.enabled};
  return {execution:'preview_only',event_types:[{id:'device.battery_low',label:'Battery low',percent_label:'Battery charge (%)'}],rules:[rule]};
}}};
vm.runInNewContext(fs.readFileSync('openrf/static/app-settings.js','utf8'),context);
(async()=>{
  assert.equal(calls.length,0);
  await nodes['automation-refresh'].listeners.click();
  assert.equal(calls.length,1);assert.equal(calls[0].method,'GET');
  assert.equal(nodes['automation-list'].children[0].children[0].textContent,rule.name);
  nodes['automation-name'].value='New';nodes['automation-event'].value='device.battery_low';nodes['automation-message'].value='Warning';nodes['automation-threshold'].value='20';
  nodes['automation-create'].listeners.click();assert.equal(calls.length,1);
  consent=true;nodes['automation-create'].listeners.click();await new Promise(setImmediate);
  assert.equal(calls[1].body.action,'create');assert.equal(calls[1].body.confirmed,true);assert.equal(calls[1].body.enabled,undefined);assert.equal(calls[1].body.threshold_percent,20);
  nodes['automation-list'].querySelectorAll()[0].listeners.click();await new Promise(setImmediate);
  assert.equal(calls[2].body.action,'set_enabled');assert.equal(calls[2].body.enabled,true);
  nodes['automation-preview-event'].value='device.battery_low';nodes['automation-preview-value'].value='20';await nodes['automation-preview'].listeners.click();
  assert.equal(nodes['automation-matches'].children[0].textContent,`${rule.name}: ${rule.message}`);
  assert.match(nodes['automation-status'].textContent,/SIMULATED: 1 matching rule.*No actions executed/);
  assert.equal(calls[3].body.value_percent,20);
  nodes['automation-preview-value'].value='';await nodes['automation-preview'].listeners.click();
  assert.equal(calls[4].body.value_percent,undefined);
  assert.match(nodes['automation-matches'].children[0].textContent,/Condition unknown/);
  nodes['automation-list'].querySelectorAll()[2].listeners.click();await new Promise(setImmediate);
  assert.equal(calls[5].body.action,'set_threshold');assert.equal(calls[5].body.threshold_percent,15);
  assert.equal(rule.enabled,false);
  console.log('PASS typed preview and threshold editing');
})().catch(e=>{console.error(e);process.exitCode=1;});
