/* Private field journal. Only explicit writes; all user content is plain DOM text. */
(() => {
  'use strict';
  const $ = name => document.getElementById('journal-' + name);
  if (!$('form')) return;
  const base = '/api/journal/entries';
  const api = (path, method, body) => OpenRFCore.jsonRequest(path, method, body, {noStore:true});
  let selected = null, dirty = false, busy = false, page = 1, generation = 0;
  let locationChange, draftLocation = null, manualPending = false, gpsPending = false, gpsGeneration = 0;
  let filters = {q:'', category:'', tag:'', sort:'newest'};
  const sortLabels = {newest:'newest first', oldest:'oldest first', updated:'recently edited', title_asc:'title A–Z', title_desc:'title Z–A'};
  const fields = ['title','note','category','tags'];
  const status = message => { $('status').textContent = message; };
  function setBusy(value) {
    busy = value;
    for (const key of [...fields,'save','new','delete','latitude','longitude','manual','location-clear','cancel-gps','map']) $(key).disabled = value;
    $('gps').disabled = value || gpsPending;
    for (const key of ['media-open','media-file','camera','photo','mic','stop-capture','media-add','media-clear']) $(key).disabled = value;
    $('media-draft-preview').disabled=value || !mediaDraft;
  }
  function describeLocation(location) {
    if (!location) return 'No location attached.';
    const coordinates = `${location.latitude}, ${location.longitude}`;
    if (location.source === 'manual') return `Manual coordinates: ${coordinates} · accuracy unknown` + (location.captured_at_utc ? ` · recorded ${location.captured_at_utc}` : '');
    return `GPS snapshot: ${coordinates} · estimated horizontal error ${location.accuracy_m} m · ${location.source_device} · fix ${location.fix_at_utc} · captured ${location.captured_at_utc} (fix age ${location.fix_age_s} s)`;
  }
  function renderLocation(message='') {
    $('location-status').textContent = describeLocation(draftLocation) + (message ? ' · ' + message : '');
    $('map').hidden = !selected?.location || locationChange !== undefined || manualPending || gpsPending;
    $('cancel-gps').hidden = !gpsPending;
  }
  function cancelGps() {
    gpsGeneration++;
    gpsPending = false;
    $('gps').disabled = busy;
  }
  function clearManual() {
    $('latitude').value = $('longitude').value = '';
    manualPending = false;
  }
  function attach(location, change) {
    cancelGps(); clearManual();
    draftLocation = location; locationChange = change; dirty = true;
    renderLocation('Unsaved — select Save entry.');
  }
  async function readGps() {
    if (busy || gpsPending) return;
    const mine = ++gpsGeneration; gpsPending = true; $('gps').disabled = true;
    renderLocation('Reading local gpsd…');
    try {
      const report = await OpenRFCore.requestJSON('/api/navigation/gnss',{cache:'no-store',headers:{'X-OpenRF-GNSS-Consent':'field-journal'}});
      if (mine !== gpsGeneration) return;
      const capture = report.journal_capture, fix = capture?.snapshot;
      const age = (Date.now()-Date.parse(fix?.fix_at_utc))/1000;
      if (report.status !== 'fix' || !fix || fix.source !== 'gpsd' || !Number.isFinite(age) || age < -3 || age > 15 || !Number.isFinite(fix.accuracy_m) || !validCoordinates(fix.latitude,fix.longitude) || typeof capture.token !== 'string') {
        renderLocation('No fresh GPS fix with known accuracy. Previous location unchanged.'); return;
      }
      attach(fix,{source:'gpsd',token:capture.token});
    } catch (_) { if (mine === gpsGeneration) renderLocation('Local GPS unavailable. Previous location unchanged.'); }
    finally { if (mine === gpsGeneration) { cancelGps(); $('cancel-gps').hidden = true; $('map').hidden = !selected?.location || locationChange !== undefined || manualPending; } }
  }
  function validCoordinates(lat,lon) { return Number.isFinite(lat)&&Number.isFinite(lon)&&Math.abs(lat)<=90&&Math.abs(lon)<=180; }
  for (const name of ['latitude','longitude']) $(name).addEventListener('input',()=>{
    cancelGps(); manualPending=true;dirty=true;renderLocation('Manual coordinates not yet attached.');
  });
  $('gps').addEventListener('click',readGps);
  $('cancel-gps').addEventListener('click',()=>{if(!busy){cancelGps();renderLocation('GPS read canceled; previous location unchanged.');}});
  $('location-clear').addEventListener('click',()=>{if(!busy)attach(null,null);});
  $('manual').addEventListener('click',()=>{
    if(busy)return;
    const a=$('latitude').value.trim(), b=$('longitude').value.trim(), lat=Number(a),lon=Number(b);
    if(!a||!b||!validCoordinates(lat,lon)){renderLocation('Enter both valid manual coordinates.');return;}
    const location={source:'manual',latitude:lat,longitude:lon};attach(location,location);
  });
  $('map').addEventListener('click',()=>{
    const location=selected?.location;
    if(busy||gpsPending||locationChange!==undefined||manualPending||!location||!validCoordinates(location.latitude,location.longitude))return;
    if(!window.OpenRFMapFeatureInfo?.snap?.(location.longitude,location.latitude))renderLocation('Map is not ready. Try again.');
  });
  // Media changes are separate explicit transactions on a saved entry.
  const mediaBase = '/api/journal/media', mediaMax = 4*1024*1024;
  let mediaEpoch=0, captureEpoch=0, mediaDraft=null, stream=null, recorder=null, captureTimer=null, previewUrl=null, capturePending=false;
  const mediaStatus = message => { $('media-status').textContent=message; };
  function dropPreview() {
    const audio=$('media-preview').querySelector?.('audio');
    if(audio){audio.pause();audio.removeAttribute('src');audio.load();}
    if(previewUrl) URL.revokeObjectURL(previewUrl);
    previewUrl=null; $('media-preview').replaceChildren();
  }
  function stopCapture(discard=true) {
    if(discard) captureEpoch++;
    if(captureTimer!==null){clearTimeout(captureTimer);captureTimer=null;}
    const finalizing=!discard && !!recorder;
    if(recorder && recorder.state !== 'inactive') recorder.stop();
    recorder=null;
    if(stream) stream.getTracks().forEach(track=>track.stop());
    stream=null; capturePending=finalizing;
    $('camera-preview').srcObject=null; $('camera-preview').hidden=true;
    $('photo').hidden=true; $('stop-capture').hidden=!finalizing;
  }
  function setDraft(file) {
    dropPreview();mediaDraft=file;
    $('media-draft-preview').disabled=!file || busy;
    $('media-draft').textContent=file?`${file.name} · ${file.size.toLocaleString()} bytes · not attached yet`:'No file selected.';
  }
  function resetMedia() {
    mediaEpoch++; stopCapture(); dropPreview(); setDraft(null);
    $('media-file').value=''; $('media-list').replaceChildren();
    $('media-controls').hidden=true; mediaStatus('');
  }
  function mediaReady() {
    if(!selected || busy || dirty || gpsPending || capturePending) {
      mediaStatus('Save or discard note changes and finish any capture before managing attachments.'); return false;
    }
    return true;
  }
  function chooseMedia(file) {
    if(!file) return;
    if(!file.size || file.size>mediaMax){mediaStatus('Choose a nonempty file up to 4 MiB.');setDraft(null);return;}
    const mime=file.type.split(';')[0].replace('audio/x-wav','audio/wav');
    if(!['image/jpeg','image/png','image/webp','audio/wav','audio/ogg','audio/webm'].includes(mime)){mediaStatus('Unsupported format. Choose JPEG, PNG, WebP, WAV, Ogg or WebM audio.');setDraft(null);return;}
    setDraft(file); mediaStatus('Select Attach to save this file locally.');
  }
  async function loadMedia() {
    if(!selected)return;
    const mine=++mediaEpoch, ident=selected.id;
    dropPreview(); $('media-list').replaceChildren(); mediaStatus('Loading attachments…');
    try {
      const result=await api(mediaBase+'?id='+encodeURIComponent(ident),'GET');
      if(mine!==mediaEpoch || selected?.id!==ident)return;
      const stale=result.revision!==selected.revision;
      mediaStatus(`${result.attachments.length}/8 attachments · ${(result.used_bytes/1048576).toFixed(2)} of 32 MiB used`+(stale?' · Entry changed; reselect it before changing attachments.':''));
      for(const attachment of result.attachments){
        const row=element('div','','journal-entry');
        row.append(element('strong',attachment.name),element('span',`${attachment.mime} · ${attachment.size.toLocaleString()} bytes`,'small muted'));
        const actions=element('div','','field-context-actions');
        const preview=element('button','Preview','btn outline');preview.type='button';
        const download=element('a','Download','btn outline');
        download.href=mediaBase+'/content?id='+encodeURIComponent(ident)+'&attachment_id='+encodeURIComponent(attachment.id);
        download.download='';
        const remove=element('button','Remove','btn outline');remove.type='button';remove.disabled=stale;
        preview.addEventListener('click',()=>previewMedia(ident,attachment));
        remove.addEventListener('click',()=>removeMedia(ident,attachment.id));
        actions.append(preview,download,remove);row.append(actions);$('media-list').append(row);
      }
    }catch(_){if(mine===mediaEpoch)mediaStatus('Could not load attachments. Try again.');}
  }
  async function previewMedia(ident,attachment){
    if(busy || selected?.id!==ident)return;
    const mine=++mediaEpoch;dropPreview();
    try{
      const response=await OpenRFCore.request(mediaBase+'/content?id='+encodeURIComponent(ident)+'&attachment_id='+encodeURIComponent(attachment.id),{cache:'no-store'});
      if(!response.ok)throw new Error('Preview unavailable');
      const blob=await response.blob();
      if(mine!==mediaEpoch || selected?.id!==ident)return;
      if(blob.type!==attachment.mime || blob.size!==attachment.size || blob.size>mediaMax)throw new Error('Unexpected preview data');
      previewUrl=URL.createObjectURL(blob);
      const media=element(attachment.mime.startsWith('image/')?'img':'audio','');
      if(attachment.mime.startsWith('image/'))media.alt=attachment.name;else {media.controls=true;media.preload='none';}
      media.src=previewUrl; $('media-preview').append(media);
    }catch(_){if(mine===mediaEpoch)mediaStatus('Preview unavailable. Download the original file if needed.');}
  }
  function encodeFile(file){
    return new Promise((resolve,reject)=>{
      const reader=new FileReader();reader.onerror=()=>reject(new Error('Could not read selected file.'));
      reader.onload=()=>resolve(String(reader.result).split(',')[1]);reader.readAsDataURL(file);
    });
  }
  async function addMedia(){
    if(!mediaReady() || !mediaDraft)return;
    const file=mediaDraft, ident=selected.id, revision=selected.revision;
    setBusy(true);
    try{
      const mime=file.type.split(';')[0].replace('audio/x-wav','audio/wav');
      const result=await api(mediaBase,'POST',{id:ident,revision,name:file.name,mime,data:await encodeFile(file)});
      selected={...selected,revision:result.revision};setDraft(null);$('media-file').value='';
      await loadMedia();await load(page);status('Attachment saved locally.');
    }catch(error){mediaStatus(error.message || 'Could not attach file. Selection retained.');}
    finally{setBusy(false);}
  }
  async function removeMedia(ident,attachment_id){
    if(!mediaReady() || selected.id!==ident || !window.confirm('Remove this attachment? Existing backups may still contain it.'))return;
    setBusy(true);
    try{
      const result=await api(mediaBase+'/remove','POST',{id:ident,revision:selected.revision,attachment_id});
      selected={...selected,revision:result.revision};await loadMedia();await load(page);status('Attachment removed.');
    }catch(error){mediaStatus(error.message || 'Could not remove attachment.');}
    finally{setBusy(false);}
  }
  async function startCapture(kind){
    if(!mediaReady())return;
    stopCapture();setDraft(null);$('media-file').value='';
    if(!navigator.mediaDevices?.getUserMedia || (kind==='audio' && typeof MediaRecorder==='undefined')){
      mediaStatus('Browser capture is unavailable. Choose an existing file instead.');return;
    }
    const mine=++captureEpoch;capturePending=true;
    $('stop-capture').hidden=false;mediaStatus('Waiting for device permission…');
    try{
      const opened=await navigator.mediaDevices.getUserMedia(kind==='audio'?{audio:true,video:false}:{audio:false,video:{width:{ideal:1280},height:{ideal:720}}});
      if(mine!==captureEpoch || !selected){opened.getTracks().forEach(t=>t.stop());return;}
      stream=opened;
      if(kind==='photo'){
        $('camera-preview').srcObject=stream;$('camera-preview').hidden=false;$('photo').hidden=false;
        mediaStatus('Camera active. Take photo or stop capture.');
        captureTimer=setTimeout(()=>{stopCapture();mediaStatus('Camera timed out.');},30000);return;
      }
      const mime=['audio/webm;codecs=opus','audio/ogg;codecs=opus','audio/webm','audio/ogg'].find(t=>MediaRecorder.isTypeSupported(t));
      if(!mime)throw new Error('No supported recording format');
      const active=new MediaRecorder(stream,{mimeType:mime,audioBitsPerSecond:64000});recorder=active;
      const chunks=[];let size=0, overflow=false;
      active.ondataavailable=e=>{if(mine!==captureEpoch)return;size+=e.data.size;if(size>mediaMax){overflow=true;stopCapture();mediaStatus('Recording exceeded 4 MiB.');}else chunks.push(e.data);};
      active.onerror=()=>{if(mine===captureEpoch){stopCapture();mediaStatus('Recording failed.');}};
      active.onstop=()=>{
        if(mine!==captureEpoch||overflow)return;
        const type=active.mimeType.split(';')[0];stopCapture();
        chooseMedia(new File(chunks,'voice-'+Date.now()+(type==='audio/ogg'?'.ogg':'.webm'),{type}));
      };
      active.start(500);mediaStatus('Recording voice locally. Stop to review and attach.');
      captureTimer=setTimeout(()=>{if(mine===captureEpoch && recorder===active)stopCapture(false);},30000);
    }catch(_){if(mine===captureEpoch){stopCapture();mediaStatus('Capture unavailable or permission denied. Choose an existing file instead.');}}
  }
  $('media-open').addEventListener('click',()=>{if(mediaReady()){$('media-controls').hidden=false;loadMedia();}});
  $('media-file').addEventListener('change',()=>{if(!busy){stopCapture();setDraft(null);chooseMedia($('media-file').files?.[0]);}});
  $('media-clear').addEventListener('click',()=>{if(!busy){stopCapture();setDraft(null);$('media-file').value='';mediaStatus('Selection cleared.');}});
  $('media-add').addEventListener('click',addMedia);
  $('media-draft-preview').addEventListener('click',()=>{
    if(busy || !mediaDraft)return;
    mediaEpoch++;dropPreview();previewUrl=URL.createObjectURL(mediaDraft);
    const image=mediaDraft.type.startsWith('image/'), media=element(image?'img':'audio','');
    if(image)media.alt=mediaDraft.name;else {media.controls=true;media.preload='none';}
    media.src=previewUrl;$('media-preview').append(media);
  });
  $('camera').addEventListener('click',()=>startCapture('photo'));
  $('mic').addEventListener('click',()=>startCapture('audio'));
  $('stop-capture').addEventListener('click',()=>{if(!busy){if(recorder){stopCapture(false);}else{stopCapture();mediaStatus('Capture canceled.');}}});
  $('photo').addEventListener('click',()=>{
    const video=$('camera-preview');if(busy||!stream||!video.videoWidth||!video.videoHeight)return;
    const mine=captureEpoch, canvas=document.createElement('canvas');
    const scale=Math.min(1,1280/video.videoWidth,960/video.videoHeight);
    canvas.width=Math.max(1,Math.round(video.videoWidth*scale));canvas.height=Math.max(1,Math.round(video.videoHeight*scale));
    const context=canvas.getContext('2d');if(!context)return;
    context.drawImage(video,0,0,canvas.width,canvas.height);
    canvas.toBlob(blob=>{if(mine!==captureEpoch)return;stopCapture();if(blob)chooseMedia(new File([blob],'photo-'+Date.now()+'.jpg',{type:'image/jpeg'}));else mediaStatus('Photo capture failed.');},'image/jpeg',0.85);
  });
  // Workspace transitions and tab hiding release hardware immediately; a late
  // permission result is invalidated by the capture generation.
  if(typeof MutationObserver!=='undefined'){
    const workspace=document.getElementById('page-field-journal');
    new MutationObserver(()=>{if(!workspace.classList.contains('active')){mediaEpoch++;stopCapture();dropPreview();}}).observe(workspace,{attributes:true,attributeFilter:['class']});
    document.addEventListener('visibilitychange',()=>{if(document.hidden){mediaEpoch++;stopCapture();dropPreview();}});
    window.addEventListener('pagehide',()=>{mediaEpoch++;stopCapture();dropPreview();});
  }
  function allowDiscard() { return !(dirty || mediaDraft || capturePending) || window.confirm('Discard unsaved journal changes or media selection?'); }
  function edit(entry) {
    resetMedia();
    selected = entry;
    $('media-panel').hidden = !entry; $('media-hint').hidden = !!entry;
    cancelGps(); clearManual(); locationChange = undefined; draftLocation = entry?.location || null; renderLocation();
    $('title').value = entry?.title || '';
    $('note').value = entry?.note || '';
    $('category').value = entry?.category || 'General';
    $('tags').value = (entry?.tags || []).join(', ');
    $('editor-heading').textContent = entry ? 'Edit entry' : 'New entry';
    $('delete').hidden = !entry;
    dirty = false;
    status(entry ? 'Editing saved entry. Changes are not saved automatically.' : 'New entry — not yet saved.');
  }
  function element(tag, text, className) {
    const node = document.createElement(tag);
    node.textContent = text;
    if (className) node.className = className;
    return node;
  }
  function dateLabel(value) { return new Date(value).toLocaleString(); }
  async function load(target = 1) {
    const request = ++generation;
    $('list-status').textContent = 'Loading local journal…';
    $('prev').disabled = $('next').disabled = true;
    try {
      const params = new URLSearchParams({...filters, page:String(target)});
      const result = await api(base + '?' + params.toString(), 'GET');
      if (request !== generation) return;
      if (!result.entries.length && target > 1) return load(target-1);
      page = result.page;
      $('list').replaceChildren();
      for (const entry of result.entries) {
        const item = element('button','','journal-entry');
        item.type = 'button';
        item.append(element('strong',entry.title), element('span',entry.category + ' · ' + dateLabel(entry.created_at_utc),'small muted'),
          element('span',entry.note.length > 180 ? entry.note.slice(0,180) + '…' : entry.note,'journal-preview'));
        if (entry.tags.length) item.append(element('span',entry.tags.join(' · '),'small muted'));
        if (entry.location) item.append(element('span',describeLocation(entry.location),'small muted'));
        item.addEventListener('click',()=>{if (!busy && allowDiscard()) { edit(entry); $('title').focus(); }});
        $('list').append(item);
      }
      $('list-status').textContent = result.entries.length ? `${result.entries.length} entries on this page · ${sortLabels[filters.sort]}` : 'No matching entries.';
      $('page').textContent = 'Page ' + page;
      $('prev').disabled = page <= 1;
      $('next').disabled = !result.has_more;
    } catch (_) {
      if (request !== generation) return;
      $('list').replaceChildren();
      $('list-status').textContent = 'Could not load journal. Select Search / refresh to retry.';
    }
  }
  for (const key of fields) $(key).addEventListener('input',()=>{dirty=true;});
  $('new').addEventListener('click',()=>{if (!busy && allowDiscard()) edit(null);});
  $('form').addEventListener('submit',async event=>{
    event.preventDefault();
    if (busy) return;
    if (capturePending || mediaDraft) {status('Attach or clear the selected media, or stop capture, before saving.');return;}
    if (gpsPending || manualPending) {status('Finish or cancel the GPS read, or attach manual coordinates before saving.');return;}
    const body = {title:$('title').value,note:$('note').value,category:$('category').value,tags:$('tags').value.split(',').map(t=>t.trim()).filter(Boolean)};
    if (locationChange !== undefined) body.location = locationChange;
    const path = selected ? base + '/update' : base;
    if (selected) Object.assign(body,{id:selected.id,revision:selected.revision});
    setBusy(true);
    try {
      const result = await api(path,'POST',body);
      edit(result.entry);
      status('Entry saved locally.');
      await load(1);
    } catch (error) { status(error.message || 'Could not save entry. Draft retained.'); }
    finally { setBusy(false); }
  });
  $('delete').addEventListener('click',async()=>{
    if (busy || !selected || !window.confirm('Delete this saved journal entry and discard any edits? Existing backups may still contain it.')) return;
    setBusy(true);
    try {
      await api(base+'/delete','POST',{id:selected.id,revision:selected.revision});
      edit(null);status('Entry deleted.');await load(page);
    } catch (error) { status(error.message || 'Could not delete entry.'); }
    finally { setBusy(false); }
  });
  function applyFilters() {
    filters = {q:$('query').value, category:$('filter-category').value, tag:$('filter-tag').value, sort:$('sort').value || 'newest'};
    load(1);
  }
  $('filter').addEventListener('submit',event=>{event.preventDefault();applyFilters();});
  $('sort').addEventListener('change',applyFilters);
  $('filter-category').addEventListener('change',applyFilters);
  $('reset').addEventListener('click',()=>{
    $('query').value = $('filter-category').value = $('filter-tag').value = '';
    $('sort').value = 'newest';
    applyFilters();
  });
  $('prev').addEventListener('click',()=>{if(page>1)load(page-1);});
  $('next').addEventListener('click',()=>load(page+1));
  document.addEventListener('openrf:field-journal-shown',()=>load(page));
  window.addEventListener('beforeunload',event=>{if(dirty || busy || gpsPending || capturePending || mediaDraft){event.preventDefault();event.returnValue='';}});
})();
