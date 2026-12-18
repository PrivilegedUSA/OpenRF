'use strict';
const assert=require('node:assert/strict'),owner=require('./community_owner.cjs');
const state=discovery=>({state:'running',mode:'pairing',transport:'https',url:'https://127.0.0.1:12345/',remaining_seconds:60,pairing:{session_id:'fixture',participants:[],discovery}});
const info=(state)=>({state,scope:'remembered_ipv4',udp_port:43432});
(async()=>{
  const t=owner(state(info('disabled')));
  await t.show();
  await t.click('Enable Companion discovery');assert.equal(t.calls.length,0);
  t.approved=true;t.current=state(info('running'));
  await t.click('Enable Companion discovery');
  assert.deepEqual(t.calls,[['/moderate',{confirm:true,session_id:'fixture',action:'pair_discovery',value:true}]]);
  t.current=state(info('disabled'));
  await t.click('Disable Companion discovery');assert.equal(t.calls.at(-1)[1].value,false);
  for(const invalid of [null,info('stopping'),{state:'running',scope:'wrong',udp_port:43432}]){
    await t.render(state(invalid));assert.ok(!t.find('Enable Companion discovery'));assert.ok(!t.find('Disable Companion discovery'));
  }
  await t.render({state:'stopped'});assert.ok(!t.find('Enable Companion discovery'));
  console.log('PASS H3 owner discovery controls require consent and current pairing state');
})().catch(e=>{console.error(e);process.exitCode=1;});
