'use strict';
// Historical charts use exactly the same identity contract as the comparison
// engine; selecting an identifier never silently mixes devices, frequencies or %/dBm.
function historySelection() {
  const engine = window.OpenRFHistoryAnalysis;
  const series = engine?.makeSeries(state.observations, $('history-include-demo').checked)
    .find(item=>item.key === $('signal-select').value);
  return {engine, series, selection:series ? engine.history(series, $('history-window').value) : null};
}
function refreshHistorySeries() {
  const engine = window.OpenRFHistoryAnalysis, select = $('signal-select'), previous = select.value;
  if (!engine) { $('history-summary').textContent = 'Historical analysis module is unavailable.'; return; }
  const list = engine.makeSeries(state.observations, $('history-include-demo').checked);
  select.replaceChildren();
  const empty = document.createElement('option'); empty.value=''; empty.textContent='Select one historical measurement series'; select.append(empty);
  for (const series of list) {
    const option = document.createElement('option'); option.value=series.key;
    option.textContent=`${series.kind} · ${series.identifier} · ${series.metricName} (${series.unit}) · ${series.frequency_mhz ?? '?'} MHz · ${series.source} · ${series.source_device} (${series.rows.length})`;
    select.append(option);
  }
  select.value = list.some(series=>series.key===previous) ? previous : '';
  drawHistory();
}
function drawHistory() {
  const {engine,series,selection} = historySelection();
  const summary = $('history-summary'), chart = $('history-graph'), details = $('history-records');
  $('history-export').disabled = !selection?.rows.length;
  if (!engine || !series || !selection?.stats) {
    summary.textContent='Choose a compatible saved measurement series. DEMO records are excluded by default.';
    chart.innerHTML='<div class="empty">No saved readings selected. A scan does not appear here until you explicitly save its observations.</div>';
    details.replaceChildren();
    return;
  }
  const fmt = val=>Number(val).toFixed(1);
  const result = selection.stats;
  summary.innerHTML=`<div class="history-summary-grid"><div><small>Saved readings in window</small><strong>${escapeHTML(result.count)}</strong></div><div><small>Median ${escapeHTML(series.unit)}</small><strong>${fmt(result.median)}</strong></div><div><small>Lowest ${escapeHTML(series.unit)}</small><strong>${fmt(result.min)}</strong></div><div><small>Highest ${escapeHTML(series.unit)}</small><strong>${fmt(result.max)}</strong></div></div>
    <p class="small muted">${escapeHTML(series.kind)} · ${escapeHTML(series.identifier)} · ${escapeHTML(series.source)} · ${escapeHTML(series.source_device)}${series.hardware_id?` · Device ID ${escapeHTML(series.hardware_id)}`:''} · ${escapeHTML(series.frequency_mhz ?? '?')} MHz · ${escapeHTML(series.metricName)}</p>
    <p class="small muted">${escapeHTML(stamp(result.first))} to ${escapeHTML(stamp(result.last))} · ${escapeHTML(selection.skipped)} older reading(s) outside window · ${escapeHTML(selection.drawn)} plotted of ${escapeHTML(result.count)} (all selected readings included in statistics and CSV)</p>
    <ul class="comparison-cautions">${selection.warnings.map(w=>`<li>${escapeHTML(w)}</li>`).join('')}</ul>`;
  const pts=selection.plot;
  const x0=40,x1=592,y0=14,y1=176;
  const low=result.min,high=result.max;
  const diff=high-low || 1;
  const a=pts[0]._time,b=pts[pts.length-1]._time;
  const coords=pts.map((row,index)=>({x:x0+(b===a?(pts.length===1?0.5:index/(pts.length-1)):(row._time-a)/(b-a))*(x1-x0),
    y:y1-((row._value-low)/diff)*(y1-y0)}));
  const path=coords.map((point,index)=>`${index===0?'M':'L'}${point.x.toFixed(2)} ${point.y.toFixed(2)}`).join(' ');
  const medianY=(y1-((result.median-low)/diff)*(y1-y0)).toFixed(2);
  const unit=escapeHTML(series.unit);
  chart.innerHTML=`<svg viewBox="0 0 620 216" role="img" aria-label="Historical ${escapeHTML(series.metricName)} timeline, ${escapeHTML(result.count)} saved readings in ${unit}, oldest to newest">
     <line x1="${x0}" x2="${x1}" y1="${y0}" y2="${y0}" class="gridline"/><line x1="${x0}" x2="${x1}" y1="${y1}" y2="${y1}" class="gridline"/>
     <line x1="${x0}" x2="${x1}" y1="${medianY}" y2="${medianY}" stroke="#c09e5b" stroke-dasharray="5 5" stroke-width="1.2"/>
     <text x="1" y="${y0+4}">${fmt(high)}</text><text x="1" y="${y1+4}">${fmt(low)}</text>
     <path d="${path}" fill="none" stroke="#41d8bd" stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round"/>
     ${coords.length===1?`<circle cx="${coords[0].x.toFixed(2)}" cy="${coords[0].y.toFixed(2)}" r="4" fill="#81f4dc"/>`:''}
     <text x="${x0}" y="204">Oldest saved</text><text x="${x1-88}" y="204">Newest saved</text></svg>
     <div class="history-chart-legend">Teal: recorded ${unit} · Dotted: median · Time-scaled; equal timestamps may overlap</div>`;
  const recent=selection.rows.slice(-12).reverse();
  details.innerHTML=`<details><summary>Show latest saved readings (${Math.min(selection.rows.length,12)} of ${selection.rows.length})</summary>
    <div class="table-scroll"><table class="data-table"><thead><tr><th>Saved time</th><th>Value</th><th>Session</th><th>Timestamp basis</th></tr></thead><tbody>${recent.map(row=>`<tr><td data-label="Saved time">${escapeHTML(stamp(row.observed_at))}</td><td data-label="Value">${fmt(row._value)} ${unit}</td><td data-label="Session">${escapeHTML(row.session_id ?? '—')}</td><td data-label="Time basis">${escapeHTML(row.timestamp_basis || 'Unspecified')}</td></tr>`).join('')}</tbody></table></div></details>`;
}
function exportHistoryCsv() {
  const {engine,series,selection}=historySelection();
  const csv=engine?.historyCsv(series,selection,$('history-export-coordinates').checked);
  if (!csv) return;
  const url=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));
  const link=document.createElement('a'); link.href=url; link.download='openrf-signal-history.csv';
  document.body.append(link);link.click();link.remove();
  setTimeout(()=>URL.revokeObjectURL(url),1000);
  flash(`Exported ${selection.rows.length} HISTORICAL readings. ${$('history-export-coordinates').checked?'Coordinates included by choice.':'Precise observer coordinates excluded.'} No upload performed.`);
}


