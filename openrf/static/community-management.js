'use strict';
(() => {
  const $=id=>document.getElementById('community-'+id);
  if(!$('refresh'))return;
  const endpoint='/api/emergency/survival-library/sharing';
  let session=null,enabled=false,preview=null,busy=false;
  const controls=()=>{
    for(const id of ['toggle','export'])$(id).disabled=busy||!session;
    if($('poll-create'))$('poll-create').disabled=busy||!session||!enabled;
    $('refresh').disabled=busy;$('days').disabled=busy;$('preview').disabled=busy||!session||enabled;
    $('apply').disabled=busy||!session||enabled||!preview;
  };
  const invalidate=()=>{preview=null;$('retention-status').textContent='No preview prepared.';};
  const clear=()=>{session=null;enabled=false;invalidate();$('counts').textContent='';$('posts').replaceChildren();$('photos').replaceChildren();$('polls')?.replaceChildren();controls();};
  const describe=c=>`${c.posts} posts, ${c.comments} comments, ${c.reactions} reactions, ${c.messages} direct messages${c.photos?`, ${c.photos} photos`:""}`;
  function render(data){
    clear();const p=data.state==='running'&&data.pairing;
    if(!p?.community){$('status').textContent='No active participant session. Start pairing to manage Community.';return;}
    session=p.session_id;enabled=p.community.enabled;
    $('status').textContent=enabled?'Community enabled for granted participants.':'Community paused; saved content remains.';
    $('toggle').textContent=enabled?'Pause Community':'Enable Community';
    const counts=p.community.counts;
    if(counts)$('counts').textContent=describe(counts)+`, ${counts.reports} pending reports`+(Number.isInteger(p.community.game_invite_count)?`, ${p.community.game_invite_count} game invitations`: '');
    for(const post of p.community.posts||[]){const row=document.createElement('p');row.textContent=`#${post.id} · ${post.author_name} · ${post.created_at}: ${post.text}`;$('posts').append(row);}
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
    controls();
  }
  const api=body=>OpenRFCore.requestJSON(endpoint+(body?'/moderate':''),body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({confirm:true,session_id:session,...body})}:{cache:'no-store'});
  async function run(task){if(busy)return;busy=true;controls();try{await task();}catch(e){clear();$('status').textContent='Community action failed: '+e.message;}finally{busy=false;controls();}}
  const refresh=()=>run(async()=>render(await api()));
  $('refresh').addEventListener('click',refresh);
  document.addEventListener('openrf:community-shown',refresh);
  $('toggle').addEventListener('click',()=>{if(!session||busy||!confirm(enabled?'Pause Community?':'Share saved content with all granted participants?'))return;run(async()=>render(await api({action:'community_enable',value:!enabled})));});
  $('export').addEventListener('click',()=>{if(!session||busy||!confirm('Download plaintext shared posts, comments and author names? Keep the file private.'))return;run(async()=>{const data=await api({action:'community_export',value:true});const url=URL.createObjectURL(new Blob([JSON.stringify(data.export,null,2)],{type:'application/json'}));const link=document.createElement('a');link.href=url;link.download='openrf-community-feed.json';link.click();setTimeout(()=>URL.revokeObjectURL(url),30000);});});
  $('poll-create')?.addEventListener('click',()=>{if(busy||!session||!enabled)return;const title=$('poll-title').value.trim(),choices=$('poll-choices').value.split(/\r?\n/).map(s=>s.trim()).filter(Boolean);if(!confirm('Publish these choices to Community?'))return;run(async()=>{await api({action:'community_poll_create',value:{kind:'general',title,choices}});$('poll-title').value='';$('poll-choices').value='';render(await api());});});
  $('days').addEventListener('input',()=>{invalidate();controls();});
  $('preview').addEventListener('click',()=>{if(!session||busy||enabled)return;const days=Number($('days').value);if(!Number.isInteger(days)||days<1||days>3650){$('retention-status').textContent='Enter 1–3650 whole days.';return;}run(async()=>{invalidate();const data=await api({action:'community_retention_preview',value:days});preview=data.preview;$('retention-status').textContent=`Before ${preview.cutoff}: ${describe(preview.counts)}. Preview expires in two minutes; pending reports excluded.`;});});
  $('apply').addEventListener('click',()=>{if(!session||busy||enabled||!preview||!confirm(`Permanently remove ${describe(preview.counts)}?`))return;run(async()=>{const token=preview.token;invalidate();const result=await api({action:'community_retention_apply',value:token});await api().then(render);$('retention-status').textContent='Removed '+describe(result.removed)+'.';});});
})();
