"""Scoring protocol p26 (frozen 2026-11-30): the id lists, the rules behind them, the keys.

Pins (a) the frozen lists load and have the sizes the README states; (b) the rules re-derive
them from the inputs (marks: ring + quality; gauges: the domain's record facts; lake flag: the
stored rule values satisfy F < P <= C exactly where listed); (c) the p26 keys on small
synthetic cases (HWM incl. the frozen lake subset and the block bootstrap, gauges, MOTF on
normally-dry land); (d) the SnapWave convergence parser on a log excerpt. Nothing runs SFINCS.
"""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
import pandas as pd
from rasterio.transform import Affine

from nj_sfincs.validate import protocol as p26
from nj_sfincs.validate import snapwave_log

DIR = p26.PROTOCOL_DIR


def _with_domain(name):
    old = os.environ.get("NJ_DOMAIN")
    os.environ["NJ_DOMAIN"] = name
    return old


def _restore(old):
    if old is None:
        os.environ.pop("NJ_DOMAIN", None)
    else:
        os.environ["NJ_DOMAIN"] = old


class TestFrozenLists(unittest.TestCase):
    def test_marks(self):
        m = p26.marks()
        self.assertEqual(len(m), 163)
        self.assertTrue(m["hwm_id"].is_unique)
        self.assertTrue(set(m["quality"].astype(int)) <= {1, 2})
        self.assertEqual((m["region"] == "NY harbour (new in 2.0)").sum(), 41)
        self.assertFalse(m["basin"].isna().any())

    def test_lake_lists(self):
        self.assertEqual(p26.lake_ids("2012"), ["6121", "6122", "6124", "6129", "6130"])
        self.assertEqual(p26.lake_ids("2026"), ["6121", "6122", "6124"])
        self.assertIsNone(p26.lake_ids(None))
        self.assertTrue(set(p26.lake_ids("2012")) <= set(p26.marks()["hwm_id"]))

    def test_bed_of(self):
        self.assertEqual(p26.bed_of("nj2w_bed2012"), "2012")
        self.assertEqual(p26.bed_of("nj2w_bed2012_final"), "2012")
        self.assertEqual(p26.bed_of("nj2w_bed2026_final"), "2026")
        self.assertIsNone(p26.bed_of("nj2w"))

    def test_gauges(self):
        g = p26.gauges()
        self.assertEqual(len(g), 47)
        self.assertTrue(g["name"].is_unique)
        self.assertEqual(
            g["comparison"].value_counts().to_dict(),
            {"whole_record": 29, "published_crest": 15, "record_to_end_holds_crest": 3},
        )
        # distance is a column, never a filter
        self.assertTrue(np.isfinite(g["dist_forced_boundary_m"].astype(float)).all())
        for _, x in g.iterrows():
            self.assertIn(x["name"], x["error_key"])

    def test_motf_spec(self):
        s = p26.motf_spec()
        self.assertEqual(s["exclude_boxes_applied"], [])
        self.assertEqual(len(s["exclude_boxes_NOT_applied"]), 4)
        self.assertIn("normally_dry", s["scored_land"])
        for k in (
            "motf_extent",
            "motf_valid_nj",
            "mhhw_navd88",
            "lake_pool",
            "water_mask",
        ):
            self.assertEqual(len(s["files"][k]["md5"]), 32)


