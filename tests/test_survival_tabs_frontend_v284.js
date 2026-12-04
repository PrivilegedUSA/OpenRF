'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const html=fs.readFileSync('openrf/static/index.html','utf8');
const script=fs.readFileSync('openrf/static/survival-tabs.js','utf8');
const keys=['assistant','library','downloads','settings'];
const node=()=>({events:{},attrs:{},hidden:false,addEventListener(e,fn){this.events[e]=fn},setAttribute(k,v){this.attrs[k]=v},focus(){this.focused=true},scrollIntoView(){this.scrolled=true}});
const tabs=keys.map(k=>({...node(),dataset:{survivalTab:k}})),panels=keys.map(()=>node());
const target=node(),root={...node(),querySelectorAll:()=>tabs,getClientRects:()=>[{}],scrollIntoView(opts){this.scrollOptions=opts;this.scrolls=(this.scrolls||0)+1}};
const lookup={'survival-library-panel':root,'survival-ai-model-manager':target};keys.forEach((k,i)=>lookup['survival-view-'+k]=panels[i]);
const docEvents={};let scrolls=0,remembered;
const window={scrollTo(){scrolls++},OpenRFWorkspaceTabs:{remember(scope,k){remembered=k},restore:()=>null}};
const document={getElementById:id=>lookup[id],addEventListener:(e,fn)=>docEvents[e]=fn};
vm.runInNewContext(script,{window,document});
assert.equal(window.OpenRFSurvivalTabs.current(),'assistant');assert.deepEqual(panels.map(n=>n.hidden),[false,true,true,true]);
tabs[2].events.click();assert.equal(remembered,'downloads');assert.equal(scrolls,0);assert.equal(root.scrolls,1);assert.equal(root.scrollOptions.block,'start');
tabs[2].events.keydown({key:'ArrowRight',preventDefault(){}});assert.equal(remembered,'settings');assert(tabs[3].focused);
window.OpenRFSurvivalTabs.open('assistant');root.events.click({target:{closest:s=>s==='[data-survival-open]'?{dataset:{survivalOpen:'settings',survivalTarget:'survival-ai-model-manager'}}:null}});assert(target.scrolled);assert.equal(remembered,'settings');
docEvents['openrf:survival-source-open']();assert.equal(remembered,'library');assert(!panels[1].hidden);
for(const k of keys){assert(html.includes(`id="survival-view-${k}"`));assert(html.includes(`aria-controls="survival-view-${k}"`));}
const library=html.slice(html.indexOf('id="survival-view-library"'),html.indexOf('id="survival-view-downloads"'));
// aria-controls appears before the panels; find exact id attribute and check original IDs.
assert(library.includes('id="survival-library-index-panel"'));assert(library.indexOf('id="survival-library-index-panel"')<library.indexOf('id="survival-library-saved-panel"'));
assert(library.indexOf('id="survival-library-index-panel"')<library.indexOf('id="survival-library-documents"'));
root.events.click({target:{closest:s=>s==='[data-survival-top]'?{}:null}});assert.equal(scrolls,0);assert(tabs[1].focused);assert(library.indexOf('Configure library storage')>library.indexOf('id="survival-library-index-panel"'));const downloads=html.slice(html.indexOf('id="survival-view-downloads"'),html.indexOf('id="survival-view-settings"'));assert(downloads.indexOf('Configure download storage')>downloads.indexOf('id="survival-library-downloads-panel"'));
console.log('PASS Survival Library four-view navigation, keyboard, shortcut and source reveal');
