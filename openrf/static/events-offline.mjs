// Feature-specific event registration; no evaluation-time side effects.

export function bindOfflineMapSelection(){
// Event source start: bindOfflineMapSelection
$('offline-map-refresh').addEventListener('click', () => runAction(refreshOfflineMaps));
$('offline-map-select').addEventListener('change', event => {
  state.offlineMap = state.offlineMaps.find(m => m.id === event.target.value) || null;
  updateOfflineAttribution();
  $('offline-map-status').textContent = state.offlineMap
    ? `LOCAL · ${state.offlineMap.name} · Offline raster tiles; outside coverage shows coordinate grid.`
    : 'Local coordinate grid selected. No external raster tile requests.';
  renderOfflineAreaDetail();
  if (state.rasterMap) {
    for (const image of state.rasterMap.tileNodes.values()) image.remove();
    state.rasterMap.tileNodes.clear(); state.rasterMap.failedTiles.clear();
    const camera = {center:[...state.rasterMap.center], zoom:state.rasterMap.zoom};
    state.rasterMap.stop();
    state.rasterMap = null;
    $('map').replaceChildren();
    startRasterMap('Offline map selection changed.', camera);
  } else if (state.map) switchToRasterMap('Offline map selected.');
  else startRasterMap('Offline map selected.');
});
// Event source end: bindOfflineMapSelection
}

export function bindTopoDownloadControls(){
// Event source start: bindTopoDownloadControls
$('area-topo-start').addEventListener('click',()=>runAction(async()=>{
  const p=state.selectedArea,mapId=$('area-topo-name').value.trim();
  if(!p||p.candidate_tiles>96)throw Error('Select a saved area with no more than 96 tiles.');
  if(!/^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$/.test(mapId)||mapId.endsWith('.'))throw Error('Choose a safe local topo filename (same name to resume).');
  if(!$('area-topo-confirm').checked)throw Error('Check the box to explicitly approve the USGS network download.');
  if(!confirm(`Download up to ${p.candidate_tiles} USGS topographic tiles for ${p.name}? USGS receives requested map tile coordinates. Package stays on your device.`))return;
  await api('/api/maps/topographic/start','POST',{area_id:p.id,map_id:mapId,confirm_network:true});
  $('area-topo-start').disabled=true;
  $('area-topo-status').textContent='Starting bounded USGS topographic download…';
  await pollTopoDownload();
}));
$('area-topo-cancel').addEventListener('click',()=>runAction(async()=>{
  await api('/api/maps/topographic/cancel','POST',{});
  $('area-topo-status').textContent='Pausing after the current tile; saved progress is retained. No incomplete package will be published.';
}));
$('area-topo-discard').addEventListener('click',()=>runAction(async()=>{
  if(!confirm('Discard the saved USGS download checkpoint? Installed maps will not be removed.'))return;
  await api('/api/maps/topographic/cancel','POST',{discard_checkpoint:true});
  await pollTopoDownload();
}));
pollTopoDownload().catch(()=>{});
// Event source end: bindTopoDownloadControls
}

