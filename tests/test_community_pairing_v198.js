'use strict';
const assert = require('node:assert/strict'), owner = require('./community_owner.cjs');
const stopped = {state:'stopped',addresses:['127.0.0.1','192.168.4.1'],https_available:true};
const live = {state:'running',mode:'pairing',transport:'https',remaining_seconds:800,listener_id:'one',
  qr_png:'data:image/png;base64,QQ==',url:'https://192.168.4.1:5555/',
  pairing:{session_id:'session',community:{enabled:false},participants:[]}};
(async()=>{
  const t=owner(stopped), $=t.$;
  await t.show();
  assert.equal($('manage-view').hidden,false);
  assert.equal($('feed-view').hidden,true);
  assert.equal($('pair-address').value,'192.168.4.1');
  await t.submit('pair-start-form');assert.equal(t.calls.length,0);
  t.approved=true;t.current=live;
  await t.submit('pair-start-form');
  assert.deepEqual(t.calls[0],['/start',{confirm:true,address:'192.168.4.1',minutes:30,transport:'https',files:[],pairing_only:true,pairing_port:0}]);
  assert.equal($('pair-qr').hidden,false);
  assert.equal($('pair-qr').src,live.qr_png);
  assert.equal($('pair-recover-identity').disabled,true);
  $('pair-name').value='Guest';
  await t.tick();
  assert.equal($('pair-name').value,'Guest');
  t.current={...live,pairing:{...live.pairing,invitation:{name:'Guest',code:'fixture',remaining_seconds:60}}};
  await t.submit('pair-invite-form');
  assert.deepEqual(t.calls.at(-1),['/moderate',{confirm:true,session_id:'session',action:'pair_invite',value:'Guest'}]);
  assert.equal($('pair-code').textContent,'fixture');
  t.current={...live,qr_png:'https://invalid.example/qr'};
  $('pair-cancel').click();await t.flush();
  assert.deepEqual(t.calls.at(-1),['/moderate',{confirm:true,session_id:'session',action:'pair_cancel'}]);
  assert.equal($('pair-code').textContent,'');
  assert.equal($('pair-qr').hidden,true);
  t.current={...live,pairing:{...live.pairing,participants:[{name:'Guest',id:'guest-id'}]}};
  await t.tick();
  assert.ok(t.find('Grant Community access to Guest'));
  // A slow status read must not cancel a stop tap or redisplay a closed session.
  let finish;
  t.current=new Promise(resolve=>{finish=resolve;});
  await t.tick();
  t.current=stopped;$('pair-stop').click();await t.flush();
  assert.deepEqual(t.calls.at(-1),['/stop',{confirm:true,listener_id:'one'}]);
  finish(live);await t.flush();
  assert.equal($('pair-state').textContent,'Off');
  assert.equal($('pair-live').hidden,true);
  await t.render(live);
  t.failure=true;
  await t.tick();
  assert.equal($('pair-live').hidden,true);
  assert.equal($('pair-url').textContent,'');
  assert.equal($('pair-stop').disabled,true);
  assert.match($('pair-result').textContent,/unavailable/);
  t.failure=false;
  for(const state of ['running','paused']){
    await t.render({state,mode:'library',listener_id:'two',remaining_seconds:100});
    assert.equal($('pair-live').hidden,true);assert.equal($('pair-start').disabled,true);
    assert.equal($('pair-stop').textContent,'Stop library sharing');
    const count=t.calls.length;t.approved=false;$('pair-stop').click();assert.equal(t.calls.length,count);
    t.approved=true;t.current=stopped;$('pair-stop').click();await t.flush();
    assert.equal(t.calls.length,count+1);
    assert.deepEqual(t.calls.at(-1),['/stop',{confirm:true,listener_id:'two'}]);
    assert.equal($('pair-start').disabled,false);
  }
  await t.render({...stopped,https_available:false});
  assert.equal($('pair-start').disabled,true);assert.equal($('pair-recover-identity').disabled,true);
  await t.render({state:'stopping',listener_id:'three',mode:'pairing'});
  assert.equal($('pair-stop').hidden,true);assert.equal($('pair-start').disabled,true);
  t.current=stopped;await t.tick();assert.equal($('pair-start').disabled,false);
  console.log('PASS H8A HTTPS-only startup, name preservation, invitation lifecycle, busy/paused library and fail-closed cleanup');
})().catch(error=>{console.error(error);process.exitCode=1;});
