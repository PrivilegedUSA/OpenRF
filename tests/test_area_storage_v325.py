"""Phase 5C: read-only estimates and filesystem capacity, not reservations."""
from pathlib import Path
from shutil import _ntuple_diskusage
import tempfile
import threading
import unittest
from unittest.mock import patch

from openrf.map_areas import save_area
from openrf.offline_area_manager import area_pack_report, raster_storage_plan, STORAGE_RESERVE_BYTES


class AreaStorageTests(unittest.TestCase):
    def test_scenarios_and_boundary(self):
        folder = Path('/fixture/maps')
        required = STORAGE_RESERVE_BYTES + 64 * 1024 * 100 * 5 // 4
        with patch('openrf.offline_area_manager.disk_usage', return_value=_ntuple_diskusage(2**32, 0, required)) as probe:
            result = raster_storage_plan(folder, 100)
        probe.assert_called_once_with(folder)
        self.assertEqual(result['free_bytes'], required)
        self.assertEqual(result['candidate_tile_slots'], 100)
        self.assertFalse(result['guaranteed_fit'])
        self.assertEqual([x['space_status'] for x in result['scenarios']], ['fits_estimate', 'fits_estimate', 'below_estimate'])
        self.assertEqual(result['scenarios'][1]['planning_required_bytes'], required)

    def test_unavailable_filesystem(self):
        with patch('openrf.offline_area_manager.disk_usage', side_effect=OSError('fixture')):
            result = raster_storage_plan(Path('/fixture/maps'), 1)
        self.assertIsNone(result['free_bytes'])
        self.assertIsNone(result['total_bytes'])
        self.assertEqual({x['space_status'] for x in result['scenarios']}, {'unknown'})

    def test_area_report_uses_real_folder_and_preserves_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            area = save_area(folder, 'Fixture', [-125,30,-115,45], 2, 2, threading.Lock())
            before = {p.name: p.read_bytes() for p in folder.iterdir()}
            report = area_pack_report(folder, area['id'])
            storage = report['storage_plan']
            self.assertEqual(storage['candidate_tile_slots'], report['area']['candidate_tile_slots'])
            self.assertEqual(storage['filesystem'], 'map_directory')
            self.assertGreaterEqual(storage['free_bytes'], 0)
            self.assertFalse(report['external_requests'])
            self.assertEqual(before, {p.name: p.read_bytes() for p in folder.iterdir()})
