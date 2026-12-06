'use strict';
function visibleWaypoints() {
  if (!$('waypoint-show-map').checked) return [];
  const chosen = Number($('waypoint-session').value);
  return chosen ? state.waypoints.filter(p=>p.session_id === chosen) : [];
}
function renderWaypoints() {
  const selector = $('waypoint-session');
  const old = selector.value;
  const available = state.sessions;
  const option = (value, label) => {
    const el = document.createElement('option');
    el.value = String(value); el.textContent = label; return el;
  };
  selector.replaceChildren(option('', 'Choose an investigation'), ...available.map(session =>
    option(session.id, `${session.name} (#${session.id} · ${session.status})`)));
  const active = available.find(s=>s.status === 'ACTIVE');
  const fallback = active || available[0];
  selector.value = available.some(s=>String(s.id)===old) ? old : String(fallback?.id || '');
  renderWaypointSelection();
}
function renderWaypointSelection() {
  const selected = Number($('waypoint-session').value);
  const matching = state.waypoints.filter(w=>w.session_id === selected);
  const session = state.sessions.find(s=>s.id===selected);
  $('waypoint-record').disabled = !session || session.status !== 'ACTIVE';
  $('waypoint-export').disabled = !session || matching.length === 0;
  const more = state.waypointsTruncated ? ' Some older waypoints are omitted from this view.' : '';
  $('waypoint-status').textContent = `${matching.length} saved, explicitly requested observer waypoint(s) for this investigation.${more} ${session?.status !== 'ACTIVE' ? 'Only an active investigation accepts new waypoints.' : 'Use Save to request one new browser position.'}`;
  $('waypoint-list').innerHTML = matching.length ? matching.slice(0,30).map(w=>`
    <div class="waypoint-row"><div><strong>${escapeHTML(w.note || 'Survey waypoint')} #${escapeHTML(w.id)}</strong>
    <p class="small muted">${escapeHTML(stamp(w.recorded_at_utc))} · Browser-reported ±${escapeHTML(Math.round(w.accuracy_m))} m · fix age ${escapeHTML(w.fix_age_seconds.toFixed(1))} s · observer only</p></div>
    <div class="button-line"><button type="button" class="btn mini outline" data-waypoint-view="${escapeHTML(w.id)}">View</button>
    <button type="button" class="btn mini danger-outline" data-waypoint-delete="${escapeHTML(w.id)}">Delete</button></div></div>`).join('') : '<div class="empty">No survey waypoints saved for this investigation. Nothing is tracked automatically.</div>';
  updateMap();
}
async function recordWaypoint() {
  const session = state.sessions.find(s=>String(s.id)===$('waypoint-session').value);
  if (!session || session.status !== 'ACTIVE') { $('waypoint-status').textContent='Start an active investigation first.';return; }
  if (!navigator.geolocation) { $('waypoint-status').textContent='Browser geolocation is unavailable.';return; }
  const button = $('waypoint-record');
  button.disabled = true;
  $('waypoint-status').textContent = 'Requesting a fresh browser location; nothing is saved until permission and validation succeed…';
  navigator.geolocation.getCurrentPosition(async pos=>{
    try {
      const age = (Date.now() - pos.timestamp) / 1000;
      if (!Number.isFinite(age) || age < 0 || age > 60) throw Error('Browser fix is stale; request a new location.');
      const {latitude, longitude, accuracy} = pos.coords;
      if (![latitude, longitude, accuracy].every(Number.isFinite)) throw Error('Browser did not report valid coordinates and accuracy.');
      const response = await api('/api/survey/waypoints','POST', {
        session_id:session.id, latitude, longitude, accuracy_m:accuracy,
        fix_age_seconds:age, fix_reported_at_utc:new Date(pos.timestamp).toISOString(),
        note:$('waypoint-note').value.trim()
      });
      $('waypoint-note').value='';
      await refresh();
      $('waypoint-status').textContent = `Waypoint #${response.waypoint.id} saved locally for investigation #${session.id}. Browser-reported, not verified GNSS or an RF detection.`;
    } catch(err) { $('waypoint-status').textContent = `Waypoint not saved: ${err.message}`; }
    finally { button.disabled = false; }
  }, err=>{
    $('waypoint-status').textContent = `Waypoint not saved: ${err.code===1?'location permission denied':err.code===3?'location timed out':'browser position unavailable'}.`;
    button.disabled=false;
  }, {enableHighAccuracy:true,maximumAge:0,timeout:15000});
}

// Workspace exports; private module state remains local.
export { visibleWaypoints, renderWaypoints, renderWaypointSelection, recordWaypoint };
