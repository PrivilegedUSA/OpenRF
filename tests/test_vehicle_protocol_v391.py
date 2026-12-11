"""Synthetic protocol fixtures; never open a real adapter or vehicle."""
import unittest

from openrf.vehicle_diagnostics.protocol import (
    FreezeTrigger, Measurement, NUMERIC_PIDS, Outcome, Readiness, Request,
    SupportedPids, TroubleCodes, WireFormat, decode_payload, decode_transcript,
)

CAN = WireFormat.CAN
LEGACY = WireFormat.LEGACY


def decode(mode, pid, text, wire=CAN):
    return decode_payload(Request(mode, pid), bytes.fromhex(text), wire)


class VehicleProtocolTests(unittest.TestCase):
    def test_allowlist(self):
        for mode, pid, expected in [(1, 0, '0100'), (1, 12, '010C'), (2, 12, '020C00'),
                                    (2, 2, '020200'), (3, None, '03'), (7, None, '07'), (10, None, '0A')]:
            self.assertEqual(Request(mode, pid).command(), expected)
        for mode, pid in [(4, None), (8, 1), (0x22, 1), (1, None), (1, 0xFF), (2, 1),
                          (3, 0), (True, 4), (1, True), ('01', 4), (1, 4.0), (9, 2), (2, 0xE0)]:
            with self.subTest(mode=mode, pid=pid), self.assertRaises(ValueError):
                Request(mode, pid)

    def test_every_numeric_definition(self):
        cases = {4: ('FF', 100, '%'), 5: ('00', -40, '°C'), 6: ('80', 0, '%'),
                 7: ('40', -50, '%'), 11: ('64', 100, 'kPa'), 12: ('1AF8', 1726, 'rpm'),
                 13: ('00', 0, 'km/h'), 14: ('80', 0, '°'), 15: ('50', 40, '°C'),
                 16: ('04D2', 12.34, 'g/s'), 17: ('FF', 100, '%'), 31: ('0100', 256, 's'),
                 33: ('FFFF', 65535, 'km'), 47: ('00', 0, '%'), 66: ('36B0', 14, 'V'),
                 70: ('28', 0, '°C')}
        self.assertEqual(set(cases), set(NUMERIC_PIDS))
        for pid, (data, expected, unit) in cases.items():
            for mode in (1, 2):
                with self.subTest(pid=pid, mode=mode):
                    prefix = f'{mode+64:02X}{pid:02X}' + ('00' if mode == 2 else '')
                    reply = decode(mode, pid, prefix + data)
                    self.assertEqual(reply.outcome, Outcome.VALID)
                    self.assertIsInstance(reply.value, Measurement)
                    self.assertAlmostEqual(reply.value.value, expected)
                    self.assertEqual(reply.value.unit, unit)
                    self.assertEqual(decode(mode, pid, prefix + data + '00').outcome, Outcome.MALFORMED)
                    self.assertEqual(decode(mode, pid, prefix + data[:-2]).outcome, Outcome.MALFORMED)

    def test_support_pages(self):
        for base in range(0, 0xE0, 32):
            self.assertEqual(decode(1, base, f'41{base:02X}80000001').value,
                             SupportedPids(base, (base + 1, base + 32)))
        self.assertEqual(decode(2, 0, '42000000000000').value, SupportedPids(0, ()))
        self.assertEqual(decode(1, 0, '410080').outcome, Outcome.MALFORMED)

    def test_readiness_raw_bits(self):
        self.assertEqual(decode(1, 1, '4101825D8101').value,
                         Readiness(True, 2, True, 5, 5, 129, 1))
        self.assertEqual(decode(1, 1, '410100000000').value,
                         Readiness(False, 0, False, 0, 0, 0, 0))
        self.assertEqual(decode(1, 1, '4101000000').outcome, Outcome.MALFORMED)

    def test_can_dtc_formats(self):
        for mode, category in [(3, 'stored'), (7, 'pending'), (10, 'permanent')]:
            sid = f'{mode+64:02X}'
            self.assertEqual(decode(mode, None, sid+'00').value, TroubleCodes(category, ()))
            self.assertEqual(decode(mode, None, sid+'04013340018002FFFF').value,
                             TroubleCodes(category, ('P0133', 'C0001', 'B0002', 'U3FFF')))
            for data in ('', '01', '010000', '020133', '000000', '01013300'):
                self.assertEqual(decode(mode, None, sid+data).outcome, Outcome.MALFORMED)
        # Bounded maximum-length counted payload.
        self.assertEqual(len(decode(3, None, '43FF'+'0133'*255).value.codes), 255)

    def test_legacy_dtc_formats(self):
        self.assertEqual(decode(3, None, '4300000000', LEGACY).value, TroubleCodes('stored', ()))
        self.assertEqual(decode(7, None, '4701330000', LEGACY).value, TroubleCodes('pending', ('P0133',)))
        for data in ('43', '4300', '4300000133', '43010133'):
            self.assertEqual(decode(3, None, data, LEGACY).outcome, Outcome.MALFORMED)
        self.assertEqual(decode(10, None, '4A0000', LEGACY).outcome, Outcome.UNSUPPORTED)
        self.assertEqual(decode(3, None, '430133', CAN).outcome, Outcome.MALFORMED)
        self.assertEqual(decode(3, None, '43010133', LEGACY).outcome, Outcome.MALFORMED)

    def test_freeze_trigger_and_frame_number(self):
        self.assertEqual(decode(2, 2, '4202000133').value, FreezeTrigger('P0133'))
        self.assertEqual(decode(2, 2, '4202000000').value, FreezeTrigger(None))
        for text in ('4202010133', '42020001', '41020133', '420C000133'):
            self.assertEqual(decode(2, 2, text).outcome, Outcome.MALFORMED)

    def test_negative_and_mismatched(self):
        self.assertEqual(decode(1, 12, '7F0111').outcome, Outcome.UNSUPPORTED)
        reply = decode(1, 12, '7F0178')
        self.assertEqual((reply.outcome, reply.negative_code), (Outcome.ERROR, 0x78))
        for text in ('7F0311', '7F01', '7F011100', '410D10', '420C001AF8', '00410C1AF8'):
            self.assertEqual(decode(1, 12, text).outcome, Outcome.MALFORMED)
        for payload in (b'', b'\0'*513, '410C1AF8', None):
            self.assertEqual(decode_payload(Request(1, 12), payload, CAN).outcome, Outcome.MALFORMED)
        with self.assertRaises(ValueError):
            decode_payload(Request(1, 12), b'\x41\x0c\0\0', 'can')

    def test_multiple_replies_and_echo(self):
        result = decode_transcript(Request(1, 12), '010c\r41 0c 1a f8\r410C0000\r>', CAN)
        self.assertEqual(result.outcome, Outcome.VALID)
        self.assertEqual([r.value.value for r in result.replies], [1726, 0])
        result = decode_transcript(Request(3), '03\r43010133\r4300\r>', CAN)
        self.assertEqual([r.value.codes for r in result.replies], [('P0133',), ()])
        result = decode_transcript(Request(3), '4300\rNO DATA\r>', CAN)
        self.assertEqual(result.outcome, Outcome.PARTIAL)
        self.assertEqual(result.replies[1].outcome, Outcome.NO_DATA)
        result = decode_transcript(Request(3), '4300\r0: 43 01\r>', CAN)
        self.assertEqual(result.outcome, Outcome.PARTIAL)
        self.assertEqual(result.replies[1].outcome, Outcome.MALFORMED)

    def test_missing_errors_and_bounds(self):
        req = Request(1, 12)
        for text, outcome in [('', Outcome.TIMEOUT), ('NO DATA\r>', Outcome.NO_DATA),
                              ('CAN ERROR\r>', Outcome.ERROR), ('>', Outcome.MALFORMED),
                              ('410C0000', Outcome.MALFORMED), ('410C0000>>', Outcome.MALFORMED),
                              ('010C\r>', Outcome.MALFORMED), ('0: 410C0000\r>', Outcome.MALFORMED),
                              ('7E8 04 41 0C 00 00\r>', Outcome.MALFORMED),
                              ('41 0C 0 000\r>', Outcome.MALFORMED), ('SEARCHING...410C0000\r>', Outcome.MALFORMED),
                              ('410C0000\r'*65+'>', Outcome.MALFORMED), ('A'*16385, Outcome.MALFORMED),
                              ('é>', Outcome.MALFORMED), ('410C0000\rNO DATA\r>', Outcome.PARTIAL)]:
            with self.subTest(text=text[:40]):
                self.assertEqual(decode_transcript(req, text, CAN).outcome, outcome)


if __name__ == '__main__':
    unittest.main()
