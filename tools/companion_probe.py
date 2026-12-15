#!/usr/bin/env python3
"""Experimental local Companion reference client; not a phone app or trust installer."""
import argparse
import getpass
import json
from pathlib import Path
import sys
import warnings

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def read_profile(path):
    from openrf.companion_trust import PROFILE_LIMIT
    with path.open('rb') as stream:
        return stream.read(PROFILE_LIMIT+1)


def secret(prompt):
    from openrf.companion_trust import CompanionError
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        raise CompanionError('An interactive private terminal is required for credentials')
    with warnings.catch_warnings():
        warnings.simplefilter('error', getpass.GetPassWarning)
        try:
            return getpass.getpass(prompt)
        except (getpass.GetPassWarning, EOFError):
            raise CompanionError('Could not safely read credential') from None


def main():
    from openrf.companion_trust import CompanionClient, CompanionError
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['verify', 'pair', 'status'])
    parser.add_argument('--profile', required=True, type=Path)
    parser.add_argument('--fingerprint', required=True,
                        help='Full SHA-256 independently read from the trusted owner display')
    parser.add_argument('--previous-profile', type=Path,
                        help='Require same address and certificate as an already verified profile; port may change')
    parser.add_argument('--discover', action='store_true',
                        help='Explicitly look up the current HTTPS port of the remembered IP; verify/status only')
    args = parser.parse_args()
    if args.discover and args.action == 'pair':
        parser.error('Use the current owner profile for initial pairing; discovery is for reconnection')
    try:
        client = CompanionClient(read_profile(args.profile), args.fingerprint,
                                 previous_profile=read_profile(args.previous_profile) if args.previous_profile else None)
        if args.discover:
            client = client.reconnect()
        else:
            client.verify()
        print('Verified local TLS base: '+client.origin)
        if args.action == 'pair':
            print('Pairing displays the new durable key once. Use a private terminal and secure credential storage.')
            receipt = client.pair(secret('One-time invitation: '))
            print('Participant: '+receipt['participant']['name'])
            print('Save this private participant key securely: '+receipt['key'])
        elif args.action == 'status':
            key = secret('Participant key: ')
            print(json.dumps({'participant': client.me(key), 'capabilities': client.capabilities(key)},
                             ensure_ascii=True, indent=2))
    except (OSError, CompanionError, KeyboardInterrupt) as exc:
        # OS errors may contain private paths. Print no raw request/response/secret.
        print(str(exc) if isinstance(exc, CompanionError) else 'Unable to complete local Companion probe', file=sys.stderr)
        raise SystemExit(1) from None


if __name__ == '__main__':
    main()
