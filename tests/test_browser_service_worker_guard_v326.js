'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const script = fs.readFileSync('tools/browser_service_worker_guard.js', 'utf8');

async function run() {
  for (const available of [true, false]) {
    let reads = 0;
    const navigator = Object.defineProperty({}, 'serviceWorker', {
      get() { reads++; throw new DOMException('Opaque origin', 'SecurityError'); },
    });
    class Container {
      register() { throw new Error('Native registration should not be called'); }
    }
    const sandbox = { navigator, DOMException };
    if (available) sandbox.ServiceWorkerContainer = Container;
    vm.runInNewContext(script, sandbox);
    assert.equal(reads, 0, 'Opaque navigator getter must never be accessed');
    if (available) {
      await assert.rejects(new Container().register(), {
        name: 'SecurityError', message: 'OpenRF smoke test blocks service worker registration',
      });
      const descriptor = Object.getOwnPropertyDescriptor(Container.prototype, 'register');
      assert.equal(descriptor.writable, false);
      assert.equal(descriptor.configurable, false);
    }
  }
  console.log('PASS: test-only service worker registration guard; opaque and unavailable contexts');
}
run().catch(error => { console.error(error); process.exitCode = 1; });
