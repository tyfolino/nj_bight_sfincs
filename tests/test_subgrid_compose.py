"""nj_sfincs.subgrid_compose: subgrid blocks from the rule-bed composer (nj3r, S3).

Synthetic sources on a toy frame rotated as nj3r's (320.833°): two planar R1 tiers (the
first covers only the west half), random-valued R2 / R3 eHydro / R4 / R6 / R8 products
on a north-up 2 m lattice, one mapped-water polygon and a random 30 m R9 n raster.
Pinned:

* the composer on hydromt's ROTATED block lattice equals point sampling of every source
  at hydromt's own pixel centres (``xc`` / ``yc``) through the inverse affine, run
  through the same ``bedrules.compose_products`` — z and src, every pixel (R1 to 1 mm on
  the planes away from the first tier's edge); the R3 sounding tier lands inside the
  water polygon (the inverted-bbox trap of ``build_bed_rules._polys_on`` would drop it);
* the source index names the product whose value the pixel holds;
* R9: n = 0.02 exactly where a water-bed source won, the R9 product elsewhere;
* end to end on a toy 3-level quadtree through ``ComposedSubgridBuilder`` (2 workers):
  the src tif sits on the dep tif's lattice, every product-won pixel of the dep tif
  holds that product's value under its centre, manning is 0.02 under water-bed sources,
  every face has finite tables, a box build touches only its blocks, and the parallel
  builder's module functions are restored afterwards.
~80 s (two toy builds, spawned workers), < 1 GB.
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import numpy as np

import nj_sfincs  # noqa: F401  (pyproj before hydromt_sfincs)

EPSG = 32618
X0, Y0, DX, ROT = 500_000.0, 4_400_000.0, 200.0, 320.833
MMAX, NMAX = 8, 6
PX, NRMAX = 4, 16  # 4 cells per block at 4 px


def _frame_xy(u, v):
    th = np.deg2rad(ROT)
    return X0 + np.cos(th) * u - np.sin(th) * v, Y0 + np.sin(th) * u + np.cos(th) * v


def _frame_bounds(pad=300.0):
    us = np.array([0, MMAX * DX, 0, MMAX * DX])
    vs = np.array([0, 0, NMAX * DX, NMAX * DX])
    x, y = _frame_xy(us, vs)
    return x.min() - pad, y.min() - pad, x.max() + pad, y.max() + pad


XMIN, YMIN, XMAX, YMAX = _frame_bounds()
XMID = 0.5 * (XMIN + XMAX)


def plane1(x, y):
    return 2.0 + 0.004 * (x - XMIN) - 0.003 * (y - YMIN)


def plane2(x, y):
    return -4.0 + 0.002 * (x - XMIN) + 0.001 * (y - YMIN)


def _write(path, a, T, nodata=np.nan):
    import rasterio

    with rasterio.open(path, "w", driver="GTiff", height=a.shape[0], width=a.shape[1], count=1,
                       dtype=a.dtype, crs=f"EPSG:{EPSG}", transform=T, nodata=nodata) as d:  # fmt: skip
        d.write(a, 1)


def _make_sources(root: Path):
    import geopandas as gpd
    import shapely
    from rasterio.transform import from_origin

    from nj_sfincs import subgrid_compose as sc

    rng = np.random.default_rng(7)
    # R1 tiers on a 1 m lattice: tier 1 west half only (nodata -9999), tier 2 everywhere
    res = 1.0
    w, h = int((XMAX - XMIN) / res), int((YMAX - YMIN) / res)
    T1 = from_origin(XMIN, YMAX, res, res)
    xs = XMIN + res * (np.arange(w) + 0.5)
    ys = YMAX - res * (np.arange(h) + 0.5)
    xx, yy = np.meshgrid(xs, ys)
    t1 = plane1(xx, yy).astype("float32")
    t1[xx > XMID] = -9999.0
    _write(root / "tier1.tif", t1, T1, -9999.0)
    _write(root / "tier2.tif", plane2(xx, yy).astype("float32"), T1, -9999.0)
    del xx, yy, t1
    # products: random values on a north-up 2 m lattice, each in its own patch
    pres = 2.0
    pw, ph = int((XMAX - XMIN) / pres), int((YMAX - YMIN) / pres)
    TP = from_origin(XMIN, YMAX, pres, pres)
    W, H = XMAX - XMIN, YMAX - YMIN
    patches = {  # product: (fractional box x0, y0, x1, y1 of the bounds, value range)
        "r2_lidar": ((0.05, 0.05, 0.75, 0.75), (1.0, 6.0)),
        "r3_ehydro": ((0.30, 0.30, 0.95, 0.95), (-12.0, -6.0)),
        "r6_lakes": ((0.55, 0.10, 0.80, 0.40), (8.0, 9.0)),
        "r4_continuity": ((0.40, 0.40, 0.60, 0.60), (-20.0, -15.0)),
        "r8_buildings": ((0.15, 0.55, 0.35, 0.80), (10.0, 10.0)),
    }
    files = {}
    pxs = XMIN + pres * (np.arange(pw) + 0.5)
    pys = YMAX - pres * (np.arange(ph) + 0.5)
    for prod, ((fx0, fy0, fx1, fy1), (lo, hi)) in patches.items():
        a = rng.uniform(lo, hi, (ph, pw)).astype("float32")
        inx = (pxs >= XMIN + fx0 * W) & (pxs <= XMIN + fx1 * W)
        iny = (pys >= YMIN + fy0 * H) & (pys <= YMIN + fy1 * H)
        a[~(iny[:, None] & inx[None, :])] = np.nan
        f = root / f"{prod}.tif"
        _write(f, a, TP)
        files[prod] = str(f)
    files["r5_sections"] = str(root / "absent.tif")  # missing: says nothing
    # mapped water: a polygon over the NE part (R3 eHydro only counts inside it)
    poly = shapely.box(XMIN + 0.45 * W, YMIN + 0.35 * H, XMIN + 0.9 * W, YMIN + 0.9 * H)
    gpd.GeoDataFrame(geometry=[poly], crs=f"EPSG:{EPSG}").to_file(root / "water.gpkg")
    # R9 n on 30 m, covering all but a southern strip
    mres = 30.0
    mw, mh = int(W / mres) + 1, int(0.8 * H / mres)
    man = rng.uniform(0.03, 0.15, (mh, mw)).astype("float32")
    _write(root / "manning.tif", man, from_origin(XMIN, YMAX, mres, mres))
    return sc.ComposeSources(
        date="2026",
        base_tiers=(str(root / "tier1.tif"), str(root / "tier2.tif")),
        product_files=files,
        water_gpkg=str(root / "water.gpkg"),
        manning_tif=str(root / "manning.tif"),
    ), poly


def _point_sample(path, x, y):
    """Pixel under each point through the inverse affine (NaN outside / nodata)."""
    import rasterio

    with rasterio.open(path) as d:
        a = d.read(1).astype("float64")
        nod = d.nodata
        col, row = ~d.transform * (x, y)
    r, c = np.floor(row).astype(int), np.floor(col).astype(int)
    ok = (r >= 0) & (r < a.shape[0]) & (c >= 0) & (c < a.shape[1])
    out = np.full(x.shape, np.nan)
    out[ok] = a[r[ok], c[ok]]
    if nod is not None and np.isfinite(nod):
        out[out == nod] = np.nan
    return out


def _rotated_block(refi=8, uv=False):
    from hydromt_sfincs import utils

    return utils.make_regular_grid(x0=X0, y0=Y0, dx=DX, dy=DX, mmax=MMAX, nmax=NMAX, rotation=ROT,
                                   mmin=0, nmin=0, refi=refi, uv_points=uv, crs=EPSG)  # fmt: skip


class TestComposerOnRotatedLattice(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.cs, cls.poly = _make_sources(cls.root)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def _expected(self, da):
        """compose_products on sources POINT-SAMPLED at hydromt's pixel centres."""
        import shapely

        from nj_sfincs import bedrules as br

        X, Y = da["xc"].values, da["yc"].values
        z1 = np.where(X <= XMID, plane1(X, Y), np.nan)
        z = np.where(np.isfinite(z1), z1, plane2(X, Y))
        src = np.full(X.shape, br.BASE_ID, np.uint8)
        water = shapely.contains_xy(self.poly, X, Y)

        def read(prod):
            f = self.cs.product_files.get(prod)
            if not f or not Path(f).exists():
                return None
            a = _point_sample(f, X, Y)
            return a if np.isfinite(a).any() else None

        return br.compose_products(z, src, read, water), water, X, Y

    def test_matches_affine_point_sampling(self):
        from nj_sfincs import bedrules as br
        from nj_sfincs import subgrid_compose as sc

        for uv in (False, True):
            da = _rotated_block(uv=uv)
            T = sc.lattice_transform(da)
            self.assertNotEqual(T.b, 0.0)  # really rotated
            self.assertGreater(T.e, 0.0)  # rows run "up": a north-up bbox inverts
            z, src = sc.compose_on(T, da.shape, self.cs)
            (ze, se), water, X, Y = self._expected(da)
            np.testing.assert_array_equal(src, se)
            prod = src != br.BASE_ID
            np.testing.assert_allclose(z[prod], ze[prod], rtol=0, atol=1e-5)
            # R1 bilinear on a plane: exact but within a pixel of tier 1's edge
            far = (src == br.BASE_ID) & (np.abs(X - XMID) > 3.0)
            np.testing.assert_allclose(z[far], ze[far], rtol=0, atol=1e-3)
            # the sounding tier won somewhere, only in water
            eh = src == br.BY_NAME["r3_ehydro"].id
            self.assertGreater(eh.sum(), 100)
            self.assertTrue(water[eh].all())
            self.assertTrue(water.any() and not water.all())

    def test_naive_bbox_would_drop_the_water(self):
        """The trap this module exists to avoid: ``_polys_on``'s bbox on this frame."""
        from nj_sfincs import subgrid_compose as sc

        da = _rotated_block()
        T, (h, w) = sc.lattice_transform(da), da.shape
        naive = (T.c, T.f + h * T.e, T.c + w * T.a, T.f)
        self.assertGreater(naive[1], naive[3])  # ymin > ymax: an empty read
        b = sc.lattice_bounds(T, (h, w))
        self.assertLess(b[0], b[2])
        self.assertLess(b[1], b[3])
        self.assertTrue(sc.water_on(self.cs.water_gpkg, (h, w), T).any())

    def test_src_names_the_winning_product(self):
        from nj_sfincs import bedrules as br
        from nj_sfincs import subgrid_compose as sc

        da = _rotated_block()
        T = sc.lattice_transform(da)
        z, src = sc.compose_on(T, da.shape, self.cs)
        X, Y = da["xc"].values, da["yc"].values
        seen = set()
        for sid in np.unique(src):
            if sid in (0, br.BASE_ID):
                continue
            prod = br.PRODUCT_OF_ID[int(sid)]
            sel = src == sid
            v = _point_sample(self.cs.product_files[prod], X[sel], Y[sel])
            if prod == "r8_buildings":  # add: ground + 10 m
                self.assertTrue(np.all(v == 10.0))
            else:
                np.testing.assert_allclose(z[sel], v, rtol=0, atol=1e-5, err_msg=prod)
            seen.add(prod)
        self.assertTrue({"r2_lidar", "r3_ehydro", "r4_continuity", "r6_lakes", "r8_buildings"} <= seen, seen)

    def test_manning_override_where_water_sources_win(self):
        from nj_sfincs import bedrules as br
        from nj_sfincs import subgrid_compose as sc

        da = _rotated_block()
        T = sc.lattice_transform(da)
        _z, src = sc.compose_on(T, da.shape, self.cs)
        n = sc.manning_on(T, da.shape, src, self.cs)
        X, Y = da["xc"].values, da["yc"].values
        wet = np.isin(src, br.WATER_IDS)
        self.assertTrue(wet.any() and (~wet).any())
        np.testing.assert_array_equal(n[wet], 0.02)
        ref = _point_sample(self.cs.manning_tif, X, Y)
        dry = ~wet & np.isfinite(ref)
        np.testing.assert_allclose(n[dry], ref[dry].astype(np.float32), rtol=0, atol=1e-7)
        self.assertTrue(np.isnan(n[~wet & np.isnan(ref)]).all())  # hydromt's fallback fills


