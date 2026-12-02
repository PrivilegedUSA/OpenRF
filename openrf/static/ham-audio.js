'use strict';
// Explicit receive capture only. No serial/HID access or radio playback.
(() => {
  const el = id => document.getElementById(id);
  const input = el('ham-audio-input'); if (!input) return;
  const confirm = el('ham-audio-confirm'), start = el('ham-audio-start'), stop = el('ham-audio-stop');
  const discard = el('ham-audio-discard'), status = el('ham-audio-status'), player = el('ham-audio-player');
  let inputs = [], available = false, running = false, ready = false, busy = false, timer = null, current = null, sequence = 0;
  function controls() {
    start.disabled = busy || running || !available || !confirm.checked || input.value === '';
    stop.disabled = busy || !running; discard.disabled = busy || running || !ready;
  }
  function clearAudio() { player.pause(); player.removeAttribute('src'); player.load(); player.hidden = true; current = null; }
  function poll() { clearTimeout(timer); timer = setTimeout(refresh, 800); }
  async function request(path, body) {
    const options = {cache:'no-store'};
    if (body !== undefined) Object.assign(options,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    const response = await fetch('/api/radio/ham-audio/'+path,options), report = await response.json();
    if (!response.ok) throw Error(report.error || `HTTP ${response.status}`); return report;
  }
  async function refresh() {
    const serial = ++sequence;
    try {
      const r = await request('status'); if (serial !== sequence) return;
      running = r.running; available = r.arecord_available; ready = r.current?.state === 'READY';
      const item = r.current;
      if (running) { clearAudio(); status.textContent = 'Capturing selected USB audio…'; poll(); }
      else if (ready) {
        status.textContent = 'Sample ready. Radio identity and signal source unverified. Play only through your computer speaker/headphones.';
        if (current !== item.id) { player.src = `/api/radio/ham-audio/clip/${encodeURIComponent(item.id)}.wav`; player.hidden = false; current = item.id; }
      } else { clearAudio(); status.textContent = item ? `${item.state} · ${item.error || ''}` : available ? 'No receive test started.' : 'Install alsa-utils in Linux (arecord missing).'; }
    } catch (e) { if (serial !== sequence) return; available = false; ready = false; clearAudio(); status.textContent = `Status unavailable: ${e.message}`; }
    finally { controls(); }
  }
  document.addEventListener('openrf:ham-inventory', e => {
    inputs = e.detail?.receive_inputs || []; available = !!e.detail?.arecord_available;
    confirm.checked = false; input.replaceChildren();
    const placeholder = document.createElement('option'); placeholder.value = ''; placeholder.textContent = inputs.length ? 'Select radio capture input' : 'No eligible capture inputs'; input.append(placeholder);
    inputs.forEach((item,i) => { const option = document.createElement('option'); option.value = String(i); option.textContent = `${item.driver === 'aioc' ? 'AIOC descriptor' : 'Generic audio candidate (manual DigiRig confirmation)'} · USB ${item.usb_path} · card ${item.card}, PCM ${item.pcm}`; input.append(option); });
    controls(); if (e.detail) refresh();
  });
  input.addEventListener('change', () => { confirm.checked = false; controls(); });
  confirm.addEventListener('change', controls);
  async function action(path, body) {
    if (busy) return; busy = true; ++sequence; clearTimeout(timer); controls();
    if (path === 'start' || path === 'discard') clearAudio();
    try { await request(path,body); await refresh(); }
    catch (e) { status.textContent = `Request failed: ${e.message}`; if (running) poll(); }
    finally { busy = false; controls(); }
  }
  start.addEventListener('click', () => { if (!start.disabled && inputs[Number(input.value)]) action('start',{selection:inputs[Number(input.value)],duration_seconds:Number(el('ham-audio-duration').value),receive_only_confirmed:confirm.checked}); });
  stop.addEventListener('click', () => action('stop',{}));
  discard.addEventListener('click', () => action('discard',{}));
  el('ham-audio-refresh').addEventListener('click', refresh);
  controls();
})();
