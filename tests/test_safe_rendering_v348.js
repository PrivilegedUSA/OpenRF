'use strict';
const assert = require('node:assert/strict');
const core = require('../openrf/static/frontend-core.js');
const fs = require('node:fs');
const vm = require('node:vm');
const attack = '<img src=x onerror="alert(1)"> & \'"';
assert.equal(core.html`<p>${attack}</p>`, `<p>${core.escapeHTML(attack)}</p>`);
assert.equal(core.html`<input value="${attack}">`, `<input value="${core.escapeHTML(attack)}">`);
assert.equal(core.html`<p>${null}${undefined}${0}</p>`, '<p>0</p>');
const elements = new Map();
const $ = id => {if(!elements.has(id)) elements.set(id,{}); return elements.get(id);};
const state = {readiness:{checklist:[{label:attack,status:'ready',explanation:attack,next_step:attack}],summary:{usb_serial_ports_visible:0}},hardwareManager:{entries:[{title:attack,state:'ready',evidence:attack,next_step:attack}],summary:{},expansion:{kind:"OPENRF_EXPANSION_DRIVER_INVENTORY",schema_version:1,metadata_only:true,hardware_probed:false,control_authorized:false,entries:[{title:attack,state:attack,evidence:attack,requirements:attack,implemented:true,hardware_verified:false,control_authorized:false}]}}};
const context = vm.createContext({OpenRFCore:core,$,state,stamp:()=>'',escapeHTML:core.escapeHTML});
const src = fs.readFileSync('openrf/static/hardware-workspace.mjs','utf8').replace(/^export \{.*$/m,'');
vm.runInContext(src+'\nrenderHardwareReadiness(); renderHardwareManager();',context);
for(const id of ['hardware-readiness-items','hardware-manager-entries','expansion-driver-entries']){
  assert(!$(id).innerHTML.includes('<img'));
  assert($(id).innerHTML.includes(core.escapeHTML(attack)));
}
// Verify waypoint selector constructs actual DOM values rather than HTML.
const opts = [];
const selector = {value:'',replaceChildren(...children){opts.push(...children);}};
const c = vm.createContext({$:()=>selector,state:{sessions:[{id:attack,name:attack,status:'ACTIVE'}]},document:{createElement:tag=>({tag})}});
let waypoint = fs.readFileSync('openrf/static/waypoint-workspace.mjs','utf8');
waypoint=waypoint.slice(0,waypoint.indexOf('function renderWaypointSelection()'));
vm.runInContext(waypoint+'\nfunction renderWaypointSelection(){}\nrenderWaypoints();',c);
assert.equal(opts[1].value,attack); assert(opts[1].textContent.includes(attack)); assert.equal(opts[1].tag,'option');
// Count-based tripwire only: new direct markup sinks require a documented review.
const limits = {'application-shell-workspace.mjs':1,'destination-map-workspace.mjs':3,'emergency-tabs.js':1,'events-guidance.mjs':1,'field-breadcrumbs.js':2,'hardware-workspace.mjs':10,'history-workspace.mjs':5,'investigations-workspace.mjs':4,'map-location-workspace.mjs':1,'navigation-follow-workspace.mjs':3,'offline-trails.js':2,'reticulum-tabs.js':5,'road-planning-workspace.mjs':1,'scan-capture-workspace.mjs':2,'surveillance.js':4,'survey-workspace.mjs':7,'waypoint-workspace.mjs':1,'wireless-results.mjs':2,'vector-map-renderer.mjs':2};
for (const file of fs.readdirSync('openrf/static').filter(f=>/\.m?js$/.test(f))) {
  const content = fs.readFileSync('openrf/static/'+file,'utf8');
  const sinks = [...content.matchAll(/\.innerHTML\s*(?:\+?=)|\.insertAdjacentHTML\s*\(|\.outerHTML\s*=|\.setHTML\s*\(/g)].length;
  if (file === 'navigation-runtime.js') {
    const sourceSinks = fs.readdirSync('openrf/static').filter(f=>f.endsWith('.mjs')).reduce((n,f)=>n+[...fs.readFileSync('openrf/static/'+f,'utf8').matchAll(/\.innerHTML\s*(?:\+?=)|\.insertAdjacentHTML\s*\(|\.outerHTML\s*=|\.setHTML\s*\(/g)].length,0);
    assert.equal(sinks,sourceSinks,'Generated runtime must match reviewed source sinks');
    continue;
  }
  assert(sinks <= (limits[file] || 0), `Review new markup sinks in ${file}`);
}
console.log('Safe rendering regressions passed');
