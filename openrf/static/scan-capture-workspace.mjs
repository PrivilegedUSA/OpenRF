// Source function: scanWifiOnce
async function scanWifiOnce() {
  const buttons = [$('scan-wifi-once'), $('map-scan-wifi')];
  buttons.forEach(button => {button.disabled=true; button.dataset.oldText=button.textContent; button.textContent='Scanning…';});
  $('map-survey-status').textContent = 'Requesting Linux Wi-Fi scan…';
  // Capture the observer position at scan request time only; a later browser
  // location may be elsewhere and must not be attached retroactively.
  const atRequest = state.browserLocation;
  const ageAtRequest = atRequest ? (Date.now() - atRequest.capturedAt) / 1000 : Infinity;
  const atScanPosition = atRequest && ageAtRequest >= 0 && ageAtRequest <= 60 ?
    {latitude:atRequest.lat, longitude:atRequest.lon, accuracy_m:atRequest.accuracy,
     fix_age_seconds:Math.round(ageAtRequest * 10) / 10} : null;
  try {
    state.wifiScan = await api('/api/wifi/scan', 'POST', {});
    state.wifiScan.observerAtRequest = atScanPosition;
    renderWifiScan(); renderMapSurveyPanel(); updateCaptureButtons();
    $('map-survey-status').textContent = `${state.wifiScan.records.length} access point(s) returned. Results may be cached; no source coordinates, RSSI dBm, or automatic map pins.`;
    flash(`Received ${state.wifiScan.records.length} Linux Wi-Fi entries. Freshness unverified; nothing stored or mapped.`);
  } catch (error) {
    $('map-survey-status').textContent = `Scan unavailable: ${error.message}`;
    flash(error.message, true);
  } finally {
    buttons.forEach(button => {button.disabled=false; button.textContent=button.dataset.oldText;});
  }
}
// Source function: saveWifiReading
async function saveWifiReading(bssid, button) {
  const scan = state.wifiScan;
  if (!scan?.scan_id || !scan.records?.some(n => n.bssid === bssid)) return flash('No verified local scan receipt to save.', true);
  let survey_location = null;
  const loc = state.browserLocation;
  if (loc && Date.now() - loc.capturedAt < 5 * 60 * 1000 && confirm('Attach your browser-reported survey location to this observation? It is NOT the access point location. Click Cancel to save without coordinates.')) {
    survey_location = {latitude:loc.lat, longitude:loc.lon, accuracy_m:loc.accuracy};
  }
  button.disabled = true;
  try {
    const active = state.sessions.find(x => x.status === 'ACTIVE');
    const saved = await api('/api/sensors/networkmanager-wifi/save', 'POST', {scan_id:scan.scan_id, bssid, survey_location, session_id:active?.id || null});
    flash(`Saved verified Linux Wi-Fi retrieval: ${saved.label} (signal quality is not RSSI).`);
    await refresh();
  } catch (error) { flash(error.message, true); }
  finally { button.disabled = false; }
}
// Source function: updateCaptureButtons
function updateCaptureButtons() {
  for (const id of ['map-save-scan', 'scanner-save-scan']) $(id).disabled = !state.wifiScan?.scan_id;
}
// Source function: surveyLocationForCapture
function surveyLocationForCapture(attach) {
  if (!attach) return null;
  const position = state.wifiScan?.observerAtRequest;
  if (!position) throw Error('No recent browser location existed when this scan was requested. Use My location and run a NEW Wi-Fi scan, or save without coordinates.');
  return position;
}
// Source function: saveScanSnapshot
async function saveScanSnapshot() {
  const scan = state.wifiScan;
  if (!scan?.scan_id) return flash('Run a new Linux Wi-Fi scan before saving a snapshot.', true);
  const attach = $('map-capture-location').checked;
  return runAction(async () => {
    const survey_location = surveyLocationForCapture(attach);
    if (!confirm(`Save this real NetworkManager retrieval (${scan.records.length} returned access point(s))?${attach ? ' Browser-reported survey location will be attached, not an access-point location.' : ' No coordinates will be stored.'}`)) return;
    const active = state.sessions.find(x => x.status === 'ACTIVE');
    const data = await api('/api/sensors/networkmanager-wifi/save-scan', 'POST', {
      scan_id: scan.scan_id, session_id: active?.id || null, survey_location,
    });
    // A receipt can be captured only once. Leave the observed values visible but disable saves.
    scan.scan_id = null;
    renderWifiScan(); renderMapSurveyPanel(); updateCaptureButtons();
    flash(`Saved snapshot #${data.id}: ${data.saved_count} Wi-Fi result(s) · ${data.location_source === 'BROWSER_REPORTED' ? 'browser survey position' : 'no position'} · cached results possible.`);
    await refresh();
  });
}
// Source function: renderBleScan
function renderBleScan() {
  const out = $('live-ble-results');
  const scan = state.bleScan;
  if (!scan) return;
  const rows = scan.records || [];
  out.innerHTML = `<p class="muted tiny">${escapeHTML(scan.controller)} · Retrieved ${escapeHTML(stamp(scan.retrieved_at_utc))} · ${rows.length} LE device(s). ${escapeHTML(scan.freshness)}. Signal RSSI when supplied by BlueZ is not distance. Device addresses may rotate.</p>` +
    (rows.length ? `<div class="table-scroll"><table class="data-table"><thead><tr><th>DEVICE</th><th>ADDRESS*</th><th>RSSI</th><th>SAVE</th></tr></thead><tbody>${rows.map(row=>`<tr><td data-label="Device">${escapeHTML(row.name || '(unnamed)')}</td><td data-label="Address">${escapeHTML(row.address)}</td><td data-label="RSSI">${escapeHTML(format(row.rssi_dbm,' dBm'))}</td><td data-label="Save"><button type="button" class="btn mini outline" data-save-ble="${escapeHTML(row.address)}" ${scan.scan_id ? '' : 'disabled'}>Save</button></td></tr>`).join('')}</tbody></table></div>` : '<div class="empty">BlueZ returned no LE device events during this request. This does not establish that no devices are nearby.</div>');
}
// Source function: scanBleOnce
async function scanBleOnce() {
  const review = typeof window !== 'undefined' ? window.OpenRFTrackerSafety?.beginScan() : null;
  const btn = $('scan-ble-once'); btn.disabled = true; btn.textContent = 'Scanning LE…';
  $('ble-scan-status').textContent = 'Running a short Linux BlueZ LE-only scan; no results saved automatically…';
  const atRequest = state.browserLocation;
  const age = atRequest ? (Date.now() - atRequest.capturedAt) / 1000 : Infinity;
  const position = atRequest && age >= 0 && age <= 60 ?
    {latitude:atRequest.lat, longitude:atRequest.lon, accuracy_m:atRequest.accuracy, fix_age_seconds:Math.round(age*10)/10} : null;
  try {
    state.bleScan = await api('/api/ble/scan', 'POST', {});
    state.bleScan.observerAtRequest = position;
    if (typeof window !== 'undefined') window.OpenRFTrackerSafety?.finishScan(review, state.bleScan);
    $('ble-scan-status').textContent = `${state.bleScan.records.length} LE device event(s) from BlueZ. Retrieval time is not exact advertisement time; nothing saved or mapped.`;
    renderBleScan(); renderMapSurveyPanel();
  } catch(error) {
    state.bleScan = null;
    if (typeof window !== 'undefined') window.OpenRFTrackerSafety?.finishScan(review, null);
    $('ble-scan-status').textContent = `BLE unavailable: ${error.message}`;
    $('live-ble-results').innerHTML = '<div class="empty">No confirmed LE scan results. Check Bluetooth readiness in Hardware; WSL may lack a Linux-visible controller.</div>';
    flash(error.message, true); renderMapSurveyPanel();
  } finally {btn.disabled = false;btn.textContent = 'Scan nearby LE devices once';}
}
// Source function: saveBleReading
async function saveBleReading(address, button) {
  const scan = state.bleScan;
  if (!scan?.scan_id || !scan.records.some(row=>row.address===address)) return flash('No verified BLE scan receipt to save.',true);
  const attach = scan.observerAtRequest && confirm('Attach browser-reported observer position from the BLE scan time? This is NOT the BLE transmitter location. Cancel saves without a location.');
  button.disabled = true;
  try {
    const active = state.sessions.find(row=>row.status==='ACTIVE');
    const saved = await api('/api/sensors/linux-ble/save','POST',{
      scan_id:scan.scan_id,address,session_id:active?.id||null,
      survey_location: attach ? scan.observerAtRequest : null,
    });
    flash(`Saved real BlueZ LE retrieval: ${saved.label}. The identifier may rotate; RSSI is not distance.`);
    await refresh();
  } catch(error){ flash(error.message,true); button.disabled=false; }
}

export { scanWifiOnce, saveWifiReading, updateCaptureButtons, surveyLocationForCapture, saveScanSnapshot, renderBleScan, scanBleOnce, saveBleReading };
