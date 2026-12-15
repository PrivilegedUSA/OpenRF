'use strict';
(() => {
  const $=id=>document.getElementById('survival-library-'+id);
  const endpoint='/api/emergency/survival-library';
  let offset=0, sequence=0, busy=false, timer, readerTimer;
  const storageLabels={not_configured:'No folder configured',available:'Available',unavailable:'Unavailable — reconnect the storage',directory_changed:'Directory identity changed — verify the drive and save the folder again'};
  const fileLabels={present:'Indexed',missing:'Missing',unknown:'Unconfirmed — rescan',storage_unavailable:'Storage unavailable',changed_since_scan:'Changed — rescan',missing_or_unreadable:'Missing or unreadable'};
  const bytes=n=>n==null?'Not available':n===0?'0 B':`${(n/1024**Math.min(4,Math.floor(Math.log(n)/Math.log(1024)))).toFixed(1)} ${['B','KiB','MiB','GiB','TiB'][Math.min(4,Math.floor(Math.log(n)/Math.log(1024)))]}`;
  async function api(path='',body){
    return OpenRFCore.requestJSON(endpoint+path,body===undefined?{cache:'no-store'}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  }
  function message(value){$('status').textContent=value;}
  function controls(active){busy=active;for(const id of ['root','scan','refresh','search','prev','next','default','stop'])$(id).disabled=active;
    $('form').querySelector('button[type="submit"]').disabled=active;
    if(!active){$('prev').disabled=true;$('next').disabled=true;}}
  let activeReader=null, articleSeq=0, articleOffset=0, articleQuery='', articlePage=null, articleBusy=false, savedSeq=0;
  function resetArticle(){
    ++articleSeq;articleOffset=0;articleQuery='';articlePage=null;articleBusy=false;
    $('article-results').replaceChildren();$('article-prev').disabled=true;$('article-next').disabled=true;$('article-native').disabled=true;
    $('article-status').textContent='Open an indexed ZIM, then search inside it. Full-text search depends on the archive.';
  }
  function navigateReader(path){
    if(!activeReader)throw Error('Reader stopped.');
    const base=new URL(activeReader.url),target=new URL(path,base);
    if(target.origin!==base.origin)throw Error('External reader location blocked.');
    $('frame').setAttribute('src',target.href);
  }
  function renderReader(reader){
    const frame=$('frame');
    // A trusted native reader must use a separate loopback port, never the
    // privileged app origin (including its localhost/127.0.0.1 aliases).
    const candidate=reader?.enabled!==false && reader?.state==='running' && /^http:\/\/127\.0\.0\.1:\d+\/$/.test(reader.url||'');
    let running=false;
    if(candidate){
      try{const url=new URL(reader.url);running=Boolean(url.port)&&url.port!==window.location.port;}catch(_){}
    }
    $('reader-state').textContent=running?`Reading: ${reader.archive}${reader.access==='unauthenticated_loopback'?' — Local reader is not password-protected; trusted, non-sensitive archives only.':''}`:reader?.error||'Reader stopped. Select Open ZIM beside an indexed archive.';
    $('stop').disabled=busy||!running;
    const next=running?reader:null;
    const changed=(activeReader?.session||null)!==(next?.session||null)||(activeReader?.url||null)!==(next?.url||null);
    activeReader=next;
    if(changed)resetArticle();
    for(const id of ['reader-home','reader-favorite','article-query','article-submit'])$(id).disabled=busy||!running||(id==='article-submit'&&articleBusy);
    if(running){if(changed||!frame.hasAttribute('src'))frame.setAttribute('src',reader.url);frame.hidden=false;}
    else{frame.hidden=true;frame.removeAttribute('src');}
    clearTimeout(readerTimer);
    if(running)readerTimer=setTimeout(()=>{if(!busy)load();},5000);
  }
  async function load(){
    const current=++sequence;
    try{
      const result=await api('?'+new URLSearchParams({q:$('search').value,offset:String(offset),format:$('format').value,category:$('category').value}));
      if(current!==sequence)return;
      const state=result.status;
      if(shareRoot!==state.root){shareRoot=state.root;shareSelected.clear();renderShareSelection();}
      if(document.activeElement!==$('root'))$('root').value=state.root||'';
      $('state').textContent=`Storage: ${storageLabels[state.storage]||state.storage}`;
      $('space').textContent=`Free: ${bytes(state.free_bytes)} · Total: ${bytes(state.total_bytes)}`;
      $('kiwix').textContent=result.reader?.enabled===false?`Kiwix: ${result.reader.error||'disabled by launch security policy.'}`:state.kiwix_serve?`Kiwix: installed${result.reader?.isolation==='landlock'?' — Landlock policy':result.reader?.isolation==='trusted-local'?' — unisolated trusted-local mode':''}.`:'Kiwix: not installed. Optional Linux package: kiwix-tools.';
      renderReader(result.reader);
      $('results').replaceChildren();
      for(const file of result.resources){
        const card=document.createElement('article');card.className='emergency-record';
        const name=document.createElement('strong');name.textContent=file.title||file.relative_path;name.style.overflowWrap='anywhere';
        const meta=document.createElement('p');meta.className='muted small';meta.textContent=`${file.format.toUpperCase()} · ${bytes(file.size_bytes)} · ${fileLabels[file.availability]||file.availability}`;
        card.append(name,meta);
        if(file.title||file.category||file.notes){const details=document.createElement('p');details.className='small muted';details.textContent=[file.title?file.relative_path:'',file.category,file.notes].filter(Boolean).join(' · ');card.append(details);}
        if(file.format==='zim'&&file.availability==='present'){
          const open=document.createElement('button');open.type='button';open.className='btn outline';open.textContent='Open ZIM';open.disabled=busy||!state.kiwix_serve||result.reader?.enabled===false;
          open.addEventListener('click',()=>mutate('/reader/start',{confirm:true,archive:file.relative_path}));card.append(open);
          const favorite=makeButton('Favorite archive',()=>readingAction('favorite',{archive:file.relative_path}));card.append(favorite);
        }
        if(file.format!=='zim'&&file.availability==='present'){
          if(['map','file'].includes(file.format)){const note=document.createElement('p');note.className='small muted';note.textContent='Download-only transfer file; use a compatible external reader.';card.append(note);}
          else card.append(makeButton('Open '+file.format.toUpperCase(),()=>openDocument(file)));
          card.append(makeButton('Edit details',()=>editDetails(file)));
        }
        if(file.availability==='present'&&file.revision)card.append(shareSelectButton(file));
        $('results').append(card);
      }
      $('prev').disabled=busy||offset===0;$('next').disabled=busy||!result.has_more;
      message(result.resources.length?`Showing ${offset+1}–${offset+result.resources.length} indexed file(s). Search includes saved titles, categories and notes.`:'No matching indexed files. Save a folder and scan to discover existing archives.');
    }catch(e){if(current===sequence){$('results').replaceChildren();$('state').textContent='Inventory unavailable';$('space').textContent='';$('kiwix').textContent='';renderReader(null);$('prev').disabled=true;$('next').disabled=true;message(e.message);}}
  }
  async function mutate(path,body){
    if(busy)return;if(path==='/storage'||path==='/default-storage'){shareSelected.clear();renderShareSelection();closeDocument();$('metadata-form').hidden=true;metadataFile=null;}clearTimeout(timer);++sequence;controls(true);message(path==='/scan'?'Scanning local filenames…':path==='/reader/start'?'Starting local Kiwix reader…':path==='/reader/stop'?'Stopping reader…':'Saving folder…');
    const storageAction=['/storage','/default-storage','/scan'].includes(path);
    if(storageAction)$('storage-action').textContent=path==='/scan'?'Scanning local filenames…':'Saving folder…';
    let notice;
    try{const result=await api(path,body);offset=0;notice=path==='/scan'?`Scan ${result.state}: ${result.indexed} indexed. ${result.errors?.[0]||''}`:path==='/reader/start'?'Reader ready.':path==='/reader/stop'?'Reader stopped.':'Storage folder saved. Scan when ready.';}
    catch(e){notice=e.message;}
    finally{controls(false);await load();message(notice);if(storageAction)$('storage-action').textContent=notice;browseCatalog();loadSaved();if(path==='/reader/start'&&activeReader)$('reader').scrollIntoView?.({block:'start'});}
  }
  $('form').addEventListener('submit',event=>{event.preventDefault();mutate('/storage',{confirm:true,path:$('root').value});});
  $('default').addEventListener('click',()=>mutate('/default-storage',{confirm:true}));
  $('stop').addEventListener('click',()=>mutate('/reader/stop',{confirm:true}));
  $('scan').addEventListener('click',()=>mutate('/scan',{confirm:true}));
  $('refresh').addEventListener('click',()=>{offset=0;load();});
  $('search').addEventListener('input',()=>{clearTimeout(timer);offset=0;timer=setTimeout(load,180);});
  for(const field of ['format','category'])$(field).addEventListener('change',()=>{offset=0;load();});
  $('prev').addEventListener('click',()=>{offset=Math.max(0,offset-100);load();});
  $('next').addEventListener('click',()=>{offset+=100;load();});
  document.addEventListener('openrf:emergency-shown',()=>{if(!busy)load();});
  document.getElementById('emergency-tab-library').addEventListener('click',()=>{if(!busy)load();});
  function makeButton(label,click){const button=document.createElement('button');button.type='button';button.className='btn outline';button.textContent=label;button.addEventListener('click',click);return button;}
  function cleanEntry(item){const {archive,root,fingerprint,path,title}=item;return {archive,root,fingerprint,path,title};}
  async function readingAction(action,body){
    if(busy)return;
    $('saved-status').textContent='Working…';
    try{
      if(action==='open'){clearTimeout(readerTimer);++sequence;controls(true);}
      const result=await api('/reader/'+action,{confirm:true,...body});
      if(action==='open'){
        controls(false);renderReader(result.reader);navigateReader(result.path);await load();
        $('reader').scrollIntoView({block:'start'});
      }
      $('saved-status').textContent=action==='bookmark'||action==='favorite'?'Saved on this device.':action==='remove'?'Bookmark removed.':'Reading list updated.';
      if(action==='bookmark'||action==='favorite')$('saved-panel').open=true;
      await loadSaved();
    }catch(e){$('saved-status').textContent=e.message;$('article-status').textContent=e.message;$('saved-panel').open=true;
      if(action==='open'){controls(false);await load();}}
  }
  document.addEventListener('openrf:survival-source-open',e=>{if(e.detail)readingAction('open',{entry:cleanEntry(e.detail)});});
  async function searchArticles(){
    if(!activeReader||busy||articleBusy)return;
    const seq=++articleSeq,session=activeReader.session;articleBusy=true;articlePage=null;
    $('article-submit').disabled=true;$('article-prev').disabled=true;$('article-next').disabled=true;$('article-native').disabled=true;
    $('article-results').replaceChildren();$('article-status').textContent='Searching local archive…';
    try{
      const data=await api('/reader/search',{confirm:true,query:articleQuery,offset:articleOffset});
      if(seq!==articleSeq||data.session!==session||activeReader?.session!==session)return;
      articlePage=data;
      for(const item of data.results){
        const entry=cleanEntry({...data,...item});
        const card=document.createElement('article');card.className='emergency-record';
        const title=document.createElement('strong');title.textContent=item.title;
        const actions=document.createElement('div');actions.className='button-line';
        actions.append(makeButton('Read',()=>readingAction('open',{entry})),makeButton('Bookmark',()=>readingAction('bookmark',{entry})));card.append(title,actions);$('article-results').append(card);
      }
      $('article-status').textContent=data.results.length?`Showing ${articleOffset+1}–${articleOffset+data.results.length} article links from ${data.archive}.`:'No article links recognized. Open native search results to check for matches or an unsupported index.';
      $('article-prev').disabled=articleOffset===0;$('article-next').disabled=!data.has_more;$('article-native').disabled=false;
    }catch(e){if(seq===articleSeq)$('article-status').textContent=e.message;}
    finally{if(seq===articleSeq){articleBusy=false;$('article-submit').disabled=!activeReader||busy;}}
  }
  $('article-form').addEventListener('submit',event=>{event.preventDefault();if(articleBusy)return;articleQuery=$('article-query').value.trim();articleOffset=0;searchArticles();});
  $('article-prev').addEventListener('click',()=>{articleOffset=Math.max(0,articleOffset-25);searchArticles();});
  $('article-next').addEventListener('click',()=>{articleOffset+=25;searchArticles();});
  $('article-native').addEventListener('click',()=>{if(articlePage&&activeReader?.session===articlePage.session)navigateReader(articlePage.native_path);});
  $('reader-home').addEventListener('click',()=>{if(activeReader)navigateReader('/');});
  $('reader-favorite').addEventListener('click',()=>{if(activeReader)readingAction('favorite',{archive:activeReader.archive});});
  async function loadSaved(){
    if(!$('saved-panel').open)return;
    const seq=++savedSeq;
    try{
      const data=await api('/reader/saved');if(seq!==savedSeq)return;
      $('history-enabled').checked=data.history_enabled;
      for(const [id,items] of [['bookmarks',data.bookmarks],['history',data.history]]){
        const list=$(id);list.replaceChildren();
        if(!items.length){const empty=document.createElement('p');empty.className='small muted';empty.textContent='Nothing saved yet.';list.append(empty);}
        for(const item of items){
          const entry=cleanEntry(item);const card=document.createElement('article');card.className='emergency-record';
          const title=document.createElement('strong');title.textContent=item.title;
          const meta=document.createElement('p');meta.className='small muted';meta.textContent=`${item.path==='/'?'Archive favorite':'Article'} · ${item.archive}${item.last_open?' · '+new Date(item.last_open).toLocaleString():''}`;
          const actions=document.createElement('div');actions.className='button-line';
          actions.append(makeButton('Open',()=>readingAction('open',{entry})),makeButton(item.bookmarked?'Remove bookmark':'Bookmark',()=>readingAction(item.bookmarked?'remove':'bookmark',{entry})));
          card.append(title,meta,actions);list.append(card);
        }
      }
    }catch(e){if(seq===savedSeq)$('saved-status').textContent=e.message;}
  }
  $('saved-panel').addEventListener('toggle',loadSaved);$('saved-refresh').addEventListener('click',loadSaved);
  $('history-enabled').addEventListener('change',()=>readingAction('history',{enabled:$('history-enabled').checked,clear:false}));
  $('history-clear').addEventListener('click',()=>{if(confirm('Clear local reading history? Bookmarks and favorites will be kept.'))readingAction('history',{enabled:null,clear:true});});
  document.addEventListener('openrf:emergency-shown',loadSaved);document.getElementById('emergency-tab-library').addEventListener('click',loadSaved);
  // Personal files: text-only previews; browser-native PDF and media.
  let documentFile=null, documentChapter=0, documentSeq=0, metadataFile=null;
  function closeDocument(){
    ++documentSeq;documentFile=null;$('document-view').hidden=true;
    $('document-content').replaceChildren();
  }
  async function openDocument(file,chapter=0){
    const seq=++documentSeq;documentFile=file;documentChapter=chapter;
    $('documents').open=true;$('document-view').hidden=false;$('documents').scrollIntoView?.({block:'start'});
    $('document-name').textContent=file.title||file.relative_path;
    $('document-content').replaceChildren();$('document-status').textContent='Opening local document…';
    $('chapter-prev').hidden=true;$('chapter-next').hidden=true;
    try{
      const data=await api('/document?'+new URLSearchParams({file:file.relative_path,revision:file.revision,chapter:String(chapter)}));
      if(seq!==documentSeq)return;
      const content=$('document-content');
      if(['text','html','epub'].includes(data.mode)){
        const text=document.createElement('div');text.style.whiteSpace='pre-wrap';text.style.overflowWrap='anywhere';text.textContent=data.text;content.append(text);
        $('document-status').textContent=data.mode==='epub'?`Chapter ${data.chapter+1} of ${data.chapters} · Text-only preview`:data.truncated?'Preview limited to first 2 MiB.':data.mode==='html'?'Text-only preview; scripts, images and links are not loaded.':'Plain text preview';
        if(data.mode==='epub'){$('chapter-prev').hidden=chapter===0;$('chapter-next').hidden=chapter+1>=data.chapters;}
      }else{
        const url=endpoint+'/document/media?'+new URLSearchParams({file:file.relative_path,revision:file.revision});
        const link=document.createElement('a');link.href=url;link.target='_blank';link.rel='noopener noreferrer';link.textContent=data.mode==='pdf'?'Open PDF in browser viewer':'Open media in browser';
        if(data.mode==='audio'||data.mode==='video'){
          const player=document.createElement(data.mode);player.controls=true;player.preload='metadata';player.src=url;player.style.maxWidth='100%';player.style.width='100%';
          player.addEventListener('error',()=>{$('document-status').textContent='Playback unavailable. Check file format and browser codec support.';});content.append(player);
        }
        content.append(link);const download=document.createElement('a');download.href=url+'&download=1';download.textContent='Save original file';download.style.marginLeft='1em';content.append(download);$('document-status').textContent=data.mode==='pdf'?'Uses your browser PDF viewer. Trusted documents only.':'Local playback; codec support depends on your browser.';
      }
    }catch(e){if(seq===documentSeq)$('document-status').textContent=e.message;}
  }
  $('document-close').addEventListener('click',closeDocument);
  $('chapter-prev').addEventListener('click',()=>{if(documentFile&&documentChapter>0)openDocument(documentFile,documentChapter-1);});
  $('chapter-next').addEventListener('click',()=>{if(documentFile)openDocument(documentFile,documentChapter+1);});
  function editDetails(file){
    metadataFile=file;$('documents').open=true;$('metadata-form').hidden=false;$('documents').scrollIntoView?.({block:'start'});
    $('metadata-file').textContent=file.relative_path;$('metadata-title').value=file.title||'';
    $('metadata-category').value=file.category||'';$('metadata-notes').value=file.notes||'';$('metadata-status').textContent='';
  }
  $('metadata-cancel').addEventListener('click',()=>{$('metadata-form').hidden=true;metadataFile=null;});
  $('metadata-form').addEventListener('submit',async event=>{
    event.preventDefault();if(!metadataFile)return;const file=metadataFile;
    try{await api('/document/metadata',{confirm:true,file:file.relative_path,revision:file.revision,title:$('metadata-title').value,category:$('metadata-category').value,notes:$('metadata-notes').value});
      if(metadataFile===file)$('metadata-status').textContent='Details saved locally.';load();
    }catch(e){if(metadataFile===file)$('metadata-status').textContent=e.message;}
  });
  $('import-form').addEventListener('submit',event=>{
    event.preventDefault();const file=$('import-file').files[0];if(!file)return;
    if(!file.size||file.size>256*1024**2){$('import-status').textContent='Choose a nonempty file up to 256 MiB, or copy larger files into the library folder and scan.';return;}
    if(!confirm(`Copy ${file.name} (${bytes(file.size)}) into the configured local library folder?`))return;
    const xhr=new XMLHttpRequest();xhr.open('POST',endpoint+'/document/import?'+new URLSearchParams({name:file.name}));
    xhr.setRequestHeader('Content-Type','application/octet-stream');xhr.setRequestHeader('X-OpenRF-Import','confirmed');
    $('import-submit').disabled=true;$('import-progress').hidden=false;$('import-progress').value=0;$('import-status').textContent='Copying file to local storage…';
    xhr.upload.onprogress=e=>{if(e.lengthComputable)$('import-progress').value=100*e.loaded/e.total;};
    xhr.onload=()=>{let result={};try{result=JSON.parse(xhr.responseText);}catch{}if(xhr.status===201){$('import-status').textContent='Imported and indexed.';$('import-file').value='';offset=0;load();}else $('import-status').textContent=result.error||`Import failed (${xhr.status}).`;};
    xhr.onerror=()=>{$('import-status').textContent='Local import connection failed; check storage and scan.';};
    xhr.onloadend=()=>{$('import-submit').disabled=false;$('import-progress').hidden=true;};
    xhr.send(file);
  });
  // Catalog calls are local except for the explicitly requested server refresh.
  let catalogOffset=0,catalogSequence=0,catalogPoll,catalogDebounce;
  const c=id=>$('catalog-'+id);
  const langName=code=>{try{return new Intl.DisplayNames(['en'],{type:'language'}).of(code)||code;}catch{return code;}};
  function options(el, values, label, display=x=>x){
    const previous=el.value;
    const option=(v,t)=>{const o=document.createElement('option');o.value=v;o.textContent=t;return o;};
    el.replaceChildren(option('',label),...values.map(v=>option(v,display(v))));
    el.value=values.includes(previous)?previous:'';
  }
  async function browseCatalog(){
    clearTimeout(catalogPoll);
    const seq=++catalogSequence;
    if(!c('panel').open)return;
    const params=new URLSearchParams({q:c('search').value,category:c('category').value,max_bytes:c('size').value,offset:String(catalogOffset)});
    try{
      const data=await api('/catalog?'+params);
      if(seq!==catalogSequence)return;
      options(c('category'),data.categories,'All categories');
      c('refresh').disabled=data.state==='refreshing';
      const snapshot=data.refreshed?`Cached ${new Date(data.refreshed).toLocaleString()} · ${data.total.toLocaleString()} English resources.`:'No catalog cached yet.';
      c('status').textContent=`${data.state==='refreshing'?'Refreshing catalog… ':data.error?'Refresh failed: '+data.error+' · ':''}${snapshot} ${data.matches} matching.`;
      c('results').replaceChildren();
      for(const item of data.resources){
        const card=document.createElement('article');card.className='emergency-record';
        const title=document.createElement('strong');title.textContent=item.title;
        const meta=document.createElement('p');meta.className='muted small';meta.textContent=[item.category,item.languages.map(langName).join(', '),bytes(item.size_bytes),item.updated||'Date not supplied'].join(' · ');
        const summary=document.createElement('p');summary.textContent=item.summary;
        const provenance=document.createElement('p');provenance.className='muted small';provenance.textContent=`${item.author||item.publisher||'Publisher not supplied'} · ${item.rights||'License not supplied in catalog'}`;
        const local=document.createElement('p');local.className='muted small';local.textContent=({matching_filename_and_size:'Local filename and size match (not integrity verified)',indexed_unverified:'Local filename indexed; availability or size not confirmed',not_indexed:'Not indexed locally'})[item.local_state];
        card.append(title,meta,summary,provenance,local);
        const download=document.createElement('button');download.type='button';download.className='btn outline';download.textContent='Download archive';download.disabled=!item.size_bytes||item.local_state==='matching_filename_and_size';
        download.addEventListener('click',()=>{if(confirm(`Download ${item.title} (${bytes(item.size_bytes)}) to the configured library folder?`))downloadAction('start',item.id);});card.append(download);
        if(item.possible_older_editions?.length){const older=document.createElement('p');older.className='muted small';older.textContent='Possible update to: '+item.possible_older_editions.join(', ')+'. Older files retained.';card.append(older);}
        c('results').append(card);
      }
      c('prev').disabled=catalogOffset===0;c('next').disabled=!data.has_more;
      if(data.state==='refreshing')catalogPoll=setTimeout(browseCatalog,1500);
    }catch(e){if(seq===catalogSequence){c('status').textContent=e.message;c('refresh').disabled=false;c('prev').disabled=true;c('next').disabled=true;}}
  }
  c('panel').addEventListener('toggle',browseCatalog);
  c('refresh').addEventListener('click',async()=>{
    c('refresh').disabled=true;
    try{await api('/catalog/refresh',{confirm:true});catalogOffset=0;await browseCatalog();}
    catch(e){c('status').textContent=e.message;c('refresh').disabled=false;}
  });
  function resetCatalog(){catalogOffset=0;browseCatalog();}
  c('search').addEventListener('input',()=>{clearTimeout(catalogDebounce);catalogDebounce=setTimeout(resetCatalog,180);});
  for(const name of ['category','size'])c(name).addEventListener('change',resetCatalog);
  c('prev').addEventListener('click',()=>{catalogOffset=Math.max(0,catalogOffset-50);browseCatalog();});
  c('next').addEventListener('click',()=>{catalogOffset+=50;browseCatalog();});
  document.addEventListener('openrf:emergency-shown',browseCatalog);
  document.getElementById('emergency-tab-library').addEventListener('click',browseCatalog);
  // Built-in handbook remains usable even if the backend, drive or catalog is unavailable.
  const handbook=$('handbook');
  const handbookEntries=[...handbook.querySelectorAll('[data-handbook-entry]')];
  function searchHandbook(){
    const tokens=$('handbook-search').value.toLowerCase().trim().split(/\s+/).filter(Boolean);
    let visible=0;
    for(const entry of handbookEntries){entry.hidden=!tokens.every(t=>entry.textContent.toLowerCase().includes(t));if(!entry.hidden)visible++;}
    $('handbook-status').textContent=`${visible} of ${handbookEntries.length} topics · available offline`;
  }
  $('handbook-search').addEventListener('input',searchHandbook);searchHandbook();
  let downloadPoll,downloadSequence=0,downloadBusy=false;
  async function browseDownloads(){
    clearTimeout(downloadPoll);const seq=++downloadSequence;
    try{
      const data=await api('/downloads');if(seq!==downloadSequence)return;
      const root=$('downloads-results');root.replaceChildren();
      $('downloads-status').textContent=data.jobs.length?`${data.jobs.length} download job(s) · ${data.active?'Transfer active':'No transfer active'}`:'No downloads yet. Select an archive from the catalog.';
      for(const job of data.jobs){
        const card=document.createElement('article');card.className='emergency-record';
        const title=document.createElement('strong');title.textContent=job.title;
        const percent=job.size_bytes?Math.min(100,Math.floor(job.received/job.size_bytes*100)):0;
        const meta=document.createElement('p');meta.className='small muted';meta.textContent=`${job.state} · ${bytes(job.received)} / ${bytes(job.size_bytes)} (${percent}%) · ${job.root}`;
        const progress=document.createElement('progress');progress.max=100;progress.value=percent;progress.className='survival-download-progress';progress.setAttribute('aria-label',`${job.title} download progress`);
        card.append(title,meta,progress);
        if(job.error){const error=document.createElement('p');error.textContent=job.error;card.append(error);}
        if(job.state==='complete'){const ok=document.createElement('p');ok.className='small muted';ok.textContent='SHA-256 matched publisher checksum at completion. Scan if the file is not in inventory.';card.append(ok);}
        const actions=document.createElement('div');actions.className='button-line';
        const active=data.active===job.id;
        for(const action of (active?['pause','cancel']:['paused','error'].includes(job.state)?['resume','cancel']:[])){
          const button=document.createElement('button');button.type='button';button.className='btn outline';button.textContent=action[0].toUpperCase()+action.slice(1);button.disabled=downloadBusy||(action==='resume'&&!!data.active);
          button.addEventListener('click',()=>{if(action!=='cancel'||confirm('Cancel and delete this incomplete download?'))downloadAction(action,job.id);});actions.append(button);
        }
        card.append(actions);root.append(card);
      }
      if(data.active)downloadPoll=setTimeout(browseDownloads,1500);
      else if(browseDownloads.wasActive){load();browseCatalog();}
      browseDownloads.wasActive=!!data.active;
    }catch(e){if(seq===downloadSequence)$('downloads-status').textContent=e.message;}
  }
  async function downloadAction(action,id){
    if(downloadBusy)return;downloadBusy=true;
    try{await api('/downloads/'+action,{confirm:true,id});}
    catch(e){$('downloads-status').textContent=e.message;downloadBusy=false;return;}
    downloadBusy=false;browseDownloads();
  }
  // Preview is local and staging never launches network transfers.
  let packPlan=null, packSequence=0, packBusy=false;
  const packSelection=()=>({packs:[...$('pack-choices').querySelectorAll('input:checked')].map(el=>el.value),profile:$('pack-profile').value});
  function invalidatePack(){++packSequence;packPlan=null;$('pack-stage').disabled=true;$('pack-results').replaceChildren();$('pack-status').textContent='Preview the selected collection.';}
  async function previewPack(){
    if(packBusy)return;
    const seq=++packSequence;packPlan=null;$('pack-stage').disabled=true;$('pack-results').replaceChildren();$('pack-status').textContent='Resolving cached catalog…';
    const selection=packSelection();
    try{
      const data=await api('/packs/preview',selection);if(seq!==packSequence)return;
      const states={ready:'Ready to stage',local_match:'Local filename and size match — not integrity verified',destination_exists:'Destination exists — scan or review manually',existing_job:'Already in download list',storage_unavailable:'Configure storage first',unsupported_url:'Unsupported download URL'};
      $('pack-status').textContent=`${data.refreshed?'Catalog cached '+new Date(data.refreshed).toLocaleString():'No catalog cached — refresh below'} · ${data.resources.length} matched · ${bytes(data.total_bytes)} selected · ${bytes(data.additional_bytes)} new · ${bytes(data.pending_bytes)} existing pending (conservative) · ${bytes(data.free_bytes)} free. ${data.can_stage?'Ready to stage.':'Staging unavailable: check storage, catalog, existing jobs or active transfer.'}`;
      for(const item of data.resources){const card=document.createElement('article');card.className='emergency-record';const title=document.createElement('strong');title.textContent=item.title;const info=document.createElement('p');info.className='small muted';info.textContent=`${item.family} · ${item.filename} · ${bytes(item.size_bytes)} · ${states[item.state]||item.state}`;const provenance=document.createElement('p');provenance.className='small muted';provenance.textContent=`${item.updated||'Date not supplied'} · ${item.rights||'License not supplied'}`;card.append(title,info,provenance);$('pack-results').append(card);}
      if(data.missing.length){const missing=document.createElement('p');missing.className='small muted';missing.textContent='No matching sized English edition in cached catalog: '+data.missing.join(', ')+'. Browse catalog manually for alternatives.';$('pack-results').append(missing);}
      packPlan={selection,token:data.token,additional:data.additional_bytes,root:data.root};$('pack-stage').disabled=!data.can_stage;
    }catch(e){if(seq===packSequence)$('pack-status').textContent=e.message;}
  }
  $('pack-choices').addEventListener('change',invalidatePack);$('pack-profile').addEventListener('change',invalidatePack);
  $('pack-preview').addEventListener('click',previewPack);
  $('pack-stage').addEventListener('click',async()=>{
    if(!packPlan||packBusy)return;
    if(!confirm(`Add ${bytes(packPlan.additional)} of archives to the paused download list for ${packPlan.root}? Resume each manually.`))return;
    const plan=packPlan;packBusy=true;$('pack-stage').disabled=true;$('pack-preview').disabled=true;
    try{const result=await api('/packs/stage',{...plan.selection,token:plan.token,confirm:true});invalidatePack();$('pack-status').textContent=`${result.staged} archive(s) staged. Use Resume in the download manager.`;browseDownloads();}
    catch(e){invalidatePack();$('pack-status').textContent=e.message;}
    finally{packBusy=false;$('pack-preview').disabled=false;}
  });
  // Temporary read-only sharing and portable metadata, never automatic.
  const shareSelected=new Map();let shareRoot=null,shareBusy=false,shareRunning=false,shareStopping=false,sharePaused=false,shareTimer,shareSeq=0,shareQrData="",peerBusy=false;
  function renderShareSelection(){
    $('share-selection').textContent=`${shareSelected.size} of 40 files selected.`;
    $('share-files').replaceChildren();
    for(const item of shareSelected.values()){
      const row=document.createElement('div');row.className='button-line';const name=document.createElement('span');name.textContent=item.file;row.append(name,makeButton('Remove',()=>{shareSelected.delete(item.file);renderShareSelection();load();}));$('share-files').append(row);
    }
    $('share-board').disabled=shareBusy||shareRunning||shareStopping||sharePaused;
    $('share-bulletin').disabled=$('share-board').disabled||!$('share-board').checked;
    $('share-posting').disabled=$('share-bulletin').disabled;
    $('pair-start').disabled=shareBusy||shareRunning||shareStopping||sharePaused;
    $('pair-recover-identity').disabled=$('pair-start').disabled;
    $('share-start').disabled=shareBusy||shareRunning||shareStopping||sharePaused||!shareSelected.size;
    $('share-stop').disabled=shareBusy||!(shareRunning||shareStopping||sharePaused);
    $('portable-export').disabled=shareBusy||!shareSelected.size;
    $('peer-export').disabled=shareBusy||peerBusy||!shareSelected.size;
    $('peer-compare').disabled=peerBusy;
  }
  function shareSelectButton(file){
    const button=makeButton(shareSelected.has(file.relative_path)?'Remove from transfer selection':'Select for sharing / export',()=>{
      if(shareSelected.has(file.relative_path))shareSelected.delete(file.relative_path);
      else if(shareSelected.size<40)shareSelected.set(file.relative_path,{file:file.relative_path,revision:file.revision});
      else{$('share-selection').textContent='Limit: 40 files. Remove one first.';return;}
      button.textContent=shareSelected.has(file.relative_path)?'Remove from transfer selection':'Select for sharing / export';renderShareSelection();
    });return button;
  }
  function renderShareQr(data){
    const holder=$('share-qr'),note=$('share-qr-note');
    // Accept only a small PNG data URI from the local session status, never a remote image URL.
    const value=data?.state==='running'&&typeof data.qr_png==='string'&&data.qr_png.length<=16384&&/^data:image\/png;base64,[A-Za-z0-9+/]+={0,2}$/.test(data.qr_png)?data.qr_png:'';
    if(value!==shareQrData){
      holder.replaceChildren();shareQrData=value;
      if(value){const img=document.createElement('img');img.alt='QR code for the temporary guest library address';img.src=value;img.className='survival-share-qr';holder.append(img);}
    }
    holder.hidden=!value;
    note.textContent=data?.state==='running'?(/^https?:\/\/127\./.test(data.url||'')?'Loopback address: only this device can open it. Select a LAN address for phones.':(value?(data.mode==='pairing'?'Scan with a phone on the same trusted Wi-Fi. Verify the certificate, then enter the invitation or participant key.':'Scan with a phone on the same trusted Wi-Fi. The username and password are still required.'):'QR unavailable; enter the guest address manually.')):'';
  }
  function clearShareConnection(){
    $('share-board-status').replaceChildren();$('share-board-status').hidden=true;$('share-connection').hidden=true;$('share-password').textContent='';$('share-url').textContent='';$('share-security').textContent='';$('share-fingerprint').textContent='';renderShareQr(null);
  }
  function renderShare(data){
    shareRunning=data.state==='running';shareStopping=data.state==='stopping';sharePaused=data.state==='paused';$('share-connection').hidden=!shareRunning;
    $('share-url').textContent=shareRunning?data.url:'';$('share-basic').hidden=data.mode==='pairing';$('share-password').textContent=shareRunning&&data.mode!=='pairing'?data.password:'';renderShareQr(data);
    const tls=shareRunning&&data.transport==='https';
    $('share-security').textContent=shareRunning?(tls?'HTTPS: self-signed certificate. Compare the guest device certificate SHA-256 fingerprint with the host value using a trusted local display before entering the password. Do not proceed if it differs or cannot be inspected.':'HTTP: unencrypted. Password and content are visible to network observers.') : '';
    $('share-fingerprint').textContent=tls?(data.certificate_persistent?'Persistent certificate SHA-256 (same address): ':'Certificate SHA-256: ')+(data.certificate_sha256||'Unavailable — do not connect'):'';
    const boardHolder=$('share-board-status');boardHolder.replaceChildren();boardHolder.hidden=!shareRunning||!(data.board||data.pairing);
    if(shareRunning&&data.board){
      const board=data.board,heading=document.createElement('strong');heading.textContent='Shared bulletin board (session only)';boardHolder.append(heading);
      const notice=document.createElement('p');notice.textContent='Host notice: '+board.bulletin;boardHolder.append(notice);
      const permission=document.createElement('p');permission.textContent=board.allow_posts?'All authenticated guests can post.':'Read-only for guests; posting paused.';boardHolder.append(permission);
      const moderate=(action,value,question)=>{if(!shareBusy&&confirm(question))sharingAction('moderate',{session_id:board.session_id,action,...(action==='clear'?{}:{value})});};
      if(typeof board.session_id==='string'){
        boardHolder.append(makeButton(board.allow_posts?'Pause guest posting':'Allow guest posting',()=>moderate('set_posting',!board.allow_posts,board.allow_posts?'Pause posting for all guests?':'Allow all authenticated guests to post shared messages?')));
        // Use a prompt only on explicit click, not an editable draft lost to periodic status refresh.
        boardHolder.append(makeButton('Edit host notice',()=>{if(shareBusy)return;const value=prompt('Host notice (up to 500 characters, visible to all guests)',board.bulletin);if(value!==null){if(value.length>500){$('share-status').textContent='Notice must be at most 500 characters.';return;}moderate('set_notice',value,'Publish this notice to all guests?');}}));
        boardHolder.append(makeButton('Clear guest messages',()=>moderate('clear',undefined,'Remove all guest messages from this session? Copies already seen cannot be revoked.')));
      }
      for(const item of board.messages||[]){const row=document.createElement('p');row.textContent=`Guest (unverified) · ${item.time}: ${item.text}`;boardHolder.append(row);if(typeof board.session_id==='string'&&typeof item.id==='string')boardHolder.append(makeButton('Remove message',()=>moderate('remove',item.id,'Remove this guest message from the board?')));}
    }
    if(shareRunning&&data.pairing){
      const pairing=data.pairing, heading=document.createElement('strong');heading.textContent='Participant pairing';boardHolder.append(heading);
      const pem=data.certificate_public_pem;
      if(typeof pem==='string'&&pem.length<=4096&&/^-----BEGIN CERTIFICATE-----\n[A-Za-z0-9+/=\n]+-----END CERTIFICATE-----\n?$/.test(pem)){
        boardHolder.append(makeButton('Download public guest certificate',()=>{const url=URL.createObjectURL(new Blob([pem],{type:'application/x-x509-ca-cert'}));const link=document.createElement('a');link.href=url;link.download='openrf-guest-public.crt';link.click();setTimeout(()=>URL.revokeObjectURL(url),30000);}));
      }
      // Export only the explicit public descriptor, never the invitation or full status.
      const profile=data.companion_profile;
      if(profile?.format==='openrf-companion-base'&&profile.version===1&&profile.origin===data.url&&
          /^https:\/\/[0-9.]{7,15}:[1-9][0-9]{0,4}\/$/.test(profile.origin)&&
          profile.certificate_sha256===data.certificate_sha256&&/^(?:[0-9A-F]{2}:){31}[0-9A-F]{2}$/.test(profile.certificate_sha256)&&
          profile.certificate_pem===pem&&typeof pem==='string'&&pem.length<=4096&&/^-----BEGIN CERTIFICATE-----\n[A-Za-z0-9+/=\n]+-----END CERTIFICATE-----\n?$/.test(pem)){
        const note=document.createElement('p');note.textContent='Companion connection profile contains the public certificate and current address only. Verify the fingerprint independently before using it. Re-export after a restart if the port changes. It does not install trust on a phone.';boardHolder.append(note);
        boardHolder.append(makeButton('Download Companion connection profile',()=>{
          const safe={format:profile.format,version:profile.version,origin:profile.origin,certificate_sha256:profile.certificate_sha256,certificate_pem:profile.certificate_pem};
          const url=URL.createObjectURL(new Blob([JSON.stringify(safe,null,2)+'\n'],{type:'application/json'}));const link=document.createElement('a');link.href=url;link.download='OpenRF-Companion-base.json';link.click();setTimeout(()=>URL.revokeObjectURL(url),30000);
        }));
      }
      const act=(action,value)=>sharingAction('moderate',{session_id:pairing.session_id,action,...(['pair_cancel','pair_revoke_all'].includes(action)?{}:{value})});
      const discovery=pairing.discovery;
      if(discovery&&['disabled','running','stopping'].includes(discovery.state)&&Number.isInteger(discovery.udp_port)&&discovery.scope==='remembered_ipv4'){
        const enabled=discovery.state==='running', line=document.createElement('p');
        line.textContent=enabled?'Companion reconnection discovery enabled on UDP '+discovery.udp_port+' at the selected address. Replies contain only the HTTPS port; clients must verify TLS.':discovery.state==='stopping'?'Companion discovery is stopping.':'Companion reconnection discovery is off. Enable only on a trusted local network.';
        boardHolder.append(line);
        if(discovery.state!=='stopping')boardHolder.append(makeButton(enabled?'Disable Companion discovery':'Enable Companion discovery',()=>{
          if(!shareBusy&&confirm(enabled?'Stop answering Companion port-discovery queries?':'Allow unauthenticated, rate-limited local UDP port hints at this base address for this pairing session only? No credentials or Community content are shared.'))act('pair_discovery',!enabled);
        }));
      }
      boardHolder.append(makeButton('Create invitation',()=>{if(shareBusy)return;const name=prompt('Participant display name (1–48 characters)');if(name!==null&&name.trim()&&confirm('Issue a new one-time invitation, replacing any pending invitation?'))act('pair_invite',name);}));
      if(pairing.invitation){const p=document.createElement('p');p.textContent=`${pairing.invitation.recovery?'Recovery invitation':'Invitation'} for ${pairing.invitation.name}: ${pairing.invitation.code} · ${Math.ceil(pairing.invitation.remaining_seconds/60)} min left. Give privately to this participant only.`;boardHolder.append(p,makeButton('Cancel invitation',()=>{if(!shareBusy&&confirm('Cancel this invitation?'))act('pair_cancel');}));}
      boardHolder.append(makeButton('Revoke all participants',()=>{if(!shareBusy&&confirm('Permanently revoke every participant key and cancel the pending invitation? Each person must pair again.'))act('pair_revoke_all');}));
      if(pairing.community){
        const info=document.createElement('p');info.textContent=pairing.community.enabled?'Community feed enabled for explicitly granted participants.':'Community feed paused. Saved posts remain on this base.';boardHolder.append(info);
        boardHolder.append(makeButton(pairing.community.enabled?'Pause Community':'Enable Community',()=>{if(!shareBusy&&confirm(pairing.community.enabled?'Pause shared feed access for this session?':'Share all saved Community posts with participants who have Community access?'))act('community_enable',!pairing.community.enabled);}));
        for(const post of pairing.community.posts||[]){const row=document.createElement('p');row.textContent=`Community #${post.id} · ${post.author_name} · ${post.created_at}${post.edited_at?' (edited)':''}: ${post.text}`;boardHolder.append(row,makeButton('Remove post #'+post.id,()=>{if(!shareBusy&&confirm('Remove this post for everyone? Copies already seen cannot be recalled.'))act('community_remove',post.id);}));
          for(const comment of post.comments||[]){const line=document.createElement('p');line.textContent=`Comment #${comment.id} on post #${post.id} · ${comment.author_name}: ${comment.text}`;boardHolder.append(line,makeButton('Remove comment #'+comment.id,()=>{if(!shareBusy&&confirm('Remove this comment for everyone?'))act('community_remove_comment',comment.id);}));}
        }
        for(const report of pairing.community.reports||[]){const line=document.createElement('p');line.textContent=`Reported direct message #${report.id} · ${report.sender_name} → ${report.recipient_name} · ${report.text}`;boardHolder.append(line,makeButton('Dismiss report #'+report.id,()=>{if(!shareBusy&&confirm('Dismiss this report and retain the message?'))act('community_dismiss_report',report.id);}),makeButton('Remove reported message #'+report.id,()=>{if(!shareBusy&&confirm('Remove this message from both histories?'))act('community_remove_reported_message',report.id);}));}
        boardHolder.append(makeButton('Remove comment by ID',()=>{if(shareBusy)return;const id=prompt('Comment ID to remove');if(id&&/^[1-9][0-9]{0,14}$/.test(id)&&confirm('Remove this comment for everyone?'))act('community_remove_comment',id);}));
        if(pairing.community.next_before)boardHolder.append(makeButton('Remove older post by ID',()=>{if(shareBusy)return;const id=prompt('Post ID to remove');if(id&&/^[1-9][0-9]{0,14}$/.test(id)&&confirm('Remove this post for everyone?'))act('community_remove',id);}));
      }
      for(const item of pairing.participants||[]){
        const row=document.createElement('p');row.textContent=`${item.name} · ${item.id.slice(0,8)} · ${item.revoked?'Revoked':item.recovery_required?'Recovery required':item.enabled===false?'Suspended':item.community_granted?'Profile + Community grant':'Profile access only'}`;boardHolder.append(row);
        if(item.revoked)boardHolder.append(makeButton('Forget '+item.name,()=>{if(!shareBusy&&confirm('Remove this revoked identity? Its old key will remain invalid.'))act('pair_forget',item.id);}));
        else {
          const suspended=item.enabled===false;
          if(pairing.community&&(item.community_granted||(!suspended&&!item.recovery_required)))boardHolder.append(makeButton((item.community_granted?'Remove Community access for ':'Grant Community access to ')+item.name,()=>{if(!shareBusy&&confirm(item.community_granted?'Remove access to the shared feed? Existing posts remain.':'Allow this participant to read existing and future shared posts and publish their own?'))act(item.community_granted?'community_ungrant':'community_grant',item.id);}));
          if(!item.recovery_required)boardHolder.append(makeButton((suspended?'Resume ':'Suspend ')+item.name,()=>{if(!shareBusy&&confirm(suspended?'Restore profile access using the existing participant key?':'Suspend all access for this participant until explicitly resumed?'))act(suspended?'pair_resume':'pair_suspend',item.id);}));
          boardHolder.append(makeButton('Recover key for '+item.name,()=>{if(!shareBusy&&confirm('Verify this participant in person. Permanently invalidate their old key and browser session, replace any pending invitation, and issue a one-use recovery code?'))act('pair_recover',item.id);}));
          boardHolder.append(makeButton('Revoke '+item.name,()=>{if(!shareBusy&&confirm('Permanently revoke this participant key and browser access?'))act('pair_revoke',item.id);}));
        }
      }
    }
    if(typeof data.https_available==='boolean')$('share-tls-ready').textContent=data.https_available?'OpenSSL detected; HTTPS can be attempted.':'OpenSSL missing; HTTPS cannot start. Install OpenSSL or explicitly select HTTP on a trusted network.';
    $('share-status').textContent=shareRunning?`${data.mode==='pairing'?'Participant pairing':`Sharing ${data.file_count} selected file(s)`} · ${Math.ceil(data.remaining_seconds/60)} minutes remaining. Trusted LAN only.`:shareStopping?'Sharing is stopping. Cleanup will retry automatically.':sharePaused?'Sharing temporarily paused: storage is unavailable. Access resumes only after validation. You can stop the session.':'Sharing stopped.';
    if(Array.isArray(data.addresses)){
      $('share-addresses').replaceChildren();for(const address of data.addresses){const option=document.createElement('option');option.value=address;$('share-addresses').append(option);}
      if(!$('share-address').value)$('share-address').value=data.addresses.find(a=>!a.startsWith('127.'))||'';
    }
    if($('sharing-panel').open===false)clearShareConnection();
    renderShareSelection();
  }
  async function refreshSharing(){
    clearTimeout(shareTimer);const seq=++shareSeq;
    try{const data=await api('/sharing');if(seq===shareSeq&&!shareBusy)renderShare(data);}
    catch(e){if(seq===shareSeq){$('share-status').textContent='Status unavailable: '+e.message;clearShareConnection();}}
    finally{if(seq===shareSeq&&$('sharing-panel').open)shareTimer=setTimeout(refreshSharing,5000);}
  }
  async function sharingAction(action,body){
    if(shareBusy)return;shareBusy=true;++shareSeq;renderShareSelection();
    try{const data=await api('/sharing/'+action,{confirm:true,...body});renderShare(data);if(data.recovery_complete)$('share-status').textContent='Certificate replaced; all participant keys revoked. Sharing remains stopped. Start pairing and verify the new fingerprint before joining.';}
    catch(e){$('share-status').textContent=e.message;clearShareConnection();}
    finally{shareBusy=false;renderShareSelection();clearTimeout(shareTimer);if($('sharing-panel').open)shareTimer=setTimeout(refreshSharing,5000);}
  }
  $('share-clear').addEventListener('click',()=>{shareSelected.clear();renderShareSelection();load();});
  $('share-board').addEventListener('change',renderShareSelection);
  $('share-start').addEventListener('click',()=>{const transport=$('share-transport').value==='http'?'http':'https';const enableBoard=$('share-board').checked===true;if(enableBoard&&transport!=='https'){$('share-status').textContent='The shared board requires HTTPS.';return;}if(enableBoard&&!confirm('Enable a temporary shared board? All authenticated guests can read messages; posting is allowed only if selected. No private messages or emergency dispatch.'))return;if(!shareSelected.size||!confirm(transport==='https'?'Share the complete contents of the selected files (including any embedded locations or metadata) using a temporary HTTPS certificate? Guests must verify its fingerprint before entering credentials.':'Share the complete contents of the selected files (including any embedded locations or metadata) over unencrypted HTTP? Anyone able to intercept this network traffic can see the password and files. Continue only on a trusted private network.'))return;sharingAction('start',{transport,...(enableBoard?{enable_board:true,bulletin:$('share-bulletin').value,allow_posts:$('share-posting').checked===true}:{}),...(transport==='http'?{confirm_cleartext:true}:{}),address:$('share-address').value.trim(),minutes:Number($('share-minutes').value),files:[...shareSelected.values()]});});
  $('pair-start').addEventListener('click',()=>{if(confirm('Start HTTPS-only participant pairing on this private address? No library files or owner controls will be shared.'))sharingAction('start',{address:$('share-address').value.trim(),minutes:Number($('share-minutes').value),transport:'https',files:[],pairing_only:true});});
  $('pair-recover-identity').addEventListener('click',()=>{if(confirm('Replace the certificate for the selected address and permanently revoke ALL participant keys, even for other addresses? Sharing will remain stopped. Every guest must verify the new certificate and pair again.'))sharingAction('recover',{address:$('share-address').value.trim()});});
  $('share-stop').addEventListener('click',()=>sharingAction('stop',{}));
  $('share-refresh').addEventListener('click',refreshSharing);
  $('sharing-panel').addEventListener('toggle',()=>{if($('sharing-panel').open)refreshSharing();else{++shareSeq;clearTimeout(shareTimer);clearShareConnection();}});
  $('portable-export').addEventListener('click',async()=>{
    if(!shareSelected.size||!confirm('Export selected filenames and labels? The manifest does not contain the files themselves.'))return;
    try{const data=await api('/portable/export',{confirm:true,files:[...shareSelected.values()]});const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));const link=document.createElement('a');link.href=url;link.download='openrf-survival-portable.json';link.click();setTimeout(()=>URL.revokeObjectURL(url),30000);$('portable-status').textContent='Manifest prepared. Copy the actual files separately.';}
    catch(e){$('portable-status').textContent=e.message;}
  });
  $('portable-restore').addEventListener('click',async()=>{
    const file=$('portable-file').files[0];if(!file||file.size>512*1024){$('portable-status').textContent='Choose a manifest no larger than 512 KiB.';return;}
    if(!confirm('Restore labels only for matching indexed files? Existing labels are kept.'))return;
    try{const manifest=JSON.parse(await file.text());const data=await api('/portable/restore',{confirm:true,manifest});$('portable-status').textContent=data.notice;$('portable-results').replaceChildren();for(const item of data.files){const row=document.createElement('p');row.textContent=item.file+' — '+item.state.replaceAll('_',' ');$('portable-results').append(row);}load();}
    catch(e){$('portable-status').textContent=e.message;}
  });
  $('peer-export').addEventListener('click',async()=>{
    if(peerBusy||!shareSelected.size||!confirm('Export selected relative filenames, sizes and available SHA-256 hashes? No content is included.'))return;
    peerBusy=true;renderShareSelection();$('peer-status').textContent='Checking selected local files…';$('peer-results').replaceChildren();
    try{const manifest=await api('/peer/export',{confirm:true,files:[...shareSelected.values()]});const url=URL.createObjectURL(new Blob([JSON.stringify(manifest,null,2)],{type:'application/json'}));const link=document.createElement('a');link.href=url;link.download='openrf-peer-files.json';link.click();setTimeout(()=>URL.revokeObjectURL(url),30000);$('peer-status').textContent=`Manifest prepared: ${manifest.files.filter(f=>f.sha256!==null).length} of ${manifest.files.length} files hashed. Exchange privately with a trusted operator.`;}
    catch(e){$('peer-status').textContent=e.message;}
    finally{peerBusy=false;renderShareSelection();}
  });
  $('peer-compare').addEventListener('click',async()=>{
    if(peerBusy)return;
    $('peer-results').replaceChildren();const file=$('peer-file').files[0];
    if(!file||file.size>512*1024){$('peer-status').textContent='Choose a peer manifest no larger than 512 KiB.';return;}
    if(!confirm('Compare this peer manifest against the scanned local library? No files or labels will change.'))return;
    peerBusy=true;renderShareSelection();$('peer-status').textContent='Checking local files…';
    try{const manifest=JSON.parse(await file.text());const data=await api('/peer/compare',{confirm:true,manifest});$('peer-status').textContent=data.notice;for(const item of data.files){const row=document.createElement('p');row.textContent=item.file+' — '+item.state.replaceAll('_',' ');$('peer-results').append(row);}}
    catch(e){$('peer-status').textContent=e.message;}
    finally{peerBusy=false;renderShareSelection();}
  });
  renderShareSelection();
  document.addEventListener('openrf:emergency-shown',browseDownloads);
  document.getElementById('emergency-tab-library').addEventListener('click',browseDownloads);
  $('refresh').addEventListener('click',browseDownloads);
  // Local migration: explicit preview, persistent job and manual resume.
  let migrationPlan=null,migrationTimer,migrationBusy=false,migrationSeq=0;
  const migrationArgs=()=>({path:$('migration-path').value.trim(),all_files:$('migration-scope').value==='all',files:$('migration-scope').value==='all'?[]:[...shareSelected.values()]});
  function clearMigrationPlan(){migrationPlan=null;$('migration-start').disabled=true;}
  function renderMigration(job){
    const running=job.state==='running',resumable=['paused','failed'].includes(job.state);
    $('migration-pause').disabled=!running||migrationBusy;$('migration-resume').disabled=!resumable||migrationBusy;$('migration-abandon').disabled=!resumable||migrationBusy;
    $('migration-preview').disabled=running||resumable||migrationBusy;
    $('migration-start').disabled=!migrationPlan||running||resumable||migrationBusy;
    const percent=job.state==='complete'?100:job.total_bytes?Math.min(100,100*(job.completed_bytes+(job.phase==='copying'?job.current_bytes:0))/job.total_bytes):0;
    $('migration-progress').value=percent;
    $('migration-status').textContent=job.state==='idle'?'No transfer started.':`${job.state} — ${job.completed}/${job.file_count} verified files (${bytes(job.completed_bytes)} / ${bytes(job.total_bytes)}). ${job.current_file?job.phase+': '+job.current_file+' — '+bytes(job.current_bytes)+'. ':''}${job.error||''}`;
    $('migration-manifests').replaceChildren();
    if(job.destination){const p=document.createElement('p');p.textContent='Destination: '+job.destination;$('migration-manifests').append(p);}
    if(job.manifests?.length){const p=document.createElement('p');p.textContent=`${job.manifests.length} portable manifest(s) saved in the destination. On another OpenRF device, choose that folder, scan, then restore matching labels with the manifests.`;$('migration-manifests').append(p);}
  }
  async function refreshMigration(){const seq=++migrationSeq;clearTimeout(migrationTimer);try{const job=await api('/migration');if(seq===migrationSeq)renderMigration(job);}catch(e){if(seq===migrationSeq)$('migration-status').textContent=e.message;}finally{if(seq===migrationSeq&&$('migration-panel').open)migrationTimer=setTimeout(refreshMigration,2000);}}
  async function migrationAction(action){
    if(migrationBusy)return;migrationBusy=true;++migrationSeq;clearTimeout(migrationTimer);
    try{
      if(action==='preview'){
        clearMigrationPlan();const args=migrationArgs();const plan=await api('/migration/preview',{confirm:true,...args});
        $('migration-plan').textContent=`${plan.file_count} files · ${bytes(plan.total_bytes)} total · ${bytes(plan.required_bytes)} new copy space · ${bytes(plan.free_bytes)} free. ${plan.possible_matches} possible existing matches (checksum checked during copy). ${plan.conflict_count} conflicts. ${plan.conflicts.join(', ')}`;
        if(plan.fits&&!plan.conflict_count)migrationPlan={args,token:plan.token};
      }else if(action==='start'){
        if(!migrationPlan||JSON.stringify(migrationArgs())!==JSON.stringify(migrationPlan.args)){clearMigrationPlan();throw Error('Selection changed; preview again.');}
        if(!confirm('Copy the previewed library files to this destination? Originals and existing files are never overwritten.'))return;
        const plan=migrationPlan;clearMigrationPlan();renderMigration(await api('/migration/start',{confirm:true,...plan.args,token:plan.token}));
      }else{
        if(action==='abandon'&&!confirm('Abandon the job? Completed and partial files stay on the destination.'))return;
        renderMigration(await api('/migration/'+action,{confirm:true}));
      }
    }catch(e){$('migration-plan').textContent=e.message;}
    finally{migrationBusy=false;await refreshMigration();}
  }
  for(const action of ['preview','start','pause','resume','abandon'])$('migration-'+action).addEventListener('click',()=>migrationAction(action));
  for(const id of ['migration-path','migration-scope'])$(id).addEventListener('change',clearMigrationPlan);
  $('migration-refresh').addEventListener('click',refreshMigration);
  $('migration-panel').addEventListener('toggle',()=>{if($('migration-panel').open)refreshMigration();else{++migrationSeq;clearTimeout(migrationTimer);}});

})();
