"""R6 pass 1 (``build_bed_rules.lake_pool_rows``) with kept-open datasets = the per-lake re-open, bit for bit.

Synthetic case: a geographic (NAD83) lidar tile inside a zip (read through /vsizip/, like a NED 1/9" tile,
GEOID03 heights), a UTM tile with NoData holes, a tidal raster and three geoid grids; lakes from a few pixels
(the ``all_touched`` branch) to a few hundred metres, some off every source. The reference is the same
function with every read re-opening its file (``_read_on``, the pre-2026-12-20 path); the cached path must
give identical rows, also with the lakes in another order and split across chunks (warm cache).
"""

import importlib.util
import math
import os
import random
import shutil
import tempfile
import unittest
import zipfile
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
SCRIPT = Path(os.environ.get("R6_SCRIPT", REPO / "scripts/build_bed_rules.py"))


def _mod():
    spec = importlib.util.spec_from_file_location("build_bed_rules_r6test", SCRIPT)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _tif(path, a, T, crs, nodata):
    import rasterio

    with rasterio.open(path, "w", driver="GTiff", height=a.shape[0], width=a.shape[1], count=1,
                       dtype=a.dtype, crs=crs, transform=T, nodata=nodata) as ds:  # fmt: skip
        ds.write(a, 1)


def _same(r1, r2):
    if r1.keys() != r2.keys():
        return False
    for k in r1:
        u, v = r1[k], r2[k]
        if isinstance(u, float) and isinstance(v, float) and math.isnan(u) and math.isnan(v):
            continue
        if u != v:
            return False
    return True


