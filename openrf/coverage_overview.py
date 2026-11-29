"""Bounded multiscale display of FCC coverage reports from existing offline packs.

Overview squares count reported H3 cells whose polygon bounding-box centers fall
inside a grid cell. They do not assert coverage throughout that square or a
coverage probability. Detailed geometry remains authoritative at local scales.
Derived caches are disposable, source-fingerprinted and atomically published.
"""
from collections import defaultdict, OrderedDict
import hashlib
import json
import math
import os
import re
from pathlib import Path
import sqlite3
import tempfile
import threading

from .fcc_coverage import open_pack

BASE = 32  # cells per degree; grid is anchored at (-180, -90)
MAX_CELLS = 9000
_LOCK = threading.Lock()
# Bound RAM use by cell count as well as entry count (especially on a Pi).
_MEMORY = OrderedDict()
_MEMORY_MAX_CELLS = 100_000
_MEMORY_MAX_ENTRIES = 32
_MEMORY_CELLS = 0


def _remember(key, cells):
    global _MEMORY_CELLS
    if key in _MEMORY:
        _MEMORY_CELLS -= len(_MEMORY.pop(key))
    if len(cells) > _MEMORY_MAX_CELLS:
        return cells
    _MEMORY[key] = cells
    _MEMORY_CELLS += len(cells)
    while _MEMORY_CELLS > _MEMORY_MAX_CELLS or len(_MEMORY) > _MEMORY_MAX_ENTRIES:
        _, old = _MEMORY.popitem(last=False)
        _MEMORY_CELLS -= len(old)
    return cells


def wide_view(bounds):
    w,s,e,n=bounds
    return max((e-w) if e>=w else (e-w+360),n-s)>3


def _fingerprint(path):
    st=path.stat()
    return [st.st_size,st.st_mtime_ns,st.st_ino,st.st_dev,st.st_ctime_ns]


# Only manage our own derived JSON entries, never source databases, staging or keys.
_ENTRY = re.compile(r'[0-9a-f]{24}\.json')
_MAX_ENTRY_BYTES = 64 * 1024 * 1024


def disk_budget():
    try: return max(0,min(4096,int(os.environ.get('OPENRF_COVERAGE_CACHE_MIB','256'))))*1024*1024
    except ValueError: return 256*1024*1024


def cache_entries(folder):
    if folder.is_symlink() or not folder.is_dir(): return []
    result=[]
    for path in folder.iterdir():
        try:
            if _ENTRY.fullmatch(path.name) and not path.is_symlink() and path.is_file():
                st=path.stat(); result.append((st.st_mtime_ns,st.st_size,path))
        except OSError: pass
    return sorted(result)


def trim_cache(folder, budget, protected=None):
    entries=cache_entries(folder); total=sum(size for _,size,_ in entries)
    for _,size,path in entries:
        if total<=budget: break
        if path==protected: continue
        try: path.unlink(); total-=size
        except OSError: pass
    return total


