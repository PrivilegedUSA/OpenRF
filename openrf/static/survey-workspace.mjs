'use strict';

// Map-first workflow: display stored observations only at actual survey coordinates.
// A one-shot NetworkManager result has no coordinates; keep its temporary list
// in the sheet, never plot it at a presumed transmitter position.
function mapVisibleObservations() {
  const mapModule=window.OpenRFSurveyMap;
  if (!mapModule) return state.observations.filter(o=>o.latitude != null && o.longitude != null &&
    state.mapKinds.has(o.kind) && (state.showDemo || o.source!=='DEMO'));
  return mapModule.visible(state.observations,{
    kinds:[...state.mapKinds], includeDemo:state.showDemo, window:$('map-survey-age').value
  });
}
function mapMetricMode() { return $('map-metric-mode').value; }
function markerAppearance(o) {
  return window.OpenRFSurveyMap?.display(o,mapMetricMode()) || {color:'#30dec0',label:'Observer point'};
}
function mapMetricLegend() {
  const mode=mapMetricMode();
  if(mode==='rssi') return 'RSSI (dBm) at the RECEIVER: teal ≥ −60, yellow −80 to −61, pink < −80, gray = no RSSI. Different receivers/locations are not directly comparable; colors do NOT indicate transmitter proximity.';
  if(mode==='quality') return 'NetworkManager quality (%) at the RECEIVER: teal ≥70%, yellow 40–69%, pink <40%, gray = no Wi-Fi quality. Quality is NOT RSSI dBm or distance.';
  return 'Marker color identifies the saved observation category. DEMO is orange. All points mark observer positions, never transmitter positions.';
}
// Only previously saved, location-bearing rows visible under the chosen layer/date
// filter are eligible for spatial comparison. History engine enforces identical
// signal identifier, receiver identity, frequency, provenance and measurement unit.
function activeMapSpatialSurvey() {
  if(!state.mapSurveySeriesKey) return null;
  const engine=window.OpenRFHistoryAnalysis,tools=window.OpenRFSurveyMap;
  if(!engine || !tools) return null;
  const series=engine.makeSeries(mapVisibleObservations(),state.showDemo).find(s=>s.key===state.mapSurveySeriesKey);
  if(!series) return null;
  const spatial=tools.spatialSeries(series);
  return spatial.total>=2 && spatial.reportedSites>=2 ? {series,spatial} : null;
}
function surveySampleColor(series, sample) {
  return markerAppearance({kind:series.kind,source:series.source,rssi_dbm:series.metric==='rssi_dbm'?sample.value:null,
    signal_quality_percent:series.metric==='signal_quality_percent'?sample.value:null}).color;
}
function renderMapSpatialSurvey() {
  const el=$('map-series-detail');
  const active=activeMapSpatialSurvey();
  if(!active){el.hidden=true;el.replaceChildren();return;}
  const {series,spatial}=active,graph=window.OpenRFSurveyMap.timeline(spatial.samples);
  const span=spatial.rows.length, locations=spatial.reportedSites;
  const warnings=[
    `Saved observer coordinates are NOT transmitter locations. Points are not a travel track or a distance/direction estimate.`,
    `Receiver: ${series.source_device || 'unspecified'} · ${series.frequency_mhz ?? 'unknown'} MHz · ${series.source}.`,
    `Reported GPS accuracy circles do not overlap for ${spatial.definiteSeparation} of ${spatial.comparablePairs} consecutive comparable sample pairs. This is not proof of distinct physical sites or transmitter localization.`,
    ...(series.metric==='signal_quality_percent'?['NetworkManager quality percentages are not RSSI; cached Wi-Fi scan results are possible.']:[]),
    ...(['MANUAL','IMPORTED'].includes(series.source)?['Manual/imported measurements are not independently verified.']:[]),
    ...(series.source==='SENSOR' && !series.hardware_id?['No verified hardware ID is attached to this saved series.']:[]),
    ...(spatial.rows.some(r=>['HOST_RETRIEVAL','HOST_RECEIPT','RETRIEVAL_ONLY','HOST_RETRIEVAL_ONLY'].includes(r.timestamp_basis))?['Some timestamps reflect host retrieval rather than actual radio emission time.']:[]),
    ...(series.source==='DEMO'?['SYNTHETIC DEMO / HISTORICAL — NOT LIVE.']:[]),
    ...(spatial.truncated?[`Only the latest ${spatial.displayed} of ${spatial.total} located samples are drawn; older saved measurements remain on the map in category view.`]:[])
  ];
  const svg=graph ? `<svg viewBox="0 0 366 134" role="img" aria-label="Historical ${escapeHTML(series.metricName)} at saved observer sites, chronological time axis, ${span} located readings">
    <path d="M18 20 H348 M18 110 H348" stroke="#355363" stroke-dasharray="3 4" fill="none"/>
    <polyline points="${graph.polyline}" fill="none" stroke="#34c9b1" stroke-width="2.7" stroke-linecap="round" stroke-linejoin="round"/>
    ${graph.points.length===1?`<circle cx="${graph.points[0].x}" cy="${graph.points[0].y}" r="4" fill="#34c9b1"/>`:''}
    <text x="18" y="130" fill="#9bb8c1">Oldest</text><text x="295" y="130" fill="#9bb8c1">Newest</text>
    </svg>` : '';
  el.hidden=false;
  el.innerHTML=`<div class="map-sheet-head"><div><strong>Saved multi-location signal survey</strong><small>${escapeHTML(series.kind)} · ${escapeHTML(series.identifier)} · ${escapeHTML(series.metricName)} (${escapeHTML(series.unit)})</small></div><button type="button" class="map-sheet-close" data-map-series-clear aria-label="Close multi-location signal survey">×</button></div>
    <p><strong>${span} located historical readings</strong> at ${locations} differing reported coordinate(s). No continuous tracking.</p>
    <div class="map-survey-plot">${svg}<small>Time-scaled historical ${escapeHTML(series.unit)} measurements, not an inferred transmitter location.${graph?.equalTimestamps?' All samples have the same timestamp.':''}</small></div>
    <div class="map-series-buttons"><button type="button" class="btn mini outline" data-map-series-fit>Show sample area</button><button type="button" class="btn mini outline" data-map-series-export>Export sample CSV</button></div>
    <details><summary>Recorded receiver positions (${Math.min(spatial.samples.length,30)} recent of ${span})</summary><div class="map-survey-samples">${spatial.samples.slice(-30).reverse().map(row=>`<div class="map-survey-sample"><strong>${escapeHTML(stamp(row.observed_at))} · ${escapeHTML(row.value)} ${escapeHTML(series.unit)}</strong><small>${row.lat.toFixed(6)}, ${row.lon.toFixed(6)} · ${row.accuracy_m===null?'accuracy unreported':`±${escapeHTML(row.accuracy_m)} m`} · ${escapeHTML(row.location_source)} · session ${escapeHTML(row.session_id??'—')}</small></div>`).join('')}</div></details>
    ${warnings.map(w=>`<p class="small muted">${escapeHTML(w)}</p>`).join('')}`;
}
function renderMapObservationDetail() {
  const out=$('map-observation-detail');
  const record=mapVisibleObservations().find(o=>o.id===state.mapObservationId);
  if(!record){ out.hidden=true;out.replaceChildren();return; }
  const metric=markerAppearance(record);
  const engine=window.OpenRFHistoryAnalysis;
  const matches=window.OpenRFSurveyMap?.seriesForRecord(state.observations,record,engine,state.showDemo) || [];
  const seriesBlocks=matches.map(series=>{
    const result=window.OpenRFSurveyMap.historySummary(series,engine);
    const n=result?.history?.stats?.count || 0;
    const median=result?.history?.stats?.median;
    const delta=result?.comparison?.delta;
    const warning=result?.history?.warnings?.slice(0,2) || [];
    const filteredSeries=engine.makeSeries(mapVisibleObservations(),state.showDemo).find(item=>item.key===series.key);
    const sites=window.OpenRFSurveyMap.spatialSeries(filteredSeries);
    const siteAction=sites.total>=2 && sites.reportedSites>=2
      ? `<button type="button" class="btn mini outline" data-map-series="${escapeHTML(series.key)}">Compare ${sites.total} saved readings at ${sites.reportedSites} coordinates</button>`
      : `<small>${sites.total} located reading(s), ${sites.reportedSites} reported coordinate(s) — multiple locations required for a spatial comparison.</small>`;
    return `<div class="map-history-metric"><strong>${escapeHTML(series.metricName)}: ${n} compatible saved reading(s)</strong>
      <span>${n ? `Historical median ${escapeHTML(median?.toFixed(1))} ${escapeHTML(series.unit)}` : 'No compatible history'}${Number.isFinite(delta) ? ` · Later−earlier median ${delta>=0?'+':''}${escapeHTML(delta.toFixed(1))} ${escapeHTML(series.unit)}` : ''}</span>
      <button type="button" class="btn mini outline" data-map-history="${escapeHTML(series.key)}">Open history / comparison</button>
      ${siteAction}
      ${warning.map(item=>`<small>${escapeHTML(item)}</small>`).join('')}</div>`;
  }).join('');
  out.hidden=false;
  out.innerHTML=`<div class="map-detail-head"><strong>Saved survey observation #${escapeHTML(record.id)}</strong><button type="button" id="map-detail-close" class="map-detail-close" aria-label="Close observation details">×</button></div>
    <button type="button" class="map-feature-snap btn mini" data-map-detail-zoom="${escapeHTML(record.id)}">Snap to location</button>
    <p><strong>${escapeHTML(record.label)}</strong> · ${escapeHTML(record.kind)} · ${escapeHTML(record.source)}</p>
    ${record.identifier ? `<p class="small muted">Identifier ${escapeHTML(record.identifier)}</p>` : ''}
    <p class="small muted">${escapeHTML(stamp(record.observed_at))} · ${escapeHTML(record.source_device || 'Source device unspecified')}</p>
    <div class="map-detail-measure"><span class="map-legend-dot" style="--mark-color:${metric.color}"></span>${escapeHTML(metric.label)}
    ${record.rssi_dbm != null ? ` · RSSI ${escapeHTML(record.rssi_dbm)} dBm` : ''}
    ${record.signal_quality_percent != null ? ` · Quality ${escapeHTML(record.signal_quality_percent)}% (not dBm)` : ''}
    ${record.frequency_mhz != null ? ` · ${escapeHTML(record.frequency_mhz)} MHz` : ''}</div>
    <p class="small muted">Observer position ${Number(record.latitude).toFixed(5)}, ${Number(record.longitude).toFixed(5)}${record.accuracy_m != null ? ` · reported ±${escapeHTML(record.accuracy_m)} m` : ' · accuracy not reported'} · ${escapeHTML(record.location_source || 'Location source unspecified')}. This is NOT a transmitter position.</p>
    ${record.notes ? `<p class="small muted">${escapeHTML(record.notes)}</p>` : ''}
    ${record.source==='DEMO' ? '<strong class="map-demo-warning">SYNTHETIC DEMO / HISTORICAL — NOT LIVE</strong>' : ''}
    ${seriesBlocks || '<p class="small muted">No compatible recorded signal-history series. An identifier and real numeric measurement are needed for comparison.</p>'}`;
}
function selectMapObservation(id) {
  if(!mapVisibleObservations().some(o=>o.id===id)) return;
  setMapSurveyOpen(true);
  state.mapObservationId=id;
  renderMapObservationDetail();
  // Scroll only the Layers sheet; never shift the map viewport on a five-inch display.
  scrollMapLayerSection($('map-observation-detail'));
  updateMap();
}
function renderMapSurveyPanel() {
  const all=mapVisibleObservations();
  const tools=window.OpenRFSurveyMap;
  const counts=tools?.counts(all) || {wireless:all.filter(o=>['WIFI','BLE','RF','CELLULAR'].includes(o.kind)).length,wifi:0,ble:0,rssi:0,quality:0};
  $('map-layer-count').textContent=String(all.length);
  $('map-layer-count').hidden=all.length===0;
  $('map-survey-toggle').setAttribute('aria-label',`Layers and scan (${all.length} mapped points)`);
  $('map-survey-summary').textContent=`${all.length} saved mapped observer point(s): ${counts.wireless} wireless · ${counts.wifi} Wi-Fi · ${counts.ble} BLE · ${counts.rssi} recorded RSSI value(s) · ${counts.quality} Wi-Fi quality value(s). No scan initiated. Observer positions only, not transmitter locations.`;
  $('map-metric-legend').textContent=mapMetricLegend();
  const recent=tools?.recent(all,12) || [];
  $('map-wireless-count').textContent=String(counts.wireless);
  $('map-wireless-recent').innerHTML=recent.length?recent.map(o=>{
    const metric=markerAppearance(o);
    return `<div class="map-survey-recent-row"><span class="map-legend-dot" style="--mark-color:${metric.color}"></span><div><strong>${escapeHTML(o.label || o.identifier || '(unnamed)')}</strong><small>${escapeHTML(o.kind)} · ${escapeHTML(stamp(o.observed_at))} · ${escapeHTML(metric.label)}</small></div><button type="button" class="btn mini outline" data-map-inspect="${escapeHTML(o.id)}">Inspect</button></div>`;
  }).join(''):'<p class="small muted">No saved Wi-Fi/BLE/RF/cellular reading with an observer coordinate matches the selected layers and date range.</p>';
  if(counts.wireless>recent.length) {
    const note = document.createElement('p'); note.className = 'small muted';
    note.textContent = `Showing latest ${recent.length} of ${counts.wireless} mapped wireless records. Use Discoveries for full history.`;
    $('map-wireless-recent').append(note);
  }
  renderMapObservationDetail();
  renderMapSpatialSurvey();
  const output=$('map-wifi-readings'),scan=state.wifiScan;
  if(!scan){output.innerHTML='<p class="small muted">No temporary Wi-Fi retrieval in memory. Scans must be started manually.</p>';}
  else{
    const entries=(scan.records||[]).slice(0,6);
    output.innerHTML=`<div class="map-live-heading"><strong>Temporary Wi-Fi retrieval · NOT MAPPED</strong><span>${escapeHTML(stamp(scan.retrieved_at_utc))}</span></div>
      <p>${escapeHTML(scan.interface)} · ${escapeHTML(scan.freshness)} · ${scan.records?.length||0} entry/entries. Not GPS-located. Quality % is NOT RSSI.</p>
      ${entries.map(n=>`<div class="map-live-row"><div><strong>${escapeHTML(n.ssid||'Hidden SSID')}</strong><span>${escapeHTML(format(n.frequency_mhz,' MHz'))} · quality ${escapeHTML(format(n.signal_quality_percent,'%'))}</span></div><button type="button" class="btn mini outline" data-save-wifi="${escapeHTML(n.bssid)}" ${scan.scan_id?'':'disabled'}>Save</button></div>`).join('')}
      ${scan.records?.length>entries.length?`<p>Showing ${entries.length} of ${scan.records.length} results; use Detailed analysis for the rest.</p>`:''}`;
  }
  const bleOut=$('map-ble-readings'),ble=state.bleScan;
  if(!ble){bleOut.innerHTML='<p class="small muted">No temporary Bluetooth LE retrieval in memory. Linux-visible hardware is required.</p>';}
  else{
    const entries=(ble.records||[]).slice(0,6);
    bleOut.innerHTML=`<div class="map-live-heading"><strong>Temporary BLE retrieval · NOT MAPPED</strong><span>${escapeHTML(stamp(ble.retrieved_at_utc))}</span></div>
      <p>${escapeHTML(ble.controller||'Linux BlueZ')} · ${ble.records?.length||0} entry/entries · retrieval time, not verified advertisement time. BLE identifiers may rotate.</p>
      ${entries.map(n=>`<div class="map-live-row"><div><strong>${escapeHTML(n.name||'(unnamed LE device)')}</strong><span>${escapeHTML(format(n.rssi_dbm,' dBm'))} · ${escapeHTML(n.address||'Address unavailable')}</span></div><button type="button" class="btn mini outline" data-save-ble="${escapeHTML(n.address)}" ${ble.scan_id?'':'disabled'}>Save</button></div>`).join('')}
      ${ble.records?.length>entries.length?`<p>Showing ${entries.length} of ${ble.records.length}; see Detailed analysis for the rest.</p>`:''}`;
  }
  updateCaptureButtons();
}
function scrollMapLayerSection(target) {
  const sheet=$('map-survey-panel');
  if(!target||sheet.hidden||!sheet.contains(target))return;
  const header=sheet.querySelector('.map-sheet-head');
  const top=target.getBoundingClientRect().top-sheet.getBoundingClientRect().top;
  sheet.scrollTop=Math.max(0,sheet.scrollTop+top-(header?.offsetHeight||0)-16);
}
function setMapSurveyOpen(open) {
  closeMapFeatureInfo();
  if(open)$('map-navigation-options').open=false;
  $('map-survey-panel').hidden = !open;
  $('map-survey-toggle').setAttribute('aria-expanded', String(open));
  if(open)alignBottomMapPopup($('map-survey-panel'));
}

// Workspace exports; private module state remains local.
export { mapVisibleObservations, mapMetricMode, markerAppearance, mapMetricLegend, activeMapSpatialSurvey, surveySampleColor, renderMapSpatialSurvey, renderMapObservationDetail, selectMapObservation, renderMapSurveyPanel, setMapSurveyOpen, scrollMapLayerSection };
