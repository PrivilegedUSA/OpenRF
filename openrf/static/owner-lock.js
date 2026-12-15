/* Private owner-session UI only. The server, not this timer, authorizes requests. */
(() => {
  'use strict';
  const clock = document.getElementById('owner-clock');
  if (clock) {
    const update = () => {
      const now = new Date();
      clock.textContent = now.toLocaleTimeString([], {hour:'numeric', minute:'2-digit'});
      document.getElementById('owner-date').textContent = now.toLocaleDateString([], {weekday:'long', month:'long', day:'numeric'});
    };
    update(); setInterval(update, 1000);
  }
  const dim = document.getElementById('lock-dim-minutes');
  if (dim) {
    const minutes = Number(dim.textContent);
    if (Number.isInteger(minutes) && minutes > 0 && minutes <= 120) {
      let timer;
      const wake = () => {
        document.body.classList.remove('lock-dimmed');
        clearTimeout(timer);
        timer = setTimeout(() => document.body.classList.add('lock-dimmed'), minutes * 60000);
      };
      for (const type of ['pointerdown','keydown','touchstart','wheel']) {
        document.addEventListener(type, event => { if (event.isTrusted) wake(); }, {passive:true,capture:true});
      }
      wake();
    }
  }
  const pad = document.getElementById('pin-pad');
  if (pad) {
    const input = document.getElementById('password');
    const toggle = document.getElementById('pin-toggle');
    const label = document.getElementById('credential-label');
    let pinMode = false;
    const switchMode = value => {
      pinMode = value; input.value = ''; pad.hidden = !value;
      input.maxLength = value ? 10 : 128;
      input.inputMode = value ? 'none' : 'text';
      input.pattern = value ? '[0-9]{4,10}' : '.*';
      label.textContent = value ? 'Security PIN' : (document.getElementById('username') ? 'Account password' : 'Owner password');
      toggle.textContent = value ? 'Use password instead' : 'Use PIN instead';
    };
    toggle.hidden = false; switchMode(true);
    const username = document.getElementById('username');
    if (username) username.addEventListener('input', () => {
      switchMode(username.value === 'owner');
      toggle.hidden = username.value !== 'owner';
    });
    toggle.addEventListener('click', () => { switchMode(!pinMode); input.focus(); });
    input.addEventListener('input', () => { if (pinMode) input.value = input.value.replace(/[^0-9]/g, '').slice(0, 10); });
    pad.addEventListener('click', event => {
      const key = event.target.closest('button[data-pin-key]')?.dataset.pinKey;
      if (!pinMode || !key) return;
      if (key === 'clear') input.value = '';
      else if (key === 'back') input.value = input.value.slice(0, -1);
      else if (/^[0-9]$/.test(key) && input.value.length < 10) input.value += key;
    });
  }
  const accountMenu = document.querySelector?.('.header-account-menu');
  if (accountMenu) {
    document.addEventListener('pointerdown', event => {
      if (!accountMenu.contains(event.target)) accountMenu.open = false;
    });
    document.addEventListener('keydown', event => {
      if (event.key === 'Escape' && accountMenu.open) {
        accountMenu.open = false; accountMenu.querySelector('summary').focus();
      }
    });
  }
  const form = document.getElementById('owner-lock-form');
  if (!form) return;
  const csrf = form.elements.csrf.value;
  let last = -Infinity, locked = false, busy = false;
  const conceal = () => { document.documentElement.style.visibility = 'hidden'; };
  const lock = () => {
    if (locked) return;
    locked = true; conceal(); location.replace(form.dataset?.sessionMode === 'open' ? '/login' : '/login?locked=1');
  };
  const check = async (activity = false) => {
    if (locked || (activity && busy)) return;
    if (activity) busy = true;
    try {
      const response = await OpenRFCore.request(activity ? '/session-activity' : '/session-status', {
        method: activity ? 'POST' : 'GET', credentials:'same-origin', cache:'no-store', redirect:'error',
        ...(activity ? {headers:{'Content-Type':'application/x-www-form-urlencoded'},body:new URLSearchParams({csrf})} : {})
      });
      if (!response.ok) lock();
    } catch (_) { lock(); }
    finally { if (activity) busy = false; }
  };
  const activity = event => {
    if (!event.isTrusted || document.hidden || locked || performance.now() - last < 1000) return;
    last = performance.now(); void check(true);
  };
  for (const type of ['pointerdown','keydown','touchstart','wheel']) document.addEventListener(type, activity, {passive:true, capture:true});
  form.addEventListener('submit', () => { locked = true; conceal(); });
  setInterval(() => void check(), 5000);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) void check(); });
  // A restored history page must not show a previously authenticated shell.
  window.addEventListener('pagehide', event => { if (event.persisted) conceal(); });
  window.addEventListener('pageshow', event => { if (event.persisted) { conceal(); location.reload(); } });
  void check();
})();