def _load_cells(cache, stamp, key, factor):
    try:
        if not disk_budget() or cache.is_symlink() or cache.parent.is_symlink() or cache.stat().st_size>min(_MAX_ENTRY_BYTES,disk_budget()): return None
        with cache.open('rb') as f: raw=f.read(min(_MAX_ENTRY_BYTES,disk_budget())+1)
        if len(raw)>min(_MAX_ENTRY_BYTES,disk_budget()): return None
        saved=json.loads(raw)
        if saved['source']!=stamp or saved['profile']!=key or saved.get('factor',1)!=factor: return None
        cells=saved['cells']
        if not isinstance(cells,list) or not all(isinstance(row,list) and len(row)==3 and all(type(v) is int for v in row) and 0<=row[0]<(360*BASE+factor-1)//factor and 0<=row[1]<(180*BASE+factor-1)//factor and row[2]>0 for row in cells): return None
        return cells
    except (OSError,ValueError,KeyError,TypeError): return None


def _save_cells(cache, stamp, key, factor, cells):
    budget=disk_budget(); folder=cache.parent; tmp=None
    if not budget or folder.is_symlink(): return
    try:
        folder.mkdir(exist_ok=True)
        with tempfile.NamedTemporaryFile(mode='w',dir=folder,prefix='.build-',delete=False) as out:
            tmp=Path(out.name)
            json.dump({'source':stamp,'profile':key,'factor':factor,'cells':cells},out,separators=(',',':'))
        size=tmp.stat().st_size
        if size>min(budget,_MAX_ENTRY_BYTES): return
        if trim_cache(folder,budget-size,protected=cache)>budget-size:
            # Existing destination will be replaced, so its own bytes do not count.
            prior=cache.stat().st_size if cache.is_file() and not cache.is_symlink() else 0
            if sum(v for _,v,_ in cache_entries(folder))-prior+size>budget: return
        os.replace(tmp,cache)
    except OSError: pass
    finally:
        if tmp is not None: tmp.unlink(missing_ok=True)


def _scaled_cells(path, layer, factor):
    if factor==1: return _base_cells(path,layer)
    path=Path(path); stamp=_fingerprint(path)
    key=[layer[k] for k in ('carrier','technology','environment')]
    memkey=(str(path.resolve()),tuple(stamp),tuple(key),factor)
    token=hashlib.sha256(json.dumps([path.name,key,factor]).encode()).hexdigest()[:24]
    cache=path.parent/'.overview-v1'/(token+'.json')
    with _LOCK:
        if memkey in _MEMORY:
            _MEMORY.move_to_end(memkey); return _MEMORY[memkey]
        saved=_load_cells(cache,stamp,key,factor)
        if saved is not None: return _remember(memkey,saved)
    bins=defaultdict(int)
    for x,y,count in _base_cells(path,layer): bins[x//factor,y//factor]+=count
    cells=[[x,y,count] for (x,y),count in sorted(bins.items())]
    if _fingerprint(path)!=stamp: raise OSError('FCC pack changed while preparing overview; reload saved data')
    with _LOCK:
        _save_cells(cache,stamp,key,factor,cells)
        return _remember(memkey,cells)


def _base_cells(path, layer):
    path=Path(path)
    key=[layer[k] for k in ('carrier','technology','environment')]
    token=hashlib.sha256(json.dumps([path.name,key]).encode()).hexdigest()[:24]
    folder=path.parent/'.overview-v1'
    cache=folder/(token+'.json')
    with _LOCK:
        stamp=_fingerprint(path)
        memkey=(str(path.resolve()),tuple(stamp),tuple(key))
        if memkey in _MEMORY:
            _MEMORY.move_to_end(memkey)
            return _MEMORY[memkey]
        saved=_load_cells(cache,stamp,key,1)
        if saved is not None: return _remember(memkey,saved)
        with open_pack(path) as db:
            all_outdoor=key[2]=='Outdoor stationary (all)'
            env='' if all_outdoor else ' AND p.environment=?'
            # Group unique source H3 IDs in each base cell. R-tree bounds are
            # sufficient for the overview; no geometry decompression needed.
            rows=db.execute(f'''SELECT CAST((r.west+r.east+360)*16 AS INTEGER) AS x,
                CAST((r.south+r.north+180)*16 AS INTEGER) AS y, count(DISTINCT g.h3)
                FROM profiles p JOIN membership m ON m.profile=p.id
                JOIN shapes g ON g.id=m.shape JOIN spatial r ON r.id=g.id
                WHERE p.carrier=? AND p.technology=?{env}
                GROUP BY x,y''',key[:2] if all_outdoor else key).fetchall()
        # An atomic pack replacement during the query invalidates this result.
        if _fingerprint(path)!=stamp:
            raise OSError('FCC pack changed while preparing overview; reload saved data')
        cells=[[min(360*BASE-1,max(0,x)),min(180*BASE-1,max(0,y)),count] for x,y,count in rows]
        _save_cells(cache,stamp,key,1,cells)
        return _remember(memkey,cells)


def _intersects(w,s,e,n,bounds):
    bw,bs,be,bn=bounds
    return s<=bn and n>=bs and ((w<=be and e>=bw) if bw<=be else (e>=bw or w<=be))


def _has_spatial_candidates(path,bounds):
    w,s,e,n=bounds
    lon='west<=? AND east>=?' if w<=e else '(east>=? OR west<=?)'
    args=(e,w) if w<=e else (w,e)
    with open_pack(path) as db:
        return db.execute(f'SELECT 1 FROM spatial WHERE south<=? AND north>=? AND {lon} LIMIT 1',(n,s,*args)).fetchone() is not None


def overview(packs,bounds,budget):
    """Return bounded display polygons and grid size; never alter source packs."""
    limit=min(MAX_CELLS,budget//5)
    if limit<1: return None, None
    w,s,e,n=bounds
    span=max(e-w if e>=w else e-w+360,n-s)
    factor=1
    while span*BASE/factor>180: factor*=2
    # Aggregate at the initial display scale as each source is loaded; do not
    # retain every state's full base grid during a national overview. Keep bins
    # outside the viewport until final coarsening, since their parent can overlap.
    all_bins=defaultdict(int)
    for path,layer in packs:
        if _has_spatial_candidates(path,bounds):
            for x,y,count in _scaled_cells(path,layer,factor):
                all_bins[x,y]+=count
    while True:
        step=factor/BASE
        bins={}
        for (ix,iy),count in all_bins.items():
            west=ix*step-180; south=iy*step-90
            east=min(180,west+step); north=min(90,south+step)
            if _intersects(west,south,east,north,bounds): bins[ix,iy]=count
        if len(bins)<=limit: break
        factor*=2
        coarser=defaultdict(int)
        for (ix,iy),count in all_bins.items():
            coarser[ix//2,iy//2]+=count
        all_bins=coarser
    polygons=[]
    for (ix,iy),count in sorted(bins.items()):
        west=ix*step-180; south=iy*step-90
        east=min(180,west+step); north=min(90,south+step)
        # Quantized intensity describes report density, not percent coverage.
        density=count/(factor*factor)
        opacity=0.10 if density<10 else 0.17 if density<50 else 0.24
        polygons.append({'polygon':[[[west,south],[east,south],[east,north],[west,north],[west,south]]],
                         'overview':True,'reports':count,'opacity':opacity})
    return polygons,step
