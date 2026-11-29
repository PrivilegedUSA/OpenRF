const assert=require('node:assert/strict');
const {storageEstimate,updatable}=require('../openrf/static/coverage-downloads.js');
const rows=[{state:'06',can_update:true,offer:{bytes:100,download_bytes:50,compression:'gzip'}},{state:'32',can_update:true,offer:{bytes:200,download_bytes:200}},{state:'04',can_update:false,offer:{bytes:999,download_bytes:999}}];
assert.equal(storageEstimate(updatable(rows,'nation',[])),350);
assert.equal(storageEstimate([]),0);
assert.equal(updatable(rows,'state',['06']).length,1);
console.log('Persistent queue planning checks passed');
