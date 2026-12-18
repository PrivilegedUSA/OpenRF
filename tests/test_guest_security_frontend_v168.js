'use strict';
const assert=require('node:assert/strict'),owner=require('./community_owner.cjs');
const participants=[{id:'a'.repeat(32),name:'Alice',enabled:true,revoked:false},{id:'b'.repeat(32),name:'Bob',enabled:false,revoked:false},{id:'c'.repeat(32),name:'<Old>',enabled:false,revoked:true}];
const data={state:'running',mode:'pairing',listener_id:'live',transport:'https',certificate_sha256:'AA:BB',certificate_persistent:true,remaining_seconds:60,pairing:{session_id:'current',participants,community:{enabled:false}}};
(async()=>{
  const t=owner(data);
  await t.show();
  assert.match(t.$('pair-fingerprint').textContent,/Persistent certificate/);
  await t.click('Suspend Alice');
  assert.equal(t.calls.length,0);
  t.approved=true;
  for(const [label,action,value] of [['Suspend Alice','pair_suspend',participants[0].id],['Resume Bob','pair_resume',participants[1].id],['Forget <Old>','pair_forget',participants[2].id],['Revoke all participants','pair_revoke_all',undefined],['Recover key for Alice','pair_recover',participants[0].id],['Revoke Alice','pair_revoke',participants[0].id]]){
    if (action==='pair_revoke_all'){t.$('pair-revoke-all').click();await t.flush();}
    else await t.click(label);
    const [path,body]=t.calls.at(-1);
    assert.equal(path,'/moderate');assert.equal(body.action,action);assert.equal(body.session_id,'current');
    assert.equal(body.confirm,true);assert.equal(body.value,value);assert.equal('value' in body,value!==undefined);
  }
  t.$('feed-tab').click();await t.flush();
  assert.equal(t.$('pair-list').children.length,0);
  console.log('PASS C2 owner controls, consent, session scope and clearing');
})().catch(e=>{console.error(e);process.exitCode=1;});
