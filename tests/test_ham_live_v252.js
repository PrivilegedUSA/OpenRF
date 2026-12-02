'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict');
const html=fs.readFileSync('openrf/static/index.html','utf8'),js=fs.readFileSync('openrf/static/ham-live.js','utf8');
for(const id of ['ham-live-input','ham-live-confirm','ham-live-start','ham-live-stop','ham-live-status','ham-mic-start','ham-mic-stop','ham-mic-level','ham-ptt-rehearse','ham-ptt-status'])assert(html.includes(`id="${id}"`));
assert(html.includes('SIMULATION · TX LOCKED'));assert(js.includes('pointercancel'));assert(js.includes('30000'));assert(js.includes('visibilitychange'));assert(js.includes('connect(analyser)'));assert(!js.includes('analyser.connect'));assert(!js.includes('MediaRecorder'));assert(!js.includes('/api/radio/ptt'));console.log('PASS live RX and local PTT rehearsal UI wiring');
