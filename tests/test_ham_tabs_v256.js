'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const html=fs.readFileSync('openrf/static/index.html','utf8'),css=fs.readFileSync('openrf/static/app.css','utf8');
assert(!html.includes('class="emergency-tab-symbol"'));
assert(css.includes('#page-emergency .emergency-tabs>button:hover,#page-hardware .hardware-tabs>button:hover,#page-hamradio .ham-tabs>button:hover,#page-weather .weather-tabs>button:hover,#page-surveillance .surveillance-tabs>button:hover{background:#1b3a43;color:#e3fef6}'));
assert(css.includes('border:1px solid transparent'));assert(!css.includes('.hardware-tab:hover,#page-hardware .hardware-tab:focus-visible'));
const keys=['console','scan','audio','interfaces','aprs','channels','winlink','logbook','study'],nodes=new Map(),events={};
for(const k of keys){assert(html.includes('id="ham-tab-'+k+'"'));assert(html.includes('id="ham-panel-'+k+'"'));for(const id of ['ham-tab-'+k,'ham-panel-'+k])nodes.set(id,{id,hidden:false,attrs:{},events:{},setAttribute(k,v){this.attrs[k]=v;},addEventListener(k,v){this.events[k]=v;},focus(o){this.focusOptions=o;}});}
const context={window:{},document:{getElementById:id=>nodes.get(id),addEventListener:(k,v)=>events[k]=v,dispatchEvent:e=>{if(events[e.type])events[e.type](e);}},CustomEvent:class{constructor(type,opts){this.type=type;this.detail=opts.detail;}}};
vm.runInNewContext(fs.readFileSync('openrf/static/ham-tabs.js','utf8'),context);
const tabs=context.window.OpenRFHamTabs;assert.equal(tabs.current(),'console');nodes.get('ham-tab-scan').events.click();assert.equal(tabs.current(),'scan');assert(nodes.get('ham-panel-console').hidden);nodes.get('ham-tab-scan').events.keydown({key:'ArrowRight',preventDefault(){}});assert.equal(tabs.current(),'audio');assert.equal(nodes.get('ham-tab-audio').focusOptions.preventScroll,true);events['openrf:ham-copy-frequency']();assert.equal(tabs.current(),'console');
console.log('PASS shared icon-free tabs, selection, keyboard, and CHIRP navigation');
