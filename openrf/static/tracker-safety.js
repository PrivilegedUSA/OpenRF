/* Private aggregate personal-safety review. No background RF, storage or identity linking. */
(() => {
  'use strict';
  const LIMIT_MS = 30 * 60 * 1000;
  const MAX_SCANS = 12;
  function createReview(clock) {
    let started = null, count = 0, positive = 0, generation = 0, pending = null;
    function clear() { started = null; count = 0; positive = 0; pending = null; generation++; }
    function active() { if (started !== null && clock() - started >= LIMIT_MS) clear(); return started !== null; }
    function start() { clear(); started = clock(); }
    function beginScan() {
      if (!active() || pending || count >= MAX_SCANS) return null;
      pending = Object.freeze({generation}); return pending;
    }
    function finishScan(token, scan) {
      if (!active() || !token || token !== pending) return 'ignored';
      pending = null;
      const marker = scan?.tracker_safety;
      if (scan?.source !== 'BLUEZ_BLE' || marker?.schema !== 1 || marker.marker !== 'FCB2_SERVICE_DATA' || typeof marker.reported !== 'boolean' || marker.freshness !== 'UNVERIFIED_CACHED_PROPERTIES_POSSIBLE') return 'unavailable';
      count++; if (marker.reported) positive++;
      return marker.reported ? 'reported' : 'not-reported';
    }
    function snapshot() { const on = active(); return {active:on, count, positive, full:count >= MAX_SCANS}; }
    return Object.freeze({start, clear, beginScan, finishScan, snapshot});
  }
  if (typeof module !== 'undefined' && module.exports) module.exports = {createReview};
  if (typeof document === 'undefined') return;
  const start = document.getElementById('tracker-safety-start');
  const clearButton = document.getElementById('tracker-safety-clear');
  const status = document.getElementById('tracker-safety-status');
  if (!start || !clearButton || !status) return;
  const review = createReview(() => performance.now());
  let expiry = null;
  function render(result) {
    const data = review.snapshot();
    start.disabled = data.active; clearButton.disabled = !data.active;
    if (!data.active) {status.textContent = 'Review off. Use Start, then request individual LE scans above.'; return;}
    const prefix = `${data.count} eligible scan result(s); marker reported in ${data.positive}. `;
    const last = result === 'unavailable' ? 'Latest scan unavailable or marker analysis unsupported. ' : result === 'reported' ? 'Latest result: marker reported. ' : result === 'not-reported' ? 'Latest result: marker not reported (not proof of absence). ' : '';
    const guidance = data.positive >= 2 ? 'Repeated marker reports: consider a personal safety check. Reports may be cached or from unrelated accessories; no same-device or movement inference.' : data.positive === 1 ? 'A marker was reported; this does not establish unwanted tracking.' : 'No supported marker reported in eligible results; absence of evidence is not evidence of safety.';
    status.textContent = prefix + last + guidance + (data.full ? ' Review limit reached. Clear / stop to start another review.' : '');
  }
  function clear() { if (expiry !== null) clearTimeout(expiry); expiry = null; review.clear(); render(); }
  start.addEventListener('click', () => {review.start(); expiry = setTimeout(clear,LIMIT_MS); render();});
  clearButton.addEventListener('click', clear);
  window.addEventListener('pagehide',clear);
  window.OpenRFTrackerSafety = Object.freeze({clear, beginScan: () => review.beginScan(), finishScan(token,scan) {const result=review.finishScan(token,scan); if(result !== 'ignored')render(result);}});
})();
