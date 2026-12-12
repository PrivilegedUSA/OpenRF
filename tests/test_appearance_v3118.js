'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync('openrf/static/appearance.js','utf8');
const css=fs.readFileSync('openrf/static/appearance-colors.css','utf8');
const html=fs.readFileSync('openrf/static/index.html','utf8');
for(const theme of ['classic','daylight','contrast','night-vision'])assert(html.includes(`value="${theme}"`));
for(const theme of ['daylight','contrast','night-vision'])assert(css.includes(`:root[data-openrf-theme="${theme}"]`));
assert(!css.includes('data-openrf-theme="classic"'));
function fixture(initial,blocked=false){
  let saved=initial,callback,attr=null,reads=0,writes=0;
  const select={value:'',addEventListener(type,fn){assert.equal(type,'change');callback=fn;}};
  const status={textContent:''};
  const doc={documentElement:{setAttribute(key,value){assert.equal(key,'data-openrf-theme');attr=value;},removeAttribute(key){assert.equal(key,'data-openrf-theme');attr=null;}},getElementById(id){return {'appearance-theme':select,'appearance-status':status}[id];}};
  const context={document:doc,window:{},OpenRFCore:{preferences:{read(_,scope,key){assert.equal(scope,'local');assert.equal(key,'openrf.appearance.v1');reads++;if(blocked)throw Error('blocked');return saved;},write(_,scope,key,val){assert.equal(scope,'local');assert.equal(key,'openrf.appearance.v1');writes++;if(blocked)throw Error('blocked');saved=val;}}}};
  vm.runInNewContext(source,context);
  return {get attr(){return attr;},get value(){return select.value;},get saved(){return saved;},get reads(){return reads;},get writes(){return writes;},get status(){return status.textContent;},change(value){select.value=value;callback();}};
}
let f=fixture(null);assert.equal(f.attr,null);assert.equal(f.value,'classic');assert.equal(f.writes,0);
for(const t of ['daylight','contrast','night-vision']){f.change(t);assert.equal(f.attr,t);assert.equal(f.saved,t);assert.equal(fixture(f.saved).attr,t);}
f.change('classic');assert.equal(f.attr,null);assert.equal(f.saved,'classic');
for(const bad of ['__proto__','constructor','unknown','',{},null,123]){const x=fixture(bad);assert.equal(x.attr,null);assert.equal(x.value,'classic');assert.equal(x.writes,0);}
f.change('unknown');assert.equal(f.attr,null);assert.equal(f.saved,'classic');
f=fixture('daylight',true);assert.equal(f.attr,null);f.change('contrast');assert.equal(f.attr,'contrast');assert.match(f.status,/session only/);
assert.doesNotMatch(source,/fetch\(|localStorage\.|matchMedia\(|setInterval\(/);
console.log('PASS opt-in appearance selection, Classic reset, persistence, invalid preferences, storage failure and no automatic actions');
