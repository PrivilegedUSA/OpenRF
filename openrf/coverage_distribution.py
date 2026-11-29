"""Prepare local immutable FCC coverage distribution objects; explicit release approval required."""
from __future__ import annotations
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import tempfile
import subprocess
import re
import shlex
from urllib.request import Request, build_opener
from . import coverage_compact as compact
from . import coverage_downloads as downloads
from .coverage_nationwide import digest, write_json
from .coverage_transfer import base_url, NoRedirect, transport_ready
from .fcc_coverage import SOURCE
from . import coverage_signing as signing

DRAFT = 'distribution-draft.json'
PUBLISHED = 'catalog.json'
ATTRIBUTION = 'FCC National Broadband Map / Broadband Data Collection; provider-modeled coverage, not measured reception. Processed by OpenRF; not FCC endorsed.'
SOURCE_URL = 'https://broadbandmap.fcc.gov/'


def prepare(folder, output, states, progress=print):
    """Read active immutable packs only; never change source files or compiler journals."""
    folder, output = Path(folder).resolve(), Path(output).resolve()
    if output == folder or folder in output.parents or output in folder.parents:
        raise ValueError('Choose a separate distribution directory')
    if not folder.is_dir(): raise ValueError('Coverage folder unavailable')
    if not states or len(set(states))!=len(states) or any(s not in downloads.NAMES for s in states):
        raise ValueError('Select valid unique states')
    output.mkdir(parents=True, exist_ok=True)
    rows=[]
    for state in states:
        active=compact.active_pack(folder,state,compact.originals(folder,state))
        if not active:
            progress(f'{state}: no active pack; skipped'); continue
        path, meta=active
        if meta['source']!=SOURCE or not downloads.iso(meta['vintage']): raise ValueError('Expected FCC coverage provenance')
        # Require standalone activation, not a compact snapshot still depending on originals.
        marker=json.loads(path.with_suffix('.active').read_text())
        if not isinstance(marker,dict) or marker.get('mode')!='standalone':
            progress(f'{state}: not standalone; skipped'); continue
        stamp=compact.stamp(path)
        with compact.open_pack(path) as db:
            if db.execute('PRAGMA quick_check').fetchall()!=[('ok',)]: raise ValueError('Source SQLite integrity check failed')
        progress(f'{state}: compressing {stamp[1]:,} bytes…')
        h=hashlib.sha256(); count=0
        with tempfile.NamedTemporaryFile(dir=output,prefix='.packing-',delete=False) as tmp:
            temp=Path(tmp.name)
        try:
            with path.open('rb') as src, temp.open('wb') as dst:
                with gzip.GzipFile(filename='',mode='wb',fileobj=dst,mtime=0,compresslevel=6) as gz:
                    for block in iter(lambda:src.read(1024*1024),b''):
                        h.update(block); count+=len(block); gz.write(block)
                dst.flush(); os.fsync(dst.fileno())
            if count!=stamp[1] or compact.stamp(path)!=stamp or compact.active_pack(folder,state,compact.originals(folder,state)) is None:
                raise ValueError('Source pack changed during packaging')
            wire=digest(temp); size=temp.stat().st_size
            name=path.name+'.gz'; target=output/'objects'/wire/name
            target.parent.mkdir(parents=True,exist_ok=True)
            if target.exists():
                if target.stat().st_size!=size or digest(target)!=wire: raise ValueError('Existing immutable object is corrupt')
            else: os.link(temp,target)
            rows.append(dict(state=state,file=path.name,bytes=count,sha256=h.hexdigest(),filing=meta['filing'],vintage=meta['vintage'],profiles=[{k:p[k] for k in ('carrier','technology','environment','count')} for p in meta['layers']],compression='gzip',download_bytes=size,download_sha256=wire))
            progress(f'{state}: {size:,} download bytes / {count:,} installed bytes')
        finally: temp.unlink(missing_ok=True)
    if not rows: raise ValueError('No eligible standalone coverage packs')
    data=dict(format='openrf-coverage-distribution-draft',version=1,attribution=ATTRIBUTION,source_url=SOURCE_URL,packs=rows,publication='Local staging only; redistribution approval required')
    write_json(output/DRAFT,data)
    return data


