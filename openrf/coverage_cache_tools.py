"""Inspect, prewarm or trim disposable FCC map overview caches; never edit source packs."""
import argparse
from pathlib import Path
from . import coverage_overview as ov
from .fcc_coverage import pack_metadata
from .coverage_downloads import NAMES


def folders(root):
    root=Path(root)
    if not root.is_dir(): raise ValueError('Coverage storage unavailable')
    return [root/'.overview-v1',root/'compact-v2'/'.overview-v1']


def status(root):
    return [(p,len(entries),sum(size for _,size,_ in entries)) for p in folders(root) for entries in [ov.cache_entries(p)]]


def warm(root, states, factors, progress=print):
    root=Path(root)
    if not root.is_dir(): raise ValueError('Coverage storage unavailable')
    if not states or any(s not in NAMES for s in states) or not factors or any(f not in (1,2,4,8,16,32,64,128) for f in factors): raise ValueError('Choose states and power-of-two scales')
    metadata=pack_metadata(root); seen=set()
    for layer in metadata.values():
        if layer['pack'].removeprefix('FCC state ') not in states: continue
        path=root/layer['fcc_file']
        key=(path,layer['carrier'],layer['technology'],layer['environment'])
        if key in seen: continue
        seen.add(key)
        for factor in factors:
            cells=ov._scaled_cells(path,layer,factor)
            progress(f'{path.name} | {layer["carrier"]} | {layer["technology"]} | {layer["environment"]} | scale {factor}: {len(cells):,} cells')
    return len(seen)


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('command',choices=['status','warm','trim']);p.add_argument('--folder',type=Path,required=True);p.add_argument('--state',action='append',choices=NAMES);p.add_argument('--factor',type=int,action='append',choices=[1,2,4,8,16,32,64,128]);p.add_argument('--mib',type=int,help='Trim target per cache directory; 0 clears derived entries only')
    a=p.parse_args()
    try:
        if a.command=='warm':
            if not a.state: p.error('warm requires at least one --state')
            if not ov.disk_budget(): p.error('warm requires a nonzero disk cache budget')
            print(f'{warm(a.folder,a.state,a.factor or [8,32])} profiles processed')
        elif a.command=='trim':
            if a.mib is None or not 0<=a.mib<=4096: p.error('trim requires --mib 0–4096')
            for path in folders(a.folder): ov.trim_cache(path,a.mib*1024*1024)
        for path,count,size in status(a.folder): print(f'{path}: {count} derived files, {size:,} bytes')
    except (OSError,ValueError) as exc: p.exit(1,f'Coverage cache: {exc}\n')

if __name__=='__main__': main()
