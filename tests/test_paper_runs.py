"""The paper's run set on the final beds (2026-11-30, agent FR; logs/paper_runs_2026-11-30/README.md).

Each arm differs from its pair ONLY in its declared delta (the ``test_slr_arms_2026_bed`` pattern). The final-bed
domains are registered by the beds agent (FB); until they are, the arm tests skip. The Sandy arms additionally need
``Experiment.discharge_from`` (logs/paper_runs_2026-11-30/patch/discharge_from.patch); until it is applied, no Sandy
paper arm may exist at all.
"""

from __future__ import annotations

import dataclasses
import unittest

import numpy as np
import pandas as pd

from nj_sfincs import experiments as X
from nj_sfincs.config import ROOT
from nj_sfincs.domain import DOMAINS

D12, D26 = X.PAPER_DOMAINS
P12_201 = "p4-premier+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright"
P26_201 = "p4-premier+struct-cohansey-checkvalve+weir-dikes-levees+weir-nwbulkhead+weir-seabright"
S12 = "struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright"
S26 = "struct-cohansey-checkvalve+weir-dikes-levees+weir-nwbulkhead+weir-seabright"
P12 = f"p4-premier+river-iv+{S12}"
N12 = f"p4-nowaves+river-iv+{S12}"
P26 = f"p4-premier+river-iv+{S26}"
N26 = f"p4-nowaves+river-iv+{S26}"
TEMPLATE_SRC = (
    ROOT
    / "experiments"
    / "nj2w_bed2012"
    / "_template_sealed"
    / "sfincs_netsrcdisfile.nc"
)


def _changed(x, y, skip=("name", "description")):
    return {
        f.name
        for f in dataclasses.fields(x)
        if f.name not in skip and getattr(x, f.name) != getattr(y, f.name)
    }


def _arms(dom):
    if dom not in DOMAINS:
        raise unittest.SkipTest(f"{dom} not registered yet (agent FB)")
    return X.EXPERIMENTS_BY_DOMAIN[dom]


