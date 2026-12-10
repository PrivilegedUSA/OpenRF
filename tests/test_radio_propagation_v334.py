from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
import math
from openrf.radio_propagation import profile_request, terrain_profile, add_line_of_sight, LIGHT_SPEED_M_S, EARTH_RADIUS_M, LINK_BOUNDS
from openrf.request_errors import RequestValidationError

BASE = {'start': [0.1, 0.1], 'end': [0.2, 0.1], 'sample_count': 5}
BUDGET = {'tx_power_dbm': 20, 'tx_gain_dbi': 2, 'rx_gain_dbi': 3, 'tx_loss_db': 1,
          'rx_loss_db': 2, 'extra_loss_db': 4, 'sensitivity_dbm': -120}
MODEL = {'start_height_m': 30, 'end_height_m': 30, 'earth_model': 'geometric',
         'fresnel': {'frequency_mhz': 915}, 'link_budget': BUDGET}


class LinkBudgetTests(TestCase):
    def profile(self, heights, model=MODEL, base=BASE):
        d, points, m = profile_request({**base, 'line_of_sight': model})
        with patch('openrf.radio_propagation.sample_point', side_effect=heights):
            result = terrain_profile(Path('/unused'), d, points)
        return add_line_of_sight(result, d, m), d

    def test_reference_equation_and_units(self):
        r,d = self.profile([100]*5)
        b = r['link_budget']
        loss = 20*math.log10(4*math.pi*d*915e6/LIGHT_SPEED_M_S)
        self.assertAlmostEqual(b['free_space_path_loss_db'],loss)
        self.assertEqual(b['eirp_dbm'],21)
        self.assertAlmostEqual(b['reference_received_dbm'],18-loss)
        self.assertAlmostEqual(b['reference_margin_db'],138-loss)
        self.assertEqual(b['reference_status'],'modeled_reference')
        self.assertFalse(b['rf_measured'])
        self.assertEqual(b['inputs'],BUDGET)

    def test_edge_at_centerline_and_clear(self):
        d,_,_ = profile_request({**BASE,'line_of_sight':MODEL})
        h = 130-d*d/(8*EARTH_RADIUS_M)
        r,_ = self.profile([100,100,h,100,100])
        b = r['link_budget']
        self.assertEqual(b['edge_status'],'modeled_samples')
        self.assertAlmostEqual(b['dominant_sample']['v'],0)
        self.assertAlmostEqual(b['single_edge_loss_db'],6.0329,places=3)
        self.assertAlmostEqual(b['single_edge_received_dbm'],b['reference_received_dbm']-b['single_edge_loss_db'])
        self.assertAlmostEqual(b['single_edge_margin_db'],b['reference_margin_db']-b['single_edge_loss_db'])
        r,_ = self.profile([100]*5,{**MODEL,'start_height_m':100,'end_height_m':100})
        self.assertEqual(r['link_budget']['single_edge_loss_db'],0)

    def test_dominant_sample_not_necessarily_highest(self):
        r,_ = self.profile([100,145,146,100,100])
        b = r['link_budget']
        self.assertEqual(b['dominant_sample']['distance_m'],r['samples'][1]['distance_m'])
        self.assertGreater(b['single_edge_loss_db'],6)

    def test_missing_terrain_preserves_only_reference(self):
        for heights in ([100,None,150,100,100],[None,100,100,100,100],[None]*5):
            with self.subTest(heights=heights):
                r,_ = self.profile(heights)
                b = r['link_budget']
                self.assertEqual(b['edge_status'],'unknown_terrain')
                self.assertIsNotNone(b['reference_margin_db'])
                for key in ('dominant_sample','single_edge_loss_db','single_edge_path_loss_db','single_edge_received_dbm','single_edge_margin_db'):
                    self.assertIsNone(b[key])

    def test_approximation_screen(self):
        r,_ = self.profile([100]*5,{**MODEL,'fresnel':{'frequency_mhz':0.1}},
                           {**BASE,'end':[0.1001,0.1]})
        self.assertEqual(r['link_budget']['reference_status'],'outside_approximation')
        self.assertEqual(r['link_budget']['edge_status'],'outside_approximation')
        r,_ = self.profile([100,900,100,100,100])
        self.assertEqual(r['link_budget']['edge_status'],'outside_approximation')

    def test_invalid_inputs(self):
        for key,(lo,hi) in LINK_BOUNDS.items():
            for value in (True, '1', None, float('nan'),float('inf'),10**400,lo-1,hi+1):
                with self.subTest(key=key,value=value),self.assertRaises(RequestValidationError):
                    profile_request({**BASE,'line_of_sight':{**MODEL,'link_budget':{**BUDGET,key:value}}})
        for obj in (None,{}, {**BUDGET,'online':True}):
            with self.assertRaises(RequestValidationError):
                profile_request({**BASE,'line_of_sight':{**MODEL,'link_budget':obj}})
        with self.assertRaises(RequestValidationError):
            profile_request({**BASE,'line_of_sight':{k:v for k,v in MODEL.items() if k!='fresnel'}})
        for bound in (0,1):
            r,_ = self.profile([100]*5,{**MODEL,'link_budget':{k:v[bound] for k,v in LINK_BOUNDS.items()}})
            self.assertTrue(math.isfinite(r['link_budget']['reference_margin_db']))
