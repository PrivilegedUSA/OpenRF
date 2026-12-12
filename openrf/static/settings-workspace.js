/* Phase 15F — Settings grouping and explicit local diagnostic snapshot. */
(() => {
  'use strict';
  const $=id=>document.getElementById(id);
  const tabs=$('settings-tabs'), page=$('page-settings');
  if(!tabs||!page)return;
  const names=['appearance','system','storage','devices','exchange','vault','automation','notifications'];
  const nodes=names.map(name=>({name,tab:$('settings-tab-'+name),panel:$('settings-section-'+name)}));
  if(nodes.some(n=>!n.tab||!n.panel))return;
  let selected=null;
  function open(name,focus=false){
    const next=nodes.find(n=>n.name===name);if(!next)return false;
    if(selected&&selected!==name){
      document.dispatchEvent(new CustomEvent('openrf:settings-tab-hidden',{detail:selected}));
      if(page.classList.contains('active'))window.scrollTo(0,0);
    }
    selected=name;
    for(const n of nodes){const active=n===next;n.panel.hidden=!active;n.tab.setAttribute('aria-selected',String(active));n.tab.tabIndex=active?0:-1;}
    window.OpenRFWorkspaceTabs?.remember('settings',name);
    if(focus)next.tab.focus({preventScroll:true});
    return true;
  }
  for(const [i,n] of nodes.entries()){
    n.tab.addEventListener('click',()=>open(n.name));
    n.tab.addEventListener('keydown',e=>{
      const index=e.key==='ArrowRight'?(i+1)%nodes.length:e.key==='ArrowLeft'?(i+nodes.length-1)%nodes.length:e.key==='Home'?0:e.key==='End'?nodes.length-1:-1;
      if(index<0)return;e.preventDefault();open(nodes[index].name,true);
    });
  }
  open(window.OpenRFWorkspaceTabs?.restore('settings',names,'appearance')||'appearance');
  tabs.hidden=false;
  window.OpenRFSettingsTabs=Object.freeze({open,current:()=>selected});

  const run=$('self-test-run'),download=$('self-test-export'),clear=$('self-test-clear'),status=$('self-test-status'),results=$('self-test-results');
  if(!run||!download||!clear||!status||!results)return;
  let generation=0,controller=null,report=null;
  const row=(id,label,state,detail)=>({id,label,state,detail});
  const unknown=(id,label)=>row(id,label,'unknown','Local check unavailable or response not recognized.');
  const validCount=v=>Number.isSafeInteger(v)&&v>=0;
  const fixedStates=['initialized','disabled','dependency_unavailable','unavailable'];
  const hardwareStates=['detected_unverified','tools_present_unverified','unavailable','not_connected','not_implemented'];
  const capabilityNames={wifi:'Wi-Fi',ble:'Bluetooth LE',sdr:'SDR tools',usbserial:'USB serial',subghz:'Sub-GHz',gps:'GPS',cellular:'Cellular',police_radar:'Radar receiver'};
  function summarize(health,device,features,hardware){
    const rows=[];
    const version=health?.status==='ok'&&typeof health.version==='string'&&/^\d{1,4}\.\d{1,4}\.\d{1,4}$/.test(health.version)?health.version:null;
    rows.push(version?row('backend','Local backend','reported','HTTP health endpoint responded. OpenRF '+version+'.'):unknown('backend','Local backend'));
    const d=device?.read_only===true?device:null, db=d?.database;
    rows.push(db?.state==='READABLE'&&db.quick_check==='OK'?row('database','Main SQLite database','reported','Read-only SQLite quick_check returned OK; not a backup or full integrity audit.'):
      db?.state==='CHECK_FAILED'&&db.quick_check==='FAILED'?row('database','Main SQLite database','attention','SQLite quick_check did not return OK. Investigate before further writes.'):
      unknown('database','Main SQLite database'));
    const disk=d?.storage;
    if(disk?.state==='OS_REPORTED'&&validCount(disk.free_bytes)&&validCount(disk.total_bytes)&&disk.total_bytes>0&&disk.free_bytes<=disk.total_bytes){
      const low=disk.free_bytes<1073741824||disk.free_bytes/disk.total_bytes<.1;
      rows.push(row('storage','Data filesystem',low?'attention':'reported',`${(disk.free_bytes/1073741824).toFixed(1)} GiB free of ${(disk.total_bytes/1073741824).toFixed(1)} GiB. This is filesystem capacity, not OpenRF file size.`));
    }else rows.push(unknown('storage','Data filesystem'));
    const battery=d?.battery?.batteries;
    if(Array.isArray(battery)&&battery.length===1&&Number.isInteger(battery[0]?.capacity_percent)&&battery[0].capacity_percent>=0&&battery[0].capacity_percent<=100){
      const capacity=battery[0].capacity_percent;rows.push(row('power','Linux battery',capacity<=20?'attention':'reported',`${capacity}% reported by Linux. Runtime and safe shutdown not verified.`));
    }else rows.push(row('power','Linux battery','unknown','No single valid battery percentage reported. WSL or a future UPS may need separate support.'));
    const f=features?.features;
    if(features?.scope==='startup initialization; not hardware readiness'&&f&&typeof f==='object'&&!Array.isArray(f)){
      const values=Object.values(f);
      if(values.length>0&&values.length<=128&&values.every(v=>fixedStates.includes(v?.state))){
        const counts=Object.fromEntries(fixedStates.map(k=>[k,values.filter(v=>v.state===k).length]));
        rows.push(row('modules','Optional modules',counts.unavailable||counts.dependency_unavailable?'attention':'reported',`${counts.initialized} initialized; ${counts.disabled} deliberately disabled; ${counts.unavailable} unavailable; ${counts.dependency_unavailable} dependency unavailable. Startup only, not live service health.`));
      }else rows.push(unknown('modules','Optional modules'));
    }else rows.push(unknown('modules','Optional modules'));
    const caps=hardware?.capabilities;
    if(Array.isArray(caps)&&caps.length<=64){
      for(const [id,label] of Object.entries(capabilityNames)){
        const matches=caps.filter(c=>c?.key===id);
        const value=matches.length===1?matches[0].status:null;
        if(!hardwareStates.includes(value)){rows.push(unknown(id,label));continue;}
        const details={detected_unverified:'Linux inventory detected a possible interface; operation unverified.',tools_present_unverified:'Local tooling present; receiver operation unverified.',unavailable:'Unavailable in the current environment.',not_connected:'No supported connected device established.',not_implemented:'Planned capability; not implemented.'};
        rows.push(row(id,label,value==='detected_unverified'||value==='tools_present_unverified'?'reported':'unknown',details[value]));
      }
    }else for(const [id,label] of Object.entries(capabilityNames))rows.push(unknown(id,label));
    return {kind:'OPENRF_SANITIZED_SELF_TEST',schema_version:1,captured_utc:new Date().toISOString(),app_version:version,read_only:true,hardware_verified:false,rows};
  }
  function reset(){generation++;controller?.abort();controller=null;report=null;run.disabled=false;download.disabled=true;results.replaceChildren();status.textContent='Results cleared. No system settings changed.';}
  function render(data){
    results.replaceChildren();
    for(const r of data.rows){
      const node=document.createElement('div');node.className='app-field-row';node.dataset.level=r.state;node.setAttribute('role','listitem');
      const title=document.createElement('strong');title.textContent=r.label;
      const state=document.createElement('span');state.className='app-field-state';state.textContent={reported:'REPORTED',attention:'NEEDS ATTENTION',unknown:'NOT VERIFIED'}[r.state];
      const note=document.createElement('p');note.textContent=r.detail;node.append(title,state,note);results.append(node);
    }
    status.textContent=`Snapshot completed ${data.captured_utc}. ${data.rows.filter(r=>r.state==='attention').length} attention; ${data.rows.filter(r=>r.state==='unknown').length} not verified. No physical operation certified.`;
  }
  async function check(){
    if(controller)return;
    const mine=++generation,abort=new AbortController();controller=abort;report=null;download.disabled=true;run.disabled=true;results.replaceChildren();status.textContent='Checking local system…';
    const paths=['/api/health','/api/emergency/device-readiness','/api/device/features','/api/hardware'];
    const timeout=setTimeout(()=>abort.abort(),15000);
    try{
      const values=await Promise.allSettled(paths.map(path=>OpenRFCore.requestJSON(path,{cache:'no-store',signal:abort.signal,headers:{Accept:'application/json'}},{statusFirst:true})));
      if(mine!==generation)return;
      report=summarize(...values.map(v=>v.status==='fulfilled'?v.value:null));render(report);download.disabled=false;
    }catch(_){if(mine===generation)status.textContent='Local self-test unavailable.';}
    finally{clearTimeout(timeout);if(mine===generation){controller=null;run.disabled=false;}}
  }
  run.addEventListener('click',check);clear.addEventListener('click',reset);
  download.addEventListener('click',()=>{
    if(!report)return;
    const url=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:'application/json'}));
    try{const a=document.createElement('a');a.href=url;a.download='openrf-system-self-test.json';a.click();}finally{setTimeout(()=>URL.revokeObjectURL(url),1000);}
  });
  document.addEventListener('openrf:settings-tab-hidden',e=>{if(e.detail==='system')reset();});
  window.addEventListener('pagehide',reset);
  if(typeof MutationObserver!=='undefined')new MutationObserver(()=>{if(!page.classList.contains('active'))reset();}).observe(page,{attributes:true,attributeFilter:['class']});
})();