def approve(output, rights_confirmed=False):
    """Create public catalog locally only after operator confirms redistribution rights."""
    if not rights_confirmed: raise ValueError('Redistribution rights must be confirmed before publication')
    output=Path(output)
    fmt, rows=downloads.catalog(output/DRAFT)
    if fmt!='openrf-coverage-distribution-draft': raise ValueError('Expected local draft')
    data=json.loads((output/DRAFT).read_text())
    for state, row in rows.items():
        if row['compression']!='gzip' or not transport_ready(row): raise ValueError('Expected compressed object')
        path=output/'objects'/row['download_sha256']/f'fcc-{state}-shared.sqlite3.gz'
        if path.stat().st_size!=row['download_bytes'] or digest(path)!=row['download_sha256']: raise ValueError('Missing or corrupt distribution object')
    data.update(format='openrf-coverage-distribution',publication='Operator-approved distribution')
    write_json(output/PUBLISHED,data)
    return data


def upload(output, account, bucket, profile, prefix='coverage', execute=False, runner=subprocess.run):
    """Upload only approved catalog objects, then the catalog; dry run by default."""
    if not re.fullmatch(r'[a-fA-F0-9]{32}',account) or not re.fullmatch(r'[a-z0-9][a-z0-9-]{1,61}[a-z0-9]',bucket) or not re.fullmatch(r'[A-Za-z0-9_-]+',profile) or not re.fullmatch(r'[A-Za-z0-9_-]+(?:/[A-Za-z0-9_-]+)*',prefix):
        raise ValueError('Invalid R2 account, bucket, profile or object prefix')
    output=Path(output); catalog_path=output/PUBLISHED
    data, verified=signing.read(catalog_path)
    fmt, rows=downloads.parse_catalog(data)
    if fmt!='openrf-coverage-distribution' or not rows: raise ValueError('No approved catalog')
    if data.get('publication')!='Operator-approved distribution': raise ValueError('Expected approved distribution catalog')
    common=['aws','--profile',profile,'--region','auto','--endpoint-url',f'https://{account}.r2.cloudflarestorage.com','s3','cp']
    commands=[]
    for state,row in rows.items():
        if row['compression']!='gzip' or not transport_ready(row): raise ValueError('Invalid approved transport')
        key=f'objects/{row["download_sha256"]}/fcc-{state}-shared.sqlite3.gz'; path=output/key
        if path.stat().st_size!=row['download_bytes'] or digest(path)!=row['download_sha256']: raise ValueError('Missing or corrupt upload object')
        commands.append(common+[str(path),f's3://{bucket}/{prefix}/{key}','--content-type','application/gzip','--cache-control','public, max-age=31536000, immutable','--only-show-errors'])
    commands.append(common+[str(catalog_path),f's3://{bucket}/{prefix}/catalog.json','--content-type','application/json','--cache-control','no-cache','--only-show-errors'])
    for command in commands:
        print(shlex.join(command),flush=True)
        if execute: runner(command,check=True)
    return commands


def fetch_catalog(base, output, opener=None):
    """Explicit operator action; fetch only from chosen HTTPS origin, no redirects."""
    base=base_url(base)
    if not base: raise ValueError('Expected a trusted HTTPS catalog base URL')
    open_request=opener or build_opener(NoRedirect()).open
    with open_request(Request(base+'/catalog.json',headers={'Accept-Encoding':'identity','User-Agent':'OpenRF/0.2.249'}),timeout=15) as res:
        if res.status!=200 or res.headers.get('Content-Encoding','identity').lower()!='identity': raise ValueError('Unexpected catalog response')
        raw=res.read(8*1024*1024+1)
    if len(raw)>8*1024*1024: raise ValueError('Catalog exceeds size limit')
    output=Path(output); output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=output.parent,delete=False) as tmp:
        tmp.write(raw); temp=Path(tmp.name)
    try:
        fmt,rows=downloads.catalog(temp)
        if fmt!='openrf-coverage-distribution' or not rows or not all(transport_ready(r) for r in rows.values()): raise ValueError('Not a published downloadable catalog')
        os.replace(temp,output)
    finally: temp.unlink(missing_ok=True)
    return len(rows)


def sign_catalog(output, private_key, public_key):
    path=Path(output)/PUBLISHED
    with path.open('rb') as f: raw=f.read(signing.MAX_BYTES+1)
    if len(raw)>signing.MAX_BYTES: raise ValueError('Catalog exceeds size limit')
    downloads.parse_catalog(json.loads(raw))
    envelope=signing.sign(raw,private_key)
    signing.decode(json.dumps(envelope).encode(),public_key)
    write_json(path,envelope)


