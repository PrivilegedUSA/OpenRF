'use strict';
const fs = require('node:fs');
const path = require('node:path');
const base = path.resolve(__dirname,'../openrf/static');
module.exports = function workspaceSource() {
  const app = fs.readFileSync(path.join(base,'app.js'),'utf8');
  return app.replace(/^\/\/ Workspace declarations: ([a-z-]+\.mjs)\n/gm,(_,file)=>{
    const src=fs.readFileSync(path.join(base,file),'utf8');
    if (!src.startsWith("'use strict';\n")) throw Error('Invalid workspace source '+file);
    const end=src.indexOf('\n// Workspace exports;');
    if(end<0) throw Error('Missing workspace export boundary '+file);
    return src.slice("'use strict';\n".length,end);
  }).replace(/^\/\/ Workspace function: ([a-z-]+\.mjs)#([a-zA-Z_$][\w$]*)$/gm,(_,file,name)=>{
    const src=fs.readFileSync(path.join(base,file),'utf8');
    const start='// Source function: '+name+'\n';
    const offset=src.indexOf(start);
    if(offset<0) throw Error('Missing native function '+name);
    const from=offset+start.length;
    const end=src.indexOf('\n// Source function: ',from);
    const stop=end<0?src.indexOf('\n\nexport {',from):end;
    if(stop<0) throw Error('Invalid native function '+name);
    return src.slice(from,stop);
  }).replace(/^\/\/ Workspace events: ([a-z-]+\.mjs)#([\w$]+)\n\2\(\);\n/gm,(_,file,name)=>{
    const src=file==='event-bindings.mjs'?require('./event_module_fixture.cjs').sourceForHashes():fs.readFileSync(path.join(base,file),'utf8');
    const marker='// Event source start: '+name+'\n';
    const offset=src.indexOf(marker);
    const end=src.indexOf('// Event source end: '+name,offset+marker.length);
    if(offset<0||end<0)throw Error('Missing event source '+name);
    return src.slice(offset+marker.length,end);
  });
};
