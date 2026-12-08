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
  function allowDiscard() { return !dirty || window.confirm('Discard unsaved journal changes?'); }
  function edit(entry) {
    selected = entry;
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
  window.addEventListener('beforeunload',event=>{if(dirty || busy || gpsPending){event.preventDefault();event.returnValue='';}});
})();