export function bindTerrainAndAreaControls(){
// Event source start: bindTerrainAndAreaControls
$('area-hgt-refresh').addEventListener('click',()=>runAction(refreshTerrainTiles));
$('area-hgt-installed').addEventListener('change',()=>{
  $('area-hgt-remove').disabled=!$('area-hgt-installed').value;
});
$('area-hgt-import').addEventListener('click',()=>runAction(async()=>{
  const file=$('area-hgt-file').files?.[0],source=$('area-hgt-source').value.trim();
  if(!file)throw Error('Choose an uncompressed .hgt terrain file first.');
  if(!/^[NS]\d{2}[EW]\d{3}\.hgt$/i.test(file.name))throw Error('File must be named like N38W121.hgt.');
  if(![1201*1201*2,3601*3601*2].includes(file.size))throw Error('HGT must contain exactly 1201×1201 or 3601×3601 16-bit heights.');
  if(source.length<3||source.length>120)throw Error('Enter the terrain dataset source (3–120 characters).');
  if(!confirm(`Import ${file.name} (${(file.size/1048576).toFixed(1)} MiB) into OpenRF's local private terrain directory? Verify the dataset license and provenance first. No external upload.`))return;
  const button=$('area-hgt-import');button.disabled=true;
  $('area-hgt-status').textContent=`Importing ${file.name} locally…`;
  try{
    const response=await OpenRFCore.request('/api/terrain/import',{method:'POST',headers:{
      'Content-Type':'application/octet-stream','X-OpenRF-Terrain-Name':file.name,
      'X-OpenRF-Terrain-Source':encodeURIComponent(source)},body:file});
    const result=await response.json();
    if(!response.ok)throw Error(result.error||`HGT import failed (${response.status})`);
    await refreshTerrainTiles();
    $('area-hgt-installed').value=result.tile.name;
    $('area-hgt-remove').disabled=false;
    $('area-hgt-status').textContent=`Imported ${result.tile.name} (${result.tile.resolution_arcseconds} arc-second HGT). New routes inside this tile can show offline terrain profiles. Source not independently verified.`;
    $('area-hgt-file').value='';
  }finally{button.disabled=false;}
}));
$('area-hgt-remove').addEventListener('click',()=>runAction(async()=>{
  const name=$('area-hgt-installed').value;
  if(!name)throw Error('Select an installed terrain tile first.');
  if(!confirm(`Permanently remove local HGT terrain tile ${name}? Previously saved USGS profiles and map image tiles remain.`))return;
  await api(`/api/terrain/tiles/${encodeURIComponent(name)}`,'DELETE');
  await refreshTerrainTiles();
}));
refreshTerrainTiles().catch(err=>{$('area-hgt-status').textContent=`Terrain inventory unavailable: ${err.message}`;});
// Presets only populate the editable draft. The usual explicit Save action is required.
const presetLoad=$('area-preset-load');
let presetCatalog=null, appliedPreset=null;
if(presetLoad){
  const stateSelect=$('area-preset-state'),regionSelect=$('area-preset-region'),apply=$('area-preset-apply'),status=$('area-preset-status');
  const regions=()=>presetCatalog?.states.find(s=>s.id===stateSelect.value)?.regions||[];
  presetLoad.addEventListener('click',()=>runAction(async()=>{
    presetLoad.disabled=true;
    try{
      const data=await api('/api/maps/region-presets');
      if(data.schema_version!==1||!Array.isArray(data.states))throw Error('Invalid preset directory');
      presetCatalog=data;
      stateSelect.replaceChildren(new Option('Select state',''));
      for(const s of data.states)stateSelect.add(new Option(s.name,s.id));
      stateSelect.disabled=false;stateSelect.value='';
      regionSelect.replaceChildren(new Option('Select region',''));regionSelect.disabled=true;apply.disabled=true;
      status.textContent=`${data.source}. ${data.notice}`;
    }catch(_){status.textContent='Bundled region presets unavailable. Manual planning remains available.';}
    finally{presetLoad.disabled=false;}
  }));
  stateSelect.addEventListener('change',()=>{
    const rows=regions();regionSelect.replaceChildren(new Option('Select region',''));
    for(const r of rows)regionSelect.add(new Option(r.name,r.id));
    regionSelect.value='';regionSelect.disabled=!rows.length;apply.disabled=true;
  });
  regionSelect.addEventListener('change',()=>{apply.disabled=!regions().some(r=>r.id===regionSelect.value);});
  apply.addEventListener('click',()=>{
    const r=regions().find(r=>r.id===regionSelect.value);if(!r)return;
    cancelAreaChoosing();
    $('area-plan-name').value=r.name;
    $('area-plan-minzoom').value=r.minzoom;$('area-plan-maxzoom').value=r.maxzoom;
    areaFormBounds(r.bounds);
    appliedPreset=r;
    status.textContent=`Draft: ${r.name}. ${presetCatalog.source}. Approximate rectangle; zooms chosen within the planning limit. Edit as needed, then save. No downloads.`;
    areaModeStatus('Preset bounds loaded; review and save the draft.');
  });
}
$('area-plan-choose').addEventListener('click',()=>{
  if (!state.map && !state.rasterMap) startMap();
  if (state.navPicking) {state.navPicking=false;syncDestinationPickMode();}
  state.areaChoosing=true;state.areaFirstCorner=null;
  areaModeStatus('Click two opposite corners on the map. Map clicks will NOT create observations until selection ends.');
  // The overlay must close so both map corners can be tapped unobstructed.
  if (state.activeMapTool) closeMapToolOverlay();
});
$('area-plan-cancel').addEventListener('click',cancelAreaChoosing);
$('area-plan-viewport').addEventListener('click',()=>{
  try {
    cancelAreaChoosing();
    const bounds=areaViewportBounds();
    if (!bounds || bounds.some(v=>!Number.isFinite(v))) throw Error('Map has not loaded yet.');
    const [w,s,e,n]=bounds;
    if (!(w>=-180 && w<e && e<=180 && s>=-85.05112878 && s<n && n<=85.05112878)) throw Error('Viewport crosses the dateline or map limits. Zoom in and try again.');
    areaFormBounds(bounds);areaModeStatus('Used visible map extent; choose zooms and a name to save.');
  } catch(err) {flash(err.message,true);}
});
for(const k of ['west','south','east','north','minzoom','maxzoom']) $('area-plan-'+k).addEventListener('input',updateAreaEstimate);
$('area-plan-save').addEventListener('click',()=>runAction(async()=>{
  const bounds=draftNumbers();if (!bounds) throw Error('Enter valid west/south/east/north bounds first.');
  const name=$('area-plan-name').value.trim();
  const minzoom=Number($('area-plan-minzoom').value),maxzoom=Number($('area-plan-maxzoom').value);
  const preset_id=appliedPreset&&bounds.every((v,i)=>v===appliedPreset.bounds[i])?appliedPreset.id:undefined;
  const response=await api('/api/maps/areas','POST',{name,bounds,minzoom,maxzoom,...(preset_id?{preset_id}:{})});
  await refreshAreaPlans(response.area.id);
  $('area-plan-selection-status').textContent=`Saved ${response.area.name} locally. No tiles downloaded.`;
  flash('Saved geographic map plan locally; no map download or RF observation was made.');
}));
$('area-saved-select').addEventListener('change',event=>{
  state.selectedArea=state.areaPlans.find(a=>a.id===event.target.value)||null;
  if(state.selectedArea) {
    const p=state.selectedArea;areaFormBounds(p.bounds);
    appliedPreset=p.region_preset?{id:p.region_preset.id,bounds:p.bounds}:null;
    $('area-plan-minzoom').value=p.minzoom;$('area-plan-maxzoom').value=p.maxzoom;$('area-plan-name').value=p.name;
    updateAreaEstimate();
    $('area-build-name').value=p.name.toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/^-|-$/g,'').slice(0,65)||`region-${p.id}`;
    $('area-zip-map-id').value=($('area-build-name').value+'-tiles').slice(0,100);
  }
  renderSavedArea();
});
const packCheck=$('area-pack-check');
let packRevision=0;
if(packCheck) packCheck.addEventListener('click',()=>runAction(async()=>{
  const plan=state.selectedArea;
  if(!plan)return;
  const revision=++packRevision;
  const current=()=>state.selectedArea===plan&&revision===packRevision;
  const status=$('area-pack-status'),results=$('area-pack-results');
  packCheck.disabled=true;results.replaceChildren();
  status.textContent='Checking local raster package metadata and storage…';
  try{
    const data=await api('/api/maps/area-manager?area_id='+encodeURIComponent(plan.id));
    if(!current())return;
    if(data.kind!=='OFFLINE_AREA_PACK_PLAN'||data.area?.area_id!==plan.id||data.tile_coverage_verified!==false||!Array.isArray(data.raster_packages))throw Error('Unexpected area report');
    const row=(heading,description)=>{
      const node=document.createElement('div');node.className='map-offline-row';
      const title=document.createElement('strong'),detail=document.createElement('span');
      title.textContent=heading;detail.textContent=description;node.append(title,detail);results.append(node);return node;
    };
    row(data.area.title,`${data.area.candidate_tile_slots.toLocaleString()} candidate tile slots · zoom ${data.area.minzoom}–${data.area.maxzoom} · plan only`);
    const label={contains:'contains requested range',overlap:'partial overlap',outside:'outside requested range',unknown:'not declared'};
    for(const map of data.raster_packages){
      const node=row(map.name,`Bounds: ${label[map.declared_geography]||'unknown'} · Zoom: ${label[map.declared_zoom]||'unknown'} · ${(map.size_bytes/1048576).toFixed(1)} MiB · ${map.attribution||'Attribution not supplied'}`);
      if(!map.id)continue;
      const verify=document.createElement('button'),detail=document.createElement('span');
      verify.type='button';verify.className='btn outline';verify.textContent='Verify saved tiles';
      detail.setAttribute('role','status');detail.setAttribute('aria-live','polite');
      verify.addEventListener('click',()=>runAction(async()=>{
        if(!current())return;
        verify.disabled=true;detail.textContent='Checking local SQLite structure and selected tile headers…';
        try{
          const v=await api('/api/maps/area-manager?area_id='+encodeURIComponent(plan.id)+'&map_id='+encodeURIComponent(map.id));
          if(!current())return;
          if(v.kind!=='OFFLINE_RASTER_VERIFICATION'||v.area_id!==plan.id||v.map_id!==map.id)throw Error('Unexpected verification report');
          const db={quick_check_passed:'SQLite quick_check passed',failed:'SQLite quick_check failed',unavailable:'Database unavailable',not_checked:'Database check incomplete'};
          const reason={active_or_unrecovered_database:'Active or unrecovered SQLite database',database_size_limit:'Package exceeds 1 GiB verification limit',area_limit:'Area exceeds tile limit',work_limit:'Verification work limit reached',sqlite_quick_check_failed:'SQLite structure check failed',unsupported_raster_metadata:'Unsupported raster metadata',invalid_coordinates:'Invalid tile coordinates',changed_or_timed_out:'Package changed or check timed out',unreadable_database:'Package unreadable'};
          detail.textContent=v.coverage_status==='all_slots_header_checked'||v.coverage_status==='incomplete'?`${db[v.database_check]||'Unknown'} · ${v.usable_tiles}/${v.candidate_tiles} unique slots passed header/size checks · ${v.missing_tiles} missing · ${v.invalid_tiles} invalid · ${v.duplicate_slots} duplicate · ${v.zoom_excluded_tiles} outside serving zooms. No image decoding or provider verification.`:`${db[v.database_check]||'Unknown'} · coverage not checked: ${reason[v.reason]||'Unknown reason'}.`;
        }catch(error){if(current())detail.textContent='Local verification unavailable. Retry when other map operations finish.';}
        finally{if(current())verify.disabled=false;}
      }));
      node.append(verify,detail);
    }
    if(!data.raster_packages.length)row('Raster packages','No readable installed raster packages found.');
    const storage=data.storage_plan;
    if(storage?.scope==='new_single_raster_package'){
      const size=bytes=>Number.isFinite(bytes)?`${(bytes/1048576).toLocaleString(undefined,{maximumFractionDigits:2})} MiB`:'unknown';
      row('Map storage filesystem',`Available: ${size(storage.free_bytes)} / total: ${size(storage.total_bytes)}. Snapshot only; space is not reserved.`);
      const states={fits_estimate:'Fits illustrative estimate',below_estimate:'Below illustrative estimate',unknown:'Available space unknown'};
      for(const scenario of storage.scenarios||[])row(`Assumed ${scenario.assumed_tile_kib} KiB per tile`,`${size(scenario.estimated_package_bytes)} estimated package · ${size(scenario.planning_required_bytes)} planning space · ${states[scenario.space_status]||'Unknown'}`);
      row('Storage assumptions',`One new raster package, every candidate slot, ${storage.package_overhead_percent}% overhead and ${size(storage.reserve_bytes)} reserve. Existing files remain. Not a size bound or guarantee; staging and other datasets are not estimated.`);
    }
    const readiness=row('Regional offline readiness','Check vector assets, local routing, nominal HGT terrain cells and reference snapshot freshness. Raster verification remains separate.');
    const check=document.createElement('button'), details=document.createElement('div');
    check.type='button';check.className='btn outline';check.textContent='Check offline readiness';
    details.setAttribute('role','status');details.setAttribute('aria-live','polite');
    check.addEventListener('click',()=>runAction(async()=>{
      if(!current())return;
      check.disabled=true;details.textContent='Checking local inventories and loopback routing…';
      try{
        const r=await api('/api/maps/area-manager?area_id='+encodeURIComponent(plan.id)+'&readiness=1');
        if(!current())return;
        if(r.kind!=='OFFLINE_AREA_READINESS'||r.area_id!==plan.id||r.overall_readiness_verified!==false||!Array.isArray(r.reference_layers))throw Error('Unexpected readiness report');
        details.textContent='';details.replaceChildren();
        const line=(title,value)=>{const item=document.createElement('p');item.textContent=`${title}: ${value}`;details.append(item);};
        line('Raster',`${r.raster.package_count} readable package(s), ${r.raster.declared_match_count} declared match(es). Use Verify saved tiles; coverage not checked here.`);
        line('Vector',r.vector.state==='assets_reported'?'Local archive and basic fonts reported available; region not verified.':'Local vector assets unavailable or incomplete.');
        line('Routing',r.routing.state==='reachable'?'Local Valhalla responds; route coverage not verified.':'Local Valhalla unavailable.');
        const t=r.terrain;
        line('Terrain',Number.isInteger(t.expected_cells)?`${t.present_cells}/${t.expected_cells} nominal HGT cells present; ${t.missing_cells} missing. Samples, voids and seams not checked.`:'Terrain inventory unavailable.');
        const states={saved:'saved',saved_empty:'saved empty',missing:'missing',unavailable:'unavailable'};
        if(!r.reference_layers.length)line('Reference snapshots','Inventory unavailable.');
        for(const ref of r.reference_layers)line(ref.label,`${states[ref.state]||'unknown'} · ${ref.freshness||'unknown'} freshness · ${ref.source||'source not supplied'} · ${ref.source_timestamp||ref.source_date||'date unknown'}. Regional coverage not verified.`);
        line('Checked',r.checked_at_utc);line('Limitations',r.notice);
      }catch(error){if(current()){details.replaceChildren();details.textContent='Local readiness report unavailable. Retry later.';}}
      finally{if(current())check.disabled=false;}
    }));
    readiness.append(check,details);
    status.textContent=`${data.declared_match_count} declared raster match(es) · checked ${data.checked_at_utc}. No tile coverage or integrity verified by this metadata report; use Verify saved tiles on a package. No pack created.`;
  }catch(error){
    if(current()){results.replaceChildren();status.textContent='Local area report unavailable. Check the saved area and retry.';}
  }finally{if(current())packCheck.disabled=false;}
}));
$('area-saved-view').addEventListener('click',()=>{
  if(state.selectedArea) {areaFormBounds(state.selectedArea.bounds);focusAreaBounds(state.selectedArea.bounds);}
});
$('area-saved-remove').addEventListener('click',()=>runAction(async()=>{
  const p=state.selectedArea;
  if(!p||!confirm(`Delete the saved area plan "${p.name}"? Installed maps and saved observations will not be deleted.`))return;
  await api(`/api/maps/areas/${p.id}`,'DELETE');
  state.selectedArea=null;await refreshAreaPlans();
  $('area-build-status').textContent='Saved area plan deleted. Map packages were not changed.';
}));
$('area-build').addEventListener('click',()=>runAction(async()=>{
  const plan=state.selectedArea,source=$('area-build-source').value,dest=$('area-build-name').value.trim();
  if(!plan) throw Error('Select a saved area.');
  if(!source) throw Error('Choose a locally installed raster source map.');
  if(!/^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$/.test(dest)||dest.endsWith('.')) throw Error('Use a safe new package filename without .mbtiles.');
  if(!$('area-license-confirm').checked) throw Error('You must confirm that the source license permits local derivatives.');
  if(!confirm(`Create ${dest}.mbtiles from local source ${source} for ${plan.name}? Only existing local tiles are copied. This will not contact a public map service.`))return;
  const button=$('area-build');button.disabled=true;
  $('area-build-status').textContent='Creating bounded local MBTiles subset; leave OpenRF open. No network downloads.';
  try {
    const result=await api(`/api/maps/areas/${plan.id}/build`,'POST',{
      source_map_id:source,output_map_id:dest,rights_confirmed:true
    });
    await refreshOfflineMaps();
    $('offline-map-select').value=result.map.id;
    $('offline-map-select').dispatchEvent(new Event('change'));
    $('area-build-status').textContent=`Created ${dest}.mbtiles locally: ${result.tiles_copied} existing tile(s), ${(result.map.size_bytes/1048576).toFixed(1)} MiB. Missing source tiles remain missing. Source and observations preserved.`;
    flash(`Offline subset ${dest}.mbtiles created with ${result.tiles_copied} local tiles.`);
  } catch(err) { $('area-build-status').textContent=`Local subset failed: ${err.message}. No source map modified.`;throw err; }
  finally{ button.disabled=!state.selectedArea; }
}));
// Event source end: bindTerrainAndAreaControls
}

