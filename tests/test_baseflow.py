"""``CalmForcing.baseflow`` (2026-11-27): constant river flows on a calm tide arm (logs/baseflow_2026-11-27/)."""

from __future__ import annotations

import dataclasses
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

from nj_sfincs import calm
from nj_sfincs.config import CalmForcing

X = np.array([500_000.0, 510_000.0, 520_000.0])
Y = np.array([4_400_000.0, 4_410_000.0, 4_420_000.0])


def _staged(d: Path) -> None:
    """A staged dir with a 3-source Sandy-style discharge file (peaks 10 / 700 / 5 m3/s)."""
    t = pd.date_range("2012-10-26", periods=4, freq="D")
    q = np.array(
        [[1.0, 400.0, 1.0], [5.0, 500.0, 2.0], [10.0, 700.0, 5.0], [3.0, 600.0, 2.0]]
    )
    ds = xr.Dataset(
        {"discharge": (("time", "stations"), q)},
        coords={
            "time": t,
            "stations": np.arange(3),
            "x": ("stations", X),
            "y": ("stations", Y),
            "area_scale": ("stations", np.ones(3)),
        },
    )
    ds.to_netcdf(
        d / calm.SRC_FILE,
        encoding={
            "time": {"units": "minutes since 2012-10-12 00:00:00", "dtype": "float64"}
        },
    )


def _csv(d: Path, q=(2.0, 250.0, 1.5), dx=0.0) -> Path:
    p = d / "bf.csv"
    pd.DataFrame({"station": range(3), "x": X + dx, "y": Y, "q_used": q}).to_csv(
        p, index=False
    )
    return p


def _cfg(p: Path | None) -> CalmForcing:
    return CalmForcing(
        0.144,
        "x.nc",
        "20121012 000000",
        "20121018 120000",
        level_m=0.07,
        baseflow=str(p) if p else None,
    )


class TestWriteBaseflow(unittest.TestCase):
    def test_constant_series_replaces_sandy(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            _staged(d)
            rec = calm.write_baseflow(d, _cfg(_csv(d)))
            with xr.open_dataset(d / calm.SRC_FILE) as o:
                q = o["discharge"].transpose("time", "stations").values
                tt = pd.DatetimeIndex(o["time"].values)
                self.assertEqual(
                    list(tt),
                    [pd.Timestamp("2012-10-12"), pd.Timestamp("2012-10-18 12:00")],
                )
                np.testing.assert_allclose(q, [[2.0, 250.0, 1.5]] * 2)
                np.testing.assert_array_equal(
                    o["x"].values, X
                )  # the template's sources, untouched
            self.assertEqual(rec["sources"], 3)
            self.assertAlmostEqual(rec["sum_m3s"], 253.5)

    def test_refuses_other_template_or_bad_flow(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            _staged(d)
            with self.assertRaises(SystemExit):  # a point moved 5 m
                calm.write_baseflow(d, _cfg(_csv(d, dx=5.0)))
            with self.assertRaises(SystemExit):  # negative flow
                calm.write_baseflow(d, _cfg(_csv(d, q=(1.0, -1.0, 1.0))))
            with self.assertRaises(SystemExit):  # nan flow
                calm.write_baseflow(d, _cfg(_csv(d, q=(1.0, np.nan, 1.0))))
            p = d / "short.csv"
            pd.read_csv(_csv(d)).iloc[:2].to_csv(p, index=False)
            with self.assertRaises(SystemExit):  # 2 rows for 3 sources
                calm.write_baseflow(d, _cfg(p))

    def test_hardlinked_file_not_written_through(self):
        with tempfile.TemporaryDirectory() as t:
            d, o = Path(t), Path(t) / "other"
            o.mkdir()
            _staged(d)
            (o / "link.nc").hardlink_to(d / calm.SRC_FILE)
            before = (o / "link.nc").read_bytes()
            calm.write_baseflow(d, _cfg(_csv(d)))
            self.assertEqual((o / "link.nc").read_bytes(), before)

    def test_apply_keeps_the_source_file_and_key_only_with_baseflow(self):
        src = Path(calm.__file__).read_text()
        self.assertIn("keep = (SRC_FILE,) if cfg.baseflow is not None else ()", src)
        self.assertIn("a still arm cannot carry baseflow", src)


class TestRegistry(unittest.TestCase):
    def test_twin_differs_only_in_baseflow(self):
        from nj_sfincs import domain, experiments

        if "nj2w_bed2026" not in domain.DOMAINS:
            self.skipTest("nj2w_bed2026 not registered")
        reg = experiments.EXPERIMENTS_BY_DOMAIN["nj2w_bed2026"]
        parent = reg["tide-0ft-msl2026-spring6d+weir-normalweather"]
        twin = reg["river-baseflow+tide-0ft-msl2026-spring6d+weir-normalweather"]
        self.assertTrue(Path(twin.calm.baseflow).name.endswith(".csv"))
        self.assertIsNone(parent.calm.baseflow)
        self.assertEqual(dataclasses.replace(twin.calm, baseflow=None), parent.calm)
        diff = {
            f.name
            for f in dataclasses.fields(twin)
            if getattr(twin, f.name) != getattr(parent, f.name)
        }
        self.assertEqual(diff, {"name", "description", "calm"})

    def test_shipped_table_matches_template_sources(self):
        from nj_sfincs import experiments

        tab = pd.read_csv(experiments.BASEFLOW_CSV)
        self.assertEqual(len(tab), 61)
        self.assertTrue(np.isfinite(tab["q_used"]).all() and (tab["q_used"] >= 0).all())
        trenton = tab[tab["site"] == 1463500]
        self.assertEqual(len(trenton), 1)
        self.assertGreater(
            float(trenton["q_used"].iloc[0]), 100.0
        )  # the Delaware, not a creek


if __name__ == "__main__":
    unittest.main()
