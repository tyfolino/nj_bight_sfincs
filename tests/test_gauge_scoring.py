"""Storm-tide sensor averaging and the creek-not-resolved gauge flag (user 2026-11-24)."""

from __future__ import annotations

import os
import unittest
from unittest import mock

import numpy as np

with mock.patch.dict(os.environ, {"NJ_DOMAIN": "v1_monmouth"}):
    from nj_sfincs import domain
    from nj_sfincs.validate import metrics


def _g(name, obs_var=None):
    return domain.ObsGauge(name, 0.0, 0.0, obs_var=obs_var)


def _times(n=60):
    return np.datetime64("2012-10-29T00:00") + (np.arange(n) * 10).astype(
        "timedelta64[m]"
    )


class TestStormtideAveraging(unittest.TestCase):
    def test_class_is_by_obs_var(self):
        self.assertTrue(_g("a", "stormtide_m").is_stormtide_sensor)
        self.assertFalse(_g("b", "waterlevel").is_stormtide_sensor)
        self.assertFalse(_g("c").is_stormtide_sensor)

    def test_centred_mean_cuts_a_spike_and_keeps_a_ramp(self):
        t = _times()
        v = np.full(t.size, 2.0)
        v[30] = 5.0  # one 10-min-wide spike
        _, sm = metrics.centred_mean(t, v)
        self.assertLess(np.nanmax(sm), 4.0)
        ramp = np.linspace(0, 1, t.size)
        _, sr = metrics.centred_mean(t, ramp)
        ok = np.isfinite(sr)
        self.assertTrue(ok[5:-5].all())
        np.testing.assert_allclose(sr[ok], ramp[ok], atol=1e-9)  # linear: unchanged

    def test_only_stormtide_gauges_are_averaged(self):
        t = _times()
        v = np.zeros(t.size)
        v[30] = 3.0
        _, a = metrics._match_obs_averaging(_g("s", "stormtide_m"), t, v)
        _, b = metrics._match_obs_averaging(_g("n", "waterlevel"), t, v)
        self.assertLess(np.nanmax(a), 3.0)
        self.assertEqual(np.nanmax(b), 3.0)


class TestCreekFlag(unittest.TestCase):
    def test_listed_names(self):
        self.assertEqual(
            set(domain.CREEK_NOT_RESOLVED_GAUGES),
            {"usgs_tidal_murderkill_frederica", "usgs_tidal_sluice_creek"},
        )
        self.assertTrue(_g("usgs_tidal_sluice_creek").creek_unresolved)
        self.assertFalse(_g("usgs_tidal_murderkill_bowers").creek_unresolved)

    def test_summary_excludes_flagged_but_keeps_their_row(self):
        class Dom:
            obs_gauges = (
                _g("good1"),
                _g("good2"),
                _g("usgs_tidal_sluice_creek"),
                _g("usgs_tidal_murderkill_frederica"),
            )

        row = {
            "peak_err_good1_m": 0.1,
            "peak_err_good2_m": -0.3,
            "peak_err_usgs_tidal_sluice_creek_m": -0.9,
            "peak_err_usgs_tidal_murderkill_frederica_m": 0.8,
        }
        s = metrics.gauge_peak_summary(row, Dom)
        self.assertEqual(s["gauge_peak_n"], 2)
        self.assertEqual(s["gauge_peak_n_excluded"], 2)
        self.assertAlmostEqual(s["gauge_peak_err_mean_m"], -0.1)
        self.assertAlmostEqual(s["gauge_peak_err_mae_m"], 0.2)
        self.assertIn("peak_err_usgs_tidal_sluice_creek_m", row)  # never deleted


def _irene_times(start, end, step_min):
    return np.arange(
        np.datetime64(start),
        np.datetime64(end) + np.timedelta64(1, "m"),
        np.timedelta64(step_min, "m"),
    ).astype("datetime64[ns]")


