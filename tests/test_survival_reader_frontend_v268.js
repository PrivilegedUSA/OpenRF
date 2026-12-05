'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const source=fs.readFileSync('openrf/static/survival-library.js','utf8');
// Execute the actual reader-control functions against a tiny DOM fixture.
const start=source.indexOf('  let activeReader=null');
const end=source.indexOf('  async function load(){');
assert(start>0&&end>start);
const nodes=new Map();
const $=id=>{if(!nodes.has(id))nodes.set(id,{attrs:{},textContent:'',replaceChildren(){},setAttribute(k,v){this.attrs[k]=v;},hasAttribute(k){return k in this.attrs;},removeAttribute(k){delete this.attrs[k];}});return nodes.get(id);};
const context={$,URL,window:{location:{port:'8765'}},busy:false,readerTimer:null,clearTimeout(){},setTimeout(){},load(){}};
vm.createContext(context);vm.runInContext(source.slice(start,end),context);
const reader={state:'running',session:'one',archive:'wiki.zim',url:'http://127.0.0.1:1234/'};
context.renderReader(reader);assert.equal($('frame').attrs.src,reader.url);
context.renderReader({...reader,access:'unauthenticated_loopback'});assert.match($('reader-state').textContent,/not password-protected/);
context.navigateReader('/content/wiki/A/Test');assert.equal($('frame').attrs.src,reader.url+'content/wiki/A/Test');
context.renderReader(reader);assert.equal($('frame').attrs.src,reader.url+'content/wiki/A/Test','status poll must not reset article');
assert.throws(()=>context.navigateReader('https://evil.example'),/External/);
context.renderReader({...reader,session:'two'});assert.equal($('frame').attrs.src,reader.url,'new reader session resets location');
context.renderReader({state:'stopped'});assert.equal($('frame').hidden,true);assert.equal($('frame').attrs.src,undefined);
for(const url of ['http://127.0.0.1:8765/','http://127.0.0.1:99999/','http://127.0.0.1:80/','https://evil.example/']){
  context.renderReader({...reader,url});assert.equal($('frame').hidden,true);assert.equal($('frame').attrs.src,undefined);
}
context.renderReader(reader);assert.equal($('frame').attrs.src,reader.url);
context.renderReader({...reader,enabled:false,error:'Disabled by policy'});assert.equal($('frame').hidden,true);assert.equal($('reader-state').textContent,'Disabled by policy');
const html=fs.readFileSync('openrf/static/index.html','utf8');
for(const id of ['article-form','article-query','article-results','saved-panel','history-enabled','history-clear','reader-favorite'])assert(html.includes(`id="survival-library-${id}"`));
console.log('PASS Survival Library reader session, navigation, polling and controls');
