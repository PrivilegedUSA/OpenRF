/* OpenRF: restore the current local workspace tab only on an actual page reload.
   A fresh application navigation still starts on the main Overview page.
   No camera credentials, device information, or message content is stored. */
(() => {
  'use strict';
  const prefix = 'openrf.workspace-tab.v1.';
  function isReload() {
    return OpenRFCore.preferences.isReload(window);
  }
  function restore(scope, allowed, fallback) {
    if (!isReload()) return fallback;
    try {
      const saved = OpenRFCore.preferences.read(window, 'session', prefix + scope);
      return allowed.includes(saved) ? saved : fallback;
    } catch (_) { return fallback; }
  }
  const scrollScopes = new Set(['emergency','hardware','hamradio','weather','surveillance','field-toolkit']);
  const current = new Map();
  const scrollKey = scope => prefix + scope + '.scroll';
  let restoreGeneration = 0;
  function active(scope) {
    return typeof document !== 'undefined' && document.getElementById('page-' + scope)?.classList.contains('active');
  }
  function resetScroll(scope) {
    if (!active(scope)) return;
    restoreGeneration++;
    window.scrollTo(0, 0);
  }
  function remember(scope, value) {
    const previous = current.get(scope);
    current.set(scope, value);
    if (scrollScopes.has(scope) && previous !== undefined && previous !== value) resetScroll(scope);
    try { OpenRFCore.preferences.write(window, 'session', prefix + scope, value); }
    catch (_) { /* Blocked storage: the current tab still works. */ }
  }
  // Save only the visible tab, never a previous tab's scroll position.
  function saveScroll() {
    for (const scope of scrollScopes) {
      if (!active(scope)) continue;
      try { OpenRFCore.preferences.write(window, 'session', scrollKey(scope), JSON.stringify({tab:current.get(scope), y:Math.max(0, window.scrollY || 0)})); } catch (_) {}
    }
  }
  function restoreScroll(scope) {
    if (!isReload() || !scrollScopes.has(scope) || !active(scope)) return;
    let saved;
    try { saved=JSON.parse(OpenRFCore.preferences.read(window, 'session', scrollKey(scope)) || 'null'); } catch (_) { return; }
    if (!saved || saved.tab !== current.get(scope) || !Number.isFinite(saved.y) || saved.y < 0) return;
    const generation=++restoreGeneration;
    let attempts=0;
    const apply=()=>{
      if(generation!==restoreGeneration || !active(scope) || current.get(scope)!==saved.tab) return;
      window.scrollTo(0,saved.y);
      // Some panels receive asynchronous content. Retry briefly if the viewport
      // was clamped, but never override an intentional user gesture.
      if (Math.abs(window.scrollY-saved.y)>2 && ++attempts<6) window.setTimeout?.(apply,250);
    };
    // Initial page visibility and panel restoration happen before the next paint.
    if(window.requestAnimationFrame)window.requestAnimationFrame(apply);else apply();
  }
  window.addEventListener?.('pagehide',saveScroll);
  // Cancel a pending restoration if the operator navigates or scrolls deliberately.
  for(const event of ['wheel','touchstart','pointerdown','keydown']) window.addEventListener?.(event,()=>{restoreGeneration++;},{passive:true});
  window.OpenRFWorkspaceTabs = Object.freeze({restore, remember, restoreScroll});
})();