export function bindAreaImportControls(){
// Event source start: bindAreaImportControls
$('area-zip-import').addEventListener('click',()=>runAction(async()=>{
  const plan=state.selectedArea;
  const file=$('area-zip-file').files?.[0];
  const mapId=$('area-zip-map-id').value.trim();
  const source=$('area-zip-source').value.trim();
  const credit=$('area-zip-attribution').value.trim();
  const scheme=$('area-zip-scheme').value;
  if(!plan) throw Error('Select a saved map area first.');
  if(!file || !file.name.toLowerCase().endsWith('.zip')) throw Error('Select a raster tile ZIP from your computer.');
  if(file.size < 100 || file.size > 512*1024*1024) throw Error('ZIP must be between 100 bytes and 512 MiB.');
  if(!/^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$/.test(mapId)||mapId.endsWith('.')) throw Error('Choose a safe output name without .mbtiles.');
  if(!source || !credit) throw Error('Provide the original tile source and its required attribution.');
  if(!$('area-zip-rights').checked) throw Error('Confirm the provider explicitly allows offline map package creation.');
  if(!confirm(`Create ${mapId}.mbtiles locally from ${file.name} for area ${plan.name}? No tile servers will be contacted.`))return;
  const button=$('area-zip-import');button.disabled=true;
  $('area-zip-status').textContent='Reading the local ZIP, validating tiles and building a private raster MBTiles package. Keep this tab open.';
  try {
    const response=await OpenRFCore.request(`/api/maps/areas/${plan.id}/import-xyz`,{
      method:'POST',headers:{'Content-Type':'application/zip','X-OpenRF-Map-Id':mapId,
        'X-OpenRF-Source-Name':encodeURIComponent(source),
        'X-OpenRF-Attribution':encodeURIComponent(credit),
        'X-OpenRF-Tile-Scheme':scheme,'X-OpenRF-Rights-Confirmed':'true'},body:file
    });
    const data=await response.json();
    if(!response.ok) throw Error(data.error||`ZIP import failed (HTTP ${response.status})`);
    await refreshOfflineMaps();
    $('offline-map-select').value=data.map.id;
    $('offline-map-select').dispatchEvent(new Event('change'));
    $('area-zip-status').textContent=`Installed ${data.map.id}.mbtiles with ${data.tiles_imported.toLocaleString()} local tile(s). ${data.tiles_ignored.toLocaleString()} tiles outside the plan were skipped. Actual coverage may be incomplete. Source ZIP and observations preserved.`;
    flash(`Imported licensed raster ZIP to ${data.map.id}.mbtiles. Verify map attribution and actual coverage.`);
  } catch(error) {
    $('area-zip-status').textContent=`Import failed: ${error.message}. Original ZIP and saved observations remain untouched.`;
    throw error;
  } finally { button.disabled=!state.selectedArea; }
}));

window.addEventListener('keydown',event=>{if(event.key==='Escape'&&state.areaChoosing)cancelAreaChoosing();});
// Event source end: bindAreaImportControls
}