def audit(base, catalog_path, full=False, opener=None, progress=print):
    """Probe the exact public immutable URLs; optional full wire digest verification."""
    base=base_url(base)
    if not base: raise ValueError('Expected HTTPS distribution base')
    fmt,rows=downloads.catalog(catalog_path)
    if fmt!='openrf-coverage-distribution' or not rows: raise ValueError('Expected published catalog')
    request=opener or build_opener(NoRedirect()).open
    for state,row in rows.items():
        if not transport_ready(row): raise ValueError('Missing transport metadata')
        compressed=row['compression']=='gzip'
        wire=row['download_sha256'] if compressed else row['sha256']
        total=row['download_bytes']; suffix='.gz' if compressed else ''
        url=f'{base}/objects/{wire}/fcc-{state}-shared.sqlite3{suffix}'
        # Verify first and last byte requests, including total size and exact range.
        for offset in sorted({0,total-1}):
            with request(Request(url,headers={'Range':f'bytes={offset}-{offset}','Accept-Encoding':'identity'}),timeout=30) as res:
                if (res.status!=206 or res.headers.get('Content-Encoding','identity').lower()!='identity'
                    or res.headers.get('Content-Range')!=f'bytes {offset}-{offset}/{total}' or len(res.read(2))!=1):
                    raise ValueError(f'{state}: range or size check failed')
        if full:
            h=hashlib.sha256(); count=0
            with request(Request(url,headers={'Accept-Encoding':'identity'}),timeout=30) as res:
                if res.status!=200 or res.headers.get('Content-Encoding','identity').lower()!='identity': raise ValueError('Unexpected object response')
                for block in iter(lambda:res.read(1024*1024),b''):
                    count+=len(block)
                    if count>total: raise ValueError('Object exceeds declared size')
                    h.update(block)
            if count!=total or h.hexdigest()!=wire: raise ValueError(f'{state}: wire checksum failed')
        progress(f'{state}: ranges and size verified'+('; full wire hash verified' if full else ' (not a full checksum)'))
    return len(rows)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='command',required=True)
    build=sub.add_parser('prepare'); build.add_argument('--folder',type=Path,required=True); build.add_argument('--output',type=Path,required=True); build.add_argument('--state',action='append',choices=downloads.NAMES)
    release=sub.add_parser('approve'); release.add_argument('--output',type=Path,required=True); release.add_argument('--rights-confirmed',action='store_true')
    push=sub.add_parser('upload'); push.add_argument('--output',type=Path,required=True); push.add_argument('--account',required=True); push.add_argument('--bucket',required=True); push.add_argument('--profile',required=True); push.add_argument('--prefix',default='coverage'); push.add_argument('--execute',action='store_true')
    fetch=sub.add_parser('fetch-catalog'); fetch.add_argument('--base-url',required=True); fetch.add_argument('--output',type=Path,required=True)
    sig=sub.add_parser('sign'); sig.add_argument('--output',type=Path,required=True); sig.add_argument('--private-key',type=Path,required=True); sig.add_argument('--public-key',type=Path,required=True)
    check=sub.add_parser('audit'); check.add_argument('--base-url',required=True); check.add_argument('--catalog',type=Path,required=True); check.add_argument('--full',action='store_true')
    args=p.parse_args(argv)
    try:
        if args.command=='prepare':
            result=prepare(args.folder,args.output,args.state or list(downloads.NAMES)); print(f'{len(result["packs"])} packs staged locally; {args.output/DRAFT}')
        elif args.command=='approve':
            result=approve(args.output,args.rights_confirmed); print(f'{len(result["packs"])} packs approved locally; upload objects before catalog; {args.output/PUBLISHED}')
        elif args.command=='upload':
            upload(args.output,args.account,args.bucket,args.profile,args.prefix,args.execute)
            print('Upload complete' if args.execute else 'Dry run only; add --execute to upload')
        elif args.command=='sign':
            sign_catalog(args.output,args.private_key,args.public_key); print('Signed approved catalog locally')
        elif args.command=='audit':
            print(f'{audit(args.base_url,args.catalog,args.full)} public objects checked')
        else: print(f'{fetch_catalog(args.base_url,args.output)} catalog packs saved')
    except (OSError,ValueError,TypeError,KeyError,subprocess.CalledProcessError) as exc: p.exit(1,f'Coverage distribution: {exc}\n')

if __name__=='__main__': main()
