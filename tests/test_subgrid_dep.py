"""``validate.core.subgrid_dep``: which bed a run's floodmap is downscaled onto.

The merged all-level bed always wins. Without it, ``dep_subgrid_lev3.tif`` is the
fallback ONLY on a mesh whose finest quadtree level is 3 (v1.5, bit-for-bit as before
2026-12-17); a level-4 mesh (Model 3.0's 12.5 m rivers) without the merged bed RAISES,
whether the finer level shows as a ``dep_subgrid_lev4.tif`` or as ``nr_levels`` in the
run's ``sfincs.nc``. The files here are empty stand-ins: the function only looks.
"""

import tempfile
import unittest
from pathlib import Path

import netCDF4

import nj_sfincs  # noqa: F401  (pyproj before hydromt_sfincs)
from nj_sfincs.validate import core


def _run_dir(root: Path, levels: int, nr_levels: int | None = None) -> Path:
    d = root / f"run{levels}_{nr_levels}"
    (d / "subgrid").mkdir(parents=True)
    for lev in range(levels):
        (d / "subgrid" / f"dep_subgrid_lev{lev}.tif").write_bytes(b"")
    if nr_levels is not None:
        with netCDF4.Dataset(d / "sfincs.nc", "w") as nc:
            nc.setncattr("nr_levels", nr_levels)
    return d


class TestSubgridDep(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_four_levels_fall_back_to_lev3(self):
        for nr in (None, 4):
            with self.subTest(nr_levels=nr):
                d = _run_dir(self.root, 4, nr)
                self.assertEqual(core.finest_subgrid_level(d), 3)
                self.assertEqual(
                    core.subgrid_dep(d), d / "subgrid" / "dep_subgrid_lev3.tif"
                )

    def test_nothing_known_keeps_the_old_answer(self):
        """No tifs, no mesh: the old path (callers test its existence themselves)."""
        d = self.root / "empty"
        d.mkdir()
        self.assertIsNone(core.finest_subgrid_level(d))
        self.assertEqual(core.subgrid_dep(d), d / "subgrid" / "dep_subgrid_lev3.tif")

    def test_five_levels_without_merged_raises(self):
        cases = {
            "lev4 tif + nr_levels 5": (5, 5),
            "lev4 tif, no mesh": (5, None),
            "nr_levels 5, lev4 tif missing": (4, 5),
        }
        for name, (levels, nr) in cases.items():
            with self.subTest(name):
                d = _run_dir(self.root, levels, nr)
                self.assertEqual(core.finest_subgrid_level(d), 4)
                with self.assertRaises(FileNotFoundError) as cm:
                    core.subgrid_dep(d)
                self.assertIn("build_merged_subgrid_dep", str(cm.exception))
                self.assertIn("rebuild_subgrid_parallel", str(cm.exception))

    def test_merged_is_preferred_at_any_depth(self):
        for levels, nr in ((4, 4), (5, 5), (4, 5)):
            with self.subTest(levels=levels, nr_levels=nr):
                d = _run_dir(self.root, levels, nr)
                merged = d / "subgrid" / "dep_subgrid_merged.tif"
                merged.write_bytes(b"")
                self.assertEqual(core.subgrid_dep(d), merged)


if __name__ == "__main__":
    unittest.main()
