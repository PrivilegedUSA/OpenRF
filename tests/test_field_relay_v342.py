import json
import subprocess
import unittest
from openrf.field_network import _relay_candidates, _current_role


def iface(name, phy, kind='ordinary_wifi_candidate', ap=True, station=True):
    return dict(name=name, phy=phy, classification=kind, os_reports_ap_mode=ap,
                os_reports_station_mode=station)


class RelayTests(unittest.TestCase):
    def test_same_or_missing_phy_is_not_two_radio(self):
        report = _relay_candidates([iface('a','phy0'), iface('b','phy0'), iface('c',None)],
                                   lambda _:None, None, False)
        self.assertEqual(report['pairs'], [])
        self.assertFalse(report['ordinary_relay_candidate'])
        self.assertFalse(report['halow_gateway_candidate'])

    def test_configured_roles_do_not_verify_forwarding(self):
        calls = []
        def run(args, **kwargs):
            calls.append(args)
            role = 'AP' if args[2]=='a' else 'managed'
            return subprocess.CompletedProcess(args, 0, f'Interface {args[2]}\n\tssid PRIVATE\n\taddr ab:cd:ef:12:34:56\n\ttype {role}\n')
        report = _relay_candidates([iface('a','phy0',station=False), iface('b','phy1',ap=False),
                                   iface('h','phy2','halow_driver_candidate',ap=False)], lambda _:'/usr/bin/iw',run,True)
        self.assertEqual(len(report['pairs']),2)
        self.assertTrue(report['ordinary_relay_candidate'])
        self.assertTrue(report['halow_gateway_candidate'])
        self.assertTrue(all(p['configured_roles_match'] for p in report['pairs']))
        self.assertFalse(report['forwarding_verified'])
        self.assertFalse(report['peer_connectivity_verified'])
        self.assertFalse(report['client_isolation_verified'])
        self.assertFalse(report['activation_available'])
        self.assertNotIn('PRIVATE',json.dumps(report))
        self.assertNotIn('ab:cd',json.dumps(report))
        self.assertTrue(all(a[1]=='dev' and a[3]=='info' for a in calls))

    def test_no_implicit_role_queries_and_caps(self):
        interfaces=[iface(f'wlan{i}',f'phy{i}') for i in range(12)]
        report=_relay_candidates(interfaces,lambda _:None,lambda *a,**k:self.fail('unexpected command'),False)
        self.assertEqual(len(report['pairs']),64)
        self.assertTrue(report['pair_limit_reached'])
        self.assertTrue(all(p['access_configured_role'] is None for p in report['pairs']))
        calls=[]
        def run(args,**kw):
            calls.append(args)
            raise subprocess.TimeoutExpired(args,2)
        report=_relay_candidates(interfaces,lambda _:'iw',run,True)
        self.assertEqual(len(calls),8)
        self.assertTrue(report['role_inspection_limited'])
        self.assertTrue(all(not p['configured_roles_match'] for p in report['pairs']))

    def test_bad_role_output_fails_closed(self):
        for output in ('type AP\ntype managed','type monitor','type AP fake',''):
            self.assertIsNone(_current_role('wlan0',lambda _:'iw',lambda args,**kw:subprocess.CompletedProcess(args,0,output)))
        self.assertIsNone(_current_role('-invalid',lambda _:'iw',lambda *a,**kw:self.fail('unsafe name')))
