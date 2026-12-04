#!/usr/bin/env python3
"""Compose the checked-in offline index from ordered, local HTML fragments."""
from pathlib import Path
import argparse
import json
import re

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'tools' / 'frontend_html'
OUTPUT = ROOT / 'openrf' / 'static' / 'index.html'


def compose() -> bytes:
    order = json.loads((SOURCE / 'order.json').read_text(encoding='utf-8'))
    if not isinstance(order, list) or not order or len(set(order)) != len(order):
        raise ValueError('Invalid or duplicate HTML fragment entries')
    if order[0] != 'shell-start.html' or order[-1] != 'shell-end.html':
        raise ValueError('Expected outer shell fragments')
    if any(not isinstance(name, str) or not re.fullmatch(r'(?:shell-(?:start|end)|page-[a-z-]+)\.html', name) for name in order):
        raise ValueError('Unexpected HTML fragment name')
    if set(order) != {path.name for path in SOURCE.glob('*.html')}:
        raise ValueError('Unregistered HTML fragment')
    return b''.join((SOURCE / name).read_bytes() for name in order)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Fail if generated index is stale')
    args = parser.parse_args()
    data = compose()
    if args.check:
        if OUTPUT.read_bytes() != data:
            parser.exit(1, 'Generated index.html is stale; run tools/build_frontend_html.py\n')
    else:
        OUTPUT.write_bytes(data)


if __name__ == '__main__':
    main()
