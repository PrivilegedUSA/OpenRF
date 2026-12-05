'use strict';
const fs = require('node:fs');
const path = require('node:path');
const source = fs.readFileSync(path.join(__dirname, '../openrf/__init__.py'), 'utf8');
const match = source.match(/^__version__\s*=\s*"(\d+\.\d+\.\d+)"\s*$/m);
if (!match) throw new Error('Missing canonical OpenRF version');
module.exports = match[1];