class TestR6LakeCache(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from pyproj import Transformer
        from rasterio.transform import from_origin
        from shapely.geometry import Point, box

        cls.m = m = _mod()
        cls.tmp = Path(tempfile.mkdtemp(prefix="r6cache_"))
        rng = np.random.default_rng(7)
        x0, y1 = 550000.0, 4480000.0  # UTM 18N, the smoke box corner
        # source 1: UTM, 1 m, NoData holes; covers the west half
        a = (5 + rng.normal(0, 0.3, (1500, 900))).astype(np.float32)
        a[200:400, 100:300] = -9999
        _tif(cls.tmp / "utm.tif", a, from_origin(x0, y1, 1.0, 1.0), "EPSG:32618", -9999)
        # source 2: NAD83 geographic, ~1/9", in a zip, covers everything (GEOID03 heights)
        tr = Transformer.from_crs(32618, 4269, always_xy=True)
        lon0, lat1 = tr.transform(x0 - 200, y1 + 200)
        lon1, lat0 = tr.transform(x0 + 1700, y1 - 1700)
        d = 1 / 32400
        nx, ny = int((lon1 - lon0) / d) + 1, int((lat1 - lat0) / d) + 1
        g = (3 + rng.normal(0, 0.2, (ny, nx))).astype(np.float32)
        g[: ny // 5, : nx // 5] = np.float32(-3.4028234663852886e38)
        _tif(cls.tmp / "ned.tif", g, from_origin(lon0, lat1, d, d), "EPSG:4269", float(np.float32(-3.4028234663852886e38)))
        with zipfile.ZipFile(cls.tmp / "ned.zip", "w", zipfile.ZIP_DEFLATED) as zf:
            zf.write(cls.tmp / "ned.tif", "ned.tif")
        (cls.tmp / "ned.tif").unlink()
        # tidal raster (25 m) and geoid grids (geographic, smooth)
        tid = np.zeros((80, 80), np.uint8)
        tid[:, 40:] = 1
        (cls.tmp / "datums").mkdir()
        _tif(cls.tmp / "datums/tidal_nj3r.tif", tid, from_origin(x0 - 100, y1 + 100, 25.0, 25.0), "EPSG:32618", 0)
        # MHHW (12-22 lake rule: tidal only if the pool is <= MHHW + 0.25 m), same grid
        _tif(cls.tmp / "datums/mhhw_navd88_nj3r.tif", np.full((80, 80), 0.8, np.float32),
             from_origin(x0 - 100, y1 + 100, 25.0, 25.0), "EPSG:32618", -9999)  # fmt: skip
        lon, lat = np.meshgrid(np.linspace(0, 1, 40), np.linspace(0, 1, 40))
        cls.geoids = {}
        for k, (name, off) in enumerate((("GEOID03", -33.1), ("GEOID09", -33.0), ("GEOID12B", -32.9))):
            p = cls.tmp / f"{name}.tif"
            _tif(p, (off + 0.05 * k * lon + 0.02 * lat).astype(np.float32),
                 from_origin(lon0 - 0.01, lat1 + 0.01, (lon1 - lon0 + 0.02) / 40, (lat1 - lat0 + 0.02) / 40),
                 "EPSG:4269", None)  # fmt: skip
            cls.geoids[name] = p
        m.OUT, m.GEOID_GRIDS = cls.tmp, cls.geoids
        cls.srcs = [
            dict(name="utm", vrt=str(cls.tmp / "utm.tif"), factor=1.0, geoid="GEOID12B",
                 bounds=(x0, y1 - 1500, x0 + 900, y1)),
            dict(name="ned", vrt=f"/vsizip/{cls.tmp}/ned.zip/ned.tif", factor=1.0, geoid="GEOID03",
                 bounds=(x0 - 200, y1 - 1700, x0 + 1700, y1 + 200)),
        ]  # fmt: skip
        lakes = []
        for i in range(40):
            cx, cy = x0 + rng.uniform(20, 1480), y1 - rng.uniform(20, 1480)
            r = float(rng.choice([1.2, 4.0, 15.0, 60.0, 180.0]))
            geom = Point(cx, cy).buffer(r) if i % 3 else box(cx - r, cy - r, cx + r * 1.7, cy + r)
            lakes.append((f"lake{i:02d}", geom))
        lakes.append(("off_every_source", box(x0 + 5000, y1 - 9000, x0 + 5100, y1 - 8900)))
        cls.lakes = lakes

    @classmethod
    def tearDownClass(cls):
        cls.m._DS_CACHE.clear()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def _reference(self):
        m = self.m
        cached = m._read_on_cached
        m._read_on_cached = m._read_on  # the per-lake re-open
        try:
            return m.lake_pool_rows((self.lakes, self.srcs, 3.0))
        finally:
            m._read_on_cached = cached

    def test_cached_rows_identical_in_any_order(self):
        m = self.m
        ref = self._reference()
        self.assertTrue(any(r["source"] == "ned" for r in ref) and any(r["source"] == "utm" for r in ref))
        self.assertTrue(any(isinstance(r["pool"], float) and math.isnan(r["pool"]) for r in ref))
        m._DS_CACHE.clear()
        m._r6_worker_init()
        got = m.lake_pool_rows((self.lakes, self.srcs, 3.0))
        self.assertEqual(len(got), len(ref))
        for a, b in zip(ref, got, strict=True):
            self.assertTrue(_same(a, b), (a, b))
        # another order, two chunks, warm cache: the same rows lake by lake
        order = list(range(len(self.lakes)))
        random.Random(3).shuffle(order)
        walk = [self.lakes[k] for k in order]
        done = m.lake_pool_rows((walk[:17], self.srcs, 3.0)) + m.lake_pool_rows((walk[17:], self.srcs, 3.0))
        back = [None] * len(walk)
        for k, r in zip(order, done, strict=True):
            back[k] = r
        for a, b in zip(ref, back, strict=True):
            self.assertTrue(_same(a, b), (a, b))
        self.assertIn(f"/vsizip/{self.tmp}/ned.zip/ned.tif", m._DS_CACHE)


if __name__ == "__main__":
    unittest.main()
