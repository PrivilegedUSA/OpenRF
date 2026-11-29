"""Coverage inventory and trusted local distribution catalog parsing."""
from __future__ import annotations
import json
import os
import re
import shutil
import sqlite3
from datetime import date
from pathlib import Path
from . import coverage_compact as compact
from .coverage_nationwide import STATES

# US Census regions; DC is in the South. Keep the FIPS IDs used by the compiler.
REGIONS = {
    'Northeast': '09 23 25 33 44 50 34 36 42',
    'Midwest': '17 18 26 39 55 19 20 27 29 31 38 46',
    'South': '10 11 12 13 24 37 45 51 54 01 21 28 47 05 22 40 48',
    'West': '04 08 16 30 32 35 49 56 02 06 15 41 53',
}
NAMES = ('Alabama|Alaska|Arizona|Arkansas|California|Colorado|Connecticut|Delaware|Washington, DC|Florida|Georgia|Hawaii|Idaho|Illinois|Indiana|Iowa|Kansas|Kentucky|Louisiana|Maine|Maryland|Massachusetts|Michigan|Minnesota|Mississippi|Missouri|Montana|Nebraska|Nevada|New Hampshire|New Jersey|New Mexico|New York|North Carolina|North Dakota|Ohio|Oklahoma|Oregon|Pennsylvania|Rhode Island|South Carolina|South Dakota|Tennessee|Texas|Utah|Vermont|Virginia|Washington|West Virginia|Wisconsin|Wyoming').split('|')
NAMES = dict(zip(STATES, NAMES, strict=True))
STATE_REGION = {state: region for region, states in REGIONS.items() for state in states.split()}
assert set(STATE_REGION) == set(STATES)


def iso(value):
    try:
        return value if isinstance(value, str) and date.fromisoformat(value).isoformat() == value else None
    except ValueError:
        return None


def catalog(path, public_key=None):
    """Read atomic compiler draft or a future locally provisioned published catalog.

    A catalog is informational only: no supplied URL or pathname is ever opened.
    """
    from .coverage_signing import read
    data, _ = read(path, public_key)
    return parse_catalog(data)


def parse_catalog(data):
    if not isinstance(data, dict) or data.get('version') != 1 or data.get('format') not in ('openrf-coverage-distribution-draft', 'openrf-coverage-distribution') or not isinstance(data.get('packs'), list):
        raise ValueError('Invalid coverage distribution catalog')
    result = {}
    for row in data['packs']:
        if not isinstance(row, dict): raise ValueError('Invalid coverage catalog entry')
        state = row.get('state')
        if not isinstance(state,str) or state not in NAMES or state in result or row.get('file') != f'fcc-{state}-shared.sqlite3' or type(row.get('bytes')) is not int or row['bytes'] <= 0 or not isinstance(row.get('sha256'),str) or not re.fullmatch('[a-fA-F0-9]{64}', row['sha256']) or not iso(row.get('vintage')):
            raise ValueError('Invalid or duplicate state catalog entry')
        profiles = row.get('profiles')
        if not isinstance(profiles,list) or not profiles or not all(isinstance(p,dict) and isinstance(p.get('carrier'),str) for p in profiles):
            raise ValueError('Invalid catalog profiles')
        # Download sizes are known only for an explicitly described transport artifact.
        transport = row.get('download_bytes')
        if type(transport) is not int or transport <= 0: transport = None
        compression = row.get('compression', 'none')
        transfer_hash = row.get('download_sha256')
        if compression not in ('none', 'gzip') or (compression == 'gzip' and (not transport or not isinstance(transfer_hash,str) or not re.fullmatch('[a-fA-F0-9]{64}',transfer_hash))):
            raise ValueError('Invalid compressed catalog entry')
        if compression == 'none' and transfer_hash is not None and (not isinstance(transfer_hash,str) or transfer_hash.lower()!=row['sha256'].lower()):
            raise ValueError('Invalid raw transport checksum')
        result[state] = dict(compression=compression, download_sha256=transfer_hash.lower() if transfer_hash else None, bytes=row['bytes'], download_bytes=transport, vintage=row['vintage'], filing=str(row.get('filing','')), carriers=sorted({p['carrier'] for p in profiles}), sha256=row['sha256'].lower())
    return data['format'], result


