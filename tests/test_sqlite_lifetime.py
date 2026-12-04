"""Explicit closure, not garbage collection, is the resource lifetime contract."""
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import threading
import unittest
from unittest.mock import patch, Mock

from openrf import emergency_backup, map_areas, offline_maps
from openrf.mesh import MeshManager
from openrf.reticulum_history import ReticulumLocalStore
from openrf.weather import WeatherStore
from test_offline_maps import PNG


class SQLiteLifetimeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.real_connect = sqlite3.connect
        self.connections = []
        self.addCleanup(self.close_connections)

    def close_connections(self):
        for db in self.connections:
            db.close()

    def tracked_connect(self, *args, **kwargs):
        db = self.real_connect(*args, **kwargs)
        self.connections.append(db)
        return db

    def assert_closed(self):
        self.assertTrue(self.connections)
        for db in self.connections:
            with self.assertRaises(sqlite3.ProgrammingError):
                db.execute('SELECT 1')

    def source(self):
        path = self.folder / 'source.mbtiles'
        with closing(self.real_connect(path)) as db, db:
            db.execute('CREATE TABLE metadata(name TEXT,value TEXT)')
            db.executemany('INSERT INTO metadata VALUES (?,?)', [('format','png'), ('minzoom','2'), ('maxzoom','2'), ('attribution','TEST')])
            db.execute('CREATE TABLE tiles(zoom_level INTEGER,tile_column INTEGER,tile_row INTEGER,tile_data BLOB)')
            db.execute('INSERT INTO tiles VALUES(2,0,2,?)', (PNG,))
        return path

    def test_raster_reads_close_on_success_and_missing_tile(self):
        source = self.source()
        before = source.read_bytes()
        with patch('sqlite3.connect', side_effect=self.tracked_connect):
            self.assertEqual(len(offline_maps.available_maps(self.folder)), 1)
            for _ in range(12):
                self.assertEqual(offline_maps.tile_bytes(self.folder,'source',2,0,1)[0], PNG)
                with self.assertRaises(offline_maps.TileMissing):
                    offline_maps.tile_bytes(self.folder,'source',2,1,1)
        self.assert_closed()
        self.assertEqual(source.read_bytes(), before)

    def test_invalid_raster_closes_connection(self):
        (self.folder / 'broken.mbtiles').write_bytes(b'not sqlite')
        with patch('sqlite3.connect', side_effect=self.tracked_connect):
            with self.assertRaises(offline_maps.MapNotFound):
                offline_maps.map_info(self.folder, 'broken')
        self.assert_closed()

    def test_subset_commit_and_failure_close_both_connections(self):
        source = self.source()
        before = source.read_bytes()
        lock = threading.Lock()
        area = map_areas.save_area(self.folder,'Subset',[-125,30,-115,45],2,2,lock)
        empty = map_areas.save_area(self.folder,'Empty',[10,30,20,45],2,2,lock)
        with patch('sqlite3.connect', side_effect=self.tracked_connect):
            self.assertEqual(map_areas.build_subset(self.folder,area['id'],'source','crop',True,lock)['tiles_copied'],1)
            with self.assertRaises(map_areas.AreaError):
                map_areas.build_subset(self.folder,empty['id'],'source','empty',True,lock)
        self.assert_closed()
        self.assertEqual(source.read_bytes(), before)
        self.assertFalse((self.folder/'empty.mbtiles').exists())
        self.assertEqual(offline_maps.tile_bytes(self.folder,'crop',2,0,1)[0],PNG)

    def test_weather_setup_failure_closes_connection(self):
        store = WeatherStore(self.folder/'weather.sqlite3')
        db = Mock()
        db.execute.side_effect = sqlite3.OperationalError('injected setup failure')
        with patch('sqlite3.connect', return_value=db):
            with self.assertRaises(sqlite3.OperationalError):
                with store._connect():
                    self.fail('setup failed')
        db.close.assert_called_once_with()

    def test_mesh_permission_failure_closes_connection(self):
        manager = MeshManager()
        manager._history_path = self.folder/'history.sqlite3'
        with patch('sqlite3.connect', side_effect=self.tracked_connect), patch.object(Path,'chmod',side_effect=PermissionError('injected')):
            with self.assertRaises(PermissionError):
                with manager._db():
                    self.fail('setup failed')
        self.assert_closed()

    def test_reticulum_schema_failure_closes_connection(self):
        store = ReticulumLocalStore(self.folder)
        with closing(self.real_connect(store.path)) as db, db:
            db.execute('CREATE VIEW messages AS SELECT 1 AS unrelated')
        with patch('sqlite3.connect', side_effect=self.tracked_connect):
            with self.assertRaises(sqlite3.OperationalError):
                store._connection(create=True)
        self.assert_closed()

    def test_backup_second_connection_failure_closes_source(self):
        path = self.folder/'source.sqlite3'
        with closing(self.real_connect(path)) as db, db:
            db.execute('CREATE TABLE data(value TEXT)')
        def connect(*args, **kwargs):
            if args[0] == ':memory:':
                raise sqlite3.OperationalError('injected second connection failure')
            return self.tracked_connect(*args, **kwargs)
        with patch('sqlite3.connect',side_effect=connect):
            with self.assertRaises(sqlite3.OperationalError):
                emergency_backup._snapshot(path)
        self.assert_closed()


if __name__ == '__main__':
    unittest.main()