class TestPaperSandy(unittest.TestCase):
    def setUp(self):
        if not X.HAS_DISCHARGE_FROM:
            self.skipTest(
                "Experiment.discharge_from not applied (logs/paper_runs_2026-11-30/patch/)"
            )

    def test_names_sorted_and_keyed(self):
        for dom in X.PAPER_DOMAINS:
            for k, e in _arms(dom).items():
                with self.subTest(dom=dom, arm=k):
                    self.assertEqual(e.name, k)
                    self.assertEqual(k.split("+"), sorted(k.split("+")))  # CLAUDE.md §6

    def test_the_2012_set(self):
        arms = _arms(D12)
        on = P12.split("+")
        want = {
            P12,
            N12,
            f"p4-premier+rain-off+river-iv+{S12}",
            *("+".join(sorted([f"null-rhoa{r}", *on])) for r in X.NULL_RHOA),
            "+".join(sorted(["null-repeat", *on])),
            "+".join(sorted([*on, "wave-nowavemaker"])),
            "+".join(sorted([*on, "wave-niter400"])),
            "+".join(sorted([*on, "tide-epoch0115"])),
            "+".join(sorted([*N12.split("+"), "tide-epoch0115"])),
            "+".join(sorted([*N12.split("+"), "wind-era5"])),
            f"p4-nowaves+river-off+{S12}",
        }
        self.assertEqual({k for k in arms if k.startswith(("p4-", "null-"))}, want)
        self.assertEqual(len(want), 14)

    def test_premiers_differ_from_201_in_bed_and_rivers_only(self):
        for dom, p, p201, src in (
            (D12, P12, P12_201, "nj2w_bed2012"),
            (D26, P26, P26_201, "nj2w_bed2026"),
        ):
            arms = _arms(dom)
            e, b = arms[p], X.EXPERIMENTS_BY_DOMAIN[src][p201]
            with self.subTest(dom=dom):
                self.assertEqual(_changed(e, b), {"subgrid_from", "discharge_from"})
                self.assertEqual(e.subgrid_from, DOMAINS[dom].face_z_from)
                self.assertEqual(e.discharge_from, X.SANDY_DISCHARGE_IV)
                self.assertTrue(e.waves.use_waves and e.waves.wavemaker and e.rain)
                n = arms[N12 if dom == D12 else N26]
                self.assertEqual(_changed(n, e), {"waves"})
                self.assertFalse(n.waves.use_waves)

    def test_each_2012_arm_differs_only_in_its_delta(self):
        arms = _arms(D12)
        p, n = arms[P12], arms[N12]
        for k, e in arms.items():
            if k in (P12, N12) or not k.startswith(("p4-", "null-")):
                continue
            with self.subTest(arm=k):
                if "null-repeat" in k:
                    self.assertEqual(_changed(e, p), set())
                elif "null-rhoa" in k:
                    self.assertEqual(_changed(e, p), {"rhoa"})
                    self.assertLess(abs(e.rhoa / 1.25 - 1), 2e-4)
                elif "rain-off" in k:
                    self.assertEqual(_changed(e, p), {"rain"})
                elif "wave-nowavemaker" in k:
                    self.assertEqual(_changed(e, p), {"waves"})
                    self.assertEqual(_changed(e.waves, p.waves, ()), {"wavemaker"})
                elif "wave-niter400" in k:
                    self.assertEqual(_changed(e.waves, p.waves, ()), {"snapwave_niter"})
                    self.assertEqual(
                        (p.waves.snapwave_niter, e.waves.snapwave_niter), (200, 400)
                    )
                    self.assertTrue(
                        e.waves.tune_physics
                    )  # else the key is never written
                elif "tide-epoch0115" in k:
                    pair = p if k.startswith(("p4-premier", "null")) else n
                    self.assertEqual(_changed(e, pair), {"boundary_point_offsets"})
                    self.assertEqual(
                        e.boundary_point_offsets.column, "epoch_1992_to_2012_m"
                    )
                elif "wind-era5" in k:
                    self.assertEqual(_changed(e, n), {"meteo_from"})
                    self.assertIsNone(e.meteo_from)
                elif "river-off" in k:
                    self.assertEqual(_changed(e, n), {"discharge_from"})
                    self.assertEqual(e.discharge_from, X.SANDY_DISCHARGE_ZERO)
                else:
                    self.fail(f"unclassified arm {k}")
        self.assertEqual(sum(1 for k in arms if "null-" in k), 5)

    def test_2026_bed_has_only_the_pair(self):
        self.assertEqual(
            {k for k in _arms(D26) if k.startswith(("p4-", "null-"))}, {P26, N26}
        )


class TestNoSandyArmWithoutTheField(unittest.TestCase):
    def test_flag(self):
        if X.HAS_DISCHARGE_FROM:
            self.skipTest("field present")
        for dom in X.PAPER_DOMAINS:
            arms = X.EXPERIMENTS_BY_DOMAIN.get(dom, {})
            self.assertFalse([k for k in arms if k.startswith(("p4-", "null-"))], dom)