def inventory(folder, manifest_path=None):
    folder = Path(folder)
    # Resolve the existing coverage symlink so the adjacent compiler workspace is
    # discoverable on external storage. No recursive scans or full DB hashing.
    root = folder.resolve()
    configured = manifest_path or os.environ.get('OPENRF_COVERAGE_CATALOG')
    candidates = [Path(configured)] if configured else [root/'distribution-manifest.json', root.parent/'fcc-nationwide'/'distribution-manifest.json']
    source, available, error, verified = 'none', {}, None, False
    for candidate in candidates:
        try:
            from .coverage_signing import read
            raw, signed = read(candidate)
            source, available = parse_catalog(raw)
            verified = signed
            break
        except FileNotFoundError:
            continue
        except (OSError, ValueError, TypeError, KeyError) as exc:
            error = 'Coverage catalog could not be read or validated.'
            break
    from .coverage_manage import maintenance_blocker, recovery_dir
    from .coverage_transfer import base_url, transport_ready
    blocker = maintenance_blocker(folder)
    published = source == 'openrf-coverage-distribution' and bool(base_url(os.environ.get('OPENRF_COVERAGE_BASE_URL')))
    rows = []
    for state in STATES:
        target = compact.compact_target(folder,state)
        originals = compact.originals(folder,state)
        active = compact.active_pack(folder,state,originals)
        try: size = target.stat().st_size
        except FileNotFoundError: size = None
        original_bytes = 0
        for p in originals:
            try: original_bytes += p.stat().st_size
            except FileNotFoundError: pass
        meta = active[1] if active else None
        offer = available.get(state)
        status = 'active' if meta else 'inactive' if size is not None else 'originals' if originals else 'missing'
        # Revision comparison is advisory, not a digest verification or a claim
        # that profiles are identical. Different coverage products can share dates.
        update = None
        if meta and offer:
            if iso(meta['vintage']) and offer['vintage'] > meta['vintage']: update = 'newer_revision'
            elif offer['vintage'] == meta['vintage']: update = 'same_revision'
            else: update = 'older_or_unknown'
        recovery = recovery_dir(folder,state).exists()
        if recovery: status = 'review'
        standalone = False
        if meta and not originals and not recovery and not target.is_symlink() and not target.with_suffix('.active').is_symlink():
            try:
                marker = json.loads(target.with_suffix('.active').read_text())
                standalone = isinstance(marker,dict) and marker.get('mode') == 'standalone'
            except (OSError,ValueError): pass
        can_remove = standalone and not blocker
        can_update = bool(can_remove and published and update == 'newer_revision' and transport_ready(offer))
        rows.append(dict(state=state,name=NAMES[state],region=STATE_REGION[state],status=status,
                         bytes=size,original_bytes=original_bytes,vintage=meta['vintage'] if meta else None,
                         carriers=sorted({p['carrier'] for p in meta['layers']}) if meta else [],offer=offer,update=update,
                         can_remove=can_remove,can_update=can_update,recovery=recovery))
    # disk_usage must use an existing parent, not create anything during a scan.
    disk = root
    while not disk.exists() and disk != disk.parent: disk = disk.parent
    disconnected=folder.is_symlink() and not folder.exists()
    free = 0 if disconnected else shutil.disk_usage(disk).free
    enabled = not disconnected and source == 'openrf-coverage-distribution' and bool(base_url(os.environ.get('OPENRF_COVERAGE_BASE_URL'))) and any(transport_ready(o) for o in available.values())
    return dict(states=rows,regions=list(REGIONS),catalog=source,catalog_error=error,catalog_signature_verified=verified,free_bytes=free,storage_disconnected=disconnected,downloads_enabled=enabled,maintenance_blocker=blocker)
