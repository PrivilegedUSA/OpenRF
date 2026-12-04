'use strict';
// Passive inventory only; separate explicit RX sample controls consume the report.
(() => {
  const el = id => document.getElementById(id);
  const refresh = el('ham-interface-refresh');
  if (!refresh) return;
  const mode = el('ham-interface-mode'), detail = el('ham-interface-detail');
  const status = el('ham-interface-status'), list = el('ham-interface-list');
  let drivers = [];
  function describe() {
    const profile = drivers.find(p => p.id === mode.value);
    detail.textContent = profile ? `${profile.transport} · ${profile.guidance}` : 'Inspect interfaces to load driver capabilities.';
  }
  function line(text) {
    const p = document.createElement('p'); p.className = 'small'; p.textContent = text; list.append(p);
  }
  async function inspect() {
    refresh.disabled = true; list.replaceChildren();
    document.dispatchEvent(new CustomEvent("openrf:ham-inventory", {detail:null}));
    status.textContent = 'Reading local Linux device descriptors…';
    try {
      const response = await OpenRFCore.request('/api/radio/interfaces', {cache:'no-store'});
      if (!response.ok) throw Error(`HTTP ${response.status}`);
      const report = await response.json();
      drivers = report.drivers || []; describe();
      document.dispatchEvent(new CustomEvent("openrf:ham-inventory", {detail:report}));
      status.textContent = report.inventory_available
        ? 'Inventory refreshed. Transmit locked. No radio or PTT verified.'
        : 'Linux USB inventory unavailable. Transmit locked.';
      for (const item of report.interfaces || []) {
        const label = item.kind === 'aioc_descriptor' ? 'AIOC descriptor match' :
          item.kind === 'generic_serial_candidate' ? 'Generic serial candidate' :
          item.kind === 'generic_audio_candidate' ? 'Generic audio candidate' : 'USB audio interface';
        line(`${label} · ${item.usb_id} · USB ${item.usb_path}${item.description ? ` · ${item.description}` : ''}`);
        line(`Serial: ${item.serial_ports.join(', ') || 'none enumerated'} · HID: ${item.hid_nodes.join(', ') || 'none enumerated'}`);
        for (const card of item.audio_cards) {
          line(`${card.card} · capture PCM: ${card.capture_devices.join(', ') || 'none'} · playback PCM: ${card.playback_devices.join(', ') || 'none'}`);
        }
      }
      if (!report.interfaces?.length) line('No matching interfaces enumerated. In WSL, USB passthrough may be required.');
      line(`rtl_fm: ${report.rtl_fm_available ? 'installed' : 'not found'} · Hamlib rigctl: ${report.hamlib_available ? 'installed, not connected' : 'not found'}`);
    } catch (error) {
      drivers = []; describe(); status.textContent = `Inventory unavailable: ${error.message}. Transmit locked.`;
    } finally { refresh.disabled = false; }
  }
  mode.addEventListener('change', describe);
  refresh.addEventListener('click', inspect);
})();
