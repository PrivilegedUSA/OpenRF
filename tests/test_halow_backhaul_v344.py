import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from openrf.field_network import readiness_report, _halow_backhaul
from openrf.halow_diagnostics import _iw_link


class BackhaulTests(unittest.TestCase):
    def test_report_association_and_privacy(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder); net=root/'net'; net.mkdir()
            for name, phy in [('wlan0','phy0'),('halow0','phy1')]:
                path=net/name; path.mkdir(); (root/phy).mkdir()
                (path/'phy80211').symlink_to(root/phy); (path/'operstate').write_text('up')
            calls=[]
            def run(args, **kw):
                calls.append(args)
                self.assertEqual(kw['timeout'], 2)
                if args[1]=='phy':
                    out='Supported interface modes:\n * managed\n * AP\n Band 1:\n'
                elif args[-1]=='info':
                    out='type AP\n' if args[2]=='wlan0' else 'type managed\n'
                else:
                    self.assertEqual(args,['iw','dev','halow0','link'])
                    out='Connected to aa:bb:cc:dd:ee:ff (on halow0)\nSSID: SECRET\n'
                return subprocess.CompletedProcess(args,0,out)
            report=readiness_report(net_root=net, halow={'candidate_interfaces':[
                {'name':'halow0','driver_hint':'morse','os_carrier_reported':True,
                 'ipv6_link_local_present':True}]}, command_lookup=lambda _: 'iw',runner=run,inspect_relay_roles=True)
            result=report['halow_backhaul_readiness']; row=result['interfaces'][0]
            self.assertEqual(row['os_association'],'os_reports_associated')
            self.assertEqual(row['distinct_phy_access_candidates'],1)
            self.assertTrue(row['ipv6_link_local_present'])
            self.assertTrue(row['os_carrier_reported'])
            self.assertFalse(any(result[key] for key in ('rf_link_verified','ip_transport_verified','guest_forwarding_verified','client_isolation_verified','reticulum_transport_verified','activation_available')))
            self.assertNotIn('SECRET',json.dumps(report)); self.assertNotIn('aa:bb',json.dumps(report))
            self.assertEqual(sum(a[-1]=='link' for a in calls),1)

    def test_limits_role_and_unknown(self):
        interfaces=[dict(name=f'h{i}',phy=None,classification='halow_driver_candidate',driver_hint='morse',os_operstate='unknown') for i in range(6)]
        known={i['name']:{} for i in interfaces}; relay={'pairs':[],'pair_limit_reached':True}
        calls=[]
        def run(args, **kw):
            calls.append(args); self.assertEqual(args[-1],'info')
            return subprocess.CompletedProcess(args,0,'type AP\n' if args[2]=='h0' else '')
        passive=_halow_backhaul(interfaces,known,relay,lambda _:'iw',run,False)
        self.assertFalse(calls); self.assertEqual(passive['interfaces'][0]['os_association'],'not_inspected')
        result=_halow_backhaul(interfaces,known,relay,lambda _:'iw',run,True)
        self.assertEqual(len(calls),4); self.assertTrue(result['inspection_limited'])
        self.assertTrue(result['pair_inventory_limited']); self.assertEqual(len(result['interfaces']),6)
        self.assertEqual(result['interfaces'][0]['os_association'],'not_station')
        self.assertEqual(result['interfaces'][1]['os_association'],'role_unknown')
        self.assertEqual(result['interfaces'][4]['os_association'],'not_inspected')
        self.assertIsNone(result['interfaces'][0]['ipv6_link_local_present'])
        self.assertIsNone(result['interfaces'][0]['os_carrier_reported'])

    def test_link_output_malformed_or_wrong_interface(self):
        for output in ('Connected to :::::::::::::::::','Connected to aa:bb:cc:dd:ee:ff (on other)','x'*65537):
            with self.subTest(output=output[:30]):
                self.assertEqual(_iw_link('h0',lambda _:'iw',lambda args,**kw:subprocess.CompletedProcess(args,0,output)),'unsupported_or_unknown')
        self.assertEqual(_iw_link('-bad',lambda _:'iw',lambda *a,**kw:self.fail('unsafe invocation')),'unsupported_or_unknown')
