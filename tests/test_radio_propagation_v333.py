from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
import math
from openrf.radio_propagation import profile_request, terrain_profile, add_line_of_sight, LIGHT_SPEED_M_S
from openrf.request_errors import RequestValidationError

BASE = {'start': [0.1, 0.1], 'end': [0.2, 0.1], 'sample_count': 5}
MODEL = {'start_height_m': 30, 'end_height_m': 30, 'earth_model': 'geometric'}

class FresnelTests(TestCase):
    def profile(self, heights, frequency=915, height=30, count=5):
        d, pts, model = profile_request({**BASE, 'sample_count': count, 'line_of_sight': {
            **MODEL, 'start_height_m': height, 'end_height_m': height,
            'fresnel': {'frequency_mhz': frequency}}})
        with patch('openrf.radio_propagation.sample_point', side_effect=heights):
            r = terrain_profile(Path('/unused'), d, pts)
        return add_line_of_sight(r, d, model), d

    def test_formula_and_frequency_scaling(self):
        r, d = self.profile([100]*5)
        f = r['fresnel']
        radius = math.sqrt(LIGHT_SPEED_M_S / 915e6 * d / 4)
        self.assertAlmostEqual(f['midpoint_radius_m'], radius)
        self.assertAlmostEqual(r['samples'][2]['fresnel_radius_m'], radius)
        self.assertAlmostEqual(r['samples'][2]['fresnel_margin_m'], r['samples'][2]['clearance_m'] - .6*radius)
        self.assertAlmostEqual(r['samples'][2]['fresnel_target_lower_m'], r['samples'][2]['ray_elevation_m']-.6*radius)
        self.assertEqual(r['samples'][0]['fresnel_radius_m'],0)
        self.assertEqual(r['samples'][-1]['fresnel_radius_m'],0)
        high,_ = self.profile([100]*5,3660)
        self.assertAlmostEqual(high['fresnel']['midpoint_radius_m'],radius/2)
        self.assertFalse(f['rf_measured'])

    def test_clear_los_can_fail_fresnel(self):
        r,_ = self.profile([100]*5,height=10)
        self.assertEqual(r['line_of_sight']['status'],'clear_samples')
        self.assertEqual(r['fresnel']['status'],'below_target_samples')
        self.assertLess(r['fresnel']['minimum_interior_margin']['margin_m'],0)
        r,_ = self.profile([100]*5,height=100)
        self.assertEqual(r['fresnel']['status'],'meets_target_samples')
        self.assertEqual(r['fresnel']['available_interior_samples'],3)

    def test_missing_data_and_known_failure(self):
        for heights,status in (([100,None,100,100,100],'unknown'),([None,100,100,100,100],'unknown'),([100,None,500,100,100],'below_target_samples'),([None]*5,'unknown')):
            with self.subTest(heights=heights):
                r,_ = self.profile(heights,height=100)
                self.assertEqual(r['fresnel']['status'],status)
                if heights[0] is None:
                    self.assertIsNone(r['samples'][2]['fresnel_target_lower_m'])
                    self.assertIsNone(r['fresnel']['minimum_interior_margin'])
                if heights[1] is None:self.assertIsNone(r['samples'][1]['fresnel_margin_m'])

    def test_strict_contract(self):
        for f in (None,{}, {'frequency_mhz':True},{'frequency_mhz':0},{'frequency_mhz':100001},{'frequency_mhz':float('nan')},{'frequency_mhz':float('inf')},{'frequency_mhz':10**400},{'frequency_mhz':'915'},{'frequency_mhz':915,'other':1}):
            with self.subTest(f=f),self.assertRaises(RequestValidationError):
                profile_request({**BASE,'line_of_sight':{**MODEL,'fresnel':f}})
        for f in (.1,100000):
            r,_=self.profile([100]*5,f)
            self.assertTrue(math.isfinite(r['fresnel']['midpoint_radius_m']))
        with self.assertRaises(RequestValidationError):
            profile_request({**BASE,'fresnel':{'frequency_mhz':915}})
