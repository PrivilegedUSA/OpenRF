'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync('openrf/static/vector-map-renderer.mjs', 'utf8');
const start = source.indexOf('function vectorMapRequest(url)');
const end = source.indexOf('function startMap()', start);
assert(start >= 0 && end > start);
const origin = 'http://127.0.0.1:12345';
const ctx = {URL, window: {location: {origin}}};
vm.runInNewContext(source.slice(start, end), ctx);
for (const path of ['/api/vector/styles/dark.json?offline=1', '/api/vector/tiles/8/42/97.pbf', '/api/vector/fonts/Noto%20Sans%20Regular/0-255.pbf']) {
  // A blob worker cannot resolve the original root-relative request.
  assert.throws(() => new URL(path, `blob:${origin}/worker-id`), TypeError);
  const result = ctx.vectorMapRequest(path);
  assert.equal(result.url, origin + path);
  assert.deepEqual(Object.keys(result), ['url']);
  assert.equal(new URL(result.url, `blob:${origin}/worker-id`).origin, origin);
}
for (const path of ['https://tiles.openfreemap.org/planet', 'https://basemap.nationalmap.gov/tile/1/2/3', '/static/map.json', '//example.invalid/api/vector/tiles/1/2/3.pbf', 'blob:http://127.0.0.1:12345/id']) {
  const result = ctx.vectorMapRequest(path);
  assert.equal(result.url, path);
  assert.deepEqual(Object.keys(result), ['url']);
}
assert.match(source, /new maplibregl\.Map\(\{[^\n]*transformRequest:vectorMapRequest/);
console.log('PASS: absolute same-origin vector URLs work from blob workers; external requests unchanged');
