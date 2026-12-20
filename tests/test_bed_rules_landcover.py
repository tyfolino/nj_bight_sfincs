"""Pure functions of scripts/bed_rules_landcover.py (R8 burn, R9 Manning / CN lookups)."""

import importlib.util
import unittest
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]


def _mod():
    spec = importlib.util.spec_from_file_location(
        "bed_rules_landcover", REPO / "scripts/bed_rules_landcover.py"
    )
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class TestLandcoverRules(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = _mod()

    def test_manning_lookup_table_and_nj_developed(self):
        m = self.m
        table = m.manning_table()
        self.assertEqual(table[11], 0.02)
        self.assertEqual(table[23], 0.10)
        nlcd = np.array([[11, 22, 23], [24, 41, 250]], np.uint8)
        in_nj = np.array([[True, True, False], [True, True, True]])
        n = m.manning_lookup(nlcd, in_nj, table)
        np.testing.assert_allclose(n[0], [0.02, 0.04, 0.10])  # NY developed keeps its n
        self.assertAlmostEqual(float(n[1, 0]), 0.04)
        self.assertAlmostEqual(float(n[1, 1]), 0.16)
        self.assertTrue(np.isnan(n[1, 2]))  # NLCD NoData

    def test_open_space_is_not_developed(self):
        m = self.m
        n = m.manning_lookup(
            np.array([21], np.uint8), np.array([True]), m.manning_table()
        )
        self.assertAlmostEqual(float(n[0]), 0.03)

    def test_hsg_code(self):
        m = self.m
        self.assertEqual(m.hsg_code("A"), 1)
        self.assertEqual(m.hsg_code("B/D"), 7)
        self.assertEqual(m.hsg_code(None), m.DEFAULT_HSG_CODE)
        self.assertEqual(m.hsg_code("X"), m.DEFAULT_HSG_CODE)

    def test_cn_lookup(self):
        m = self.m
        tbl = m.cn_table()
        nlcd = np.array([41, 41, 24, 11, 250, 41], np.uint8)
        hsg = np.array(
            [1, 3, 6, 1, 1, 0], np.uint8
        )  # A, D, B, (water), (nodata), none -> D
        cn = m.cn_lookup(nlcd, hsg, tbl)
        np.testing.assert_allclose(cn, [30, 77, 92, 100, 100, 77])

    def test_cn_rises_a_to_d(self):
        m = self.m
        tbl = m.cn_table()
        nlcd = np.full(4, 82, np.uint8)
        cn = m.cn_lookup(nlcd, np.array([1, 6, 5, 3], np.uint8), tbl)
        self.assertTrue(np.all(np.diff(cn) > 0))

    def test_burn_footprints_pixel_centre(self):
        from rasterio.transform import from_origin
        from shapely.geometry import box

        m = self.m
        T = from_origin(0.0, 30.0, 3.0, 3.0)  # 10 x 10 px of 3 m
        # covers the centres of columns 0-1 (x 1.5, 4.5) of rows 0-1, not column 2 (x 7.5)
        z = m.burn_footprints([box(0.0, 23.0, 7.0, 30.0)], (10, 10), T)
        self.assertEqual(int(np.isfinite(z).sum()), 4)
        self.assertTrue(np.all(z[:2, :2] == m.R8_HEIGHT))
        self.assertTrue(np.isnan(z[0, 2]))
        self.assertTrue(np.isnan(m.burn_footprints([], (3, 3), T)).all())


if __name__ == "__main__":
    unittest.main()
