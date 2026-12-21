"""The nj3r grid rules in ``nj_sfincs.model`` (2026-12-19): the edge rule, its raster
sampler, and the frame fitted to region ∪ ``Domain.frame_regions``.

* an outflow edge below the fill level closes, one above it stays open, a non-outflow face
  never changes, and a face with no level is left alone;
* the sampler reads the nearest pixel through the affine, NaN off the raster;
* with no extra polygons the frame region IS the region file (old domains unchanged);
  with one, the frame polygon covers both and the region file is untouched.

No mesh, < 1 s.
"""

from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np

import nj_sfincs  # noqa: F401  (pyproj before hydromt_sfincs)
from nj_sfincs import model

EPSG = 32618


class TestEdgeRule(unittest.TestCase):
    def test_close_below_open_above(self):
        mask = np.array([3, 3, 3, 1, 2, 0, 3])
        zb = np.array([2.0, 6.0, 5.0, -3.0, -9.0, 1.0, 1.0])
        lev = np.array([5.0, 5.0, 5.0, 5.0, 5.0, 5.0, np.nan])
        new, n = model.close_edges_below_level(mask, zb, lev)
        self.assertEqual(new.tolist(), [1, 3, 3, 1, 2, 0, 3])
        self.assertEqual(n, 1)
        self.assertEqual(mask.tolist(), [3, 3, 3, 1, 2, 0, 3])  # input untouched


class TestSampleRaster(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import rasterio
        from rasterio.transform import from_origin

        cls.tmp = Path(tempfile.mkdtemp(prefix="nj3r_rules_"))
        cls.tif = cls.tmp / "lev.tif"
        a = np.arange(12, dtype="float32").reshape(3, 4)  # rows top->bottom
        with rasterio.open(
            cls.tif,
            "w",
            driver="GTiff",
            width=4,
            height=3,
            count=1,
            dtype="float32",
            crs=f"EPSG:{EPSG}",
            transform=from_origin(500_000, 4_400_300, 100, 100),
        ) as dst:
            dst.write(a, 1)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_nearest_pixel_and_off_raster(self):
        fx = np.array([500_050.0, 500_350.0, 500_150.0, 499_900.0, 500_050.0])
        fy = np.array([4_400_250.0, 4_400_050.0, 4_400_150.0, 4_400_250.0, 4_399_950.0])
        v = model.sample_raster_at(self.tif, EPSG, fx, fy)
        self.assertEqual(v[:3].tolist(), [0.0, 11.0, 5.0])
        self.assertTrue(np.isnan(v[3]) and np.isnan(v[4]))


class TestFrameRegion(unittest.TestCase):
    def setUp(self):
        import geopandas as gpd
        import shapely

        self.tmp = Path(tempfile.mkdtemp(prefix="nj3r_frame_"))
        self.region = self.tmp / "region.geojson"
        self.band = self.tmp / "band.geojson"
        gpd.GeoDataFrame(
            geometry=[shapely.box(-74.2, 39.5, -74.1, 39.6)], crs=4326
        ).to_file(self.region)
        gpd.GeoDataFrame(
            geometry=[shapely.box(-74.05, 39.5, -73.9, 39.6)], crs=4326
        ).to_file(self.band)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_no_extra_is_the_region_itself(self):
        self.assertEqual(
            model.frame_region_file(self.region, (), self.tmp / "out"), self.region
        )
        self.assertFalse((self.tmp / "out").exists())

    def test_union_covers_both(self):
        import geopandas as gpd
        import shapely

        out = model.frame_region_file(self.region, (self.band,), self.tmp / "out")
        g = gpd.read_file(out).to_crs(4326).union_all()
        self.assertTrue(g.contains(shapely.Point(-74.15, 39.55)))
        self.assertTrue(g.contains(shapely.Point(-73.95, 39.55)))
        self.assertAlmostEqual(gpd.read_file(self.region).union_all().bounds[2], -74.1)


class TestGateElevation(unittest.TestCase):
    """The refinement gate list falls back to the face-z list (every domain before nj3r)."""

    def test_fallback_and_override(self):
        from dataclasses import replace
        from unittest import mock

        from nj_sfincs import domain as D
        from nj_sfincs.config import BaseConfig

        with mock.patch.dict("os.environ", {"NJ_DOMAIN": "v1_monmouth"}):
            b = BaseConfig()
        self.assertIsNone(D.DOMAINS["v1_monmouth"].gate_elevation_list)
        self.assertEqual(b.gate_elevation(), b.coarse_elevation())
        g = ({"elevation": "gate.tif"},)
        self.assertEqual(
            replace(b, gate_elevation_list=g).gate_elevation(), [dict(g[0])]
        )

    def test_nj3r_gates_on_the_rule_bed_alone(self):
        from nj_sfincs import domain as D

        d = D.DOMAINS["nj3r"]
        self.assertEqual(len(d.gate_elevation_list), 1)
        self.assertEqual(d.gate_elevation_list[0], d.coarse_elevation_list[0])


if __name__ == "__main__":
    unittest.main()