export function bindOfflineMapFileControls(){
// Event source start: bindOfflineMapFileControls
$('offline-map-zoom').addEventListener('click', () => zoomToOfflineArea(state.offlineMap));
$('offline-map-remove').addEventListener('click', () => runAction(async () => {
  const pack = state.offlineMap;
  if (!pack || !confirm(`Remove the local map file ${pack.id}.mbtiles? Survey observations and investigations will be preserved.`)) return;
  const button = $('offline-map-remove'); button.disabled = true;
  try {
    await api(`/api/maps/${encodeURIComponent(pack.id)}`, 'DELETE');
    state.offlineMap = null;
    await refreshOfflineMaps();
    if (state.rasterMap) {
      for (const image of state.rasterMap.tileNodes.values()) image.remove();
      state.rasterMap.tileNodes.clear(); state.rasterMap.failedTiles.clear();
      state.rasterMap.render();
    }
    $('offline-map-operation').textContent = 'Map file removed. Survey records and investigations were not modified.';
  } finally { renderOfflineAreaDetail(); }
}));

$('offline-map-import').addEventListener('click', () => runAction(async () => {
  const file = $('offline-map-file').files?.[0];
  if (!file) throw Error('Choose a local .mbtiles file first.');
  const match = /^([A-Za-z0-9][A-Za-z0-9_.-]{0,127})\.mbtiles$/i.exec(file.name);
  if (!match || match[1].endsWith('.')) throw Error('Rename the file with ASCII letters, digits, dashes, dots or underscores, ending in .mbtiles.');
  if (file.size < 100 || file.size > 1073741824) throw Error('File must be between 100 bytes and 1 GiB.');
  const button = $('offline-map-import'); button.disabled = true;
  $('offline-map-operation').textContent = `Importing ${file.name} (${(file.size/1048576).toFixed(1)} MiB). Keep this page open; no public tile service is contacted.`;
  try {
    const response = await OpenRFCore.request('/api/maps/import', {
      method: 'POST', headers: {'Content-Type':'application/octet-stream', 'X-OpenRF-Map-Id':match[1]}, body: file
    });
    const result = await response.json();
    if (!response.ok) throw Error(result.error || `Import failed (${response.status})`);
    await refreshOfflineMaps();
    $('offline-map-select').value = result.map.id;
    $('offline-map-select').dispatchEvent(new Event('change'));
    $('offline-map-file').value = '';
    $('offline-map-operation').textContent = `Imported ${result.map.name} (${(result.map.size_bytes/1048576).toFixed(1)} MiB) into private local storage.`;
  } catch (err) {
    $('offline-map-operation').textContent = `Import failed: ${err.message}. The previous maps were preserved.`;
    throw err;
  } finally { button.disabled = false; }
}));
const updateButton=$('area-update-import');
if(updateButton)updateButton.addEventListener('click',()=>runAction(async()=>{
  const plan=state.selectedArea,previous=state.offlineMap,file=$('area-update-file').files?.[0];
  const status=$('area-update-status');
  if(!plan||!previous||!file)throw Error('Select a saved area, existing offline raster basemap and candidate file.');
  const match=/^([A-Za-z0-9][A-Za-z0-9_.-]{0,127})\.mbtiles$/i.exec(file.name);
  if(!match||match[1].endsWith('.')||match[1].toLowerCase()===previous.id.toLowerCase())throw Error('Use a new, distinct versioned .mbtiles filename.');
  if(file.size<100||file.size>1073741824)throw Error('File must be between 100 bytes and 1 GiB.');
  if(!confirm(`Validate ${file.name} for ${plan.name} and install alongside ${previous.id}.mbtiles? The original will remain. No external network requests.`))return;
  updateButton.disabled=true;status.textContent='Uploading to private staging and checking selected-area tiles…';
  try{
    const response=await OpenRFCore.request('/api/maps/import',{method:'POST',headers:{'Content-Type':'application/octet-stream','X-OpenRF-Map-Id':match[1],'X-OpenRF-Update-Area':plan.id,'X-OpenRF-Previous-Map':previous.id},body:file});
    if(!response.ok)throw Error('Candidate rejected or storage unavailable.');
    const result=await response.json();
    if(result.original_preserved!==true||result.previous_map_id!==previous.id||result.map?.id!==match[1]||result.verification?.coverage_status!=='all_slots_header_checked')throw Error('Unexpected update result.');
    status.textContent=`Installed ${result.map.id}.mbtiles; all ${result.verification.candidate_tiles} selected slots passed header/size checks. Original ${previous.id}.mbtiles retained. Select the new package in Offline basemap to try it; select the original to roll back. No source freshness or image decoding verified.`;
    $('area-update-file').value='';
    try{await refreshOfflineMaps();}catch(error){status.textContent+=' Refresh the map list manually.';}
  }catch(error){status.textContent='Update not confirmed. Original map is not overwritten by this workflow. Refresh the map list before retrying.';throw error;}
  finally{updateButton.disabled=false;}
}));
// Event source end: bindOfflineMapFileControls
}

export function bindTripOfflineControls(){
// Event source start: bindTripOfflineControls
$('map-trip-offline').addEventListener('toggle',()=>{
  if($('map-trip-offline').open)tripMapController?.poll();
});
// Event source end: bindTripOfflineControls
}

export function bindTerrainProfileControls(){
// Event source start: bindTerrainProfileControls
$('map-elevation-cached').addEventListener('click',()=>loadRouteTerrainProfile(false));
$('map-elevation-prepare').addEventListener('click',()=>loadRouteTerrainProfile(true));
// Event source end: bindTerrainProfileControls
}
