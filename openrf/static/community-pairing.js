'use strict';
// Owner-only view. Community management owns the request queue and session.
globalThis.OpenRFCommunityPairing = function ({moderate, service, isBusy}) {
  const $ = id => document.getElementById('community-pair-' + id);
  const text = (tag, value, className = '') => {
    const node = document.createElement(tag);
    node.className = className;
    node.textContent = value;
    return node;
  };
  const button = (label, callback) => {
    const node = text('button', label, 'btn outline');
    node.type = 'button';
    node.addEventListener('click', () => { if (!isBusy()) callback(); });
    return node;
  };
  function action(label, question, name, value) {
    return button(label, () => { if (confirm(question)) moderate(name, value); });
  }
  let listener = null, library = false, canStart = false, active = false;
  let roster = '', trust = '', discoveryState = '';
  let lastAddress = '', editedPort = false;
  const address = () => $('address').value.trim();
  function feedback(message = '') {
    $('result').hidden = !message;
    $('result').textContent = message;
  }
  function controls() {
    const busy = isBusy();
    $('start').disabled = $('recover-identity').disabled = busy || !canStart || !address();
    $('stop').disabled = busy || !listener;
    for (const name of ['invite', 'cancel', 'revoke-all']) $(name).disabled = busy || !active;
    $('address').disabled = $('port').disabled = $('minutes').disabled = busy;
  }
  $('address').addEventListener('input', controls);
  $('port').addEventListener('input', () => { editedPort = true; feedback(); });
  $('start-form').addEventListener('submit', event => {
    event.preventDefault();
    if ($('start').disabled) return;
    const raw = $('port').value.trim();
    if (raw && (!/^[1-9][0-9]{3,4}$/.test(raw) || Number(raw) < 1024 || Number(raw) > 65535)) {
      feedback('Enter a port from 1024 to 65535 or clear the field for Automatic.');
      $('port').focus();
      return;
    }
    const unlimited = $('minutes').value === 'until_stopped';
    const minutes = unlimited ? 'until_stopped' : Number($('minutes').value);
    const duration = unlimited ? ' until you stop pairing or exit OpenRF' :
      minutes >= 60 ? ' for ' + minutes / 60 + (minutes === 60 ? ' hour' : ' hours') : ' for ' + minutes + ' minutes';
    const changed = lastAddress && address() !== lastAddress;
    const review = changed ? 'The previous address was ' + lastAddress +
      '. This address has its own certificate. Review the new fingerprint on each phone. ' : '';
    if (!confirm(review + 'Start HTTPS pairing on ' + address() + (raw ? ':' + raw : ' with an automatic port') +
        duration + '? No files or owner controls will be shared.')) return;
    service('start', {address:address(), minutes, transport:'https',
                      files:[], pairing_only:true, pairing_port:Number(raw)});
  });
  $('stop').addEventListener('click', () => {
    if (!listener || isBusy()) return;
    const question = library
      ? 'Stop Survival Library sharing for all guests? This ends downloads and clears the temporary bulletin board. Pairing will stay off until you start it.'
      : 'End this pairing session for everyone and cancel the invitation? Saved keys and Community content will remain.';
    if (confirm(question)) service('stop', {listener_id:listener});
  });
  $('invite-form').addEventListener('submit', event => {
    event.preventDefault();
    const name = $('name').value.trim();
    if (!active || isBusy() || !name) return;
    const label = $('label').value.trim();
    const community = Boolean($('grant').checked);
    const access = community ? 'Profile and Community access, including earlier shared posts.' : 'Profile access only.';
    if (confirm('Create a one-time invitation for ' + name + '? ' + access + ' This replaces any pending invitation.')) {
      if (label || community) moderate('pair_invite_phone', {name, label: label || 'OpenRF', community});
      else moderate('pair_invite', name);
    }
  });
  $('cancel').addEventListener('click', () => {
    if (active && !isBusy() && confirm('Cancel the pending invitation? Its code will stop working.')) moderate('pair_cancel');
  });
  $('revoke-all').addEventListener('click', () => {
    if (active && !isBusy() && confirm('Permanently revoke ALL participant keys on this base, end browser access and cancel the pending invitation? Everyone must pair again.')) {
      moderate('pair_revoke_all');
    }
  });
  $('recover-identity').addEventListener('click', () => {
    if (!$('recover-identity').disabled && confirm('Replace the certificate for ' + address() +
        ' and permanently revoke ALL participant keys, including keys for other addresses? Everyone must verify the new fingerprint and pair again.')) {
      service('recover', {address:address()});
    }
  });
  function save(name, content, type) {
    const url = URL.createObjectURL(new Blob([content], {type}));
    const link = document.createElement('a');
    link.href = url;
    link.download = name;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 30000);
  }
  function connection(data) {
    const pem = data.certificate_public_pem, pin = data.certificate_sha256;
    const profile = data.companion_profile;
    const validLeaf = typeof pem === 'string' && pem.length <= 4096 &&
      /^-----BEGIN CERTIFICATE-----\n[A-Za-z0-9+/=\n]+-----END CERTIFICATE-----\n?$/.test(pem);
    const validProfile = validLeaf && profile?.format === 'openrf-companion-base' && profile.version === 1 &&
      profile.origin === data.url && /^https:\/\/[0-9.]{7,15}:[1-9][0-9]{0,4}\/$/.test(profile.origin) &&
      profile.certificate_sha256 === pin && /^(?:[0-9A-F]{2}:){31}[0-9A-F]{2}$/.test(pin) &&
      profile.certificate_pem === pem;
    const qr = typeof data.qr_png === 'string' && data.qr_png.length <= 16384 &&
      /^data:image\/png;base64,[A-Za-z0-9+/]+={0,2}$/.test(data.qr_png) ? data.qr_png : '';
    const signature = JSON.stringify([data.url, pin, validLeaf && pem, validProfile, qr]);
    if (trust === signature) return;
    trust = signature;
    $('url').textContent = data.url;
    $('fingerprint').textContent = pin ? 'Persistent certificate · ' + pin : 'Unavailable. Do not connect.';
    $('qr').hidden = !qr;
    if (qr) $('qr').src = qr;
    else $('qr').removeAttribute('src');
    $('hint').textContent = /^https:\/\/127\./.test(data.url)
      ? 'This address only works on the base. Choose a LAN address for phones.'
      : qr ? 'On the same Wi-Fi, scan to open the browser portal. The QR contains only the address.'
           : 'On the same Wi-Fi, open this address in the phone browser.';
    const downloads = $('downloads');
    downloads.replaceChildren();
    if (validProfile) {
      // Build an allowlist, never serialize the owner response or invitation.
      const descriptor = {format:profile.format, version:profile.version, origin:profile.origin,
                          certificate_sha256:pin, certificate_pem:pem};
      downloads.append(button('Download Companion connection profile', () =>
        save('OpenRF-Companion-base.json', JSON.stringify(descriptor, null, 2) + '\n', 'application/json')));
    }
    if (validLeaf) downloads.append(button('Download public guest certificate', () =>
      save('openrf-guest-public.crt', pem, 'application/x-x509-ca-cert')));
  }
  function discovery(info) {
    const signature = JSON.stringify(info);
    if (signature === discoveryState) return;
    discoveryState = signature;
    const target = $('discovery');
    target.replaceChildren();
    if (!info || !['disabled', 'running', 'stopping'].includes(info.state) ||
        !Number.isInteger(info.udp_port) || info.scope !== 'remembered_ipv4') return;
    const on = info.state === 'running';
    target.append(text('p', on
      ? 'Companion discovery is on. UDP ' + info.udp_port + ' returns the HTTPS port only. Verify the certificate on reconnect.'
      : info.state === 'stopping' ? 'Companion discovery is stopping.'
      : 'Companion discovery is off. Enable only on a trusted local network.', 'small muted'));
    if (info.state !== 'stopping') target.append(action(on ? 'Disable Companion discovery' : 'Enable Companion discovery',
      on ? 'Stop answering port discovery requests?' : 'Allow local devices to request the HTTPS port without signing in for this session? No credentials or content are included.',
      'pair_discovery', !on));
  }
  function participants(pair) {
    const items = pair.participants || [];
    const signature = JSON.stringify([pair.session_id, !!pair.community, items]);
    if (roster === signature) return;
    roster = signature;
    $('count').textContent = 'Participants (' + items.length + ')';
    const list = $('list');
    list.replaceChildren();
    if (!items.length) list.append(text('p', 'No paired participants yet. Create an invitation above.', 'small muted'));
    for (const item of items) {
      const row = document.createElement('div');
      row.className = 'pair-member';
      const suspended = item.enabled === false;
      const state = item.revoked ? 'Revoked' : item.recovery_required ? 'Recovery required' :
        suspended ? 'Suspended' : item.community_granted ? 'Profile + Community grant' : 'Profile access only';
      row.append(text('strong', item.name), text('small', state + ' · ' + item.id.slice(0, 8), 'muted'));
      const add = (label, question, name) => {
        const control = action(label.replace(/ (to|for)$/, ''), item.name + ' · ' + item.id.slice(0, 8) + '\n' + question, name, item.id);
        control.setAttribute('aria-label', label + ' ' + item.name);
        row.append(control);
      };
      if (item.revoked) {
        add('Forget', 'Forget this revoked identity? The old key will stay invalid.', 'pair_forget');
      } else {
        if (pair.community && item.community_granted) {
          add('Remove Community access for', 'Remove access to the shared feed? Existing posts remain.', 'community_ungrant');
        } else if (pair.community && !suspended && !item.recovery_required) {
          add('Grant Community access to', 'Allow access to existing and future shared posts and permission to publish?', 'community_grant');
        }
        if (!item.recovery_required) {
          if (suspended) add('Resume', 'Restore access with the same participant key and any existing grant?', 'pair_resume');
          else add('Suspend', 'Suspend all access until resumed?', 'pair_suspend');
        }
        add('Recover key for', 'Verify the participant in person first. Permanently invalidate the old key and browser session, replace any pending invitation and issue a recovery code?', 'pair_recover');
        add('Revoke', 'Permanently revoke this participant key and browser access?', 'pair_revoke');
      }
      list.append(row);
    }
  }
  function clearLive() {
    active = false;
    trust = roster = discoveryState = '';
    $('live').hidden = $('pending').hidden = $('qr').hidden = $('expired').hidden = true;
    $('qr').removeAttribute('src');
    $('tools').open = false;
    $('name').value = $('label').value = '';
    $('grant').checked = false;
    $('private').hidden = true;
    $('private').removeAttribute('src');
    $('fallback').open = false;
    $('ticket').textContent = $('compare').textContent = '';
    for (const id of ['url','hint','fingerprint','code','invite-label','count']) $(id).textContent = '';
    for (const id of ['list','discovery','downloads']) $(id).replaceChildren();
  }
  function hide() {
    listener = null;
    canStart = false;
    clearLive();
    $('danger').open = false;
    $('port-help').hidden = $('change').hidden = true;
    $('change').textContent = '';
    editedPort = false;
    $('start-form').hidden = $('danger').hidden = $('stop').hidden = true;
    $('state').textContent = 'Check status';
    $('state').removeAttribute('data-running');
    $('status').textContent = 'Refresh to check the service.';
    feedback();
    controls();
  }
  function render(data) {
    const stopped = data.state === 'stopped';
    const running = data.state === 'running';
    const pair = running && data.mode === 'pairing' && data.transport === 'https' && data.pairing;
    if (listener !== data.listener_id || !pair) {
      if (listener !== (data.listener_id || null)) $('danger').open = false;
      clearLive();
    }
    listener = data.listener_id || null;
    library = !stopped && data.mode === 'library';
    active = Boolean(pair);
    const endpoint = data.pairing_endpoint;
    if (endpoint) {
      lastAddress = endpoint.address;
      if (active) editedPort = false;
      if (!editedPort) $('port').value = endpoint.preferred_port ? String(endpoint.preferred_port) : '';
    }
    $('port-help').hidden = !stopped;
    let notice = '';
    if (active && endpoint) {
      if (endpoint.change === 'address' || endpoint.change === 'certificate') {
        notice = (endpoint.change === 'address' ? 'Base address changed. ' : 'Certificate changed. ') +
          'Export the new profile and compare the complete fingerprint with every guest before sending an invitation or key.';
      } else if (endpoint.change === 'port') {
        notice = 'The port changed. Download a fresh Companion profile. The certificate fingerprint is unchanged.';
      }
    }
    if (Array.isArray(data.addresses)) {
      $('addresses').replaceChildren();
      for (const addr of data.addresses) {
        const opt = document.createElement('option');
        opt.value = addr;
        $('addresses').append(opt);
      }
      if (!address() && document.activeElement !== $('address')) {
        $('address').value = data.addresses.includes(lastAddress) ? lastAddress :
          data.addresses.find(addr => !addr.startsWith('127.')) || '';
      }
      if ((active || stopped) && lastAddress && !data.addresses.includes(lastAddress)) {
        notice += (notice ? ' ' : '') + lastAddress + ' is missing from the address list. Check Wi-Fi and refresh. If the address changed, restart pairing and verify the new profile.';
      }
    }
    if (stopped && data.pairing_expired) {
      notice = 'The pairing session expired. Start a new session. Existing participant keys are retained. ' + notice;
    }
    $('change').hidden = !notice;
    $('change').textContent = notice;
    const minutes = Math.ceil(data.remaining_seconds / 60);
    const remaining = minutes >= 60 ? Math.floor(minutes / 60) + ' h ' + minutes % 60 + ' min' : minutes + ' min';
    const missingTLS = data.https_available === false;
    canStart = stopped && !missingTLS;
    $('start-form').hidden = !stopped;
    $('live').hidden = !active;
    $('danger').hidden = !active && !stopped;
    $('revoke-all').hidden = !active;
    $('recover-identity').hidden = !stopped;
    $('warning').textContent = active
      ? 'Revoking all keys ends access for every participant. Stop pairing first if you need to replace the certificate.'
      : 'Only reset an expired, damaged or compromised certificate. Reset affects the selected address and revokes every participant key on this base.';
    $('stop').hidden = !listener || stopped || data.state === 'stopping';
    $('stop').textContent = library ? 'Stop library sharing' : 'Stop pairing';
    $('state').textContent = active ? 'HTTPS active' : stopped ? 'Off' : data.state === 'stopping' ? 'Stopping' : 'Service busy';
    $('state').toggleAttribute('data-running', active);
    $('status').textContent = active
      ? (endpoint ? 'HTTPS port ' + endpoint.bound_port + (endpoint.preferred_port ? ' (fixed)' : ' (automatic)') : 'Pairing is on') +
        ' · ' + (data.until_stopped ? 'Until stopped or OpenRF exits' : remaining + ' remaining') + '. Only invited participants can join.'
      : stopped ? (missingTLS ? 'OpenSSL is required for HTTPS pairing. Install it on the base and refresh.'
        : 'Choose the base address on your trusted Wi-Fi. HTTPS pairing shares no library files or owner controls.')
      : data.state === 'stopping' ? 'The previous session is closing. Pairing can start when cleanup finishes.'
      : library ? 'Survival Library sharing is ' + (data.state === 'paused' ? 'paused' : 'active') +
        ' · ' + minutes + ' min remaining. Stop it first to use this service for pairing.'
      : 'Service status unavailable. Refresh before continuing.';
    if (active) {
      connection(data);
      discovery(pair.discovery);
      participants(pair);
      $('expired').hidden = !pair.invitation_expired;
      const invite = pair.invitation;
      $('pending').hidden = !invite;
      $('invite-label').textContent = invite ? (invite.recovery ? 'Recovery for ' : 'Invitation for ') + invite.name +
        ' · ' + Math.ceil(Math.min(invite.remaining_seconds, data.remaining_seconds ?? Infinity) / 60) + ' min left' : '';
      if (!$('label').value && pair.base_label && document.activeElement !== $('label')) $('label').value = pair.base_label;
      const value = invite ? invite.code : '';
      if ($('code').textContent !== value) {
        $('fallback').open = false;
        const valid = invite && typeof invite.ticket === 'string' && invite.ticket.startsWith('ORF1|') &&
          typeof invite.qr_png === 'string' && invite.qr_png.length < 65536 &&
          /^data:image\/png;base64,[A-Za-z0-9+/]+={0,2}$/.test(invite.qr_png);
        $('private').hidden = !valid;
        if (valid) $('private').src = invite.qr_png;
        else $('private').removeAttribute('src');
        $('ticket').textContent = valid ? invite.ticket : '';
        $('compare').textContent = valid ? (invite.community ? 'Profile + Community' : 'Profile only') +
          ' · Check ' + value.slice(0,8) + '. Show only to this guest. Scan inside Companion on the same Wi-Fi.' : '';
      }
      if ($('code').textContent !== value) $('code').textContent = value;
    }
    controls();
  }
  return {render, hide, controls, feedback};
};