class TestPaperSLR(unittest.TestCase):
    def _rungs(self):
        arms = _arms(D26)
        return {k: e for k, e in arms.items() if e.calm is not None}

    def test_six_rungs_differ_only_in_the_offset(self):
        rungs = self._rungs()
        want = {
            f"river-baseflow5+tide-{t}-noaacuts+weir-normalweather"
            for t in X.SLR_PAPER_RUNGS
        }
        self.assertEqual(set(rungs), want)
        ref = rungs["river-baseflow5+tide-0ft-noaacuts+weir-normalweather"]
        p201 = X.EXPERIMENTS_BY_DOMAIN["nj2w_bed2026"][P26_201]
        self.assertEqual(
            _changed(ref, p201),
            {
                "subgrid_from",
                "waves",
                "weir_from",
                "meteo_from",
                "rain",
                "infiltration",
                "cnb_effective",
                "calm",
            },
        )
        self.assertEqual(ref.subgrid_from, DOMAINS[D26].face_z_from)
        self.assertEqual(ref.weir_from, X._NJ2_NW_WEIR)
        for k, e in rungs.items():
            with self.subTest(arm=k):
                self.assertEqual(k.split("+"), sorted(k.split("+")))
                self.assertEqual(_changed(e, ref), set() if e is ref else {"calm"})
                self.assertEqual(
                    _changed(e.calm, ref.calm, ())
                    - {"offset_m", "boundary", "level_m"},
                    set(),
                )
                s = X.SLR_PAPER_RUNGS[
                    k.split("+")[1].removeprefix("tide-").removesuffix("-noaacuts")
                ][0]
                self.assertEqual(e.calm.offset_m, s)
                self.assertAlmostEqual(
                    e.calm.level_m, round(s + X._NJ2_TIDE_MEAN_OFFSET, 3)
                )
                self.assertEqual(
                    (e.calm.tstart, e.calm.tstop, e.calm.dtmapout, e.calm.dtmaxout),
                    ("20121012 000000", "20121113 000000", 3600.0, 10800.0),
                )
                self.assertEqual(e.calm.baseflow, str(X.BIGRIVERS_CSV))

    def test_offsets(self):
        # D3: STAP 2025 Table B2 (Atlantic City, ~50 %): 2020 0.12, 2030 0.21 m above 2005; + 0.059 NTDE -> 2005
        self.assertEqual(round(0.12 + 0.6 * (0.21 - 0.12) + 0.059, 3), 0.233)
        self.assertEqual(
            [v[0] for v in X.SLR_PAPER_RUNGS.values()],
            [0.0, 0.233, 0.459, 0.61, 0.939, 1.22],
        )

    def test_tide_files_are_p000_plus_s(self):
        import netCDF4

        f0 = X.SLR_PAPER_TIDE_DIR / "sfincs_netbndbzsbzifile_tide_noaacuts_nj2_p000.nc"
        with netCDF4.Dataset(f0) as d:
            z0, t0 = d["zs"][:].filled(np.nan), d["time"][:]
        for s, tag in X.SLR_PAPER_RUNGS.values():
            with netCDF4.Dataset(
                X.SLR_PAPER_TIDE_DIR
                / f"sfincs_netbndbzsbzifile_tide_noaacuts_nj2_{tag}.nc"
            ) as d:
                self.assertTrue(np.array_equal(d["time"][:], t0))
                self.assertTrue(
                    np.allclose(d["zs"][:].filled(np.nan) - z0, s, atol=1e-12, rtol=0),
                    tag,
                )
                self.assertEqual(float(d.getncattr("offset_m")), s)

    def test_baseflow_rule_picks_the_five_big_rivers(self):
        big = pd.read_csv(X.BIGRIVERS_CSV, dtype={"site": str})
        full = pd.read_csv(
            X.DATA / "nj2_design" / "baseflow" / "baseflow_normalweather_nj2.csv",
            dtype={"site": str},
        )
        on = set(big.site[big.q_used > 0])
        self.assertEqual(on, set(full.site[full.q_used >= X.BASEFLOW_MIN_M3S]))
        self.assertEqual(on, set(big.site[big.q_full >= X.BASEFLOW_MIN_M3S]))
        self.assertEqual(
            on, {"01463500", "01474500", "01389890", "01400500", "01481500"}
        )
        kept = big[big.q_used > 0]
        self.assertTrue(np.array_equal(kept.q_used.values, kept.q_full.values))
        self.assertTrue(np.array_equal(big[["x", "y"]].values, full[["x", "y"]].values))


