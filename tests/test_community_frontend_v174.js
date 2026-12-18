'use strict';
const assert=require('node:assert/strict'),owner=require('./community_owner.cjs');
const participant={id:'a'.repeat(32),name:'Alice',enabled:true,revoked:false,community_granted:false};
const data={state:'running',mode:'pairing',listener_id:'live',transport:'https',remaining_seconds:60,pairing:{session_id:'current',participants:[participant],community:{enabled:false,reports:[{id:'3',sender_name:'Bob',recipient_name:'Alice',text:'<report>'}],posts:[{id:'1',author_name:'Alice',created_at:'now',text:'<script>x</script>',comments:[{id:'2',author_name:'Bob',text:'<img src=x>'}]}]}}};
(async()=>{
  const t=owner(data);
  await t.show();
  t.$('toggle').click();
  for(const label of ['Remove comment #2','Dismiss report #3','Remove reported message #3'])await t.click(label);
  assert.equal(t.calls.length,0);
  assert.ok(t.texts('reports').some(x=>x.includes('<report>')));
  for(const inert of ['<img src=x>','<script>x</script>'])assert.ok(t.texts('moderation').some(x=>x.includes(inert)));
  t.approved=true;
  for(const [label,action,value] of [['Enable Community','community_enable',true],['Grant Community access to Alice','community_grant',participant.id],['Remove post #1','community_remove','1'],['Remove comment #2','community_remove_comment','2'],['Dismiss report #3','community_dismiss_report','3'],['Remove reported message #3','community_remove_reported_message','3']]){
    if(action==='community_enable'){t.$('toggle').click();await t.flush();}
    else await t.click(label);
    const [path,body]=t.calls.at(-1);
    assert.equal(path,'/moderate');assert.deepEqual(body,{confirm:true,session_id:'current',action,value});
  }
  participant.community_granted=true;await t.render(data);
  await t.click('Remove Community access for Alice');
  assert.equal(t.calls.at(-1)[1].action,'community_ungrant');
  console.log('PASS E1/E2/E3 Community controls, opt-in grants and report moderation');
})().catch(e=>{console.error(e);process.exitCode=1;});
