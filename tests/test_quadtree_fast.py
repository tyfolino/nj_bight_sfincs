"""``nj_sfincs.quadtree_fast``: the fast quadtree refinement builds the SAME mesh as stock hydromt_sfincs
(2026-12-20, logs/mesh_speed_2026-12-20/).

Pinned on a small rotated frame with a synthetic DEM and refinement polygons that exercise every branch
the fast path replaces:

* overlapping polygons of levels 1-3, one with a HOLE, one long thin diagonal, one reaching past the frame;
* zmin / zmax gates (the per-polygon elevation test runs, and a cell's corners can pass a gate its
  parent's corners fail, so polygon ORDER can matter: both orders are built);
* 2:1 balancing (a level-3 patch inside level-0 cells forces neighbour refinement);
* ``pad_cells`` 0 and 1 (``create_quadtree_frame``'s two paths);
* a case built so the polygon ORDER changes the stock mesh (a gated level-2 polygon whose cells pass the
  gate only at level 1, overlapping an ungated level-1 polygon): fast must follow stock in BOTH orders,
  which a "dissolve the polygons per setting" shortcut would not.

Every variable, coordinate and attribute of the stock and fast grid datasets must be exactly equal
(n, m, level, the neighbour arrays, face-node connectivity, node x / y, ...). ~20 s.
"""

from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np

import nj_sfincs  # noqa: F401  (pyproj before hydromt_sfincs)

EPSG = 32618
X0, Y0 = 499_800, 4_399_800


def _region(path: Path) -> None:
    """A tilted quadrilateral (~2.4 x 1.8 km) so hydromt fits a ROTATED frame."""
    import geopandas as gpd
    import shapely

    poly = shapely.Polygon(
        [
            (500_000, 4_400_000),
            (502_400, 4_400_090),
            (502_340, 4_401_800),
            (499_960, 4_401_720),
        ]
    )
    gpd.GeoDataFrame(geometry=[poly], crs=f"EPSG:{EPSG}").to_file(path)


def _dem(path: Path) -> None:
    """10 m DEM: a seaward slope (-6 m .. +6 m west to east) with a channel and a mound, so gated
    polygons keep some cells and drop others."""
    import rasterio
    from rasterio.transform import from_origin

    nx, ny, res = 300, 260, 10.0
    x = X0 + res * (np.arange(nx) + 0.5)
    y = Y0 + 2600 - res * (np.arange(ny) + 0.5)
    xx, yy = np.meshgrid(x, y)
    z = -6 + 12 * (xx - X0) / (nx * res)
    z -= 4 * np.exp(-(((yy - 4_400_900) / 60) ** 2))  # an east-west channel
    z += 5 * np.exp(
        -(((xx - 501_600) ** 2 + (yy - 4_401_300) ** 2) / 150**2)
    )  # a mound
    prof = dict(
        driver="GTiff",
        width=nx,
        height=ny,
        count=1,
        dtype="float32",
        crs=f"EPSG:{EPSG}",
        transform=from_origin(X0, Y0 + 2600, res, res),
        nodata=-9999.0,
    )
    with rasterio.open(path, "w", **prof) as dst:
        dst.write(z.astype("float32"), 1)


def _refinement():
    import geopandas as gpd
    import shapely

    ring = shapely.box(500_400, 4_400_300, 501_400, 4_401_200)
    hole = shapely.box(500_700, 4_400_600, 501_000, 4_400_900)
    diag = shapely.LineString([(500_100, 4_400_150), (502_200, 4_401_650)]).buffer(30)
    rows = [
        # level, zmin, zmax, geometry
        (2, -100.0, 3.0, ring.difference(hole)),  # gated, with a hole
        (3, -1.0, 5.0, diag),  # thin diagonal, gated
        (
            1,
            -99999.0,
            99999.0,
            shapely.box(501_200, 4_400_100, 503_500, 4_401_000),
        ),  # past the frame
        (
            3,
            -8.0,
            3.0,
            shapely.box(501_500, 4_401_200, 501_700, 4_401_400),
        ),  # gate vs the mound
        (2, -99999.0, 99999.0, shapely.box(500_050, 4_401_300, 500_600, 4_401_650)),
        (
            3,
            -99999.0,
            99999.0,
            shapely.box(500_900, 4_401_450, 500_960, 4_401_510),
        ),  # tiny: balancing
    ]
    return gpd.GeoDataFrame(
        {
            "refinement_level": [r[0] for r in rows],
            "zmin": [r[1] for r in rows],
            "zmax": [r[2] for r in rows],
        },
        geometry=[r[3] for r in rows],
        crs=f"EPSG:{EPSG}",
    )


