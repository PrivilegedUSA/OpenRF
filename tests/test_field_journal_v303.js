'use strict';
const assert=require('node:assert/strict'), fs=require('node:fs'),vm=require('node:vm');
const html=fs.readFileSync('openrf/static/index.html','utf8');
assert(html.includes('data-page="field-journal"'));assert(html.includes('id="page-field-journal"'));
assert(require('../openrf/static/frontend-core.js').pageLifecycleEvents('field-journal').includes('openrf:field-journal-shown'));
class Element {
  constructor(){this.value='';this.children=[];this.listeners={};this.textContent='';this.hidden=false;this.disabled=false;}
  append(...nodes){this.children.push(...nodes);}
  replaceChildren(...nodes){this.children=nodes;}
  addEventListener(name,fn){this.listeners[name]=fn;}
  focus(){this.focused=true;}
  fire(name){return this.listeners[name]?.({preventDefault(){}});}
  set innerHTML(v){throw new Error('Unsafe HTML sink');}
}
const nodes=new Map(), get=id=>{if(!nodes.has(id))nodes.set(id,new Element());return nodes.get(id);};
const $=name=>get('journal-'+name);const doc=new Element(),win=new Element();win.confirm=()=>true;
const calls=[];let stored=[];let fail=false;
let gpsCalls=[], gpsResolve, gpsResult;
const snapCalls=[];win.OpenRFMapFeatureInfo={snap:(lon,lat)=>{snapCalls.push([lon,lat]);return true;}};
const requestJSON=(path,options)=>{gpsCalls.push({path,options});return gpsResult!==undefined?Promise.resolve(gpsResult):new Promise(resolve=>{gpsResolve=resolve;});};
const api=async (path,method,body)=>{
  calls.push({path,method,body});
  if(method==='GET')return {page:1,entries:stored,has_more:false};
  if(fail)throw new Error('Entry changed. Reload before editing or deleting.');
  if(path.endsWith('/delete')){stored=[];return {deleted:true};}
  const location = 'location' in body ? (body.location?.source==='gpsd'?gpsResult.journal_capture.snapshot:body.location) : (stored[0]?.location || null);
  const result={...body,location,id:1,revision:body.revision?body.revision+1:1,created_at_utc:'2026-01-01T00:00:00Z'};stored=[result];return {entry:result};
};
vm.runInNewContext(fs.readFileSync('openrf/static/field-journal.js','utf8'),{window:win,document:Object.assign(doc,{getElementById:get,createElement:()=>new Element()}),OpenRFCore:{jsonRequest:api,requestJSON},URLSearchParams,Date});
const settle=()=>new Promise(r=>setImmediate(r));
(async()=>{
  assert.equal(calls.length,0);doc.fire('openrf:field-journal-shown');await settle();assert.equal(calls.length,1);assert.equal(calls[0].method,'GET');
  $('title').value='<img src=x onerror=alert(1)>';$('note').value='<script>bad</script>';$('category').value='Radio';$('tags').value='a, b';$('note').fire('input');
  await $('form').fire('submit');assert.equal(calls[1].method,'POST');assert.equal(calls[1].body.note,'<script>bad</script>');
  const row=$('list').children[0];row.fire('click');assert.equal($('title').focused,true);assert.equal(row.children[0].textContent,'<img src=x onerror=alert(1)>');assert.equal(row.children[2].textContent,'<script>bad</script>');
  $('note').value='updated';$('note').fire('input');fail=true;await $('form').fire('submit');assert.equal($('note').value,'updated');assert.match($('status').textContent,/Entry changed/);
  fail=false;await $('form').fire('submit');assert.equal(stored[0].revision,2);assert.equal(stored[0].note,'updated');
  await $('delete').fire('click');assert.equal(stored.length,0);assert.equal($('delete').hidden,true);
  $('query').value='100% & test';$('filter-category').value='Radio';$('filter').fire('submit');await settle();assert.equal(new URLSearchParams(calls.at(-1).path.split('?')[1]).get('q'),'100% & test');
  $('sort').value='oldest';$('filter-tag').value='Café';$('sort').fire('change');await settle();
  let params=new URLSearchParams(calls.at(-1).path.split('?')[1]);assert.equal(params.get('sort'),'oldest');assert.equal(params.get('tag'),'Café');assert.equal(params.get('page'),'1');
  $('reset').fire('click');await settle();params=new URLSearchParams(calls.at(-1).path.split('?')[1]);assert.equal(params.get('sort'),'newest');assert.equal(params.get('q'),'');assert.equal(params.get('tag'),'');assert.equal(params.get('category'),'');
  // No implicit GPS on opening, editing, saving, filtering, or deleting.
  assert.equal(gpsCalls.length,0);
  $('title').value='location fixture';$('note').value='note';$('category').value='General';
  $('latitude').value='0';$('latitude').fire('input');$('longitude').value='-180';$('longitude').fire('input');
  const before=calls.length;await $('form').fire('submit');assert.equal(calls.length,before);
  $('manual').fire('click');assert.match($('location-status').textContent,/accuracy unknown/);assert.equal($('map').hidden,true);
  await $('form').fire('submit');assert.equal(stored[0].location.latitude,0);assert.equal(stored[0].location.longitude,-180);
  assert.equal($('map').hidden,false);$('map').fire('click');assert.deepEqual(snapCalls,[[-180,0]]);
  $('note').value='text only';await $('form').fire('submit');assert.equal(stored[0].location.latitude,0);assert.equal('location' in calls.at(-2).body,false);
  const snapshot={source:'gpsd',latitude:38,longitude:-120,accuracy_m:9,source_device:'fixture',fix_at_utc:new Date().toISOString(),captured_at_utc:new Date().toISOString(),fix_age_s:0};
  gpsResult={status:'fix',journal_capture:{snapshot:{...snapshot,fix_at_utc:'2020-01-01T00:00:00Z'},token:'stale'}};
  await $('gps').fire('click');assert.match($('location-status').textContent,/Previous location unchanged/);assert.match($('location-status').textContent,/Manual coordinates/);
  assert.equal(gpsCalls[0].options.headers['X-OpenRF-GNSS-Consent'],'field-journal');assert.equal(gpsCalls[0].path,'/api/navigation/gnss');
  gpsResult=undefined;const pending=$('gps').fire('click');assert.equal($('cancel-gps').hidden,false);$('cancel-gps').fire('click');
  gpsResolve({status:'fix',journal_capture:{snapshot,token:'late'}});await pending;assert.match($('location-status').textContent,/Manual coordinates/);
  gpsResult={status:'fix',journal_capture:{snapshot,token:'server-token'}};await $('gps').fire('click');assert.match($('location-status').textContent,/GPS snapshot/);assert.equal($('map').hidden,true);
  await $('form').fire('submit');assert.equal(calls.at(-2).body.location.token,'server-token');assert.equal(stored[0].location.source,'gpsd');
  $('location-clear').fire('click');await $('form').fire('submit');assert.equal(stored[0].location,null);assert.equal($('map').hidden,true);
  assert.equal(gpsCalls.length,3);
  assert.match(fs.readFileSync('openrf/static/app.css','utf8'),/\.journal-grid\{display:grid;grid-template-columns:minmax\(0,1fr\);/);
  console.log('PASS journal lazy loading, explicit writes, safe text, draft preservation, revision and deletion');
})().catch(e=>{console.error(e);process.exitCode=1;});
