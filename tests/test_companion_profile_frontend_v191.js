'use strict';
const assert=require('node:assert/strict'),owner=require('./community_owner.cjs');
const pem='-----BEGIN CERTIFICATE-----\nQUJD\n-----END CERTIFICATE-----\n',pin=Array(32).fill('AA').join(':');
const profile={format:'openrf-companion-base',version:1,origin:'https://127.0.0.1:12345/',certificate_sha256:pin,certificate_pem:pem};
const state={state:'running',mode:'pairing',transport:'https',url:profile.origin,certificate_sha256:pin,certificate_public_pem:pem,certificate_persistent:true,remaining_seconds:60,pairing:{session_id:'session-secret-fixture',participants:[],invitation:{code:'private-invite-fixture',name:'Guest',remaining_seconds:60}}};
(async()=>{
  const t=owner({...state,companion_profile:{...profile,key:'private-key-fixture',invitation:state.pairing.invitation}});
  const label='Download Companion connection profile';
  await t.show();
  await t.click(label);
  const [download,saved]=t.downloads[0];
  assert.equal(download,'OpenRF-Companion-base.json');assert.deepEqual(JSON.parse(saved),profile);
  assert.ok(!saved.includes('private-'));assert.ok(!saved.includes('session-secret'));
  for(const bad of [{...profile,origin:'https://evil.invalid/'},{...profile,certificate_sha256:'BB'},{...profile,certificate_pem:pem+'PRIVATE KEY'},{...profile,version:2},null]){
    await t.render({...state,companion_profile:bad});assert.ok(!t.find(label));
  }
  await t.render({state:'stopped'});assert.ok(!t.find(label));
  console.log('PASS H2 public-only companion profile export, invalid descriptor guard and stopped-state removal');
})().catch(e=>{console.error(e);process.exitCode=1;});
