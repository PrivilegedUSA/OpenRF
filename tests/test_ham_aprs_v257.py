import json
import socket
import time
import unittest
from openrf.ham_aprs import AprsReceiver, KissDecoder, ax25_tnc2, parse_tnc2
from test_radio_v053 import RadioApiTests


def frame(text):
    def addr(s,end=False): return bytes([ord(c)<<1 for c in s.ljust(6)])+bytes([0x60|int(end)])
    return addr('APRS')+addr('N0CALL',True)+b'\x03\xf0'+text.encode('ascii')


def kiss(packet): return b'\xc0\x00'+packet.replace(b'\xdb',b'\xdb\xdd').replace(b'\xc0',b'\xdb\xdc')+b'\xc0'


class ParserTests(unittest.TestCase):
    def test_message(self):
        p=parse_tnc2('N0CALL-1>APRS,WIDE1-1*::TEST     :Hello{42')
        self.assertEqual((p['kind'],p['source'],p['addressee'],p['text'],p['message_id']),('message','N0CALL-1','TEST','Hello','42'))
        self.assertEqual(parse_tnc2('N0CALL>APRS::TEST     :ack42')['kind'],'acknowledgement')
        self.assertEqual(parse_tnc2('N0CALL>APRS::TEST     :rej42')['kind'],'rejection')
    def test_position_and_unsupported(self):
        p=parse_tnc2('N0CALL>APRS:!3900.00S/12030.00W-Test')
        self.assertEqual(p['position'],{'lat':-39.0,'lon':-120.5})
        for payload in ['!3960.00N/12000.00W-','!3900.  N/12000.00W-','!9900.00N/12000.00W-','/123456z3900.00N/12000.00W-','}N0CALL>APRS:>foo']:
            self.assertEqual(parse_tnc2('N0CALL>APRS:'+payload)['kind'],'unsupported')
        self.assertEqual(parse_tnc2('N0CALL>APRS:>Test')['text'],'Test')
        for text in ['','invalid','N0CALL>APRS:','N0CALL>APRS:>bad\x00','N0CALL>APRS,qAR:>test']:
            with self.assertRaises(ValueError): parse_tnc2(text)
    def test_kiss_fragment_and_recovery(self):
        d=KissDecoder();p=frame('>test');raw=kiss(p)
        self.assertEqual(list(d.feed(raw[:8])),[]);self.assertEqual(list(d.feed(raw[8:])),[p]);self.assertEqual(ax25_tnc2(p),'N0CALL>APRS:>test')
        self.assertEqual(list(d.feed(b'\xc0\x01abc\xc0\x00\xdb\x00\xc0'+raw)),[p])
        self.assertEqual(list(d.feed(b'\xc0\x00'+b'a'*600+b'\xc0'+raw)),[p])
        self.assertEqual(list(d.feed(kiss(b'\xdb\xc0'))),[b'\xdb\xc0'])
        with self.assertRaises(ValueError): ax25_tnc2(p[:14]+b'\x00\xf0'+p[16:])
    def test_import_limits_and_latest_position(self):
        r=AprsReceiver();self.addCleanup(r.close)
        out=r.import_text({'text':'N0CALL>APRS:!3900.00N/12000.00W-\ninvalid\nN0CALL>APRS:!4000.00N/12000.00W-'})
        self.assertEqual(out['accepted'],2);self.assertEqual(len(out['errors']),1);self.assertEqual(len(out['packets']),1);self.assertEqual(out['packets'][0]['origin'],'HISTORICAL_IMPORT');self.assertFalse(out['packets'][0]['rf_verified'])
        for _ in range(3): r.import_text({'text':'\n'.join(['N0CALL>APRS:>test']*100)})
        self.assertEqual(len(r.status()['packets']),200);self.assertEqual(r.clear()['packets'],[])
        with self.assertRaises(ValueError): r.start({'confirm_receive_only':False})
        with self.assertRaises(ValueError): r.import_text({'text':'x\n'*101})
    def test_receive_socket_never_writes(self):
        client,peer=socket.socketpair();self.addCleanup(peer.close);calls=[]
        r=AprsReceiver(connect=lambda address,timeout: calls.append(address) or client);self.addCleanup(r.close)
        r.start({'confirm_receive_only':True});peer.sendall(kiss(frame('>synthetic')))
        deadline=time.monotonic()+2
        while not r.status()['packets'] and time.monotonic()<deadline: time.sleep(.01)
        p=r.status()['packets'][0];self.assertEqual(p['origin'],'LOCAL_TNC_RECEIPT');self.assertFalse(p['rf_verified']);self.assertEqual(calls,[('127.0.0.1',8001)])
        peer.settimeout(.05)
        with self.assertRaises(socket.timeout): peer.recv(1)
        self.assertFalse(r.stop()['running']);self.assertEqual(peer.recv(1),b'')


class AprsApiTests(RadioApiTests):
    def test_aprs_api(self):
        b='/api/radio/aprs'
        self.assertEqual(self.http('GET',b+'/status')[0],200)
        self.assertEqual(self.http('GET','/static/ham-aprs.js')[0],200)
        self.assertEqual(self.http('POST',b+'/import',{'text':'N0CALL>APRS:>test'},origin='http://untrusted.test')[0],403)
        status,raw,_=self.http('POST',b+'/import',{'text':'N0CALL>APRS:>test'});self.assertEqual(status,200);self.assertEqual(json.loads(raw)['accepted'],1)
        large='\n'.join(['N0CALL>APRS:>'+('a'*200)]*100)
        status,raw,_=self.http('POST',b+'/import',{'text':large});self.assertEqual(status,200);self.assertEqual(json.loads(raw)['accepted'],100)
        self.assertEqual(self.http('POST',b+'/start',{'confirm_receive_only':False})[0],400)
        self.assertEqual(self.http('POST',b+'/send',{'text':'test'})[0],400)
        self.assertEqual(json.loads(self.http('POST',b+'/clear',{})[1])['packets'],[])