// v0.2.17: comparisons operate on already-saved, historical observations only.
// Group by measurement units + recorded receiver/provenance rather than by name alone.
function renderComparison() {
  const engine = window.OpenRFHistoryAnalysis;
  const selector = $('compare-series');
  if (!engine) { $('comparison-result').textContent = 'Saved comparison engine unavailable. No analysis performed.'; return; }
  const seriesList = engine.makeSeries(state.observations, $('compare-include-demo').checked);
  const previous = selector.value;
  selector.replaceChildren();
  const blank = document.createElement('option'); blank.value = ''; blank.textContent = 'Choose a recorded signal'; selector.append(blank);
  for (const series of seriesList) {
    const option = document.createElement('option'); option.value = series.key;
    option.textContent = `${series.kind} · ${series.identifier} · ${series.metricName} (${series.unit}) · ${series.frequency_mhz ?? '?'} MHz · ${series.source} · ${series.source_device} (${series.rows.length})`;
    selector.append(option);
  }
  selector.value = seriesList.some(series=>series.key === previous) ? previous : '';
  for (const controlId of ['compare-before-session','compare-after-session']) {
    const control = $(controlId), prior = control.value;
    control.replaceChildren();
    const option = document.createElement('option'); option.value = ''; option.textContent = 'Choose an investigation'; control.append(option);
    for (const session of state.sessions) {
      const item = document.createElement('option'); item.value = String(session.id);
      item.textContent = `${session.name} (#${session.id})`;
      control.append(item);
    }
    control.value = state.sessions.some(session=>String(session.id) === prior) ? prior : '';
  }
  renderComparisonResult(seriesList);
}
function renderComparisonResult(seriesList = null) {
  const engine = window.OpenRFHistoryAnalysis;
  const mode = $('compare-mode').value;
  for (const field of document.querySelectorAll('.compare-session-field')) field.hidden = mode !== 'sessions';
  const series = (seriesList || engine?.makeSeries(state.observations, $('compare-include-demo').checked) || [])
    .find(item=>item.key === $('compare-series').value);
  const output = $('comparison-result'), exportButton = $('compare-export');
  if (!engine || !series) {
    exportButton.disabled = true;
    output.textContent = 'Choose a recorded measurement series. DEMO is excluded unless you explicitly enable it.';
    return;
  }
  const result = engine.compare(series, {mode, beforeSession:$('compare-before-session').value, afterSession:$('compare-after-session').value});
  exportButton.disabled = !!result.error;
  if (result.error) {
    output.textContent = result.error;
    return;
  }
  const n = value => Number(value).toFixed(1);
  const phaseLabel = mode === 'sessions' ? 'Baseline session' : 'Earlier saved readings';
  const followLabel = mode === 'sessions' ? 'Follow-up session' : 'Later saved readings';
  const group = (label, stats) => `<div class="comparison-metric"><div class="muted small">${label} · ${escapeHTML(stats.count)} saved</div><strong>${n(stats.median)} ${escapeHTML(series.unit)}</strong><div class="muted small">Range ${n(stats.min)} to ${n(stats.max)} · ${escapeHTML(stamp(stats.first))} → ${escapeHTML(stamp(stats.last))}</div></div>`;
  output.innerHTML = `<div class="comparison-metric-grid">${group(phaseLabel,result.baseline)}${group(followLabel,result.followup)}</div>
    <p class="comparison-delta"><strong>Median difference: ${result.delta >= 0 ? '+' : ''}${n(result.delta)} ${escapeHTML(series.unit)}</strong> · follow-up minus baseline (descriptive only)</p>
    <p class="small muted">${escapeHTML(series.kind)} · ${escapeHTML(series.identifier)} · ${escapeHTML(series.source)} · ${escapeHTML(series.source_device)}${series.hardware_id ? ` · Hardware ${escapeHTML(series.hardware_id)}` : ''} · ${escapeHTML(series.frequency_mhz ?? '?')} MHz</p>
    <ul class="comparison-cautions">${result.warnings.map(warning=>`<li>${escapeHTML(warning)}</li>`).join('')}</ul>`;
}
function exportComparisonCsv() {
  const engine = window.OpenRFHistoryAnalysis;
  const series = engine.makeSeries(state.observations, $('compare-include-demo').checked)
    .find(item=>item.key === $('compare-series').value);
  const comparison = engine.compare(series, {mode:$('compare-mode').value,
    beforeSession:$('compare-before-session').value, afterSession:$('compare-after-session').value});
  if (comparison.error) return;
  const fields = ['phase','id','observed_at','kind','identifier','source','source_device','hardware_id','frequency_mhz','measurement_type','measurement_value','measurement_unit','latitude','longitude','accuracy_m','location_source','session_id','survey_capture_id','timestamp_basis','device_reported_at_utc'];
  const makeRow = (phase, obs) => {
    const record = {...obs, phase, measurement_type:series.metric, measurement_value:obs._value, measurement_unit:series.unit};
    return fields.map(field=>csvCell(record[field])).join(',');
  };
  const csv = '\uFEFF' + fields.join(',') + '\r\n' + [
    ...comparison.before.map(obs=>makeRow('BASELINE', obs)),
    ...comparison.after.map(obs=>makeRow('FOLLOWUP', obs))].join('\r\n') + '\r\n';
  const url = URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));
  const link = document.createElement('a'); link.href = url; link.download = 'openrf-historical-comparison.csv';
  document.body.append(link); link.click(); link.remove();
  setTimeout(()=>URL.revokeObjectURL(url),1000);
  flash('Exported historical comparison locally. No collection or upload performed.');
}


// Workspace exports; private module state remains local.
export { historySelection, refreshHistorySeries, drawHistory, exportHistoryCsv, renderComparison, renderComparisonResult, exportComparisonCsv };
