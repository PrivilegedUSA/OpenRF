"""Fault injection; no radio hardware or RF transmission."""
import base64
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch
from pathlib import Path
from openrf.mesh import MeshManager, MeshError
from openrf.meshcore_radio import MeshCoreManager, MeshCoreError
from openrf.reticulum_lan import ReticulumManager, ReticulumError
from openrf.bluetooth_files import BluetoothFileManager, BluetoothFileError
from openrf.server import OpenRFHTTPServer, Handler

PORT='/dev/ttyUSB0'
PEER='AA:BB:CC:DD:EE:01'

class MessagingShutdownTests(unittest.TestCase):
    def test_mesh_cleanup_retry_and_reservation(self):
        for cls, error in ((MeshManager,MeshError),(MeshCoreManager,MeshCoreError)):
            with self.subTest(manager=cls.__name__):
                bridge=Mock(); bridge.initial={'contacts':{},'device':{}}
                bridge.close.side_effect=[RuntimeError('private detail'),False,True]
                manager=cls(bridge_factory=lambda *args:bridge,port_provider=lambda:['ttyUSB0'],sdk_available=lambda:True)
                manager.connect({'port':PORT})
                with self.assertRaises(error) as exc: manager.disconnect()
                self.assertNotIn('private detail',str(exc.exception))
                self.assertEqual(manager.status()['state'],'STOPPING')
                self.assertEqual(manager.status()['port'],PORT)
                with self.assertRaises(error): manager.connect({'port':PORT})
                self.assertFalse(manager.close())
                self.assertIs(manager._bridge,bridge)
                self.assertTrue(manager.close())
                self.assertIsNone(manager._bridge)
                self.assertEqual(manager.status()['state'],'DISCONNECTED')
                with self.assertRaises(error): manager.connect({'port':PORT})

    def test_reticulum_keeps_child_until_confirmed_exit(self):
        with tempfile.TemporaryDirectory() as folder:
            manager=ReticulumManager(Path(folder),dependencies_available=lambda:True)
            process=Mock(); process.is_alive.return_value=True
            pipe=Mock(); pipe.poll.return_value=False
            manager._process,manager._pipe=process,pipe
            manager._rnodes=[{'port':PORT}]
            self.assertFalse(manager.close())
            self.assertIs(manager._process,process)
            self.assertEqual(manager.status()['rnode_ports'],[PORT])
            self.assertTrue(manager.status()['stopping'])
            pipe.close.assert_not_called()
            with self.assertRaises(ReticulumError): manager._command('announce')
            process.is_alive.return_value=False
            self.assertTrue(manager.close())
            pipe.close.assert_called_once()
            self.assertFalse(manager.status()['enabled'])
            with self.assertRaises(ReticulumError): manager.start({})

    def test_bluetooth_worker_launch_failure_releases_slot(self):
        manager=BluetoothFileManager(); manager._paired=lambda peer:None
        listener=Mock(); manager._socket=lambda:listener
        with patch('openrf.bluetooth_files.threading.Thread.start',side_effect=RuntimeError('private detail')):
            with self.assertRaises(BluetoothFileError): manager.arm({'address':PEER,'confirm':True})
            self.assertIsNone(manager._listener)
            listener.close.assert_called_once()
            with self.assertRaises(BluetoothFileError): manager.send({'address':PEER,'filename':'test.txt','data_base64':base64.b64encode(b'x').decode(),'confirm':True})
            self.assertIsNone(manager._busy)
            self.assertEqual(manager._recent[0]['status'],'FAILED')
        self.assertTrue(manager.close())

    def test_bluetooth_close_waits_and_can_retry(self):
        manager=BluetoothFileManager(); release=threading.Event()
        manager._worker=threading.Thread(target=release.wait,daemon=True)
        manager._worker.start()
        try:
            self.assertFalse(manager.close(timeout=0.01))
            self.assertTrue(manager._cancel.is_set())
            self.assertTrue(manager._worker.is_alive())
        finally:
            release.set()
            self.assertTrue(manager.close())

    def test_monitor_dependencies_retained_on_shutdown_timeout(self):
        server=OpenRFHTTPServer(('127.0.0.1',0),Handler)
        server.mesh_monitor=Mock()
        server.mesh_monitor.close.return_value=False
        managers=[Mock(),Mock(),Mock()]
        server.mesh_manager,server.meshcore_manager,server.reticulum_manager=managers
        server.recovery_lock=Mock(); server.recovery_lock.__exit__=Mock()
        lock=server.recovery_lock
        try:
            with self.assertLogs(level='WARNING'):
                self.assertFalse(server.server_close())
            for manager in managers: manager.close.assert_not_called()
            lock.__exit__.assert_not_called()
        finally:
            server.mesh_monitor.close.return_value=True
            self.assertTrue(server.server_close())
        for manager in managers: manager.close.assert_called_once()
        lock.__exit__.assert_called_once()

if __name__=='__main__':unittest.main()
