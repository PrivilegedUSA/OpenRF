'use strict';
/* Hardware workspace functions; initialized by app.js, no startup side effects. */

function renderCaptures() {
  const dest = $('captures-list');
  $('capture-count').textContent = `${state.captures.length} captures`;
  dest.innerHTML = state.captures.length ? state.captures.slice(0, 50).map(c => `
    <div class="capture-entry"><div><strong>${escapeHTML(c.sensor_id === 'openrf-serial-v1' ? 'USB sensor snapshot' : 'Wi-Fi survey')} #${escapeHTML(c.id)} · ${escapeHTML(c.saved_count)} saved of ${escapeHTML(c.result_count)} returned</strong>
    <p>Retrieved ${escapeHTML(stamp(c.retrieved_at_utc))} · ${escapeHTML(c.interface)} · ${escapeHTML(c.freshness)} · ${escapeHTML(c.location_source === 'BROWSER_REPORTED' ? `browser survey fix ±${c.accuracy_m} m; reported age ${c.fix_age_seconds}s` : 'no survey location')} · ${c.session_id ? `session #${escapeHTML(c.session_id)}` : 'not linked to a session'}</p></div><span class="badge">SENSOR</span></div>`).join('') :
    '<div class="empty">No wireless survey snapshots saved. Start a supported Wi-Fi scan from Map or Analysis, then choose Save scan snapshot.</div>';
}

function renderSensorRegistry() {
  const dest = $('sensor-registry-list');
  const diag = state.diagnostics;
  if (diag) $('sensor-diagnostics').textContent = `Inventory ${stamp(diag.collected_at_utc)} · Wi-Fi ${diag.wifi.prerequisites.possible ? 'prerequisites visible; scan not guaranteed' : 'unavailable'} · Last retrieval: ${diag.wifi.last_retrieval.last_scan} · ${diag.receiver_status}`;
  dest.innerHTML = state.sensors.map(sensor => `<div class="sensor-row">
    <div><strong>${escapeHTML(sensor.label)}</strong><div class="tiny">${escapeHTML(sensor.description)} · ${escapeHTML(sensor.sensor_id)}</div></div>
    <span class="pill ${sensor.status === 'ready' ? 'green' : 'amber'}">${escapeHTML(sensor.status.replaceAll('_',' '))}</span>
  </div>`).join('') || '<div class="empty">No sensor adapters registered.</div>';
}

function renderSerialPorts() {
  const select = $('usb-sensor-port');
  const previouslySelected = select.value;
  const ports = state.serialTransport?.ports || state.hardware?.serial_ports || [];
  const diagnostics = state.hardware?.serial_port_diagnostics || [];
  select.replaceChildren();
  if (!ports.length) {
    const option = document.createElement('option'); option.value = ''; option.textContent = 'No Linux USB-serial ports visible'; select.append(option);
    $('usb-sensor-status').textContent = 'No ttyUSB/ttyACM device is visible to Linux. On WSL, a physical USB board usually needs passthrough. This does not indicate RF coverage or a working receiver.';
  } else {
    for (const port of ports) { const option = document.createElement('option'); option.value = port; const info = diagnostics.find(d=>d.port===port); option.textContent = `/dev/${port} — ${info?.access === 'permission_denied' ? 'permission denied' : 'protocol unverified'}`; select.append(option); }
    if (ports.includes(previouslySelected)) select.value = previouslySelected;
  }
  for (const id of ['usb-sensor-probe','usb-sensor-capture']) $(id).disabled = ports.length === 0;
}
function recentSerialSurveyLocation() {
  if (!$('usb-sensor-location').checked) return null;
  const loc = state.browserLocation;
  const seconds = loc ? (Date.now() - loc.capturedAt) / 1000 : Infinity;
  if (!loc || seconds < 0 || seconds > 60) throw Error('No recent browser fix. Open Map → My location, then capture within 60 seconds, or uncheck the location option.');
  return {latitude:loc.lat, longitude:loc.lon, accuracy_m:loc.accuracy, fix_age_seconds:Math.round(seconds*10)/10};
}
async function runSerialSensor(snapshot) {
  const button = $(snapshot ? 'usb-sensor-capture' : 'usb-sensor-probe');
  const port = $('usb-sensor-port').value;
  if (!port) return flash('No inventoried USB serial port is available.', true);
  const survey_location = snapshot ? recentSerialSurveyLocation() : null;
  if (snapshot && !confirm('Request and save ONE snapshot from the selected, device-reported OpenRF Serial v1 module? No location is attached unless selected. The sensor identity and readings are not independently verified.')) return;
  const active = state.sessions.find(s=>s.status === 'ACTIVE');
  const body = snapshot ? {port, survey_location, session_id: active?.id || null} : {port};
  const buttons = [$('usb-sensor-probe'), $('usb-sensor-capture')];
  buttons.forEach(b=>b.disabled=true);
  $('usb-sensor-status').textContent = snapshot ? 'Requesting a single sensor snapshot over USB…' : 'Probing selected Linux USB serial port…';
  try {
    const result = await api(snapshot ? '/api/sensors/serial/snapshot' : '/api/sensors/serial/probe', 'POST', body);
    if (snapshot) {
      const cap = result.capture; const data = result.snapshot;
      $('usb-sensor-status').textContent = `Saved snapshot #${cap.id}: ${cap.saved_count} device-reported records from ${data.hardware_id} at ${stamp(data.retrieved_at_utc)}. ${data.freshness}. Identity and calibration unverified. ${cap.location_source === 'BROWSER_REPORTED' ? 'Browser observer position attached.' : 'No GPS position attached.'}`;
      flash(`USB snapshot saved: ${cap.saved_count} unverified device-reported observation(s).`);
    } else {
      $('usb-sensor-status').textContent = `Protocol ${result.protocol}; device-reported ID ${result.hardware_id}; declared measurements: ${result.capabilities.join(', ') || 'none'}. ${result.warning}`;
      flash(`OpenRF serial protocol responded on /dev/${port}. This is not a measurement or hardware identity verification.`);
    }
    await refresh();
  } catch(error) { $('usb-sensor-status').textContent = `USB sensor unavailable: ${error.message}`; flash(error.message,true); }
  finally {
    buttons.forEach(b=>b.disabled=!($('usb-sensor-port').value));
    try {
      state.diagnostics = await api('/api/sensors/diagnostics');
      state.readiness = await api('/api/hardware/readiness');
      renderSensorRegistry(); renderHardwareReadiness();
    } catch (_) { /* Never mask the actual probe outcome if diagnostics fail. */ }
  }
}

function renderHardwareReadiness() {
  const report = state.readiness;
  const items = $('hardware-readiness-items');
  const updated = $('hardware-readiness-updated');
  const exportButton = $('hardware-readiness-export');
  if (!report || !Array.isArray(report.checklist)) {
    items.innerHTML = '<div class="empty">No read-only readiness report is available.</div>';
    updated.textContent = 'Readiness unavailable. Try Refresh inventory.';
    exportButton.disabled = true;
    return;
  }
  exportButton.disabled = false;
  updated.textContent = `Checked ${stamp(report.collected_at_utc)} · ${report.summary.usb_serial_ports_visible} Linux serial port(s) visible · No RF scan started.`;
  items.innerHTML = report.checklist.map(check => globalThis.OpenRFCore.html`
    <div class="readiness-item"><div class="readiness-heading"><strong>${check.label}</strong><span class="pill">${check.status.replaceAll('_', ' ')}</span></div>
      <p>${check.explanation}</p><div class="tiny"><strong>Next:</strong> ${check.next_step}</div></div>`).join('');
}
function downloadHardwareReadiness() {
  if (!state.readiness) return flash('Refresh hardware readiness before exporting.', true);
  if (!confirm('Save a read-only hardware readiness report? It contains Linux environment and device counts, not private investigations, GPS, USB serial numbers, or RF samples.')) return;
  const content = JSON.stringify(state.readiness, null, 2);
  const url = URL.createObjectURL(new Blob([content], {type:'application/json;charset=utf-8'}));
  const a = document.createElement('a'); a.href = url;
  a.download = 'openrf-hardware-readiness.json'; document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function renderHardwareManager() {
  const report = state.hardwareManager;
  const expansionSummary = $('expansion-driver-summary');
  const expansionEntries = $('expansion-driver-entries');
  if (expansionSummary && expansionEntries) {
    const expansion = report?.expansion;
    expansionEntries.innerHTML = '';
    if (expansion?.kind === 'OPENRF_EXPANSION_DRIVER_INVENTORY' && expansion.schema_version === 1 &&
        expansion.metadata_only === true && expansion.hardware_probed === false && expansion.control_authorized === false &&
        Array.isArray(expansion.entries) && expansion.entries.length <= 32 && expansion.entries.every(entry =>
          entry && typeof entry.title === 'string' && typeof entry.state === 'string' &&
          typeof entry.evidence === 'string' && typeof entry.requirements === 'string' &&
          typeof entry.implemented === 'boolean' && entry.hardware_verified === false && entry.control_authorized === false)) {
      expansionSummary.textContent = `${expansion.entries.filter(entry => entry.implemented).length} existing adapter implementations · ${expansion.entries.filter(entry => !entry.implemented).length} planned capabilities. Hardware, service state and calibration not verified. No control permission granted.`;
      const sdk = expansion.sdk;
      if (sdk?.sdk_version === 1 && sdk.state === 'synthetic_opt_in_required' &&
          sdk.third_party_loading === false && sdk.hardware_access === false && sdk.control_authorized === false) {
        expansionSummary.textContent += ' SDK v1: developer-only synthetic fixture available; external plugins cannot run.';
      }
      expansionEntries.innerHTML = expansion.entries.map(entry => globalThis.OpenRFCore.html`
        <div class="hardware-manager-row">
          <div class="hardware-manager-heading"><strong>${entry.title}</strong><span class="pill">${entry.implemented ? 'Adapter code exists' : 'Planned only'}</span></div>
          <p>${entry.state.replaceAll('_', ' ')} · ${entry.evidence}</p>
          <div class="tiny"><strong>Requires:</strong> ${entry.requirements}</div>
        </div>`).join('');
    } else {
      expansionSummary.textContent = 'Expansion inventory unavailable. Refresh hardware to retry; no control permission granted.';
    }
  }
  const summary = $('hardware-manager-summary');
  const entries = $('hardware-manager-entries');
  if (!report || !Array.isArray(report.entries)) {
    summary.textContent = 'Hardware manager unavailable. Refresh inventory to retry.';
    entries.innerHTML = '<div class="empty">No current read-only device status.</div>';
    return;
  }
  const counts = report.summary || {};
  summary.textContent = `Read-only check ${stamp(report.collected_at_utc)} · ${counts.linux_usb_descriptors_visible ?? 0} USB descriptors, ${counts.linux_serial_ports_visible ?? 0} serial ports, ${counts.linux_wifi_interfaces_visible ?? 0} Linux Wi-Fi interfaces, ${counts.linux_bluetooth_controllers_visible ?? 0} BLE controllers. No continuous RF capture is running or verified by this screen.`;
  entries.innerHTML = report.entries.map(entry => globalThis.OpenRFCore.html`
    <div class="hardware-manager-row">
      <div class="hardware-manager-heading"><strong>${entry.title}</strong><span class="pill">${entry.state.replaceAll('_', ' ')}</span></div>
      <p>${entry.evidence}</p>
      <div class="tiny"><strong>Next:</strong> ${entry.next_step}</div>
    </div>`).join('');
}

function renderHardware() {
  const hw = state.hardware; if (!hw) return;
  $('hardware-platform').textContent = hw.environment;
  $('hardware-cards').innerHTML = hw.capabilities.map(c => `
    <div class="hardware-card"><div class="panel-title"><h3>${escapeHTML(c.title)}</h3><span class="pill ${c.status === 'ready'?'green':'amber'}">${escapeHTML(c.status.replaceAll('_',' '))}</span></div>
    <p>${escapeHTML(c.description)}</p><small>Requires: ${escapeHTML(c.requires)}</small></div>`).join('');
  $('wifi-driver-status').textContent = hw.wifi_one_shot?.possible ?
    `Adapter ${hw.wifi_one_shot.interface} and nmcli found. A user-started survey is possible; actual operation unverified.` :
    `Not ready: ${hw.wifi_one_shot?.reason || 'No supported Linux interface'}. No WSL internal Wi-Fi passthrough.`;
  $('environment-info').textContent = [
    `Runtime: ${hw.environment}`, `Python: ${hw.python}`,
    `Inventory collected (UTC): ${hw.inventory_collected_utc || 'unknown'}`,
    `Network interfaces: ${hw.network_interfaces.join(', ') || 'none'}`,
    `Linux Wi-Fi interfaces: ${hw.network_details?.filter(n=>n.wireless).map(n=>n.name).join(', ') || 'none visible'}`,
    `Bluetooth controller interfaces: ${hw.bluetooth_adapters?.join(', ') || 'none visible'}`,
    `Bluetooth readiness: ${hw.bluetooth_readiness?.reason || 'unknown'}; no BLE scan running`,
    `NetworkManager utility: ${hw.command_availability.nmcli ? 'present' : 'not found'}`,
    `BlueZ utility: ${hw.command_availability.bluetoothctl ? 'present' : 'not found'}`,
    `RF tools: ${['iw','rtl_test','rtl_power','hackrf_info','gpsd'].filter(x=>hw.command_availability[x]).join(', ') || 'none found'}`,
    `SDR spectrum: opt-in bounded rtl_power captures when supported plus browser-local CSV/DEMO analysis; receiver hardware unverified`,
    `USB serial endpoints: ${(hw.serial_ports || []).join(', ') || 'none visible'}` ,
    `RF capture: INACTIVE — ${hw.scan_status}`
  ].join('\n');
  const inventory = $('device-inventory');
  const usb = hw.usb_devices || [];
  const ports = hw.serial_ports || [];
  const portDetails = hw.serial_port_diagnostics || [];
  const nets = hw.network_details || [];
  inventory.innerHTML = `
    <div class="device-group"><h4>USB descriptors (${usb.length})</h4>
      ${usb.length ? usb.map(d=>`<div class="device-line">${escapeHTML(d.product || 'Unnamed USB device')} <small>${escapeHTML(d.manufacturer || 'Unknown manufacturer')} · ${escapeHTML(d.vendor_id)}:${escapeHTML(d.product_id)} · Port ${escapeHTML(d.port)}</small></div>`).join('') : '<div class="device-empty">No USB device descriptors visible. WSL USB passthrough may not be configured.</div>'}
    </div>
    <div class="device-group"><h4>Network and serial interfaces</h4>
      ${nets.map(d=>`<div class="device-line">${escapeHTML(d.name)} <small>${d.wireless ? 'Linux wireless interface visible; scan unverified' : 'Not identified as Linux wireless'}</small></div>`).join('')}
      ${ports.map(d=>{ const info=portDetails.find(p=>p.port===d); return `<div class="device-line">/dev/${escapeHTML(d)}<small>${escapeHTML(info?.access || 'unverified')} · ${escapeHTML(info?.device_type || 'unknown')} · group ${escapeHTML(info?.group || 'unknown')}<br>${escapeHTML(info?.guidance || 'No sensor protocol verified')}</small></div>`; }).join('')}
      ${!(nets.length || ports.length) ? '<div class="device-empty">No relevant interfaces visible.</div>' : ''}
    </div>`;
}


// Workspace exports; private module state remains local.
export { renderCaptures, renderSensorRegistry, renderSerialPorts, recentSerialSurveyLocation, runSerialSensor, renderHardwareReadiness, downloadHardwareReadiness, renderHardwareManager, renderHardware };
