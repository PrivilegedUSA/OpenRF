'use strict';
// v0.2.16: browse only stored observations. Filters do not request hardware,
// infer transmitter positions, or mutate the SQLite investigation database.
function refreshDiscoverySessions() {
  const select = $('discovery-session');
  const chosen = select.value || 'ALL';
  select.replaceChildren();
  for (const [value, label] of [['ALL','All investigations'],['NONE','Not linked to a session']]) {
    const opt = document.createElement('option'); opt.value = value; opt.textContent = label; select.append(opt);
  }
  state.sessions.forEach(session => {
    const opt = document.createElement('option');
    opt.value = String(session.id); opt.textContent = `${session.name} (#${session.id})`;
    select.append(opt);
  });
  select.value = [...select.options].some(opt=>opt.value === chosen) ? chosen : 'ALL';
}
function filteredDiscoveries(now = Date.now()) {
  const keyword = $('discovery-search').value.trim().toLowerCase();
  const kind = $('discovery-kind').value;
  const source = $('discovery-source').value;
  const session = $('discovery-session').value;
  const age = $('discovery-age').value;
  const mapped = $('discovery-mapped').checked;
  const includeDemo = $('show-demo-list').checked;
  const cutoff = age === 'ALL' ? null : now - Number(age) * 86400000;
  const items = state.observations.filter(o =>
    (includeDemo || o.source !== 'DEMO') &&
    (kind === 'ALL' || kind === o.kind) &&
    (source === 'ALL' || source === o.source) &&
    (session === 'ALL' || (session === 'NONE' ? o.session_id == null : String(o.session_id) === session)) &&
    (!mapped || (o.latitude != null && o.longitude != null)) &&
    (cutoff === null || (Number.isFinite(Date.parse(o.observed_at)) && Date.parse(o.observed_at) >= cutoff && Date.parse(o.observed_at) <= now)) &&
    (!keyword || [o.label, o.identifier, o.notes, o.source_device].some(s => String(s || '').toLowerCase().includes(keyword)))
  );
  // Timestamp sorts are explicitly historical; stable ID resolves duplicate times.
  items.sort((a,b) => {
    const order = (Date.parse(a.observed_at) || 0) - (Date.parse(b.observed_at) || 0) || a.id - b.id;
    return $('discovery-sort').value === 'OLDEST' ? order : -order;
  });
  return items;
}
function csvCell(value) {
  if (typeof value === 'number') return Number.isFinite(value) ? String(value) : '';
  let s = String(value ?? '');
  // Never let exported labels/notes from imports become spreadsheet formulas.
  if (/^[\s\uFEFF]*[=+\-@]/u.test(s)) s = "'" + s;
  return '"' + s.replace(/"/g,'""') + '"';
}
function discoveriesCsv(items) {
  const cols = ['id','observed_at','kind','source','label','identifier','notes','source_device','frequency_mhz','rssi_dbm','signal_quality_percent','latitude','longitude','accuracy_m','location_source','fix_age_seconds','session_id','survey_capture_id','timestamp_basis','device_reported_at_utc','hardware_id'];
  return '\uFEFF' + cols.join(',') + '\r\n' + items.map(item => cols.map(col=>csvCell(item[col])).join(',')).join('\r\n') + '\r\n';
}
function downloadShownDiscoveries() {
  const items = filteredDiscoveries();
  if (!items.length) return;
  const blob = new Blob([discoveriesCsv(items)], {type:'text/csv;charset=utf-8'});
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url; link.download = 'openrf-filtered-observations.csv';
  document.body.append(link); link.click(); link.remove();
  setTimeout(()=>URL.revokeObjectURL(url),1000);
  flash(`Prepared local CSV for ${items.length} matching saved record(s). No upload performed.`);
}
function resetDiscoveryFilters() {
  $('discovery-search').value = '';
  $('discovery-kind').value = 'ALL';
  $('discovery-source').value = 'ALL';
  $('discovery-session').value = 'ALL';
  $('discovery-age').value = 'ALL';
  $('discovery-sort').value = 'NEWEST';
  $('discovery-mapped').checked = false;
  $('show-demo-list').checked = false;
  $('discovery-refine').open = false;
  renderDiscoveries();
}
function renderDiscoveries() {
  const items = filteredDiscoveries();
  $('discovery-results-count').textContent = `${items.length} of ${state.observations.length} saved observation(s) shown${state.observations.length >= 10000 ? ' (latest 10,000 records loaded)' : ''}`;
  $('discovery-export').disabled = !items.length;
  $('discoveries-list').innerHTML = items.length ? items.map(o => `
    <article class="item"><div><div class="item-top"><h4>${escapeHTML(o.label)}</h4>
    <span class="badge">${escapeHTML(o.kind)}</span><span class="badge ${o.source === 'DEMO'?'demo':'manual'}">${escapeHTML(o.source)}</span></div>
    <p>${escapeHTML(o.notes || (o.identifier ? `Identifier: ${o.identifier}` : 'No notes'))}</p>
    <div class="tiny">${escapeHTML(stamp(o.observed_at))} · ${o.latitude === null ? 'No survey coordinates' : `${Number(o.latitude).toFixed(5)}, ${Number(o.longitude).toFixed(5)} — observer position`} · ${escapeHTML(o.source_device)}</div>
    ${o.rssi_dbm !== null ? `<div class="tiny">RSSI ${escapeHTML(o.rssi_dbm)} dBm ${o.frequency_mhz !== null ? `· ${escapeHTML(o.frequency_mhz)} MHz` : ''}</div>` : ''}
    ${o.signal_quality_percent !== null && o.signal_quality_percent !== undefined ? `<div class="tiny">NetworkManager quality ${escapeHTML(o.signal_quality_percent)}% (not RSSI) · ${escapeHTML(o.location_source || 'UNSPECIFIED')} observer location ${o.fix_age_seconds !== null ? `· fix age ${escapeHTML(o.fix_age_seconds)} seconds` : ''}</div>` : ''}
    </div><div class="item-actions">${o.latitude !== null ? `<button class="btn mini outline" data-zoom="${escapeHTML(o.id)}">Map</button>` : ''}<button class="btn mini danger-outline" data-delete="${escapeHTML(o.id)}">Delete</button></div></article>`).join('') :
    '<div class="empty">No saved observations match these filters. DEMO data requires explicit opt-in. Clear filters to view all available non-demo records.</div>';
}

function updateSessionReportSelector() {
  const select = $('session-report-select');
  const previous = select.value;
  select.replaceChildren();
  const placeholder = document.createElement('option');
  placeholder.value = ''; placeholder.textContent = 'Select an investigation';
  select.append(placeholder);
  for (const session of state.sessions) {
    const opt = document.createElement('option');
    opt.value = String(session.id);
    opt.textContent = `#${session.id} · ${session.name} (${session.status})`;
    select.append(opt);
  }
  if (state.sessions.some(s => String(s.id) === previous)) select.value = previous;
  else if (state.sessions.length === 1) select.value = String(state.sessions[0].id);
  const active = !!select.value;
  ['session-report-preview', 'session-report-html', 'session-report-json'].forEach(id => $(id).disabled = !active);
  $('session-report-status').textContent = active
    ? 'Ready for a historical report. DEMO and exact coordinates are opt-in. Review notes and identifiers before sharing.'
    : 'Choose an investigation. No files are generated automatically.';
}

function sessionReportUrl(kind, download = false) {
  const selected = $('session-report-select').value;
  if (!/^[0-9]+$/.test(selected) || !state.sessions.some(s => String(s.id) === selected)) {
    throw Error('Choose an investigation first.');
  }
  const query = new URLSearchParams({
    include_demo: $('session-report-demo').checked ? '1' : '0',
    include_coordinates: $('session-report-coordinates').checked ? '1' : '0',
    download: download ? '1' : '0'
  });
  return `/api/reports/sessions/${selected}.${kind}?${query.toString()}`;
}

function openSessionReport(kind, download = false) {
  const url = sessionReportUrl(kind, download);
  // A trusted local same-origin URL is built solely from an existing numeric
  // session ID, validated options and a fixed HTML/JSON format.
  if (download) {
    const link = document.createElement('a');
    link.href = url; link.download = `openrf-investigation-${$('session-report-select').value}.${kind}`;
    document.body.append(link); link.click(); link.remove();
  } else {
    window.open(url, '_blank', 'noopener');
  }
  $('session-report-status').textContent = download
    ? 'Historical report download requested. File remains on this device unless you share it.'
    : 'Report opened in a new tab. Use Ctrl+P or your browser’s Print menu to print or Save as PDF.';
}

const FIELD_RECEIVERS = Object.freeze({
  UNASSIGNED: {label:'Unassigned receiver',page:'hardware',status:'No receiver has been selected.'},
  WIFI_NM: {label:'Linux Wi-Fi · NetworkManager',page:'scanner',status:'Requires a Linux-visible Wi-Fi interface and NetworkManager.'},
  BLE_BLUEZ: {label:'Linux BLE · BlueZ',page:'scanner',status:'Requires a Linux-visible Bluetooth controller and BlueZ.'},
  USB_SERIAL: {label:'OpenRF USB serial',page:'hardware',status:'A visible tty port does not confirm compatible firmware.'},
  RTL_POWER_FILE: {label:'Offline SDR CSV',page:'spectrum',status:'Offline historical CSV review and user-started short RTL-SDR captures, when compatible Linux-visible hardware and rtl_power are available.'},
  MANUAL: {label:'Manual field notes',page:'map',status:'Manual records are not verified RF measurements.'},
});
function activeFieldSurvey() { return state.sessions.find(s=>s.status==='ACTIVE') || null; }
function renderActiveFieldSurvey() {
  const active=activeFieldSurvey();
  $('field-action-row').hidden=!active;
  $('field-active-state').textContent=active?'ACTIVE · MANUAL SAVE':'NONE ACTIVE';
  const receiver=FIELD_RECEIVERS[active?.receiver_plan] || FIELD_RECEIVERS.UNASSIGNED;
  $('field-active-summary').innerHTML=active
    ? `<h4>${escapeHTML(active.name)} · #${escapeHTML(active.id)}</h4><p class="small">Planned: <strong>${escapeHTML(receiver.label)}</strong> · ${escapeHTML(active.site_label || 'No site label')}</p>
       <p class="small">${escapeHTML(active.objective || 'No objective recorded.')}</p>
       <div class="field-counts"><span>${escapeHTML(active.observation_count)} saved observations</span><span>${escapeHTML(active.positioned_observations)} non-DEMO records with observer coordinates</span><span>${escapeHTML(active.sensor_observations)} SENSOR readings</span><span>${escapeHTML(active.capture_count)} scan snapshots</span><span>${escapeHTML(active.waypoint_count)} manually recorded waypoints</span></div>
       <p class="small muted">${escapeHTML(receiver.status)} No scanning or location tracking is running because this investigation exists.</p>`
    : '<p class="small muted">No field survey is active. Start one to group manually saved observations with a survey objective and planned receiver.</p>';
  const linked=active
    ? `Active investigation #${active.id} · ${active.name} · ${receiver.label} (planned only). A saved reading will be linked to this investigation; unsaved scans are temporary.`
    : 'No active investigation. A saved reading remains unlinked unless you start one; a scan never saves automatically.';
  $('field-scanner-link').textContent=linked;
  $('field-map-link').textContent=linked;
  $('field-open-receiver').textContent=active ? `Open ${receiver.label}` : 'Open receiver workspace';
}
function renderSessions() {
  renderActiveFieldSurvey();
  $('session-count').textContent = `${state.sessions.length} sessions`;
  $('session-list').innerHTML = state.sessions.length ? state.sessions.map(s => `
    <article class="item"><div><div class="item-top"><h4>${escapeHTML(s.name)}</h4><span class="badge ${s.status === 'ACTIVE' ? '' : 'manual'}">${escapeHTML(s.status)}</span></div>
    <p>${escapeHTML(FIELD_RECEIVERS[s.receiver_plan]?.label || 'Unassigned receiver')} <span class="tiny">(planned, not verified)</span> · ${escapeHTML(s.site_label || 'No site label')}</p>
    <p class="small">${escapeHTML(s.objective || 'No survey objective recorded')}</p>
    <div class="field-counts"><span>${Number(s.observation_count)||0} saved</span><span>${Number(s.positioned_observations)||0} observer-coordinate records (non-DEMO)</span><span>${Number(s.sensor_observations)||0} SENSOR records</span><span>${Number(s.demo_observations)||0} DEMO</span><span>${Number(s.capture_count)||0} snapshots</span><span>${Number(s.waypoint_count)||0} waypoints</span></div>
    <div class="tiny">Started ${escapeHTML(stamp(s.started_at))} · ${s.ended_at ? `Ended ${escapeHTML(stamp(s.ended_at))}` : 'Not stopped'} · Saved data is local and historical${s.last_observed_at?` · Last record ${escapeHTML(stamp(s.last_observed_at))}`:''}</div>
    </div><div class="item-actions"><button class="btn mini outline" data-session-filter="${escapeHTML(s.id)}">Records</button><button class="btn mini outline" data-session-report="${escapeHTML(s.id)}">Report</button>
    ${s.status === 'ACTIVE' ? `<button class="btn mini danger-outline" data-stop="${escapeHTML(s.id)}">Stop</button>` : ''}</div></article>`).join('') :
    '<div class="empty">No sessions started. You can record notes against a session, but no background collection occurs.</div>';
  updateSessionReportSelector();
}

function renderSignals() {
  const signals = state.observations.filter(o => ['WIFI','BLE','RF','CELLULAR'].includes(o.kind));
  const rows = signals.filter(o => o.source !== 'DEMO').slice(0, 100);
  $('scan-count').textContent = `${signals.filter(o=>o.source !== 'DEMO').length} saved · DEMO excluded`;
  renderWifiScan();
  $('signal-table').innerHTML = rows.length ? `<table class="data-table"><thead><tr><th>IDENTIFIER</th><th>KIND</th><th>RSSI</th><th>QUALITY</th><th>FREQUENCY</th><th>PROVENANCE</th><th>TIME</th></tr></thead><tbody>${rows.map(o=>`<tr><td data-label="Identifier">${escapeHTML(o.identifier || o.label)}</td><td data-label="Kind">${escapeHTML(o.kind)}</td><td data-label="RSSI">${escapeHTML(format(o.rssi_dbm, ' dBm'))}</td><td data-label="Quality">${escapeHTML(format(o.signal_quality_percent, '%'))}</td><td data-label="Frequency">${escapeHTML(format(o.frequency_mhz, ' MHz'))}</td><td data-label="Source">${escapeHTML(o.source)}</td><td data-label="Time">${escapeHTML(stamp(o.observed_at))}</td></tr>`).join('')}</tbody></table>` : '<div class="empty">No saved RF measurements yet. One-shot Wi-Fi results above are temporary and not stored automatically.</div>';
  refreshHistorySeries();
  renderComparison();
}

// Workspace exports; private module state remains local.
export { refreshDiscoverySessions, filteredDiscoveries, csvCell, discoveriesCsv, downloadShownDiscoveries, resetDiscoveryFilters, renderDiscoveries, updateSessionReportSelector, sessionReportUrl, openSessionReport, activeFieldSurvey, renderActiveFieldSurvey, renderSessions, renderSignals, FIELD_RECEIVERS };
