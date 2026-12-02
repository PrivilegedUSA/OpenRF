'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs');
const html=fs.readFileSync('openrf/static/index.html','utf8'),js=fs.readFileSync('openrf/static/ham-aprs.js','utf8');
for(const id of ['tab-aprs','panel-aprs','aprs-start','aprs-stop','aprs-confirm','aprs-results','aprs-import','aprs-call','aprs-filter'])assert(html.includes(`id="ham-${id}"`));
assert(html.includes('RX ONLY · TX LOCKED'));assert(js.includes('textContent'));assert(!js.includes('innerHTML'));assert(!js.includes("action('/send'"));assert(js.includes('HISTORICAL IMPORT'));assert(js.includes('RF UNVERIFIED'));
console.log('PASS APRS tab and receive-only rendering contracts');