class TestComposedBuilder(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import geopandas as gpd
        import shapely

        from hydromt_sfincs import SfincsModel
        from nj_sfincs import subgrid_compose as sc
        from nj_sfincs import subgrid_parallel as sp

        cls.tmp = tempfile.TemporaryDirectory()
        root = cls.root = Path(cls.tmp.name)
        cls.cs, _ = _make_sources(root)
        cls.saved = {k: getattr(sp, k) for k in ("worker_init", "run_task", "cell_blocks", "uv_blocks")}

        mesh = root / "mesh"
        sf = SfincsModel(root=str(mesh), mode="w+", write_gis=False)
        cu, cv = 0.5 * MMAX * DX, 0.5 * NMAX * DX
        ref = gpd.GeoDataFrame(
            {"refinement_level": [1, 2]},
            geometry=[shapely.Polygon([_frame_xy(u, v) for u, v in
                                       ((cu - 500, cv - 300), (cu + 500, cv - 300), (cu + 500, cv + 300), (cu - 500, cv + 300))]),
                      shapely.Polygon([_frame_xy(u, v) for u, v in
                                       ((cu - 200, cv - 120), (cu + 200, cv - 120), (cu + 200, cv + 120), (cu - 200, cv + 120))])],
            crs=f"EPSG:{EPSG}",
        )  # fmt: skip
        sf.quadtree_grid.create(x0=X0, y0=Y0, nmax=NMAX, mmax=MMAX, dx=DX, dy=DX, rotation=ROT,
                                epsg=EPSG, refinement_polygons=ref)  # fmt: skip
        sf.quadtree_elevation.create(elevation_list=[{"elevation": cls.cs.base_tiers[1]}], buffer_cells=0)
        sf.quadtree_mask.create_active(zmin=-100.0, zmax=100.0)
        sf.write()
        params = sp.BuildParams(nr_subgrid_pixels=PX, nrmax=NRMAX)

        def build(name, box=None, params=params):
            d = root / name
            d.mkdir()
            import shutil

            for f in ("sfincs.nc", "sfincs.inp"):
                shutil.copy2(mesh / f, d / f)
            b = sc.ComposedSubgridBuilder(d, cls.cs, params, root / f"work_{name}", box=box, workers=2,
                                          timing=True, tif_threads=1, log=lambda *a, **k: None)  # fmt: skip
            sf = b.open_model()
            arr = b.build(sf)
            return b, arr

        cls.b, cls.arr = build("full")
        g = cls.b.grid
        cls.level = np.asarray(g["level"].values).astype(int) - 1
        cls.nlev = int(cls.level.max()) + 1
        # a box over the frame's first level-0 block only
        p = sc.block_polygon(cls.b.geo.attrs, cls.b.geo.levels[0], sp._block_bounds(cls.b.geo.levels[0], 0, 0))
        c = p.centroid
        bare = sp.BuildParams(nr_subgrid_pixels=PX, nrmax=NRMAX, write_dep_tif=False, write_man_tif=False)
        _b, cls.arr_bare = build("bare", params=bare)
        cls.bbox_b, cls.arr_box = build("box", box=(c.x - 10, c.y - 10, c.x + 10, c.y + 10))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def _tif(self, kind, lev, work="work_full"):
        return self.root / work / "subgrid" / f"{kind}_subgrid_lev{lev}.tif"

    def test_tables_only_build_has_the_same_tables_and_no_tif(self):
        self.assertEqual(set(self.arr), set(self.arr_bare))
        for k, v in self.arr.items():
            np.testing.assert_array_equal(np.asarray(v), np.asarray(self.arr_bare[k]), err_msg=k)
        self.assertEqual(list((self.root / "work_bare").rglob("*.tif")), [])

    def test_module_functions_restored(self):
        from nj_sfincs import subgrid_parallel as sp

        for k, v in self.saved.items():
            self.assertIs(getattr(sp, k), v, k)

    def test_src_tif_on_the_dep_lattice(self):
        import rasterio

        for lev in range(self.nlev):
            with rasterio.open(self._tif("dep", lev)) as d, rasterio.open(self._tif("src", lev)) as s:
                self.assertEqual(d.transform, s.transform)
                self.assertEqual((d.width, d.height), (s.width, s.height))
                self.assertEqual(s.dtypes[0], "uint8")
                a = s.read(1)
                dep = d.read(1)
            self.assertTrue((a > 0).any())
            self.assertTrue(np.array_equal(a > 0, np.isfinite(dep) & (a > 0)))  # src only where dep

    def test_dep_tif_holds_the_winning_product_under_each_centre(self):
        import rasterio

        from nj_sfincs import bedrules as br

        rng = np.random.default_rng(3)
        n_checked = 0
        for lev in range(self.nlev):
            with rasterio.open(self._tif("dep", lev)) as d, rasterio.open(self._tif("src", lev)) as s, \
                    rasterio.open(self._tif("manning", lev)) as m:  # fmt: skip
                dep, src, man, T = d.read(1), s.read(1), m.read(1), d.transform
            rr, cc = np.nonzero(src > br.BASE_ID)
            pick = rng.choice(rr.size, min(400, rr.size), replace=False)
            rr, cc = rr[pick], cc[pick]
            x, y = T * (cc + 0.5, rr + 0.5)
            for sid in np.unique(src[rr, cc]):
                prod = br.PRODUCT_OF_ID[int(sid)]
                sel = src[rr, cc] == sid
                if prod == "r8_buildings":
                    continue
                v = _point_sample(self.cs.product_files[prod], x[sel], y[sel])
                np.testing.assert_allclose(dep[rr[sel], cc[sel]], v, rtol=0, atol=1e-5, err_msg=f"lev{lev} {prod}")
                n_checked += int(sel.sum())
            wet = np.isin(src, br.WATER_IDS)
            np.testing.assert_array_equal(man[wet], np.float32(0.02))
        self.assertGreater(n_checked, 500)

    def test_every_face_has_finite_tables(self):
        for k in ("z_zmin", "z_zmax", "z_volmax"):
            self.assertTrue(np.isfinite(self.arr[k]).all(), k)
        self.assertTrue(np.all(self.arr["z_zmax"] >= self.arr["z_zmin"]))
        self.assertTrue(np.isfinite(self.arr["uv_zmin"]).all())

    def test_box_build_touches_only_its_blocks(self):
        from nj_sfincs import subgrid_parallel as sp

        keep = self.bbox_b._box_blocks
        self.assertEqual(len(keep[0]), 1)
        built = np.zeros(self.arr["z_zmin"].size, bool)
        for lev, ibs in keep.items():
            blocks = sp.cell_blocks(self.bbox_b.geo, lev)
            for ib in ibs:
                if ib in blocks:
                    built[blocks[ib]] = True
        self.assertTrue(built.any() and not built.all())
        np.testing.assert_array_equal(self.arr_box["z_zmin"][built], self.arr["z_zmin"][built])
        np.testing.assert_array_equal(self.arr_box["z_volmax"][built], self.arr["z_volmax"][built])
        self.assertTrue(np.all(self.arr_box["z_zmax"][~built] == 0.0))


if __name__ == "__main__":
    unittest.main()
