#!/usr/bin/env python3
"""Experimental opt-in offline event snapshot; Linux private storage only."""
import argparse
import json
from pathlib import Path
import sys

from companion_probe import read_profile, secret
from openrf.companion_cache import clear, offline, refresh
from openrf.companion_trust import CompanionClient, CompanionError


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['refresh', 'offline', 'clear'])
    parser.add_argument('--cache-dir', required=True, type=Path,
                        help='Dedicated user-owned private Linux directory, preferably under your home')
    parser.add_argument('--profile', type=Path)
    parser.add_argument('--fingerprint', help='Independently verified full certificate fingerprint')
    parser.add_argument('--participant', help='Participant ID from verified Companion status')
    parser.add_argument('--confirm-cache', action='store_true',
                        help='Explicitly agree to plaintext event schedule retention for up to 24 hours')
    parser.add_argument('--discover', action='store_true', help='Refresh only: request remembered-base port hint')
    args = parser.parse_args()
    if args.action != 'clear' and not all((args.profile, args.fingerprint, args.participant)):
        parser.error('refresh/offline require --profile, --fingerprint and --participant')
    if args.action != 'refresh' and (args.confirm_cache or args.discover):
        parser.error('--confirm-cache and --discover are refresh-only')
    if args.action == 'refresh' and not args.confirm_cache:
        parser.error('Refresh requires explicit --confirm-cache; private plaintext storage is not encrypted')
    try:
        if args.action == 'clear':
            clear(args.cache_dir)
            result = {'state': 'CLEARED'}
        else:
            client = CompanionClient(read_profile(args.profile), args.fingerprint)
            if args.action == 'offline':
                result = offline(args.cache_dir, client, args.participant)
            else:
                if args.discover:
                    client = client.reconnect()
                else:
                    client.verify()
                key = secret('Participant key: ')
                result = refresh(args.cache_dir, client, key, args.participant, consent=True)
        print(json.dumps(result, ensure_ascii=True, indent=2))
    except (OSError, CompanionError, KeyboardInterrupt) as exc:
        print(str(exc) if isinstance(exc, CompanionError) else 'Unable to complete private cache operation',
              file=sys.stderr)
        raise SystemExit(1) from None


if __name__ == '__main__':
    main()
