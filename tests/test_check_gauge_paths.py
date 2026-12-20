"""``scripts/check_gauge_paths.py``: the pure sill test on synthetic profiles (plan S4).

A profile runs from the gauge (index 0) DOWNSTREAM to tidal water (index -1). G = the running
max from downstream; a sill is a crest with the pool it holds, height = crest - pool bottom.
"""

import importlib.util
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "check_gauge_paths.py"


def _load():
    spec = importlib.util.spec_from_file_location(
        "check_gauge_paths_under_test", SCRIPT
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


M = _load()


class TestFindSills(unittest.TestCase):
    def test_monotone_descent_has_no_sill(self):
        z = np.linspace(5.0, -2.0, 200)
        G, sills = M.find_sills(z)
        self.assertEqual(sills, [])
        np.testing.assert_allclose(G, z)

    def test_one_weir_and_one_small_bump(self):
        z = np.linspace(4.0, 0.0, 100)
        z[30:40] = z[30:40] - 1.0  # a 1 m pool upstream of ...
        z[40] = z[29] + 0.2  # ... a crest 0.2 m above the bed just above the pool
        z[70] += 0.2  # a 0.2 m bump: below the threshold
        G, sills = M.find_sills(z, thresh=0.3)
        self.assertEqual(len(sills), 1)
        s = sills[0]
        self.assertEqual(s["crest"], 40)
        self.assertAlmostEqual(s["crest_z"], z[40])
        self.assertEqual(s["pool_min_i"], 39)
        self.assertAlmostEqual(s["height"], z[40] - z[39])
        self.assertGreater(s["height"], 1.0)
        self.assertTrue(np.all(np.diff(G) <= 0))  # spill level never rises downstream
        # the 0.2 m bump is found at a lower threshold
        _, low = M.find_sills(z, thresh=0.1)
        self.assertEqual([d["crest"] for d in low], [40, 70])

    def test_gauge_sitting_in_a_pool_and_a_split_pool_merges(self):
        z = np.array([0.0, -0.5, 0.995, -0.4, 0.2, 1.0, 0.5, -1.0])
        _, sills = M.find_sills(z, thresh=0.3, eps=0.01)
        # stations 0..4 all spill over the crest at 5 (z = 1.0); the 0.995 point (within eps of
        # G) splits the pond run, but both runs share the crest -> ONE sill
        self.assertEqual(len(sills), 1)
        self.assertEqual(sills[0]["crest"], 5)
        self.assertEqual(sills[0]["pool_start"], 0)
        self.assertAlmostEqual(sills[0]["height"], 1.5)

    def test_two_sills_in_series(self):
        z = np.array([1.0, 0.0, 2.0, 1.5, 0.5, 3.0, 0.0])
        _, sills = M.find_sills(z, thresh=0.3)
        self.assertEqual(
            [d["crest"] for d in sills], [5]
        )  # 2.0 drowns under the 3.0 crest
        self.assertAlmostEqual(sills[0]["height"], 3.0)
        z = np.array([1.0, 0.0, 3.0, 1.5, 0.5, 2.0, 0.0])
        _, sills = M.find_sills(z, thresh=0.3)
        self.assertEqual(
            [(d["crest"], d["height"]) for d in sills], [(2, 3.0), (5, 1.5)]
        )

    def test_fill_nan(self):
        z = M.fill_nan([np.nan, 1.0, np.nan, 3.0, np.nan])
        np.testing.assert_allclose(z, [1.0, 1.0, 2.0, 3.0, 3.0])
        self.assertEqual(len(M.find_sills([])[1]), 0)


if __name__ == "__main__":
    unittest.main()
