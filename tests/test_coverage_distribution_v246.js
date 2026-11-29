const assert=require('node:assert/strict');
const {downloadable,plan}=require('../openrf/static/coverage-downloads.js');
const offer={sha256:'a'.repeat(64),download_sha256:'b'.repeat(64),compression:'gzip',bytes:100,download_bytes:50};
const rows=[{state:'06',status:'missing',region:'West',offer,original_bytes:0}];
assert.equal(downloadable(rows,'nation',[]).length,1);
assert.equal(plan(rows,'nation',[]).transferEstimate,50);
assert.equal(plan(rows,'nation',[]).installedEstimate,100);
assert.equal(downloadable([{...rows[0],offer:{...offer,download_sha256:'bad'}}],'nation',[]).length,0);
console.log('Compressed coverage selection checks passed');
