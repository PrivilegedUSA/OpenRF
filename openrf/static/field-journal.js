/* Private field journal. Only explicit writes; all user content is plain DOM text. */
(() => {
  'use strict';
  const $ = name => document.getElementById('journal-' + name);
  if (!$('form')) return;
  const base = '/api/journal/entries';
  const api = (path, method, body) => OpenRFCore.jsonRequest(path, method, body, {noStore:true});
  let selected = null, dirty = false, busy = false, page = 1, generation = 0;
  let filters = {q:'', category:''};
  const fields = ['title','note','category','tags'];
  const status = message => { $('status').textContent = message; };
  function setBusy(value) {
    busy = value;
    for (const key of [...fields,'save','new','delete']) $(key).disabled = value;
  }
  function allowDiscard() { return !dirty || window.confirm('Discard unsaved journal changes?'); }
  function edit(entry) {
    selected = entry;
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
        item.addEventListener('click',()=>{if (!busy && allowDiscard()) edit(entry);});
        $('list').append(item);
      }
      $('list-status').textContent = result.entries.length ? `${result.entries.length} entries on this page · newest created first` : 'No matching entries.';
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
    const body = {title:$('title').value,note:$('note').value,category:$('category').value,tags:$('tags').value.split(',').map(t=>t.trim()).filter(Boolean)};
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
  $('filter').addEventListener('submit',event=>{event.preventDefault();filters={q:$('query').value,category:$('filter-category').value};load(1);});
  $('prev').addEventListener('click',()=>{if(page>1)load(page-1);});
  $('next').addEventListener('click',()=>load(page+1));
  document.addEventListener('openrf:field-journal-shown',()=>load(page));
  window.addEventListener('beforeunload',event=>{if(dirty || busy){event.preventDefault();event.returnValue='';}});
})();
