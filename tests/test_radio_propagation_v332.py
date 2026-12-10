from unittest import TestCase
from unittest.mock import patch
from pathlib import Path
from openrf.radio_propagation import profile_request, terrain_profile, add_line_of_sight, EARTH_RADIUS_M
from openrf.request_errors import RequestValidationError

BASE = {'start': [0.1, 0.1], 'end': [0.2, 0.1], 'sample_count': 5}
MODEL = {'start_height_m': 10, 'end_height_m': 10, 'earth_model': 'geometric'}


class LineOfSightTests(TestCase):
    def profile(self, heights, model=MODEL):
        d, pts, m = profile_request({**BASE, 'line_of_sight': model})
        with patch('openrf.radio_propagation.sample_point', side_effect=heights):
            r = terrain_profile(Path('/unused'), d, pts)
        return add_line_of_sight(r, d, m), d

    def test_curvature_and_refraction(self):
        r, d = self.profile([100]*5)
        self.assertEqual(r['line_of_sight']['status'], 'clear_samples')
        self.assertAlmostEqual(r['samples'][2]['clearance_m'], 10-d*d/(8*EARTH_RADIUS_M))
        s, _ = self.profile([100]*5, {**MODEL, 'earth_model': 'standard_refraction'})
        self.assertGreater(s['samples'][2]['clearance_m'], r['samples'][2]['clearance_m'])
        self.assertEqual(r['samples'][0]['clearance_m'], 10)
        self.assertFalse(r['rf_measured'])

    def test_obstruction_and_unknown(self):
        for heights, status in (([100,100,150,100,100],'obstructed_samples'), ([100,None,100,100,100],'unknown'), ([None,100,100,100,100],'unknown'), ([100,None,150,100,100],'obstructed_samples'), ([None]*5,'unknown')):
            with self.subTest(heights=heights):
                r,_=self.profile(heights)
                self.assertEqual(r['line_of_sight']['status'],status)
                if heights[0] is None:self.assertIsNone(r['samples'][2]['ray_elevation_m'])
                if heights[1] is None:self.assertIsNone(r['samples'][1]['clearance_m'])

    def test_asymmetric_heights_and_zero(self):
        r,d=self.profile([100]*5,{**MODEL,'start_height_m':0,'end_height_m':20})
        self.assertEqual(r['samples'][0]['ray_elevation_m'],100)
        self.assertEqual(r['samples'][-1]['ray_elevation_m'],120)
        self.assertEqual(r['samples'][2]['ray_elevation_m'],110)
        r,_=self.profile([100]*5,{**MODEL,'start_height_m':0,'end_height_m':0})
        self.assertEqual(r['line_of_sight']['obstructed_interior_samples'],3)

    def test_input_contract(self):
        self.assertIsNone(profile_request(BASE)[2])
        for m in (None, {}, {**MODEL,'start_height_m':True}, {**MODEL,'end_height_m':float('nan')}, {**MODEL,'end_height_m':10**400}, {**MODEL,'start_height_m':-1}, {**MODEL,'end_height_m':1001}, {**MODEL,'earth_model':'flat'}, {**MODEL,'frequency':915}):
            with self.subTest(m=m), self.assertRaises(RequestValidationError):
                profile_request({**BASE,'line_of_sight':m})
        with self.assertRaises(RequestValidationError):
            profile_request({**BASE,'sample_count':2,'line_of_sight':MODEL})
