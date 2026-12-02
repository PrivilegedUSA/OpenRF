import io
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import wave

from openrf import ham_bench as b


DEVICE = {'usb_path':'1-2','connection':'1209:7388/1/2','kind':'aioc_descriptor','usb_id':'1209:7388',
          'hid_nodes':['hidraw2'],'audio_cards':[{'card':'card3','capture_devices':[0],'playback_devices':[1]}]}


class BenchTests(unittest.TestCase):
    def test_candidate_identity_and_stale_selection(self):
        report = {'interfaces':[DEVICE, dict(DEVICE, usb_id='0d8c:013c'), dict(DEVICE, connection=None)]}
        self.assertEqual(len(b.candidates(report)),1)
        with self.assertRaises(ValueError):
            b.selected(lambda:report,'1-2','stale')

    def test_reports(self):
        self.assertEqual(b.cm108_report(3,True),bytes([0,0,4,4,0]))
        self.assertEqual(b.cm108_report(3,False),bytes([0,0,0,4,0]))
        for gpio in (0,5,True):
            with self.assertRaises(ValueError): b.cm108_report(gpio,True)

    def test_pulse_releases(self):
        calls=[]; now=[0.0]
        def write(data): calls.append(data); return len(data)
        b.pulse(write,3,.25,clock=lambda:now[0],sleep=lambda delta:now.__setitem__(0,now[0]+delta))
        self.assertEqual(calls,[b.cm108_report(3,False),b.cm108_report(3,True),b.cm108_report(3,False)])

    def test_exception_releases(self):
        calls=[]; checks=[0]
        def write(data): calls.append(data); return len(data)
        def check():
            checks[0]+=1
            if checks[0]==2: raise KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt): b.pulse(write,3,.25,check=check)
        self.assertEqual(calls[-1],b.cm108_report(3,False))

    def test_release_failure_reported(self):
        with self.assertRaisesRegex(OSError,'release NOT confirmed'):
            b.pulse(lambda data:0,3,.25)

    def test_audio_limits(self):
        tone=b.audio_sample(); self.assertEqual(len(tone),96000)
        self.assertLessEqual(max(abs(v[0]) for v in struct.iter_unpack('<h',tone)),1000)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'voice.wav'
            with wave.open(str(p),'wb') as f:
                f.setparams((1,2,48000,0,'NONE','not compressed')); f.writeframes(struct.pack('<hh',32767,-32768))
            self.assertEqual(struct.unpack('<hh',b.audio_sample(p)),(3000,-3000))
            with wave.open(str(p),'wb') as f:
                f.setparams((1,2,16000,0,'NONE','not compressed')); f.writeframes(b'\0\0')
            with self.assertRaises(ValueError): b.audio_sample(p)

    def test_playback_explicit(self):
        cmd=b.playback_argv(DEVICE,3,1,lookup=lambda name:'/usr/bin/aplay')
        self.assertIn('plughw:3,1',cmd)
        with self.assertRaises(ValueError): b.playback_argv(DEVICE,3,0,lookup=lambda name:'/usr/bin/aplay')

    def test_dry_run_and_noninteractive_reject(self):
        args=['ptt','--usb-path','1-2','--connection','1209:7388/1/2','--hid','hidraw2','--gpio','3']
        with patch.object(b,'inspect_interfaces',return_value={'interfaces':[DEVICE]}), patch.object(b,'open_hid') as opened, patch.object(b.sys,'stdin',io.StringIO()), patch('sys.stdout',new_callable=io.StringIO), patch('sys.stderr',new_callable=io.StringIO):
            self.assertEqual(b.main(args),0)
            self.assertEqual(b.main(args+['--execute','--isolated-adapter']),1)
            opened.assert_not_called()

if __name__=='__main__': unittest.main()