def _arrays(ds) -> dict:
    out = {k: np.asarray(v.values) for k, v in ds.ugrid.to_dataset().variables.items()}
    out["__attrs__"] = dict(ds.attrs)
    return out


class TestQuadtreeFast(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from hydromt_sfincs import SfincsModel
        from nj_sfincs import quadtree_fast
        from nj_sfincs.model import create_quadtree_frame

        cls.tmp = Path(tempfile.mkdtemp(prefix="quadtree_fast_"))
        region = cls.tmp / "region.geojson"
        dem = cls.tmp / "dem.tif"
        _region(region)
        _dem(dem)
        ref = _refinement()
        cls.grids = {}
        for order in ("fwd", "rev"):
            r = ref if order == "fwd" else ref.iloc[::-1].reset_index(drop=True)
            for pad in (0, 1):
                for fast in (False, True):
                    sf = SfincsModel(
                        root=str(cls.tmp / f"{order}{pad}{fast}"), mode="w+"
                    )
                    create_quadtree_frame(
                        sf,
                        region={"geom": str(region)},
                        res=200,
                        rotated=True,
                        crs=EPSG,
                        refinement_polygons=r,
                        elevation_list=[{"elevation": str(dem)}],
                        pad_cells=pad,
                        fast=fast,
                    )
                    cls.grids[(order, pad, fast)] = _arrays(sf.quadtree_grid.data)
        # the patch is scoped: stock methods are back after the block
        from hydromt_sfincs.components.quadtree import quadtree_builder as qb

        cls.restored = all(
            qb.QuadtreeGrid.__dict__[k] is not f
            for k, f in quadtree_fast.PATCHES.items()
        )

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def _assert_same(self, a, b):
        self.assertEqual(sorted(a), sorted(b))
        self.assertEqual(a["__attrs__"], b["__attrs__"])
        for k in a:
            if k == "__attrs__":
                continue
            with self.subTest(var=k):
                self.assertEqual(a[k].dtype, b[k].dtype)
                if a[k].dtype.kind == "f":
                    self.assertTrue(np.array_equal(a[k], b[k], equal_nan=True))
                else:
                    self.assertTrue(np.array_equal(a[k], b[k]))

    def test_fast_equals_stock(self):
        for order in ("fwd", "rev"):
            for pad in (0, 1):
                with self.subTest(order=order, pad=pad):
                    self._assert_same(
                        self.grids[(order, pad, False)], self.grids[(order, pad, True)]
                    )

    def test_case_is_not_trivial(self):
        g = self.grids[("fwd", 0, False)]
        lev = g["level"]
        self.assertEqual(
            set(np.unique(lev)), {1, 2, 3, 4}
        )  # hydromt stores level 0 as 1
        self.assertGreater(lev.size, 500)

    def test_patch_is_scoped(self):
        self.assertTrue(self.restored)


class TestOrderMatters(unittest.TestCase):
    """Stock refinement is order-dependent under zmin / zmax gates; fast keeps that order."""

    @classmethod
    def setUpClass(cls):
        import geopandas as gpd
        import rasterio
        import shapely
        from rasterio.transform import from_origin

        from hydromt_sfincs import SfincsModel
        from nj_sfincs.model import create_quadtree_frame

        cls.tmp = Path(tempfile.mkdtemp(prefix="quadtree_order_"))
        region = cls.tmp / "region.geojson"
        _region(region)
        kw = dict(
            region={"geom": str(region)}, res=200, rotated=True, crs=EPSG, pad_cells=0
        )
        sf = SfincsModel(root=str(cls.tmp / "frame"), mode="w+")
        create_quadtree_frame(
            sf, refinement_polygons=None, elevation_list=None, fast=False, **kw
        )
        at = sf.quadtree_grid.data.attrs
        rot = np.deg2rad(float(at["rotation"]))
        m, n = (
            5,
            4,
        )  # a level-0 cell inside the frame; its centre is a corner of its level-1 children
        xc = at["x0"] + np.cos(rot) * (m + 0.5) * 200 - np.sin(rot) * (n + 0.5) * 200
        yc = at["y0"] + np.sin(rot) * (m + 0.5) * 200 + np.cos(rot) * (n + 0.5) * 200
        # flat 0 m with an 8 m plateau (r 60 m) on that centre: the level-0 corners (141 m away) miss it,
        # the level-1 corner on the centre sits on it
        nx, ny, res = 300, 260, 10.0
        x = X0 + res * (np.arange(nx) + 0.5)
        y = Y0 + 2600 - res * (np.arange(ny) + 0.5)
        xx, yy = np.meshgrid(x, y)
        z = np.where((xx - xc) ** 2 + (yy - yc) ** 2 < 60**2, 8.0, 0.0).astype(
            "float32"
        )
        dem = cls.tmp / "dem.tif"
        with rasterio.open(
            dem,
            "w",
            driver="GTiff",
            width=nx,
            height=ny,
            count=1,
            dtype="float32",
            crs=f"EPSG:{EPSG}",
            transform=from_origin(X0, Y0 + 2600, res, res),
        ) as dst:
            dst.write(z, 1)
        box = shapely.box(xc - 150, yc - 150, xc + 150, yc + 150)
        # a seed: one level-0 cell elsewhere refined first, so level 1 exists when the gated polygon
        # finds nothing at level 0 (stock hydromt raises IndexError otherwise; see test_same_crash)
        xs = at["x0"] + np.cos(rot) * 1.5 * 200 - np.sin(rot) * 1.5 * 200
        ys = at["y0"] + np.sin(rot) * 1.5 * 200 + np.cos(rot) * 1.5 * 200
        seed = ((1, -99999.0, 99999.0), shapely.box(xs - 20, ys - 20, xs + 20, ys + 20))
        gated = ((2, 4.0, 99999.0), box)  # needs a corner above +4 m
        plain = ((1, -99999.0, 99999.0), box)

        def gdf(rows):
            return gpd.GeoDataFrame(
                {
                    "refinement_level": [r[0][0] for r in rows],
                    "zmin": [r[0][1] for r in rows],
                    "zmax": [r[0][2] for r in rows],
                },
                geometry=[r[1] for r in rows],
                crs=f"EPSG:{EPSG}",
            )

        cls.levels = {}
        for order, rows in (
            ("gated_first", [seed, gated, plain]),
            ("plain_first", [seed, plain, gated]),
        ):
            for fast in (False, True):
                sf = SfincsModel(root=str(cls.tmp / f"{order}{fast}"), mode="w+")
                create_quadtree_frame(
                    sf,
                    refinement_polygons=gdf(rows),
                    elevation_list=[{"elevation": str(dem)}],
                    fast=fast,
                    **kw,
                )
                cls.levels[(order, fast)] = _arrays(sf.quadtree_grid.data)
        cls.crash = {}
        for fast in (
            False,
            True,
        ):  # no seed, gated first: stock raises; fast must raise the same
            sf = SfincsModel(root=str(cls.tmp / f"crash{fast}"), mode="w+")
            try:
                create_quadtree_frame(
                    sf,
                    refinement_polygons=gdf([gated, plain]),
                    elevation_list=[{"elevation": str(dem)}],
                    fast=fast,
                    **kw,
                )
                cls.crash[fast] = None
            except Exception as e:  # noqa: BLE001
                cls.crash[fast] = type(e).__name__

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_stock_depends_on_order(self):
        a = self.levels[("gated_first", False)]["level"]
        b = self.levels[("plain_first", False)]["level"]
        self.assertEqual(int(a.max()), 2)  # the gated polygon never reaches level 2 ...
        self.assertEqual(
            int(b.max()), 3
        )  # ... unless the plain one refined its parent first

    def test_same_crash(self):
        self.assertEqual(self.crash[False], "IndexError")
        self.assertEqual(self.crash[True], self.crash[False])

    def test_fast_follows_stock_in_both_orders(self):
        for order in ("gated_first", "plain_first"):
            with self.subTest(order=order):
                TestQuadtreeFast._assert_same(
                    self, self.levels[(order, False)], self.levels[(order, True)]
                )


if __name__ == "__main__":
    unittest.main()