class TestStormPeakWindow(unittest.TestCase):
    """Irene audit S2 (obs peak after tstop) and S3 (raw model peak NaN), 2026-11-28."""

    FLOOR = np.datetime64("2011-08-27T00:00")
    TSTOP = "2011-08-30T00:00"

    def _run(self, peak_floor):
        # model: 2011-08-25 21:00 -> tstop, 10-min, crest 1.5 m on 08-28 12:00
        mt = _irene_times("2011-08-25T21:00", self.TSTOP, 10)
        mv = np.where(mt == np.datetime64("2011-08-28T12:00"), 1.5, 0.5)
        # obs: runs a day past tstop; in-window crest 1.2 m on 08-28 12:00, a bigger
        # tide 1.9 m on 08-30 06:00 (after the model stops)
        ot = _irene_times("2011-08-25T21:00", "2011-08-31T00:00", 6)
        ov = np.full(ot.size, 0.4)
        ov[ot == np.datetime64("2011-08-28T12:00")] = 1.2
        ov[ot == np.datetime64("2011-08-30T06:00")] = 1.9

        class Dom:
            obs_gauges = (_g("tide"), _g("stn", "stormtide_m"))

        with (
            mock.patch.object(metrics._domain, "active", return_value=Dom),
            mock.patch.object(metrics, "_obs_series", return_value=(ot, ov)),
            mock.patch.object(metrics, "his_series", return_value=(mt, mv)),
            mock.patch.object(metrics, "his_bed", return_value=0.0),
        ):
            return metrics.gauge_peak_metrics(None, None, peak_floor=peak_floor)

    def test_until_drops_samples_after_the_end(self):
        t = _irene_times("2011-08-28T00:00", "2011-08-28T03:00", 60)
        v = np.array([1.0, 2.0, 3.0, 4.0])
        self.assertEqual(metrics.peak_after_floor(t, v, self.FLOOR)[0], 4.0)
        p, pt = metrics.peak_after_floor(t, v, self.FLOOR, t[2])
        self.assertEqual(p, 3.0)
        self.assertEqual(pt, t[2])

    def test_storm_obs_peak_is_capped_at_the_model_window(self):
        r = self._run(self.FLOOR)
        self.assertAlmostEqual(r["peak_obs_tide_m"], 1.2)
        self.assertEqual(r["peak_obs_time_tide"], "2011-08-28T12:00")
        self.assertAlmostEqual(r["peak_err_tide_m"], 0.3)
        self.assertAlmostEqual(r["peak_lag_tide_min"], 0.0)
        # the record's own maximum is kept and flagged, never scored
        self.assertAlmostEqual(r["peak_obs_record_tide_m"], 1.9)
        self.assertEqual(r["peak_obs_record_time_tide"], "2011-08-30T06:00")
        self.assertTrue(r["peak_obs_after_window_tide"])
        self.assertEqual(r["gauge_peak_obs_after_window"], "tide;stn")
        self.assertEqual(r["gauge_peak_obs_after_window_n"], 2)

    def test_storm_raw_model_peak_uses_the_storm_floor(self):
        r = self._run(self.FLOOR)
        self.assertAlmostEqual(r["peak_mod_raw_stn_m"], 1.5)  # was NaN (Sandy's floor)
        self.assertLess(r["peak_mod_full_stn_m"], 1.5)  # the 30-min mean cuts the spike

    def test_sandy_rows_are_unchanged(self):
        # no storm floor: Sandy's default floor, no cap, no new keys
        mt = _times()
        mv = np.linspace(0, 1, mt.size)

        class Dom:
            obs_gauges = (_g("tide"),)

        ot = _times(80)
        ov = np.linspace(0, 2, ot.size)  # record runs past the model, still rising
        with (
            mock.patch.object(metrics._domain, "active", return_value=Dom),
            mock.patch.object(metrics, "_obs_series", return_value=(ot, ov)),
            mock.patch.object(metrics, "his_series", return_value=(mt, mv)),
            mock.patch.object(metrics, "his_bed", return_value=0.0),
        ):
            r = metrics.gauge_peak_metrics(None, None)
        self.assertAlmostEqual(r["peak_obs_tide_m"], 2.0)
        self.assertNotIn("peak_obs_after_window_tide", r)
        self.assertNotIn("gauge_peak_gapfree_n", r)

    def test_gapfree_summary_sits_beside_the_full_one(self):
        class Dom:
            obs_gauges = (_g("a"), _g("b"), _g("c"), _g("usgs_tidal_sluice_creek"))

        row = {
            "peak_err_a_m": 0.1,
            "peak_obs_gap_a_h": 0.1,
            "peak_err_b_m": -0.3,
            "peak_obs_gap_b_h": 0.5,
            "peak_err_c_m": 0.9,
            "peak_obs_gap_c_h": 6.0,  # missed the crest
            "peak_err_usgs_tidal_sluice_creek_m": -0.9,
            "peak_obs_gap_usgs_tidal_sluice_creek_h": 0.1,
            "peak_obs_after_window_c": True,
        }
        s = metrics.gauge_peak_summary(row, Dom)
        self.assertEqual(s["gauge_peak_n"], 3)
        self.assertAlmostEqual(s["gauge_peak_err_mean_m"], 0.7 / 3)
        self.assertEqual(s["gauge_peak_gapfree_n"], 2)
        self.assertAlmostEqual(s["gauge_peak_gapfree_err_mean_m"], -0.1)
        self.assertAlmostEqual(s["gauge_peak_gapfree_err_rmse_m"], np.sqrt(0.05))
        self.assertEqual(s["gauge_peak_obs_after_window"], "c")


if __name__ == "__main__":
    unittest.main()
