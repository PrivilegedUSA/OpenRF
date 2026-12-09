"""Explicit side-by-side regional raster updates; never replace an installed file."""
from .offline_area_manager import checked_area_manifest
from .offline_maps import import_map, map_info, MapExists
from .raster_verification import verify_raster_area
from .request_errors import RequestValidationError


def import_regional_update(folder, area_id, previous_id, candidate_id, source, length, lock):
    """Validate a private staging file under the existing map operation lock.

    A successful import publishes a new name only. The caller must separately
    select it; the original package remains available for rollback.
    """
    if previous_id.casefold() == candidate_id.casefold():
        raise MapExists('Use a distinct versioned filename; the original map is preserved')
    report = None

    def validate(staging):
        nonlocal report
        area = checked_area_manifest(folder, area_id)
        map_info(folder, previous_id)
        report = verify_raster_area(folder, area, candidate_id, staged_path=staging)
        if (report['database_check'] != 'quick_check_passed' or
                report['coverage_status'] != 'all_slots_header_checked'):
            raise RequestValidationError('Candidate did not pass selected-area structural and tile-header checks; original map preserved')

    installed = import_map(folder, candidate_id, source, length, lock, validate_staged=validate)
    return {'map': installed, 'verification': report, 'previous_map_id': previous_id,
            'original_preserved': True, 'selection_changed': False,
            'provider_freshness_verified': False, 'external_requests': False}
