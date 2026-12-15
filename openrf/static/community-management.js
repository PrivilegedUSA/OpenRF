'use strict';
(() => {
  const $=id=>document.getElementById('community-'+id);
  if(!$('refresh'))return;
  const endpoint='/api/emergency/survival-library/sharing';
  let session=null,enabled=false,preview=null,busy=false,trailChoices=[];
  const controls=()=>{
    $('manage-status').textContent=$('status').textContent;
    for(const id of ['toggle','export'])$(id).disabled=busy||!session;
    if($('event-create'))$('event-create').disabled=busy||!session||!enabled;
    if($('poll-create'))$('poll-create').disabled=busy||!session||!enabled;
    $('refresh').disabled=busy;$('manage-refresh').disabled=busy;$('days').disabled=busy;$('preview').disabled=busy||!session||enabled;
    $('apply').disabled=busy||!session||enabled||!preview;
  };
  const invalidate=()=>{preview=null;$('retention-status').textContent='No preview prepared.';};
  const clear=()=>{session=null;enabled=false;invalidate();$('counts').textContent='No activity loaded.';$('feed-empty').hidden=false;$('feed-empty').textContent='No active participant session. Start pairing to view the local feed.';$('posts').replaceChildren();$('photos').replaceChildren();$('polls')?.replaceChildren();$('events')?.replaceChildren();$('event-feed')?.replaceChildren();controls();};
  const describe=c=>`${c.posts} posts, ${c.comments} comments, ${c.reactions} reactions, ${c.messages} direct messages${c.photos?`, ${c.photos} photos`:""}`;
  function render(data){
    clear();const p=data.state==='running'&&data.pairing;
    if(!p?.community){$('status').textContent='No active participant session. Start pairing to manage Community.';controls();return;}
    session=p.session_id;enabled=p.community.enabled;
    $('status').textContent=enabled?'Community enabled for granted participants.':'Community paused; saved content remains.';
    $('toggle').textContent=enabled?'Pause Community':'Enable Community';
    const counts=p.community.counts;
    if(counts)$('counts').textContent=describe(counts)+`, ${counts.reports} pending reports`+(Number.isInteger(p.community.game_invite_count)?`, ${p.community.game_invite_count} game invitations`: '');
    const posts=p.community.posts||[];
    $('feed-empty').hidden=posts.length>0;
    $('feed-empty').textContent=enabled?'No posts yet. Invite participants to start the conversation.':'Community is paused. Enable sharing in Manage when ready.';
    const el=(tag,cls,text)=>{const n=document.createElement(tag);n.className=cls;if(text!==undefined)n.textContent=text;return n;};
    for(const post of posts){
      const row=el('article','panel community-post');
      const head=el('div','community-post-head');
      const avatar=el('span','community-avatar',(post.author_name||'?').trim().slice(0,1).toUpperCase()||'?');
      const identity=el('div','community-identity');
      identity.append(el('strong','',post.author_name),el('small','muted',post.created_at+(post.edited_at?' · Edited':'')));
      head.append(avatar,identity);row.append(head,el('p','community-post-body',post.text));
      const photo=(p.community.photos||[]).find(x=>x.post_id===post.id&&x.approved);
      if(photo){
        const image=el('img','community-feed-photo');image.alt='Approved shared photo';image.hidden=true;
        const view=el('button','btn outline','View shared photo');view.type='button';
        view.addEventListener('click',()=>run(async()=>{const result=await api({action:'community_photo_preview',value:photo.id});if(result.photo.id!==photo.id||!/^([A-Za-z0-9+/]+={0,2})$/.test(result.photo.jpeg_base64))throw Error('Invalid photo preview');image.src='data:image/jpeg;base64,'+result.photo.jpeg_base64;image.hidden=false;view.hidden=true;}));
        row.append(view,image);
      }
      const reactions=post.reactions||{},comments=post.comments||[];
      row.append(el('div','community-post-stats',`${reactions.like||0} Likes · ${reactions.thanks||0} Thanks · ${reactions.support||0} Support · ${comments.length} Comments`));
      if(comments.length){const list=el('div','community-comments');for(const c of comments){const item=el('div','community-comment');item.append(el('strong','',c.author_name),el('p','',c.text));list.append(item);}row.append(list);}
      $('posts').append(row);
    }
    if(p.community.photo_upload_available===false)$('photos').append(Object.assign(document.createElement('p'),{textContent:'Photo uploads unavailable: install optional Pillow support on the base.'}));
    for(const photo of p.community.photos||[]){
      const row=document.createElement('div'),label=document.createElement('p'),image=document.createElement('img');
      label.textContent=`Post #${photo.post_id} · ${photo.width} × ${photo.height} · ${photo.approved?'Approved':'Pending review'}`;row.append(label);
      image.alt='Host review photo';image.style.maxWidth='100%';image.hidden=true;
      const button=(text,cb)=>{const b=document.createElement('button');b.type='button';b.className='btn outline';b.textContent=text;b.addEventListener('click',cb);row.append(b);return b;};
      let approve;
      button('View photo',()=>run(async()=>{const result=await api({action:'community_photo_preview',value:photo.id});if(result.photo.id!==photo.id||!/^([A-Za-z0-9+/]+={0,2})$/.test(result.photo.jpeg_base64))throw Error('Invalid photo preview');image.src='data:image/jpeg;base64,'+result.photo.jpeg_base64;image.hidden=false;if(approve)approve.disabled=false;}));
      row.append(image);
      if(!photo.approved){approve=button('Approve photo',()=>{if(!approve.disabled&&confirm('Share this photo with authorized Community participants?'))run(async()=>render(await api({action:'community_photo_approve',value:photo.id})));});approve.disabled=true;}
      button('Remove photo',()=>{if(confirm('Permanently remove this photo?'))run(async()=>render(await api({action:'community_photo_remove',value:photo.id})));});
      $('photos').append(row);
    }
    for(const album of p.community.albums||[]){
      const row=document.createElement('div'),label=document.createElement('p'),button=document.createElement('button');
      label.textContent=`Album: ${album.title} · ${album.photos.length} approved photos`;row.append(label);
      button.type='button';button.className='btn outline';button.textContent='Remove album';
      button.addEventListener('click',()=>{if(confirm('Remove album? Original photos and posts will remain.'))run(async()=>render(await api({action:'community_album_remove',value:album.id})));});row.append(button);$('photos').append(row);
    }
    for(const poll of p.community.polls||[]){
      const row=document.createElement('div'),label=document.createElement('p');
      label.textContent=`${poll.title} · ${poll.kind} · ${poll.closed?'Closed':'Open'} · ${poll.choices.map((c,i)=>`${c}: ${poll.counts[i]}`).join(' / ')}`;row.append(label);
      for(const [action,text] of [...(poll.closed?[]:[['community_poll_close','Close voting']]),['community_poll_remove','Remove poll']]){
        const b=document.createElement('button');b.type='button';b.className='btn outline';b.textContent=text;
        b.addEventListener('click',()=>{if(confirm(text+'?'))run(async()=>render(await api({action,value:poll.id})));});row.append(b);
      }
      $('polls')?.append(row);
    }
    for(const event of p.community.events||[]){
      const detail=()=>{
        const row=el('article','community-stack');
        row.append(el('strong','',event.title),el('p','small muted',`${event.kind} · ${event.cancelled?'Cancelled':'Scheduled'} · ${event.start_utc} UTC`),el('p','small',`Meeting: ${event.meeting}`),el('p','small',event.details),el('p','small muted',`${event.counts.going} going · ${event.counts.maybe} maybe · ${event.counts.declined} declined`));
        if(event.route){
          row.append(el('p','small',`Shared route: ${event.route.name} · ${(event.route.distance_m/1000).toFixed(2)} km · Unverified GPX · ${event.route.attribution}`));
          if(!event.cancelled){const b=el('button','btn outline','View route on map');b.type='button';b.addEventListener('click',()=>run(async()=>{const result=await api({action:'community_event_route_get',value:event.id});if(!window.OpenRFCommunityRouteBridge?.open(result.route))throw Error('Map preview unavailable; finish active navigation or check the map renderer.');}));row.append(b);}
        }
        return row;
      };
      $('event-feed')?.append(detail());
      const row=detail();
      for(const [action,label] of [...(event.cancelled?[]:[['community_event_cancel','Cancel event']]),['community_event_remove','Remove event']]){
        const b=el('button','btn outline',label);b.type='button';b.addEventListener('click',()=>{if(confirm(label+'?'))run(async()=>render(await api({action,value:event.id})));});row.append(b);
      }
      if(event.kind==='hike'&&!event.cancelled){const b=el('button','btn outline',event.route?'Replace shared route':'Attach selected trail');b.type='button';b.disabled=!enabled;b.addEventListener('click',()=>{
        if(busy||!enabled)return;const trail=trailChoices.find(t=>String(t.id)===$('trail-select').value);
        if(!trail){$('trail-status').textContent='Load and select an imported trail first.';return;}
        if(confirm(`Share the exact coordinates, name and source of “${trail.name}” with all granted participants? Previously downloaded copies cannot be recalled.`))run(async()=>render(await api({action:'community_event_route_set',value:{id:event.id,trail_id:trail.id}})));
      });row.append(b);}
      if(event.route){const b=el('button','btn outline','Remove shared route');b.type='button';b.addEventListener('click',()=>{if(confirm('Remove shared route? Copies already downloaded remain.'))run(async()=>render(await api({action:'community_event_route_remove',value:event.id})));});row.append(b);}
      if(Array.isArray(event.attendance)){
        const section=el('div','community-stack');
        const completed=event.attendance.filter(a=>a.completed_at).length;
        section.append(el('strong','','Voluntary attendance · '+(event.checkins_open?'Open':'Closed')),el('p','small muted',`${event.attendance.length} arrival reports · ${completed} completion reports. Self-reported; not GPS-verified or emergency monitoring.`));
        if(!event.cancelled){const action=event.checkins_open?'community_event_checkins_close':'community_event_checkins_open',label=event.checkins_open?'Close check-ins':'Open check-ins';const b=el('button','btn outline',label);b.type='button';b.disabled=!enabled&&!event.checkins_open;b.addEventListener('click',()=>{if(confirm(label+'? Participants report their own attendance; no location is collected.'))run(async()=>render(await api({action,value:event.id})));});section.append(b);}
        for(const a of event.attendance)section.append(el('p','small',`${a.name} · Arrived ${a.arrived_at}${a.completed_at?' · Completed '+a.completed_at:''}${a.access_active?'':' · Access inactive'}`));
        row.append(section);
      }
      $('events')?.append(row);
    }
    if(!(p.community.events||[]).length)$('event-feed')?.append(el('p','small muted','No group events published.'));
    controls();
  }
  const api=body=>OpenRFCore.requestJSON(endpoint+(body?'/moderate':''),body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({confirm:true,session_id:session,...body})}:{cache:'no-store'});
  async function run(task){if(busy)return;busy=true;controls();try{await task();}catch(e){clear();$('status').textContent='Community action failed: '+e.message;}finally{busy=false;controls();}}
  const refresh=()=>run(async()=>render(await api()));
  $('manage-refresh').addEventListener('click',refresh);
  const switchView=manage=>{
    $('feed-view').hidden=manage;$('manage-view').hidden=!manage;
    $('feed-tab').setAttribute?.('aria-pressed',String(!manage));$('manage-tab').setAttribute?.('aria-pressed',String(manage));
  };
  $('feed-tab').addEventListener('click',()=>switchView(false));$('manage-tab').addEventListener('click',()=>switchView(true));
  $('refresh').addEventListener('click',refresh);
  document.addEventListener('openrf:community-shown',refresh);
  $('toggle').addEventListener('click',()=>{if(!session||busy||!confirm(enabled?'Pause Community?':'Share saved content with all granted participants?'))return;run(async()=>render(await api({action:'community_enable',value:!enabled})));});
  $('export').addEventListener('click',()=>{if(!session||busy||!confirm('Download plaintext shared posts, comments and author names? Keep the file private.'))return;run(async()=>{const data=await api({action:'community_export',value:true});const url=URL.createObjectURL(new Blob([JSON.stringify(data.export,null,2)],{type:'application/json'}));const link=document.createElement('a');link.href=url;link.download='openrf-community-feed.json';link.click();setTimeout(()=>URL.revokeObjectURL(url),30000);});});
  $('poll-create')?.addEventListener('click',()=>{if(busy||!session||!enabled)return;const title=$('poll-title').value.trim(),choices=$('poll-choices').value.split(/\r?\n/).map(s=>s.trim()).filter(Boolean);if(!confirm('Publish these choices to Community?'))return;run(async()=>{await api({action:'community_poll_create',value:{kind:'general',title,choices}});$('poll-title').value='';$('poll-choices').value='';render(await api());});});
  $('event-create')?.addEventListener('click',()=>{
    if(busy||!session||!enabled)return;
    const value=Object.fromEntries(['title','kind','start','meeting','details'].map(k=>[k,$('event-'+k).value.trim()]));
    if(!confirm('Share this event and meeting point with all granted Community participants?'))return;
    run(async()=>{await api({action:'community_event_create',value});for(const k of ['title','start','meeting','details'])$('event-'+k).value='';render(await api());});
  });
  $('trail-refresh')?.addEventListener('click',()=>run(async()=>{
    const result=await OpenRFCore.requestJSON('/api/navigation/trails',{cache:'no-store'});
    trailChoices=result.trails||[];const select=$('trail-select');select.replaceChildren();
    const placeholder=document.createElement('option');placeholder.value='';placeholder.textContent='Select a trail';select.append(placeholder);select.value='';
    for(const trail of trailChoices){const opt=document.createElement('option');opt.value=String(trail.id);opt.textContent=trail.name+' · '+(trail.distance_m/1000).toFixed(2)+' km';select.append(opt);}
    $('trail-status').textContent=trailChoices.length?'Choose a trail and attach it to a scheduled hike.':'No imported trails. Open the map trail library to import GPX.';
  }));
  $('trail-import')?.addEventListener('click',()=>{if(!window.OpenRFCommunityRouteBridge?.open())$('trail-status').textContent='Finish active navigation before opening the map trail library.';});
  $('days').addEventListener('input',()=>{invalidate();controls();});
  $('preview').addEventListener('click',()=>{if(!session||busy||enabled)return;const days=Number($('days').value);if(!Number.isInteger(days)||days<1||days>3650){$('retention-status').textContent='Enter 1–3650 whole days.';return;}run(async()=>{invalidate();const data=await api({action:'community_retention_preview',value:days});preview=data.preview;$('retention-status').textContent=`Before ${preview.cutoff}: ${describe(preview.counts)}. Preview expires in two minutes; pending reports excluded.`;});});
  $('apply').addEventListener('click',()=>{if(!session||busy||enabled||!preview||!confirm(`Permanently remove ${describe(preview.counts)}?`))return;run(async()=>{const token=preview.token;invalidate();const result=await api({action:'community_retention_apply',value:token});await api().then(render);$('retention-status').textContent='Removed '+describe(result.removed)+'.';});});
})();
