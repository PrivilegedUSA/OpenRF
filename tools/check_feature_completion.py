#!/usr/bin/env python3
"""Validate and render the planning register. No services or hardware are invoked."""
from __future__ import annotations
import argparse
from collections import Counter
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
STATUSES = {
    'core': 'Usable bounded core; acceptance open',
    'partial': 'Partial; essential software work or validation open',
    'blocked': 'Hardware/provider-dependent; software gates also open',
    'missing': 'Requested integration not implemented',
    'deferred': 'Explicitly deferred optional work',
}
BATCHES = {
    'A': 'Module maturity audit and completion register (v0.3.165)',
    'B': 'Owner trust bootstrap, recovery and persistent authentication protections (initial v0.3.166; acceptance open)',
    'C': 'Isolated guest service, identities, permissions and pairing foundation (C1 v0.3.167; C2 security v0.3.168; C3 recovery v0.3.169; acceptance open)',
    'D': 'Backup/recovery, Vault and verified update trust boundaries (D1 isolated rehearsal v0.3.170; D2 guarded main restore v0.3.171; D3 Vault recovery checks v0.3.172; D4 pinned update trust v0.3.173; acceptance open)',
    'E': 'Community feed, profiles, comments, reactions, direct messages and moderation (E1 text feed v0.3.174; E2 comments/reactions/editing v0.3.175; E3 direct messaging/blocking/reporting v0.3.176; E4 owner workspace/export/retention v0.3.177; acceptance open)',
    'F': 'Community media, polls, slideshows and existing games integration (F1 photos v0.3.178; F2 shared albums v0.3.179; F3 polls v0.3.180; acceptance open)',
    'G': 'Group events, hikes, RSVP, route sharing and check-ins (G1 events v0.3.183; G2 shared trail snapshots v0.3.184; G3 voluntary check-ins v0.3.185; acceptance open)',
    'H': 'Mobile browser, PWA evaluated/not selected, versioned guest API; Android/iOS companion development (H1 responsive portal and capability discovery v0.3.190; H2 public trust profiles and reference client v0.3.191; H3 opt-in remembered-base discovery and architecture v0.3.192; H4 opt-in offline event snapshot v0.3.193; H5 opt-in offline shared geometry and idempotency design v0.3.194; H6 explicit atomic RSVP receipts v0.3.195; H7 Flutter source foundation and shared guest contract v0.3.196; H8A base participant management v0.3.198, H8B saved HTTPS ports v0.3.199 and Companion v0.1.2 diagnostics, H8C QR enrollment and saved communities v0.3.200 and Companion v0.1.3, Samsung preview partially verified, both-phone trust gate open; acceptance open)',
    'I': 'Team consent/location, local calling and rooms',
    'J': 'Reliable peer and mesh exchange, Pocket interoperability',
    'K': 'Calendar, inventory, trip reminders and emergency notification integration',
    'L': 'Offline media/audio, NOAA, weather, survival library, speech/translation',
    'M': 'Ham study, logbook, Winlink/Pat integration',
    'N': 'Hardware-facing adapters and safe simulated acceptance',
    'O': 'Vehicle diagnostics and animal tracking completion',
    'P': 'Offline maps, route data, reference imports and navigation acceptance',
    'Q': 'RF, wireless, propagation, observations and exports',
    'R': 'Remaining standalone tools, browser, diagnostics and platform usability',
    'S': 'Reconcile acceptance and explicitly deferred scope before Phase 20',
}


def validate(root: Path, data: dict) -> list[dict]:
    if not re.fullmatch(r'\d+\.\d+\.\d+', data['baseline']):
        raise ValueError('Invalid audit baseline')
    rows = data['records']
    ids = set(); phases = set(); pages = set(); routes = set(); batches = set()
    for row in rows:
        if not re.fullmatch(r'F\d{2,}', row['id']) or row['id'] in ids:
            raise ValueError('Missing or duplicate requirement group ID')
        ids.add(row['id'])
        if row['status'] not in STATUSES or row['batch'] not in BATCHES or row['batch'] == 'A':
            raise ValueError(f"Unknown status or completion batch: {row['id']}")
        batches.add(row['batch'])
        if not all(isinstance(row[k], str) and row[k].strip() for k in ('title','observed','acceptance','phase')) or not row['sources']:
            raise ValueError(f"Missing audit evidence or acceptance gate: {row['id']}")
        for source in row['sources']:
            p = Path(source)
            if p.is_absolute() or '..' in p.parts or not (root / p).is_file() or not (root / p).resolve().is_relative_to(root.resolve()):
                raise ValueError(f'Missing or unsafe evidence path: {source}')
        phases.update(s.strip() for s in row['phase'].split(','))
        pages.update(row['pages']); routes.update(row['routes'])
    expected_phases = {str(i) for i in range(20)} | {'Security','Community'}
    expected_pages = {p.stem.removeprefix('page-') for p in (root/'tools/frontend_html').glob('page-*.html')}
    expected_routes = {p.stem for p in (root/'openrf/routes').glob('*.py') if p.stem != '__init__'}
    for name, actual, expected in [('phase',phases,expected_phases),('page',pages,expected_pages),('route group',routes,expected_routes),('batch',batches,set(BATCHES)-{'A'})]:
        if actual != expected:
            raise ValueError(f'{name} coverage drift: missing {sorted(expected-actual)}; unexpected {sorted(actual-expected)}')
    return rows


