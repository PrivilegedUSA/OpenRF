'use strict';
const fs=require('node:fs');
const assert=require('node:assert/strict');
const vm=require('node:vm');
const root='openrf/static/';
const app=fs.readFileSync(root+'app.js','utf8');
const html=fs.readFileSync(root+'index.html','utf8');
const modules=[...app.matchAll(/^\/\/ Workspace declarations: ([a-z-]+\.mjs)$/gm)].map(m=>m[1]);
assert.equal(modules.length,9);
assert.equal(new Set(modules).size,modules.length);
const bridge=fs.readFileSync(root+'navigation-workspaces.mjs','utf8');
assert(html.indexOf('/static/navigation-workspaces.mjs?')<html.indexOf('/static/app.js?'));
for(const name of modules){
  assert(bridge.includes('./'+name+'?'));
  assert(!html.includes('/static/'+name+'?'));
  assert(fs.readFileSync(root+name,'utf8').includes('export {'));
}
// Actual inert ES-module evaluation and global compatibility are exercised in test_native_workspaces.js.
assert(require('./workspace_source.cjs')().includes('function renderDiscoveries('));
console.log('PASS inert workspace declarations, actual script ordering and source boundaries');