class TestRulesReproduceLists(unittest.TestCase):
    def setUp(self):
        self._old = _with_domain("nj2w_bed2012")

    def tearDown(self):
        _restore(self._old)

    def test_mark_rule(self):
        import geopandas as gpd

        from nj_sfincs import domain
        from nj_sfincs.validate.metrics import _clip_to_region

        dom = domain.active()
        self.assertTrue(p26.applies(dom))
        h = gpd.read_file(dom.hwm_geojson).to_crs(dom.epsg)
        h = _clip_to_region(h)
        ids = set(h.loc[h["quality"].astype(float) <= 2, "hwm_id"].astype(str))
        self.assertEqual(ids, set(p26.marks()["hwm_id"]))

    def test_gauge_rule(self):
        from nj_sfincs import domain

        want = {}
        for g in domain.active().obs_gauges:
            if not g.obs_file or g.obs_station is None:
                continue
            if g.record_ends is None:
                want[g.name] = f"peak_err_{g.name}_m"
            elif g.published_peak is not None:
                want[g.name] = f"peak_err_pub_{g.name}_m"
            elif g.survives_crest:
                want[g.name] = f"peak_err_prefail_{g.name}_m"
        got = dict(zip(p26.gauges()["name"], p26.gauges()["error_key"]))
        self.assertEqual(got, want)

    def test_lake_rule_values(self):
        v = pd.read_csv(
            DIR / "lake_flag_rule_values.csv", dtype={"hwm_id": str, "bed": str}
        )
        for bed in ("2012", "2026"):
            t = v[v["bed"] == bed]
            self.assertEqual(len(t), 163)
            rule = (t.lake_floor_m < t.lake_sea_peak_m) & (
                t.lake_sea_peak_m <= t.lake_connect_level_m
            )
            self.assertTrue((rule == t.lake_outlet_blocked).all())
            self.assertEqual(sorted(t.loc[rule, "hwm_id"]), p26.lake_ids(bed))


def _synthetic_protocol(tmp: Path):
    pd.DataFrame(
        {
            "hwm_id": ["1", "2", "3", "4", "5", "6"],
            "basin": ["a", "a", "b", "b", "c", "c"],
        }
    ).to_csv(tmp / p26.MARKS_CSV, index=False)
    pd.DataFrame({"bed": ["2012"], "hwm_id": ["6"]}).to_csv(
        tmp / p26.LAKE_CSV, index=False
    )
    pd.DataFrame(
        {
            "name": ["g1", "g2", "g3"],
            "error_key": [
                "peak_err_g1_m",
                "peak_err_pub_g2_m",
                "peak_err_prefail_g3_m",
            ],
            "lag_key": ["peak_lag_g1_min", "", ""],
        }
    ).to_csv(tmp / p26.GAUGES_CSV, index=False)


