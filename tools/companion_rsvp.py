#!/usr/bin/env python3
"""Explicit reference RSVP prepare, one submit, receipt lookup, status and clear."""
import argparse
import json
from pathlib import Path
import sys

from companion_probe import read_profile, secret
from openrf import companion_rsvp as rsvp
from openrf.companion_trust import CompanionClient, CompanionError


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['prepare','submit','lookup','status','clear'])
    parser.add_argument('--intent-dir',required=True,type=Path,help='Dedicated private Linux directory')
    parser.add_argument('--profile',type=Path)
    parser.add_argument('--fingerprint',help='Independently verified SHA-256 fingerprint')
    parser.add_argument('--participant',help='Verified participant ID')
    parser.add_argument('--event',help='Selected group event ID, prepare only')
    parser.add_argument('--choice',choices=['going','maybe','declined','withdraw'])
    parser.add_argument('--confirm-retention',action='store_true')
    parser.add_argument('--confirm-send',action='store_true')
    parser.add_argument('--confirm-clear',action='store_true')
    parser.add_argument('--discover',action='store_true',help='Explicit remembered-base reconnect for online actions')
    args = parser.parse_args()
    if args.action!='clear' and not all((args.profile,args.fingerprint,args.participant)):
        parser.error('profile, fingerprint and participant are required')
    if args.action=='prepare':
        if not all((args.event,args.choice,args.confirm_retention)):
            parser.error('prepare requires event, choice and --confirm-retention')
    elif args.event or args.choice or args.confirm_retention:
        parser.error('event, choice and retention confirmation are prepare-only')
    if args.confirm_send!=(args.action=='submit'):
        parser.error('--confirm-send is required for submit and disallowed otherwise')
    if args.confirm_clear!=(args.action=='clear'):
        parser.error('--confirm-clear is required for clear and disallowed otherwise')
    if args.discover and args.action in ('status','clear'):
        parser.error('Offline status and clear never use discovery')
    try:
        if args.action=='clear':
            rsvp.clear(args.intent_dir,confirm=True)
            result = {'state':'CLEARED locally; a possible server commit was not undone'}
        else:
            client = CompanionClient(read_profile(args.profile),args.fingerprint)
            if args.action=='status':
                result = rsvp.status(args.intent_dir,client,args.participant)
            else:
                if args.discover:
                    client = client.reconnect()
                else:
                    client.verify()
                key = secret('Participant key: ')
                if args.action=='prepare':
                    result = rsvp.prepare(args.intent_dir,client,key,args.participant,args.event,args.choice,consent=True)
                elif args.action=='submit':
                    result = rsvp.submit(args.intent_dir,client,key,args.participant,confirm=True)
                else:
                    result = rsvp.lookup(args.intent_dir,client,key,args.participant)
        print(json.dumps(result,indent=2,ensure_ascii=True))
    except (OSError,CompanionError,KeyboardInterrupt) as exc:
        print(str(exc) if isinstance(exc,CompanionError) else 'Unable to complete private RSVP operation',file=sys.stderr)
        raise SystemExit(1) from None


if __name__=='__main__':
    main()
