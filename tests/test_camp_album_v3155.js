'use strict';
const assert=require('node:assert/strict'), A=require('../openrf/static/camp-album.js');
assert.deepEqual(A.photoSize(4000,3000),[1600,1200]);assert.deepEqual(A.photoSize(600,800),[600,800]);assert.deepEqual(A.photoSize(1,24000000),[1,1600]);
for(const [w,h] of [[0,12],[-1,1],[1.5,5],[100000,100000],[Infinity,5]])assert.throws(()=>A.photoSize(w,h));
assert.equal(A.photoType([255,216,255]),'image/jpeg');assert.equal(A.photoType([137,80,78,71,13,10,26,10]),'image/png');assert.equal(A.photoType([137,80,78]),'');assert.equal(A.photoType([60,115,118,103]),'');
const p={format:'OpenRF-camp-photos-1',name:'Camp',photos:['/9j/AA==']};assert.deepEqual(A.albumData(JSON.stringify(p)),{name:'Camp',photos:p.photos});
for(const x of [{...p,format:'other'},{...p,name:'a'.repeat(81)},{...p,photos:Array(25).fill('AAAA')},{...p,photos:['data:image/svg+xml,abc']},{...p,photos:['AAA']},{...p,photos:['A=A=']},{...p,photos:[null]},{...p,photos:['A'.repeat(1400000)]}])assert.throws(()=>A.albumData(JSON.stringify(x)));
assert.equal(A.nextIndex(0,0,1),-1);assert.equal(A.nextIndex(3,2,1),0);assert.equal(A.nextIndex(3,0,-1),2);assert.equal(A.nextIndex(3,0,1),1);
console.log('PASS camp album input, quota, geometry, metadata-format and slideshow index checks');
