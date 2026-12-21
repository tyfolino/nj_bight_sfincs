"""The miche-2 engine keys on WaveConfig (2026-12-21, the Model 3.0 waves-on premier).

Pins: an arm that sets neither key writes neither (older arms' inps unchanged) and keeps its repr; an arm that
sets them writes exactly ``snapwave_nj_fluxform`` 1 and ``snapwave_gammax`` 2.0; the nj3r_bed2012b premier and its
rain-off twin carry the 12-18 setup (rule SnapWave area, flux form, gammax 2, no warm start).
"""

from __future__ import annotations

import os
import unittest
from dataclasses import replace

from nj_sfincs.config import WaveConfig
from nj_sfincs.model import engine_wave_keys


class TestEngineWaveKeys(unittest.TestCase):
    def test_unset_writes_nothing_and_keeps_repr(self):
        w = WaveConfig(use_waves=True, snapwave_domain="rule")
        self.assertEqual(engine_wave_keys(w), {})
        self.assertNotIn("fluxform", repr(w))
        self.assertNotIn("gammax", repr(w))

    def test_set_writes_both(self):
        w = replace(
            WaveConfig(use_waves=True), snapwave_nj_fluxform=1, snapwave_gammax=2.0
        )
        self.assertEqual(
            engine_wave_keys(w), {"snapwave_nj_fluxform": 1, "snapwave_gammax": 2.0}
        )
        self.assertEqual(repr(w), repr(WaveConfig(use_waves=True)))


class TestNj3rPremierArms(unittest.TestCase):
    def test_premier_and_rain_off_twin(self):
        old = os.environ.get("NJ_DOMAIN")
        os.environ["NJ_DOMAIN"] = "nj3r_bed2012b"
        try:
            from nj_sfincs.experiments import experiments

            e = experiments()
        finally:
            if old is None:
                os.environ.pop("NJ_DOMAIN")
            else:
                os.environ["NJ_DOMAIN"] = old
        p = e["p4-premier+river-iv+struct-registry2012"]
        r = e["p4-premier+rain-off+river-iv+struct-registry2012"]
        for a in (p, r):
            self.assertTrue(
                a.waves.use_waves and a.waves.wavemaker and a.waves.wave_wind
            )
            self.assertEqual(a.waves.snapwave_domain, "rule")
            self.assertEqual(
                engine_wave_keys(a.waves),
                {"snapwave_nj_fluxform": 1, "snapwave_gammax": 2.0},
            )
            self.assertEqual(a.subgrid_from, "_subgrid_nj3r_2012b")
        self.assertTrue(p.rain)
        self.assertFalse(r.rain)
        self.assertEqual(
            replace(r, name=p.name, description=p.description, rain=True), p
        )


if __name__ == "__main__":
    unittest.main()