class TestKeys(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        _synthetic_protocol(self.tmp)
        p26.marks.cache_clear()
        p26.lake_table.cache_clear()
        p26.gauges.cache_clear()

    def tearDown(self):
        self._tmp.cleanup()
        p26.marks.cache_clear()
        p26.lake_table.cache_clear()
        p26.gauges.cache_clear()

    def test_err_stats(self):
        s = p26.err_stats("x", [0.1, -0.3, 0.6, np.nan])
        self.assertEqual(s["x_n"], 3)
        self.assertAlmostEqual(s["x_rmse_m"], np.sqrt((0.01 + 0.09 + 0.36) / 3))
        self.assertAlmostEqual(s["x_bias_m"], 0.4 / 3)
        self.assertAlmostEqual(s["x_medae_m"], 0.3)
        self.assertAlmostEqual(s["x_within0.25"], 1 / 3)
        self.assertAlmostEqual(s["x_within0.5"], 2 / 3)

    def test_hwm_keys(self):
        # scorer frame: marks 1..6 plus a q>2 mark "9" the frozen list does not hold
        ids = ["9", "1", "2", "3", "4", "5", "6"]
        resid = np.array([5.0, 0.1, -0.1, 0.2, -0.2, 0.0, -2.0])
        wet = np.array([True] * 6 + [False])
        k = p26.hwm_keys(
            ids,
            resid,
            wet,
            domain_name="nj2w_bed2012_final",
            live_lake_ids="[6]",
            resid_nocap=resid + np.r_[0, 0, 0, 0, 0, 0.05, 0],
            protocol_dir=self.tmp,
        )
        self.assertEqual(k["p26_hwm_n"], 6)
        self.assertEqual(k["p26_hwm_n_missing"], 0)
        self.assertEqual(k["p26_hwm_n_dry"], 1)
        a = np.array([0.1, -0.1, 0.2, -0.2, 0.0, -2.0])
        self.assertAlmostEqual(k["p26_hwm_rmse_m"], np.sqrt((a**2).mean()))
        self.assertAlmostEqual(k["p26_hwm_bias_m"], a.mean())
        self.assertEqual(k["p26_hwm_lake_list"], "frozen:bed2012")
        self.assertEqual(k["p26_hwm_lake_ids"], "[6]")
        self.assertTrue(k["p26_hwm_lake_live_agrees"])
        self.assertEqual(k["p26_hwm_excl_lake_n"], 5)
        self.assertAlmostEqual(k["p26_hwm_excl_lake_bias_m"], 0.0)
        self.assertEqual(k["p26_hwm_excl_lake_n_dry"], 0)
        self.assertEqual(k["p26_hwm_nocap_n_changed"], 1)
        self.assertEqual(k["p26_hwm_ci_blocks"], 3)
        self.assertLessEqual(k["p26_hwm_rmse_ci95_lo_m"], k["p26_hwm_rmse_m"])
        self.assertGreaterEqual(k["p26_hwm_rmse_ci95_hi_m"], k["p26_hwm_rmse_m"])

    def test_hwm_keys_missing_and_live_fallback(self):
        k = p26.hwm_keys(
            ["1", "2", "3"],
            [0.1, np.nan, 0.3],
            [True, True, True],
            domain_name="nj2w",
            live_lake_ids="[3]",
            protocol_dir=self.tmp,
        )
        self.assertEqual(k["p26_hwm_n"], 2)
        self.assertEqual(k["p26_hwm_n_missing"], 4)
        self.assertEqual(k["p26_hwm_missing_ids"], "[2;4;5;6]")
        self.assertTrue(k["p26_hwm_lake_list"].startswith("live-rule"))
        self.assertEqual(k["p26_hwm_excl_lake_n"], 1)

    def test_block_bootstrap_reproducible(self):
        e = np.r_[np.full(10, 0.1), np.full(10, -0.3), np.full(10, 0.5)]
        blk = np.repeat(["a", "b", "c"], 10)
        c1 = p26.block_bootstrap_ci(e, blk)
        c2 = p26.block_bootstrap_ci(e, blk)
        self.assertEqual(c1, c2)
        self.assertEqual(c1["k"], 3)
        self.assertAlmostEqual(c1["bias_lo"], -0.3)
        self.assertAlmostEqual(c1["bias_hi"], 0.5)

    def test_gauge_keys(self):
        row = {
            "peak_err_g1_m": 0.1,
            "peak_lag_g1_min": -30.0,
            "peak_err_pub_g2_m": -0.4,
            "peak_err_g2_m": 9.0,  # not the key g2 is scored on
            "peak_err_prefail_g3_m": float("nan"),
        }
        k = p26.gauge_keys(row, protocol_dir=self.tmp)
        self.assertEqual(k["p26_gauge_n"], 2)
        self.assertEqual(k["p26_gauge_n_missing"], 1)
        self.assertEqual(k["p26_gauge_missing"], "[g3]")
        self.assertAlmostEqual(k["p26_gauge_bias_m"], -0.15)
        self.assertEqual(k["p26_gauge_n_timed"], 1)
        self.assertEqual(k["p26_gauge_n_lag_within60"], 1)

    def test_motf_keys_normally_dry(self):
        # 1 x 6 strip; ground [-1, 0.5, 1.5, 2, 3, nan]; "normally dry" = ground >= 1 here
        T = Affine(15, 0, 0, 0, -15, 15)
        dep = np.array([[-1.0, 0.5, 1.5, 2.0, 3.0, np.nan]])
        motf = np.array([[1, 1, 1, 1, 0, 1]], bool)
        mod = np.array([[1, 1, 1, 0, 1, 1]], bool)
        base = np.ones_like(motf)

        def fake_dry(x, y, ground, domain_name=None):
            return np.asarray(ground) >= 1.0

        with mock.patch("nj_sfincs.normal_surface.normally_dry", side_effect=fake_dry):
            k = p26.motf_keys(motf, mod, dep, base, T, "nj2w_bed2012")
        # scored: ground 1.5 (hit), 2 (miss), 3 (false alarm)
        self.assertAlmostEqual(k["p26_motf_csi"], 1 / 3)
        self.assertAlmostEqual(k["p26_motf_pod"], 0.5)
        self.assertAlmostEqual(k["p26_motf_far"], 0.5)
        km2 = 225e-6
        self.assertAlmostEqual(k["p26_motf_km2_scored"], 3 * km2)
        # all land (ground > 0): 0.5 hit, 1.5 hit, 2 miss, 3 FA -> the 0.5 m cell was removed
        self.assertAlmostEqual(k["p26_motf_km2_normally_wet"], km2)
        self.assertAlmostEqual(k["p26_motf_csi_allland"], 2 / 4)


LOG = """\
---------- Starting simulation -----------
INFO SnapWave - Making directional grid around boundary mean wind direction
   iteration      1 error =    1.00000   %ok =   45.85
    ended at iteration     50 error =    0.95881   %ok =   97.02
Computing SnapWave at t =        0.0 s took  99.62 seconds
INFO SnapWave - Making directional grid around boundary mean wind direction
   converged at iteration     34 error =    0.00003   %ok =  100.00
Computing SnapWave at t =     3600.8 s took  55.88 seconds
INFO SnapWave - Making directional grid around boundary mean wind direction
    ended at iteration     50 error =    0.83878   %ok =   97.74
Computing SnapWave at t =   169200.7 s took  85.12 seconds
INFO SnapWave - Making directional grid around boundary mean wind direction
    ended at iteration     50 error =    0.99994   %ok =   89.04
Computing SnapWave at t =   172800.3 s took ****** seconds
INFO SnapWave - Making directional grid around boundary mean wind direction
   converged at iteration     13 error =    0.00065   %ok =  100.00
Computing SnapWave at t =   180000.1 s took  36.38 seconds
"""


class TestSnapWaveLog(unittest.TestCase):
    def test_parse_excerpt(self):
        calls = snapwave_log.parse(LOG)
        self.assertEqual(len(calls), 5)
        k = snapwave_log.summarise(calls)
        self.assertEqual(k["snapwave_conv_calls"], 5)
        self.assertEqual(k["snapwave_conv_capped"], 3)
        self.assertAlmostEqual(k["snapwave_conv_min_pct_ok"], 89.04)
        self.assertAlmostEqual(k["snapwave_conv_min_pct_ok_t_h"], 172800.3 / 3600)
        self.assertEqual(k["snapwave_conv_max_consecutive_capped"], 2)
        self.assertEqual(k["snapwave_conv_cap_iter_logged"], 50)
        self.assertEqual(k["snapwave_conv_capped_t_h"], "[0;47;48]")

    def test_no_snapwave_and_missing_log(self):
        k = snapwave_log.summarise(snapwave_log.parse("no waves here\n"))
        self.assertEqual(k["snapwave_conv_calls"], 0)
        self.assertEqual(k["snapwave_conv_capped"], 0)
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(
                snapwave_log.convergence_keys(d), {"snapwave_conv_log": "missing"}
            )
            (Path(d) / "sfincs.log").write_text(LOG + "===== resumed run =====\n" + LOG)
            k = snapwave_log.convergence_keys(d)
            self.assertEqual(k["snapwave_conv_calls"], 10)
            self.assertEqual(k["snapwave_conv_log"], "resumed")


if __name__ == "__main__":
    unittest.main()
