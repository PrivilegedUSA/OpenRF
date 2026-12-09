"""Read-only inventory of local Map Intelligence snapshots, not geographic coverage."""
from datetime import datetime, timezone
from pathlib import Path

from . import map_hazards, map_intelligence

# Stable display order; tests assert every supported snapshot is represented.
LAYERS = (
    ('repeaters', 'Amateur radio repeaters'),
    ('wildfires', 'Wildfires'), ('evacuation', 'Evacuation zones'),
    ('earthquakes', 'Earthquakes'), ('floods', 'Flood areas'),
    ('public-lands', 'Public lands'), ('campgrounds', 'Campgrounds'),
    ('water-sources', 'Water sources'), ('road-closures', 'Road closures'),
    ('hospitals', 'Hospitals'), ('emergency-shelters', 'Emergency shelters'),
    ('hiking-trails', 'Hiking trails'), ('elevation-points', 'Elevation reference points'),
)


def inventory(folder: Path):
    rows = []
    for key, label in LAYERS:
        repeater = key == 'repeaters'
        days = 90 if repeater else map_hazards.stale_days(key)
        row = dict(id=key, label=label, state='missing', feature_count=None,
                   source=None, source_date=None, source_timestamp=None,
                   imported_at=None, source_age_days=None, source_age_seconds=None,
                   freshness='unknown', stale_after_days=days,
                   stale_rule='greater_than' if repeater else 'at_least',
                   offline_available=False, live=False)
        try:
            data = map_intelligence.snapshot(folder) if repeater else map_hazards.snapshot(folder, key)
            if data['state'] == 'cached':
                count = len(data['records'] if repeater else data['collection']['features'])
                row.update(state='saved' if count else 'saved_empty', feature_count=count,
                           source=data['source'], source_date=data.get('source_date'),
                           source_timestamp=data.get('source_timestamp'), imported_at=data['imported_at'],
                           source_age_days=data.get('source_age_days'), source_age_seconds=data.get('source_age_seconds'),
                           freshness=data['freshness'], offline_available=True)
        except (OSError, ValueError, KeyError, TypeError, RecursionError, OverflowError):
            # A bad cache must not hide healthy layers or expose local paths/errors.
            row['state'] = 'unavailable'
        rows.append(row)
    return dict(checked_at=datetime.now(timezone.utc).isoformat(), live=False,
                scope='local_reference_snapshots_only',
                basemap_readiness='not_checked', geographic_coverage='not_verified',
                rows=rows)
