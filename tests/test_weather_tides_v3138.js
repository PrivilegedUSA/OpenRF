'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs');
const {curve}=require('../openrf/static/weather-tides.js');
const rows=Array.from({length:24},(_,i)=>[`2027-01-01 ${String(i).padStart(2,'0')}:00`,i-12,null]);
assert.equal(curve(rows).min,-12);assert.equal(curve(rows).max,11);assert.equal(curve(rows).points.split(' ').length,24);assert.equal(curve(rows.slice(1)),null);assert.equal(curve(rows.map((r,i)=>i===8?[r[0],NaN]:r)),null);
const html=fs.readFileSync('openrf/static/index.html','utf8');for(const id of ['weather-tab-tides','weather-panel-tides','weather-tides-confirm','tide-map-visible'])assert(html.includes(`id="${id}"`));
assert(fs.readFileSync('openrf/static/navigation-runtime.js','utf8').includes('OpenRFTideMap?.vector'));
console.log('PASS tide curve and workspace integration');
