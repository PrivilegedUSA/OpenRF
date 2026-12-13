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
  const form = document.getElementById('owner-lock-form');
  if (!form) return;
  const csrf = form.elements.csrf.value;
  let last = -Infinity, locked = false, busy = false;
  const conceal = () => { document.documentElement.style.visibility = 'hidden'; };
  const lock = () => {
    if (locked) return;
    locked = true; conceal(); location.replace('/login?locked=1');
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
