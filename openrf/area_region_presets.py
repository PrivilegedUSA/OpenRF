"""Shipped offline planning presets; no external lookup or location disclosure."""
from functools import lru_cache
import json
from pathlib import Path


@lru_cache(maxsize=1)
def region_catalog():
    return json.loads((Path(__file__).parent / 'resources' / 'area-region-presets.json').read_text(encoding='utf-8'))


def preset_provenance(preset_id, bounds):
    from .map_areas import AreaError
    if not isinstance(preset_id, str) or len(preset_id) > 7:
        raise AreaError('Invalid region preset identifier')
    catalog = region_catalog()
    for state in catalog['states']:
        for row in state['regions']:
            if row['id'] == preset_id:
                if row['bounds'] != bounds:
                    raise AreaError('Preset bounds changed; save as a custom area instead')
                return {'id': row['id'], 'name': row['name'], 'state': state['name'],
                        'source': catalog['source'], 'source_url': catalog['source_url']}
    raise AreaError('Unknown region preset')