class TestPaperForcingFiles(unittest.TestCase):
    def test_epoch_table(self):
        e = pd.read_csv(X.EPOCH_POINT_TABLE_NJ2)
        s = pd.read_csv(
            X.DATA
            / "nj2_design"
            / "boundary_offsets"
            / "support_point_slr_stap2025_nj2.csv"
        )
        self.assertEqual(len(e), 244)
        self.assertTrue((e.epoch_1992_to_2012_m == 0.115).all())
        self.assertTrue(
            np.array_equal(e[["lon", "lat"]].values, s[["lon", "lat"]].values)
        )

    def test_discharge_files_keep_the_template_sources(self):
        import xarray as xr

        if not X.SANDY_DISCHARGE_IV.exists():
            self.skipTest("IV discharge file not built")
        for f in (X.SANDY_DISCHARGE_IV, X.SANDY_DISCHARGE_ZERO):
            with xr.open_dataset(f) as d:
                self.assertEqual(d.discharge.dims, ("time", "stations"))
                self.assertEqual(d.sizes["stations"], 61)
                t = pd.DatetimeIndex(d.time.values)
                self.assertEqual(t[0], pd.Timestamp("2012-10-28 00:00"))
                self.assertGreaterEqual(t[-1], pd.Timestamp("2012-10-31 00:00"))
                self.assertTrue((np.diff(t.values) == np.timedelta64(15, "m")).all())
                q = d.discharge.values
                self.assertTrue(np.isfinite(q).all() and (q >= 0).all())
                if f == X.SANDY_DISCHARGE_ZERO:
                    self.assertFalse(q.any())
                else:
                    self.assertGreater(
                        q.sum(axis=1).max(), 1000.0
                    )  # Trenton alone crests ~ 700 m3/s
                if TEMPLATE_SRC.exists():
                    with xr.open_dataset(TEMPLATE_SRC) as tpl:
                        for k in ("stations", "x", "y", "area_scale"):
                            self.assertTrue(
                                np.array_equal(d[k].values, tpl[k].values), k
                            )


class TestRunEnvStamp(unittest.TestCase):
    """engine.txt carries the run environment (paper audit A3 robustness #1; nj_sfincs.run.stamp_run_env)."""

    def test_stamp_is_parsed_and_idempotent(self):
        import os
        import tempfile
        from pathlib import Path

        from nj_sfincs import provenance, run

        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            (d / "engine.txt").write_text(
                "label              bin:x@1234abcd\nthreads            64\n"
            )
            (d / "provenance.txt").write_text(
                "RUN PROVENANCE\n\n[engine]\n  label    bin:x@1234abcd   <- engine.txt\n"
            )
            (d / "sfincs.log").write_text(
                "   nj-swomp-2 wavefront sweep, levels per direction: 1 2 3 4\n"
            )
            old = os.environ.get("NJ_SWOMP_WAVEFRONT")
            os.environ["NJ_SWOMP_WAVEFRONT"] = "1"
            try:
                run.stamp_run_env(d)
                run.stamp_run_env(d)
            finally:
                if old is None:
                    os.environ.pop("NJ_SWOMP_WAVEFRONT")
                else:
                    os.environ["NJ_SWOMP_WAVEFRONT"] = old
            rec = provenance.read_engine(d)
            self.assertEqual(rec["label"], "bin:x@1234abcd")
            for k in run.RUN_ENV_KEYS:
                self.assertIn(k, rec)
            self.assertEqual(rec["nj_swomp_wavefront"], "1")
            self.assertEqual(rec["swomp_wavefront_log"], "yes")
            self.assertRegex(rec["repo_commit"], r"^([0-9a-f]{40}|unknown)$")
            lines = (d / "engine.txt").read_text().splitlines()
            self.assertEqual(len(lines), 2 + len(run.RUN_ENV_KEYS))  # idempotent
            self.assertEqual(
                (d / "provenance.txt").read_text().count("(run env)"),
                len(run.RUN_ENV_KEYS),
            )


if __name__ == "__main__":
    unittest.main()
