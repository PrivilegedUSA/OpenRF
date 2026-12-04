'use strict';
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const REALM = 'OpenRF local administration';
function credentialsFor(details, authInfo, localUrl, home = os.homedir()) {
  const local = new URL(localUrl);
  let requested;
  try { requested = new URL(details.url); } catch (_) { return null; }
  if (requested.origin !== local.origin || authInfo.isProxy ||
      String(authInfo.scheme).toLowerCase() !== 'basic' || authInfo.realm !== REALM ||
      authInfo.host !== local.hostname || Number(authInfo.port) !== Number(local.port)) return null;
  const file = path.join(home, '.local', 'share', 'openrf', 'runtime', `admin-${local.port}.token`);
  let fd;
  try {
    fd = fs.openSync(file, fs.constants.O_RDONLY | fs.constants.O_NOFOLLOW | fs.constants.O_NONBLOCK);
    const stat = fs.fstatSync(fd);
    if (!stat.isFile() || stat.uid !== process.getuid() || (stat.mode & 0o077) !== 0 || stat.size > 128) return null;
    const password = fs.readFileSync(fd, 'ascii').trim();
    return /^[A-Za-z0-9_-]{43}$/.test(password) ? {username: 'openrf', password} : null;
  } catch (_) { return null; }
  finally { if (fd !== undefined) fs.closeSync(fd); }
}
module.exports = {credentialsFor, REALM};
