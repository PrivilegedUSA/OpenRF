'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const os=require('node:os');
const path=require('node:path');
const {credentialsFor,REALM}=require('../tools/openrf-electron/local-auth');
const home=fs.mkdtempSync(path.join(os.tmpdir(),'openrf-auth-'));
try {
  const local='http://127.0.0.1:8765/';
  const auth={scheme:'basic',realm:REALM,host:'127.0.0.1',port:8765,isProxy:false};
  const file=path.join(home,'.local/share/openrf/runtime/admin-8765.token');
  fs.mkdirSync(path.dirname(file),{recursive:true,mode:0o700});
  const password='a'.repeat(43);
  fs.writeFileSync(file,password+'\n',{mode:0o600});
  assert.deepEqual(credentialsFor({url:local},auth,local,home),{username:'openrf',password});
  for(const details of [{url:'https://example.com/'},{url:'http://127.0.0.1:9999/'},{url:'http://localhost:8765/'}])assert.equal(credentialsFor(details,auth,local,home),null);
  for(const change of [{isProxy:true},{realm:'other'},{host:'localhost'},{port:8766},{scheme:'digest'}])assert.equal(credentialsFor({url:local},{...auth,...change},local,home),null);
  fs.chmodSync(file,0o644);assert.equal(credentialsFor({url:local},auth,local,home),null);
  fs.unlinkSync(file);fs.symlinkSync('/etc/passwd',file);assert.equal(credentialsFor({url:local},auth,local,home),null);
  assert(require('../tools/openrf-electron/package.json').build.files.includes('local-auth.js'));
  console.log('PASS local credential challenge and packaging guards');
}finally{fs.rmSync(home,{recursive:true,force:true});}
