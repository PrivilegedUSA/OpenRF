'use strict';
const assert = require('node:assert/strict'), owner = require('./community_owner.cjs');
const endpoint = {preferred_port:48085,bound_port:48085,address:'192.168.4.1'};
const idle = {state:'stopped',addresses:['127.0.0.1','192.168.4.1'],https_available:true,pairing_endpoint:endpoint};
const live = {state:'running',mode:'pairing',transport:'https',remaining_seconds:800,listener_id:'one',
  url:'https://192.168.4.1:48085/',pairing_endpoint:endpoint,
  pairing:{session_id:'session',community:{enabled:false},participants:[],invitation_expired:true}};
(async()=>{
  const t=owner(idle), $=t.$;
  await t.show();
  assert.equal($('pair-port').value,'48085');
  t.approved=true;
  const edit=value=>{ $('pair-port').value=value; $('pair-port').events.input(); };
  for(const value of ['0','1023','65536','4444.5','4000e0','+6000','-4444']) {
    edit(value);
    await t.submit('pair-start-form');
    assert.equal(t.calls.length,0);
    assert.match($('pair-result').textContent,/1024 to 65535/);
  }
  edit('6000');
  await t.render(idle);
  assert.equal($('pair-port').value,'6000');
  edit('');
  await t.submit('pair-start-form');
  assert.equal(t.calls[0][1].pairing_port,0);
  edit('48085');
  t.current=live;
  await t.submit('pair-start-form');
  assert.equal(t.calls[1][1].pairing_port,48085);
  assert.match($('pair-status').textContent,/48085 \(fixed\)/);
  assert.equal($('pair-expired').hidden,false);
  for(const [change, pattern] of [['certificate',/Certificate changed/],['port',/port changed/],['address',/address changed/]]) {
    await t.render({...live,pairing_endpoint:{...endpoint,change}});
    assert.match($('pair-change').textContent,pattern);
  }
  await t.render({...live,addresses:['127.0.0.1']});
  assert.match($('pair-change').textContent,/Check Wi-Fi/);
  await t.render({...idle,pairing_expired:true});
  assert.match($('pair-change').textContent,/session expired/);
  assert.equal($('pair-expired').hidden,true);
  assert.equal($('pair-code').textContent,'');
  console.log('PASS H8B port entry, refresh, endpoint changes, Wi-Fi loss and expiry');
})().catch(error=>{console.error(error);process.exitCode=1;});
