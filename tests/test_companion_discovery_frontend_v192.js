'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync('openrf/static/survival-library.js','utf8');
const nodes=new Map(),$=id=>{if(!nodes.has(id))nodes.set(id,{children:[],value:'',events:{},replaceChildren(){this.children=[];},append(...items){this.children.push(...items);},addEventListener(event,fn){this.events[event]=fn;}});return nodes.get(id);};
let consent=false,calls=[],ownerState;
const state=discovery=>({state:'running',mode:'pairing',transport:'https',url:'https://127.0.0.1:12345/',remaining_seconds:60,pairing:{session_id:'fixture',participants:[],discovery}});
const info=(state)=>({state,scope:'remembered_ipv4',udp_port:43432});
ownerState=state(info('disabled'));
const context={$,document:{createElement:tag=>({tag,children:[],append(...items){this.children.push(...items);}})},makeButton:(label,click)=>({textContent:label,click}),load(){},api:async(path,body)=>{calls.push([path,body]);return ownerState;},confirm:()=>consent,clearTimeout(){},setTimeout(){}};
vm.createContext(context);vm.runInContext(source.slice(source.indexOf('  // Temporary read-only sharing'),source.indexOf("  document.addEventListener('openrf:emergency-shown',browseDownloads)")),context);
const button=label=>$('share-board-status').children.find(x=>x.textContent===label);
const flush=()=>new Promise(r=>setImmediate(r));
(async()=>{
  context.renderShare(ownerState);
  button('Enable Companion discovery').click();await flush();assert.equal(calls.length,0);
  consent=true;ownerState=state(info('running'));
  button('Enable Companion discovery').click();await flush();
  assert.equal(calls.length,1);assert.equal(calls[0][0],'/sharing/moderate');
  assert.equal(calls[0][1].confirm,true);assert.equal(calls[0][1].session_id,'fixture');
  assert.equal(calls[0][1].action,'pair_discovery');assert.equal(calls[0][1].value,true);
  assert.ok(button('Disable Companion discovery'));
  ownerState=state(info('disabled'));
  button('Disable Companion discovery').click();await flush();assert.equal(calls.at(-1)[1].value,false);
  for(const invalid of [null,info('stopping'),{state:'running',scope:'wrong',udp_port:43432}]){
    context.renderShare(state(invalid));assert.ok(!button('Enable Companion discovery'));assert.ok(!button('Disable Companion discovery'));
  }
  context.renderShare({state:'stopped'});assert.ok(!button('Enable Companion discovery'));
  console.log('PASS H3 owner discovery controls require consent and current pairing state');
})().catch(e=>{console.error(e);process.exitCode=1;});