/* Phase 15G — explicit bounded local storage inventory and cache review. */
(() => {
  'use strict';
  const $=id=>document.getElementById(id);
  const page=$('page-settings'),run=$('storage-inventory-run'),clear=$('storage-inventory-clear'),status=$('storage-inventory-status'),results=$('storage-inventory-results');
  const preview=$('storage-cleanup-preview'),consent=$('storage-cleanup-confirm'),apply=$('storage-cleanup-apply'),cleanupStatus=$('storage-cleanup-status');
  if(!page||!run||!clear||!status||!results||!preview||!consent||!apply||!cleanupStatus)return;
  const labels={records:'Local record databases',maps:'Offline maps and terrain',map_assets:'Map assets and reference layers',cellular_reference:'Cellular reference database',coverage:'FCC coverage datasets and cache',library:'Configured Survival Library folder',recordings:'Surveillance recordings',sdr:'SDR captures',vault:'Personal Vault container',public_mesh:'Public mesh directory files'};
  const number=v=>Number.isSafeInteger(v)&&v>=0;
  function bytes(v){if(!number(v))return 'Unknown';const units=['B','KiB','MiB','GiB','TiB'];let i=0;while(v>=1024&&i<4){v/=1024;i++;}return `${i?v.toFixed(1):v} ${units[i]}`;}
  let generation=0,busy=false,review=null,controller=null;
  function controls(){run.disabled=busy;preview.disabled=busy;consent.disabled=busy||!review;apply.disabled=busy||!review||!consent.checked;}
  function forgetReview(){review=null;consent.checked=false;controls();}
  function reset(){generation++;controller?.abort();controller=null;busy=false;forgetReview();results.replaceChildren();status.textContent='Not checked yet.';cleanupStatus.textContent='No cleanup reviewed.';controls();}
  function row(title,state,detail){const n=document.createElement('div');n.className='app-field-row';n.dataset.level=state==='MEASURED'?'reported':'unknown';n.setAttribute('role','listitem');const a=document.createElement('strong');a.textContent=title;const b=document.createElement('span');b.className='app-field-state';b.textContent=state;const c=document.createElement('p');c.textContent=detail;n.append(a,b,c);results.append(n);}
  async function request(path,body,render,failed){
    if(busy)return;busy=true;controls();const mine=++generation;const abort=new AbortController();controller=abort;const timer=setTimeout(()=>abort.abort(),15000);
    try{const opts={cache:'no-store',signal:abort.signal,headers:{Accept:'application/json'}};if(body!==undefined){opts.method='POST';opts.headers['Content-Type']='application/json';opts.body=JSON.stringify(body);}const data=await OpenRFCore.requestJSON(path,opts,{statusFirst:true});if(mine===generation)render(data);}
    catch(_){if(mine===generation)failed();}
    finally{clearTimeout(timer);if(mine===generation){controller=null;busy=false;controls();}}
  }
  run.addEventListener('click',()=>{if(busy)return;results.replaceChildren();status.textContent='Checking configured local stores…';return request('/api/device/storage-inventory',undefined,data=>{
    if(data?.kind!=='OPENRF_STORAGE_INVENTORY'||data.read_only!==true||!Array.isArray(data.categories)||!Array.isArray(data.volumes)||data.categories.length>10||data.volumes.length>10)throw Error('Invalid storage report');
    for(const v of data.volumes){if(!number(v.id)||v.id<1||v.id>10)continue;row(`Filesystem ${v.id}`,number(v.free_bytes)&&number(v.total_bytes)?'MEASURED':'UNAVAILABLE',`${bytes(v.free_bytes)} available of ${bytes(v.total_bytes)}`);}
    for(const c of data.categories){if(!Object.hasOwn(labels,c.id))continue;const state={measured:'MEASURED',partial:'PARTIAL',not_found:'NOT FOUND',unavailable:'UNAVAILABLE'}[c.state]||'UNAVAILABLE';row(labels[c.id],state,`${bytes(c.bytes)}${number(c.files)?' · '+c.files+' files':''}${number(c.volume)?' · filesystem '+c.volume:''}`);}
    status.textContent='Local snapshot complete. Partial figures may omit files; categories are not additive.';
  },()=>{results.replaceChildren();status.textContent='Storage inventory unavailable. Retry when local storage is accessible.';});});
  clear.addEventListener('click',reset);
  preview.addEventListener('click',()=>{if(busy)return;forgetReview();cleanupStatus.textContent='Reviewing verified disposable files…';return request('/api/device/storage-cleanup',{action:'preview'},data=>{
    if(data?.kind!=='OPENRF_CACHE_REVIEW'||!number(data.files)||!number(data.bytes)||!/^([0-9a-f]{64})$/.test(data.review))throw Error('Invalid review');
    review=data.files?data.review:null;cleanupStatus.textContent=data.files?`${data.files} verified disposable files · ${bytes(data.bytes)} logical size. Confirm to remove this batch.`:'No eligible files in this bounded review. Other files may remain.';
  },()=>{forgetReview();cleanupStatus.textContent='Cache review unavailable or unsafe. No files removed.';});});
  consent.addEventListener('change',controls);
  apply.addEventListener('click',()=>{if(busy||!review||!consent.checked)return;const token=review;forgetReview();cleanupStatus.textContent='Removing reviewed files…';return request('/api/device/storage-cleanup',{action:'apply',review:token,confirm:true},data=>{
    if(data?.kind!=='OPENRF_CACHE_REVIEW'||!number(data.removed_files)||!number(data.removed_bytes)||!number(data.skipped))throw Error('Invalid cleanup response');
    cleanupStatus.textContent=`Removed ${data.removed_files} files (${bytes(data.removed_bytes)} logical size); ${data.skipped} skipped. Refresh storage usage for a new snapshot.`;results.replaceChildren();status.textContent='Storage inventory cleared; check again for current figures.';
  },()=>{cleanupStatus.textContent='Cleanup outcome unavailable or review changed. Preview again before retrying; no outcome assumed.';results.replaceChildren();status.textContent='Check storage usage again.';});});
  document.addEventListener('openrf:settings-tab-hidden',e=>{if(e.detail==='storage')reset();});
  window.addEventListener('pagehide',reset);
  if(typeof MutationObserver!=='undefined')new MutationObserver(()=>{if(!page.classList.contains('active'))reset();}).observe(page,{attributes:true,attributeFilter:['class']});
  controls();
})();
