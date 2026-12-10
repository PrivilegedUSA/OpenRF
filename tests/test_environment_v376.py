"""Phase 12B synthetic environmental fixtures; no physical sensor claims."""
import csv
import io
import sqlite3
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from openrf.weather import AIR_QUALITY_FIELDS, LEGACY_WEATHER_FIELDS, WeatherError, WeatherStore, normalize_measurements
from openrf.weather_serial import WeatherSerialError, WeatherSerialReceipts, parse_weather_hello, parse_weather_snapshot
from openrf.device_sensors import _record, _from_row, operate
from openrf.request_errors import RequestValidationError
from openrf.storage import Repository
from test_weather_serial_v172 import HELLO, SNAPSHOT


class EnvironmentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'local.sqlite3'
        self.repo = Repository(self.path)
        self.store = WeatherStore(self.path)
        self.station = self.store.create_station({'name': 'SYNTHETIC environment'})['id']

    def test_nullable_migration_and_csv(self):
        self.store.add_manual({'station_id': self.station, 'observed_at_utc': '2025-01-01T12:00:00Z', 'measurements': {'temperature_c': 20}})
        with sqlite3.connect(self.path) as db:
            for name in AIR_QUALITY_FIELDS:
                db.execute(f'ALTER TABLE weather_readings DROP COLUMN {name}')
        self.store = WeatherStore(self.path)
        old = self.store.readings(self.station, 0)[0]
        self.assertEqual(old['temperature_c'], 20)
        self.assertTrue(all(old[k] is None for k in AIR_QUALITY_FIELDS))
        self.store.import_csv({'station_id': self.station, 'csv_text': 'observed_at_utc,pm25_ug_m3,pm10_ug_m3,co2_ppm\n2025-01-01T13:00:00Z,0,12.5,420\n'})
        rows = WeatherStore(self.path).readings(self.station, 0)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1]['source_kind'], 'IMPORTED_HISTORICAL')
        self.assertEqual(rows[1]['pm25_ug_m3'], 0)
        self.assertIsNone(rows[1]['temperature_c'])
        exported = list(csv.DictReader(io.StringIO(self.store.export_csv(self.station).decode())))
        self.assertEqual(exported[0]['co2_ppm'], '')
        self.assertEqual(float(exported[1]['co2_ppm']), 420)
        summary = self.store.compare_periods(self.station, 1, 'pm25_ug_m3', now=datetime(2025,1,2,tzinfo=timezone.utc))
        self.assertEqual(summary['current']['count'], 1)
        self.assertEqual(summary['current']['mean'], 0)
        self.assertIsNone(summary['previous']['mean'])

    def test_serial_receipt_and_peer_compatibility(self):
        sample = {'sensor_id': 'air-fixture', 'model': 'SYNTHETIC', 'measurements': {'pm25_ug_m3': 4.2, 'co2_ppm': 400}, 'measurement_age_seconds': 180}
        hello = parse_weather_hello(HELLO)
        capture = parse_weather_snapshot({**SNAPSHOT, 'sensors': [sample]}, hello, '2025-01-01T12:00:00Z')
        capture['port'] = 'ttyACM0'
        self.assertTrue(capture['candidates'][0]['stale'])
        receipt = WeatherSerialReceipts()
        issued = receipt.remember(capture)
        row = receipt.save({'run_id': issued['run_id'], 'candidate_id': issued['candidates'][0]['candidate_id'], 'station_id': self.station}, self.store)
        self.assertFalse(row['hardware_verified'])
        self.assertEqual(row['pm25_ug_m3'], 4.2)
        self.assertEqual(row['freshness'], 'STALE_DEVICE_REPORTED')
        archived = self.store.readings(self.station, 0)[0]
        self.assertIn('air-fixture', archived['source_device'])
        with self.assertRaises(RequestValidationError):
            _from_row(archived)
        self.assertEqual(operate(self.repo, {'action':'list','confirmed':True})['readings'], [])
        legacy = normalize_measurements({'temperature_c': 20})
        record = {'source_kind': 'OPENRF_SERIAL_WEATHER_REPORTED', 'observed_at_utc': '2025-01-01T12:00:00Z', 'measurements': {k: legacy[k] for k in LEGACY_WEATHER_FIELDS}}
        self.assertEqual(_record(record), record)
        with self.assertRaises(RequestValidationError):
            _record({**record, 'measurements': legacy})
        for bad in (True, '400', -1, float('nan'), float('inf'), 1000001):
            invalid = {**sample, 'measurements': {'co2_ppm': bad}}
            with self.assertRaises(WeatherSerialError):
                parse_weather_snapshot({**SNAPSHOT, 'sensors':[invalid]}, hello, '2025-01-01T12:00:00Z')

    def test_invalid_and_missing_data(self):
        for bad in ({'pm25_ug_m3':-1}, {'pm10_ug_m3':100001}, {'co2_ppm': True}, {'eco2_ppm': 420}, {'aqi': 20}, {'pm25_ug_m3': None}):
            with self.subTest(bad=bad), self.assertRaises(WeatherError):
                normalize_measurements(bad)
        values = normalize_measurements({'pm10_ug_m3': 0})
        self.assertEqual(values['pm10_ug_m3'], 0)
        self.assertIsNone(values['co2_ppm'])
        self.assertIsNone(values['pm25_ug_m3'])