def render(data: dict, rows: list[dict]) -> str:
    counts = Counter(r['status'] for r in rows)
    lines = ['# Module maturity audit and completion register', '',
             f"Baseline v{data['baseline']}; initial audit delivered in v0.3.165. This is a source-and-documentation triage of requirement groups, not an independent line-by-line audit, test-coverage report or operational certification.", '',
             'The register covers every Phase 0–19, Device Security and Community, all current page fragments and all private route handler groups. Representative code paths and existing acceptance documents underpin the classifications. The grouping is not a count of individual features or completed requirements. No acceptance gate below is claimed passed by this audit. Earlier release results remain historical; full behavior must be verified in the assigned batch.', '',
             '| Classification | Requirement groups |', '|---|---:|']
    lines += [f'| {label} | {counts[status]} |' for status,label in STATUSES.items()]
    lines += ['', '## Proposed completion sequence', '', 'The sequence is a dependency-based planning decision, not a fixed patch count. Each batch can be subdivided into one cumulative release per subphase. B and C establish the authorization foundation before E–I share data; D protects recovery before durable data expansion. H starts browser-first and uses the approved same-repository independently versioned Companion project and separate CI. No group is accepted without concrete evidence or explicit owner disposition. Phase 20 and 21 stay unchanged.', '', '| Batch | Scope | Groups |', '|---|---|---|']
    for batch,title in BATCHES.items():
        groups=', '.join(r['id'] for r in rows if r['batch']==batch) or 'Audit'
        lines.append(f'| {batch} | {title} | {groups} |')
    lines += ['', '## Requirement groups and acceptance gates', '', 'Each entry records present source scope, remaining essential behavior and planned verification. Hardware-dependent status does not excuse software tests. All gates remain open unless explicitly deferred; no new owner acceptance is assumed.', '']
    for r in rows:
        links=', '.join(f'[{Path(p).name}](../{p})' for p in r['sources'])
        lines += [f"### {r['id']} — {r['title']}", '', f"Phase(s): {r['phase']} · Batch {r['batch']} · {STATUSES[r['status']]}", '', f"- **Observed:** {r['observed']}", f"- **Acceptance / disposition:** {r['acceptance']}", f'- **Source anchors:** {links}', '']
    lines += ['## Evidence and gate policy', '',
              'For each completion patch, update the corresponding group with the narrower implemented behavior and actual release-test evidence, record unresolved gates individually, and retain the baseline audit history. Do not infer operational acceptance from this register, a file name, or a passing unit test. Check privacy, storage migration, offline startup, failure/recovery and resource limits for every changed workflow. Real native hardware, providers, Windows installer and independent review are separate acceptance gates.', '',
              'Reference registers: [foundation acceptance](PHASE_0P_ACCEPTANCE.md), [prior maturity assessment](RECENT_FEATURE_MATURITY.md), [expansion roadmap](../ROADMAP.md), [device security](DEVICE_SECURITY_PLAN.md), [API inventory](API_ROUTES.md), [vehicle hardware](VEHICLE_HARDWARE_ACCEPTANCE.md), [animal tracking acceptance](ANIMAL_TRACKING_ACCEPTANCE.md), [ham hardware](HAM_HARDWARE_VALIDATION.md), [survival library validation](SURVIVAL_LIBRARY_VALIDATION.md), [completion plan](FEATURE_COMPLETION_PLAN.md).', '',
              'Canonical planning data: [FEATURE_COMPLETION_REGISTER.json](FEATURE_COMPLETION_REGISTER.json). Run `python3 tools/check_feature_completion.py` to detect missing source anchors or drift in the page/route/phase coverage; use `--write` after reviewed register edits. The checker does not execute the features or validate their behavioral claims.', '']
    return '\n'.join(lines)


def check(root: Path = ROOT, *, write: bool = False) -> tuple[int,int,int]:
    data=json.loads((root/'docs/FEATURE_COMPLETION_REGISTER.json').read_text('utf-8'))
    rows=validate(root,data)
    text=render(data,rows)
    target=root/'docs/FEATURE_COMPLETION_AUDIT.md'
    if write:
        target.write_text(text,encoding='utf-8')
    if target.read_text('utf-8') != text:
        raise ValueError('Generated audit is stale; review register and run --write')
    return len(rows),len({p for r in rows for p in r['pages']}),len({p for r in rows for p in r['routes']})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    args=parser.parse_args()
    groups,pages,routes=check(write=args.write)
    print(f'PASS: {groups} requirement groups, {pages} workspace fragments, {routes} private route groups; planning evidence only')

if __name__=='__main__':
    main()
