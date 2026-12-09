"""Development-only generator from the existing Basemap UScounties dataset.

Requires basemap-data 2.0.0, Fiona and Shapely; runtime is stdlib-only.
Retain docs/licenses/trip-boundaries-* notices. Historical NAD83 envelopes
are approximate WGS84 planning rectangles, not authoritative boundaries.
"""
from collections import defaultdict
from importlib.metadata import version
from importlib.resources import files
import json
import math
from pathlib import Path
import sys

import fiona
from shapely.geometry import shape

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from openrf.coverage_downloads import NAMES
from openrf.map_areas import estimate, MAX_DERIVED_TILES

SOURCE = 'Matplotlib basemap-data 2.0.0 / UScounties.shp (NAD83; original survey date unknown)'
LABELS = {'CA': 'Census Area', 'Cty&Bor': 'City and Borough', 'Muny': 'Municipality',
          'Muno': 'Municipio', '0': ''}


def envelope(parts):
    return [max(-180, math.floor(min(p[0] for p in parts)*1e6)/1e6),
            math.floor(min(p[1] for p in parts)*1e6)/1e6,
            min(180, math.ceil(max(p[2] for p in parts)*1e6)/1e6),
            math.ceil(max(p[3] for p in parts)*1e6)/1e6]


def presets(key, name, parts):
    bounds = envelope(parts)
    groups = [(key, name, parts)]
    if bounds[2] - bounds[0] > 180:
        # Source polygon pieces are already split at the dateline. Keep each
        # longitude hemisphere separate; never silently discard island pieces.
        assert all(p[2]-p[0] < 180 for p in parts)
        assert all(p[2] <= 0 or p[0] >= 0 for p in parts)
        groups = [(key+'-W', name+' (west longitude)', [p for p in parts if p[2] <= 0]),
                  (key+'-E', name+' (east longitude)', [p for p in parts if p[0] >= 0])]
    rows = []
    for identifier, label, pieces in groups:
        bounds = envelope(pieces)
        hi = 12
        while estimate(bounds, 6, hi) > MAX_DERIVED_TILES:
            hi -= 1
        rows.append({'id': identifier, 'name': label, 'bounds': bounds, 'minzoom': 6, 'maxzoom': hi})
    return rows


def main():
    assert version('basemap-data') == '2.0.0'
    source = files('mpl_toolkits.basemap_data').joinpath('UScounties.shp')
    states = defaultdict(list)
    counties = defaultdict(list)
    with fiona.open(str(source), encoding='latin1') as records:
        assert records.crs.to_epsg() == 4269
        for record in records:
            p = record.properties
            state = p['STATE_FIPS']
            if state not in NAMES:
                continue
            geometry = shape(record.geometry)
            parts = [geometry] if geometry.geom_type == 'Polygon' else list(geometry.geoms)
            bounds = [part.bounds for part in parts]
            states[state].extend(bounds)
            suffix = LABELS.get(p['LSAD'], p['LSAD'])
            name = p['NAME'] + (' '+suffix if suffix else '')
            counties[state].extend(presets(p['FIPS'], name, bounds))
    assert set(states) == set(NAMES)
    output = {'schema_version': 1, 'source': SOURCE, 'source_url': 'https://github.com/matplotlib/basemap',
              'notice': 'Historical approximate rectangular planning bounds; not legal boundaries, current county definitions, downloaded tiles or verified coverage. Split dateline regions are separate plans.',
              'states': [{'id': state, 'name': name, 'regions': presets(state, name, states[state]) + sorted(counties[state], key=lambda x: (x['name'].casefold(),x['id']))} for state, name in NAMES.items()]}
    Path('openrf/resources/area-region-presets.json').write_text(json.dumps(output, ensure_ascii=False, separators=(',', ':'))+'\n',encoding='utf-8')


if __name__ == '__main__':
    main()
