'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync('openrf/static/survival-library.js','utf8');
const nodes=new Map(),$=id=>{if(!nodes.has(id))nodes.set(id,{children:[],value:'',events:{},replaceChildren(){this.children=[];},append(...items){this.children.push(...items);},addEventListener(event,fn){this.events[event]=fn;}});return nodes.get(id);};
let saved=null,download=null;
const context={$,document:{createElement:tag=>({tag,children:[],append(...items){this.children.push(...items);},click(){download=this.download;}})},makeButton:(label,click)=>({textContent:label,click}),load(){},clearTimeout(){},setTimeout(){},Blob:class{constructor(parts){this.content=parts.join('');}},URL:{createObjectURL(blob){saved=blob.content;return 'blob:fixture';},revokeObjectURL(){} }};
vm.createContext(context);vm.runInContext(source.slice(source.indexOf('  // Temporary read-only sharing'),source.indexOf("  document.addEventListener('openrf:emergency-shown',browseDownloads)")),context);
const pem='-----BEGIN CERTIFICATE-----\nQUJD\n-----END CERTIFICATE-----\n',pin=Array(32).fill('AA').join(':');
const profile={format:'openrf-companion-base',version:1,origin:'https://127.0.0.1:12345/',certificate_sha256:pin,certificate_pem:pem};
const state={state:'running',mode:'pairing',transport:'https',url:profile.origin,certificate_sha256:pin,certificate_public_pem:pem,certificate_persistent:true,remaining_seconds:60,pairing:{session_id:'session-secret-fixture',participants:[],invitation:{code:'private-invite-fixture',name:'Guest',remaining_seconds:60}}};
const button=()=>$('share-board-status').children.find(x=>x.textContent==='Download Companion connection profile');
context.renderShare({...state,companion_profile:{...profile,key:'private-key-fixture',invitation:state.pairing.invitation}});
assert.ok(button());button().click();assert.equal(download,'OpenRF-Companion-base.json');assert.deepEqual(JSON.parse(saved),profile);assert.ok(!saved.includes('private-'));assert.ok(!saved.includes('session-secret'));
for(const bad of [{...profile,origin:'https://evil.invalid/'},{...profile,certificate_sha256:'BB'},{...profile,certificate_pem:pem+'PRIVATE KEY'},{...profile,version:2},null]){
  context.renderShare({...state,companion_profile:bad});assert.ok(!button());
}
context.renderShare({state:'stopped'});assert.ok(!button());
console.log('PASS H2 public-only companion profile export, invalid descriptor guard and stopped-state removal');
