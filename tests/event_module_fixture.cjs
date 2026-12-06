'use strict';
// Exercise the real versioned module graph, not concatenated executable copies.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const version = require('./release_version.cjs');
const base = path.resolve(__dirname, '../openrf/static');
const read = name => fs.readFileSync(path.join(base, name), 'utf8');
const facade = 'event-bindings.mjs';
const eventFiles = [...read(facade).matchAll(/from '\.\/(events-[a-z-]+\.mjs)\?v=([\d.]+)'/g)].map(m => {
  assert.equal(m[2], version); return m[1];
});
assert.equal(new Set(eventFiles).size, eventFiles.length);
function sourceForHashes(){ return eventFiles.map(read).join('\n'); }
async function loadEvents(context){
  const modules = new Map();
  function load(name){
    if(!modules.has(name)) modules.set(name, new vm.SourceTextModule(read(name), {context, identifier:name}));
    return modules.get(name);
  }
  const root = load(facade);
  await root.link(specifier => {
    const m = /^\.\/(events-[a-z-]+\.mjs)\?v=([\d.]+)$/.exec(specifier);
    assert(m && m[2]===version && eventFiles.includes(m[1]), specifier);
    return load(m[1]);
  });
  await root.evaluate();
  const seen = new Set();
  for (const name of eventFiles) {
    const module = modules.get(name);
    assert(module, 'Unloaded event module: '+name);
    for (const [binding, fn] of Object.entries(module.namespace)) {
      assert.equal(typeof fn, 'function', binding);
      assert(!seen.has(binding), 'Duplicate event binding: '+binding);
      assert.equal(root.namespace[binding], fn, binding);
      seen.add(binding);
    }
  }
  assert.equal(seen.size, 67);
  assert.equal(Object.keys(root.namespace).length, seen.size);
  return root;
}
module.exports = {eventFiles, sourceForHashes, loadEvents};
