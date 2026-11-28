"""Optional development-only generator; basemap-data 2.0.0, Fiona, Shapely.
Run from project root. The runtime only needs the bundled JSON and stdlib.
"""
import json
from collections import defaultdict
from importlib.resources import files
from pathlib import Path
import fiona
from shapely.geometry import shape
from shapely.ops import unary_union
from shapely import make_valid


def main():
    source = files('mpl_toolkits.basemap_data').joinpath('UScounties.shp')
    groups = defaultdict(list)
    with fiona.open(str(source), encoding='latin1') as records:
        for record in records:
            state = record.properties['STATE_FIPS']
            if int(state) <= 56 and record.geometry:
                groups[state].append(make_valid(shape(record.geometry)))
    output = {}
    for state, parts in sorted(groups.items()):
        # Approximate planning boundaries: expand before simplification, ignore
        # holes, and retain small islands. Not authoritative legal boundaries.
        geom = unary_union(parts).buffer(0.035).simplify(0.012, preserve_topology=True)
        polys = [geom] if geom.geom_type == 'Polygon' else geom.geoms
        output[state] = [[[round(x, 5), round(y, 5)] for x,y in p.exterior.coords] for p in polys if p.geom_type == 'Polygon']
    Path('openrf/resources/trip-state-boundaries.json').write_text(json.dumps(output, separators=(',', ':'))+'\n')

if __name__ == '__main__':
    main()
