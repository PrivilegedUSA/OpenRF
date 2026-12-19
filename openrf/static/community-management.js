'use strict';
(() => {
  const $=id=>document.getElementById('community-'+id);
  if(!$('refresh'))return;
  const endpoint='/api/emergency/survival-library/sharing';
  let session=null,hasCommunity=false,enabled=false,preview=null,busy=false,trailChoices=[];
  const controls=()=>{
    pairing?.controls();
    $('manage-status').textContent=$('status').textContent;
    for(const id of ['toggle','export'])$(id).disabled=busy||!hasCommunity;
    if($('event-create'))$('event-create').disabled=busy||!session||!enabled;
    if($('poll-create'))$('poll-create').disabled=busy||!session||!enabled;
    $('refresh').disabled=busy;$('manage-refresh').disabled=busy;$('days').disabled=busy;$('preview').disabled=busy||!hasCommunity||enabled;
    $('apply').disabled=busy||!hasCommunity||enabled||!preview;
  };
  const invalidate=()=>{preview=null;$('retention-status').textContent='No preview prepared.';};
  const clear=()=>{renderModeration(null);session=null;hasCommunity=false;enabled=false;invalidate();$('counts').textContent='No activity loaded.';$('feed-empty').hidden=false;$('feed-empty').textContent='No active participant session. Start pairing to view the local feed.';$('posts').replaceChildren();$('photos').replaceChildren();$('polls')?.replaceChildren();$('events')?.replaceChildren();$('event-feed')?.replaceChildren();controls();};
  const describe=c=>`${c.posts} posts, ${c.comments} comments, ${c.reactions} reactions, ${c.messages} direct messages${c.photos?`, ${c.photos} photos`:""}`;
  function render(data, polling = false){
    const p=data.state==='running'&&data.pairing;
    monitor = data.state !== 'stopped';
    if (managing()) pairing.render(data);
    // A live clock update must not clear a retention preview or a photo under review.
    if (polling && p?.community && p.session_id === session && p.community.enabled === enabled) return;
    clear();
    if (managing()) renderModeration(p?.community);
    session=p?.session_id || null;
    hasCommunity=Boolean(session && p.community);
    if(!hasCommunity){
      $('status').textContent=session ? 'Community is unavailable for this session.' : 'No active participant session. Start pairing to manage Community.';
      controls();
      return;
    }
    enabled=p.community.enabled;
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
  function renderModeration(community) {
    const posts = community?.posts || [], reports = community?.reports || [];
    const reportList = $('reports'), review = $('moderation');
    reportList.replaceChildren();
    review.replaceChildren();
    $('review').hidden = !community;
    $('review-status').textContent = community
      ? reports.length + ' pending reports · ' + posts.length + ' recent posts'
      : 'Start pairing to review posts and reports.';
    const item = (container, description) => {
      const row = document.createElement('div');
      const line = document.createElement('p');
      line.textContent = description;
      row.append(line);
      container.append(row);
      return row;
    };
    const add = (row, label, question, action, id) => {
      const control = document.createElement('button');
      control.type = 'button';
      control.className = 'btn outline';
      control.textContent = label;
      control.addEventListener('click', () => {
        if (busy) return;
        const target = id ?? prompt('Enter the numeric ID to remove');
        if (target && (id != null || /^[1-9][0-9]{0,14}$/.test(target)) && confirm(question)) {
          moderate(action, target);
        }
      });
      row.append(control);
    };
    for (const report of reports) {
      const row = item(reportList, 'Reported message #' + report.id + ' · ' + report.sender_name +
        ' → ' + report.recipient_name + ' · ' + report.text);
      add(row, 'Dismiss report #' + report.id, 'Dismiss this report and retain the message?', 'community_dismiss_report', report.id);
      add(row, 'Remove reported message #' + report.id, 'Remove this message from both histories?', 'community_remove_reported_message', report.id);
    }
    if (!community) return;
    const options = document.createElement('div');
    review.append(options);
    const removePost = 'Remove this post for everyone? Previously seen copies cannot be recalled.';
    const removeComment = 'Remove this comment for everyone?';
    add(options, 'Remove comment by ID', removeComment, 'community_remove_comment');
    if (community.next_before) add(options, 'Remove older post by ID', removePost, 'community_remove');
    for (const post of posts) {
      const row = item(review, 'Post #' + post.id + ' · ' + post.author_name + ' · ' + post.created_at +
        (post.edited_at ? ' (edited)' : '') + ' · ' + post.text);
      add(row, 'Remove post #' + post.id, removePost, 'community_remove', post.id);
      for (const comment of post.comments || []) {
        const line = document.createElement('p');
        line.textContent = 'Comment #' + comment.id + ' · ' + comment.author_name + ' · ' + comment.text;
        row.append(line);
        add(row, 'Remove comment #' + comment.id, removeComment, 'community_remove_comment', comment.id);
      }
    }
  }

  const postOwner = (path, body) => OpenRFCore.requestJSON(endpoint + '/' + path, {
    method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({confirm:true, ...body})
  });
  const api = body => body
    ? postOwner('moderate', {session_id:session, ...body})
    : OpenRFCore.requestJSON(endpoint + '?view=pairing', {cache:'no-store'});
  const page = document.getElementById('page-community');
  const visible = () => !document.hidden && page.classList.contains('active');
  const managing = () => pairing && visible() && !$('manage-view').hidden;
  let pollTimer, pendingRefresh = false, monitor = false, generation = 0;
  function failed(error) {
    clear();
    monitor = false;
    pairing?.hide();
    $('status').textContent = 'Community action failed. ' + error.message;
    if (managing()) pairing.feedback($('status').textContent + ' Refresh to check the current session.');
  }
  function schedule() {
    if (!pairing) return;
    clearTimeout(pollTimer);
    if (monitor && managing()) pollTimer = setTimeout(poll, 5000);
  }
  // A background read must never swallow a tap or undo a newer owner action.
  async function poll() {
    if (busy || !managing()) return;
    const current = generation;
    try {
      const data = await api();
      if (current === generation && managing()) render(data, true);
    } catch (error) {
      if (current === generation && managing()) failed(error);
    } finally {
      if (current === generation) {
        controls();
        schedule();
      }
    }
  }
  async function run(task) {
    if (busy) return;
    ++generation;
    busy = true;
    controls();
    pairing?.feedback();
    try {
      await task();
    } catch (error) {
      failed(error);
    } finally {
      busy = false;
      controls();
      if (pendingRefresh) {
        pendingRefresh = false;
        if (visible()) return refresh();
      }
      schedule();
    }
  }
  function refresh() {
    if (busy) {
      pendingRefresh = true;
      return;
    }
    return run(async () => render(await api()));
  }
  function moderate(action, value) {
    if (!session || busy) return;
    return run(async () => {
      const result = await api({action, value});
      if (action === 'pair_invite' || action === 'pair_invite_phone') {
        $('pair-name').value = '';
        $('pair-grant').checked = false;
      }
      render(result);
      if (['pair_recover','pair_invite','pair_invite_phone'].includes(action) && managing()) $('pair-pending').scrollIntoView({block:'nearest'});
    });
  }
  function service(path, body) {
    return run(async () => {
      let result;
      try {
        result = await postOwner(path, body);
      } catch (error) {
        if (path !== 'start' || !managing()) throw error;
        // A lost start reply does not establish failure. Read status once, never replay the start.
        const actual = await api();
        render(actual);
        if (managing()) pairing.feedback(actual.state === 'stopped' ? error.message :
          'The start request was not confirmed. Check the current session below before trying again.');
        return;
      }
      render(result);
      if (managing() && result.recovery_complete) {
        pairing.feedback('Certificate replaced and all participant keys revoked. Start pairing and verify the new fingerprint.');
      }
    });
  }
  const pairing = globalThis.OpenRFCommunityPairing?.({moderate, service, isBusy:() => busy});
  const switchView = (manage, focus = false) => {
    $('feed-view').hidden = manage;
    $('manage-view').hidden = !manage;
    $('feed-tab').setAttribute('aria-pressed', String(!manage));
    $('manage-tab').setAttribute('aria-pressed', String(manage));
    window.scrollTo(0, 0);
    if (focus) $('pair-title').focus({preventScroll:true});
    if (!manage) {
      pairing?.hide();
      renderModeration(null);
    }
    refresh();
  };
  $('setup').addEventListener('click', () => switchView(true, true));
  $('feed-tab').addEventListener('click', () => switchView(false));
  $('manage-tab').addEventListener('click', () => switchView(true));
  $('manage-refresh').addEventListener('click', () => refresh());
  $('refresh').addEventListener('click', () => refresh());
  document.addEventListener('openrf:community-shown', () => refresh());
  if (pairing) {
    // Never keep a live invitation or polling loop on a hidden workspace.
    function onLeave() {
      if (visible()) return;
      ++generation;
      clearTimeout(pollTimer);
      pairing.hide();
      renderModeration(null);
    }
    new MutationObserver(onLeave).observe(page, {attributes:true, attributeFilter:['class']});
    document.addEventListener('visibilitychange', () => visible() ? refresh() : onLeave());
    document.getElementById('survival-library-open-pairing').addEventListener('click', () => {
      setTimeout(() => { if (visible()) switchView(true, true); }, 0);
    });
  }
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
