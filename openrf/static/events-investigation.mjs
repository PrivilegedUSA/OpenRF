// Feature-specific event registration; no evaluation-time side effects.

export function bindFieldPlanEvents(){
// Event source start: bindFieldPlanEvents
$('add-discovery').addEventListener('click',()=>openObservation());
$('new-session').addEventListener('click',()=>{
  if(activeFieldSurvey()) return flash('Stop the active investigation before starting another.',true);
  $('session-dialog').showModal();
});
$('field-open-receiver').addEventListener('click',()=>{
  const current=activeFieldSurvey();if(!current)return;
  const page=FIELD_RECEIVERS[current.receiver_plan]?.page || 'hardware';
  showPage(page);
  if(page==='scanner' && current.receiver_plan==='BLE_BLUEZ') $('scan-ble-once').focus();
  else if(page==='scanner') $('scan-wifi-once').focus();
  else if(page==='hardware') $('refresh-hardware').focus();
});
$('field-open-map').addEventListener('click',()=>showPage('map'));
$('field-add-observation').addEventListener('click',()=>{$('observation-dialog').showModal();});
$('field-edit-plan').addEventListener('click',()=>{
  const active=activeFieldSurvey();if(!active)return;
  const form=$('field-plan-form');
  for(const key of ['receiver_plan','site_label','objective','field_notes']) form.elements[key].value=active[key] || (key==='receiver_plan'?'UNASSIGNED':'');
  $('field-plan-dialog').showModal();
});
$('field-plan-form').addEventListener('submit',e=>{
  e.preventDefault();runAction(async()=>{
    const active=activeFieldSurvey();if(!active)throw Error('This survey is no longer active. Refresh before editing.');
    const data=Object.fromEntries(new FormData(e.target).entries());
    await api(`/api/sessions/${active.id}/plan`,'POST',data);
    $('field-plan-dialog').close();flash('Survey plan updated. Previously saved evidence was not changed.');await refresh();
  });
});
// Event source end: bindFieldPlanEvents
}

export function bindHistoryDiscoveryEvents(){
// Event source start: bindHistoryDiscoveryEvents
$('discovery-search').addEventListener('input',renderDiscoveries);
for (const id of ['discovery-kind','discovery-source','discovery-session','discovery-age','discovery-sort','discovery-mapped','show-demo-list']) {
  $(id).addEventListener('change',renderDiscoveries);
}
$('discovery-reset').addEventListener('click',resetDiscoveryFilters);
$('discovery-export').addEventListener('click',downloadShownDiscoveries);
$('signal-select').addEventListener('change',drawHistory);
$('history-window').addEventListener('change',drawHistory);
$('history-include-demo').addEventListener('change',refreshHistorySeries);
$('history-export').addEventListener('click',exportHistoryCsv);
$('compare-series').addEventListener('change',()=>renderComparisonResult());
$('compare-mode').addEventListener('change',()=>renderComparisonResult());
$('compare-before-session').addEventListener('change',()=>renderComparisonResult());
$('compare-after-session').addEventListener('change',()=>renderComparisonResult());
$('compare-include-demo').addEventListener('change',renderComparison);
$('compare-export').addEventListener('click',exportComparisonCsv);
$('discoveries-list').addEventListener('click',e=>{
  const del=e.target.closest('[data-delete]'); const zoom=e.target.closest('[data-zoom]');
  if(zoom) zoomToRecord(Number(zoom.dataset.zoom));
  if(del && confirm('Permanently delete this local observation?')) runAction(async()=>{await api(`/api/observations/${del.dataset.delete}`,'DELETE');flash('Record deleted.');await refresh();});
});
// Event source end: bindHistoryDiscoveryEvents
}

export function bindSessionObservationEvents(){
// Event source start: bindSessionObservationEvents
$('session-report-select').addEventListener('change', updateSessionReportSelector);
$('session-report-preview').addEventListener('click', () => openSessionReport('html'));
$('session-report-html').addEventListener('click', () => openSessionReport('html', true));
$('session-report-json').addEventListener('click', () => openSessionReport('json', true));
$('session-list').addEventListener('click',e=>{
  const stop=e.target.closest('[data-stop]'); const view=e.target.closest('[data-session-filter]');
  const report=e.target.closest('[data-session-report]');
  if(report) { $('session-report-select').value = report.dataset.sessionReport; updateSessionReportSelector(); $('session-report-select').focus(); }
  if(stop) runAction(async()=>{await api(`/api/sessions/${stop.dataset.stop}/stop`,'POST',{});flash('Session stopped.');await refresh();});
  if(view) {const selected = String(view.dataset.sessionFilter);resetDiscoveryFilters();$('discovery-session').value=selected; $('discovery-refine').open=true;renderDiscoveries();showPage('discoveries');flash(`Showing saved observations from investigation #${selected}. Choose Clear filters to return to all records.`);}
});
$('observation-use-location').addEventListener('click', useLocationForObservation);
$('observation-dialog').addEventListener('close', () => {
  ++state.observationLocationRequestId;
  state.observationLocationFix = null;
  $('observation-use-location').disabled = false;
});
for (const name of ['latitude','longitude']) {
  $('observation-form').elements[name].addEventListener('input', observationCoordinateEdited);
}
$('observation-form').addEventListener('submit',e=>{
  e.preventDefault();runAction(async()=>{
    const values=Object.fromEntries(new FormData(e.target).entries());
    if (values.location_source === 'BROWSER_REPORTED') {
      const age = state.observationLocationFix ? (Date.now()-state.observationLocationFix.reportedAt)/1000 : Infinity;
      if (!Number.isFinite(age) || age < -5 || age > 60) {
        throw Error('Browser location is now over 60 seconds old. Press Use my location again before saving, or enter the coordinates manually.');
      }
      values.fix_age_seconds = Math.max(0,age).toFixed(1);
    }
    const active=state.sessions.find(s=>s.status==='ACTIVE');
    if(active) values.session_id=active.id;
    await api('/api/observations','POST',values);
    $('observation-dialog').close();flash('Manual observation stored locally. Coordinates, if provided, are survey positions.');await refresh();
  });
});
$('session-form').addEventListener('submit',e=>{
  e.preventDefault();runAction(async()=>{
    const values=Object.fromEntries(new FormData(e.target).entries());
    await api('/api/sessions','POST',values);
    $('session-dialog').close();e.target.reset();
    flash('Field survey started. Planned receiver selected; no hardware was activated or location recorded.');await refresh();
  });
});
$('load-demo').addEventListener('click',()=>runAction(async()=>{
  const answer=await api('/api/demo/load','POST',{});
  flash(answer.created?`Created ${answer.created} clearly labeled synthetic test records.`:'Demo records were already loaded.');await refresh();
}));
$('clear-demo').addEventListener('click',()=>runAction(async()=>{const out=await api('/api/demo/clear','POST',{});flash(`Removed ${out.removed} synthetic record(s).`);await refresh();}));

// Event source end: bindSessionObservationEvents
}
