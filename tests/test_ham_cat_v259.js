'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict');
const html=fs.readFileSync('openrf/static/index.html','utf8'),js=fs.readFileSync('openrf/static/ham-cat.js','utf8');
for(const id of ['inspect','readiness','confirm','read','status','result'])assert(html.includes(`id="ham-cat-${id}"`));
assert(html.includes('id="ham-cat-read" disabled'));
assert(js.includes("'/api/radio/cat/snapshot'"));
assert(js.includes('confirm_receive_only:true'));
assert(!/innerHTML|\/api\/radio\/cat\/set|\/api\/radio\/ptt/.test(js));
console.log('PASS CAT snapshot UI wiring');
