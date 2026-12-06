/* A silent dead sidebar is not an acceptable startup failure. This guard owns
   no data, network requests, sensor actions or alternative page implementation. */
(() => {
  'use strict';
  let ready = false, failed = false, pending = null;
  const status = document.getElementById('startup-status');
  function report(message) {
    status.textContent = message;
    status.hidden = false;
  }
  function fail() {
    if (ready) return;
    failed = true;
    pending = null;
    document.documentElement.dataset.openrfStartup = 'failed';
    report('OpenRF could not finish starting. Reload the page (Ctrl+F5). If this persists, check the browser console for the first script error.');
  }
  document.documentElement.dataset.openrfStartup = 'loading';
  document.addEventListener('click', event => {
    if (ready) return; // The normal application handlers own all page transitions.
    const button = event.target.closest?.('[data-page], [data-jump]');
    const page = button?.dataset.page || button?.dataset.jump;
    if (!page || !document.getElementById('page-' + page)) return;
    event.preventDefault();
    event.stopImmediatePropagation();
    if (failed) { fail(); return; }
    pending = page;
    report('OpenRF is starting. Your selected workspace will open when startup finishes.');
  }, true);
  document.addEventListener('DOMContentLoaded', () => { if (!ready) fail(); }, {once: true});
  window.OpenRFStartup = Object.freeze({complete(navigate) {
    if (ready || failed) return;
    ready = true;
    document.documentElement.dataset.openrfStartup = 'ready';
    status.hidden = true;
    const page = pending;
    pending = null;
    if (page) navigate(page);
  }});
})();
