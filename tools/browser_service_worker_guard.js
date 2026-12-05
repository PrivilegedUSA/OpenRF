// Test harness only. Playwright 1.57's service_workers='block' init script
// reads navigator.serviceWorker even in opaque-origin sandboxed iframes,
// where Chromium throws SecurityError. Never read that getter here.
(() => {
  'use strict';
  if (typeof ServiceWorkerContainer === 'undefined') return;
  Object.defineProperty(ServiceWorkerContainer.prototype, 'register', {
    value: function () {
      return Promise.reject(new DOMException('OpenRF smoke test blocks service worker registration', 'SecurityError'));
    },
    writable: false,
    configurable: false,
  });
})();
