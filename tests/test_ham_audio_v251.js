'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict');
const html=fs.readFileSync('openrf/static/index.html','utf8'), js=fs.readFileSync('openrf/static/ham-audio.js','utf8');
for(const id of ['input','duration','confirm','start','stop','discard','refresh','status','player']) assert(html.includes(`id="ham-audio-${id}"`));
assert(html.includes(`/static/ham-audio.js?v=${require("./release_version.cjs")}"`)); assert(js.includes('receive_only_confirmed:confirm.checked')); assert(js.includes('receive_inputs')); assert(!/getUserMedia|\.play\(|\/ptt|innerHTML/.test(js));
console.log('PASS external radio RX-only UI');
