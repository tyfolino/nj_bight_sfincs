"""A toy 5-level quadtree, end to end through OUR bed pipeline (PLAN step 6, 2026-12-17).

Model 3.0 adds a level-4 (12.5 m) river band to a 4-level mesh
(``logs/level4_support_2026-12-14/PLAN.md``). This builds the real thing in miniature,
with hydromt-sfincs and no engine run: a 2.0 x 1.6 km rotated frame (200 m level-0
cells, the production rotation 359.183°), an analytic plane with a 30 m channel carved
across it, refinement boxes for levels 1-3 and a 400 x 40 m level-4 strip on the
channel, and the subgrid at 4 pixels per cell (level-4 pixels 3.125 m) in blocks of 16
cells, so the per-level tifs are written block by block as on the real mesh. Pinned:

* ``sfincs.nc`` says ``nr_levels = 5`` (the QUADTREE level count) and every level 0-4
  has faces; ``levels_in`` and ``core.finest_subgrid_level`` both find level 4;
* the per-level tifs NEST (each level's pixel exactly half the next coarser one's,
  origins on whole pixels), and each level's tif has data under each of its faces;
* ⚠️ a hydromt fact, pinned as a canary (found here 2026-12-17, NOT new with level 4):
  hydromt writes each per-level tif from its UV pass (a corner-centred lattice) and
  drops the last ``refi`` pixels, so a level's tif covers frame cells
  ``[m0 - 0.5, m1 + 0.5)``, not ``[m0, m1 + 1)``: the OUTER HALF of the last column /
  row of each run of written blocks is NaN. The tables are not affected (computed in
  memory), and inside the mesh the merged bed fills that half-cell from a coarser
  level; only the grid RECTANGLE's top / right half-cell is NaN in the merged bed;
* the parallel builder (``nj_sfincs.subgrid_parallel``) equals hydromt's serial
  ``quadtree_subgrid.create`` bit for bit at 5 levels: every ``sfincs_subgrid.nc``
  variable and every pixel of every tif;
* without a merged bed, ``core.subgrid_dep`` RAISES on this mesh (lev3 is not the
  finest level); the merged bed (base level 2, 12.5 m) is finite under every active
  face (but for that rectangle-edge half-cell), keeps the level-4 channel, and
  serial == parallel;
* ``core.downscale_floodmap_native`` runs on the merged bed and lands on its lattice.

~20 s, < 1 GB. Prints hydromt's progress lines; that is noise, not failure.
"""

from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

import nj_sfincs  # noqa: F401  (pyproj before hydromt_sfincs)

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import rasterio  # noqa: E402
from build_merged_subgrid_dep import (  # noqa: E402
    _check_aligned,
    _finer_offset,
    build_merged,
    levels_in,
)

EPSG = 32618
X0, Y0, DX, ROT = 500_000.0, 4_400_000.0, 200.0, 359.183
MMAX, NMAX = 10, 8
W, H = MMAX * DX, NMAX * DX
CY = Y0 + 0.5 * H  # the channel's axis (in the unrotated frame; the box is rotated)
CHANNEL_Z, PX, NRMAX, BASE = -3.0, 4, 64, 2  # NRMAX: 16 cells per block at 4 px


def _bed(x, y):
    """A plane from -6 m (south edge) to +4 m (north edge); a 30 m channel at -3 m."""
    z = -6.0 + 10.0 * (y - Y0) / H
    return np.where(np.abs(y - CY) < 15.0, np.minimum(z, CHANNEL_Z), z)


def _write_dem(path: Path) -> None:
    from rasterio.transform import from_origin

    res, margin = 1.0, 100.0
    nx, ny = int((W + 2 * margin) / res), int((H + 2 * margin) / res)
    xs = X0 - margin + res * (np.arange(nx) + 0.5)
    ys = Y0 + H + margin - res * (np.arange(ny) + 0.5)
    xx, yy = np.meshgrid(xs, ys)
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        height=ny,
        width=nx,
        count=1,
        dtype="float32",
        crs=f"EPSG:{EPSG}",
        transform=from_origin(X0 - margin, Y0 + H + margin, res, res),
        nodata=-9999.0,
        tiled=True,
    ) as d:
        d.write(_bed(xx, yy).astype("float32"), 1)


def _refinement():
    """Nested boxes, levels 1-3, and the level-4 strip on the channel. Nested, not
    overlapping to the edge: hydromt crashes on a level with no cells left to refine."""
    import geopandas as gpd
    import shapely

    return gpd.GeoDataFrame(
        {"refinement_level": [1, 2, 3, 4]},
        geometry=[
            shapely.box(X0 + 2.0 * DX, CY - 2.0 * DX, X0 + W - 2.0 * DX, CY + 2.0 * DX),
            shapely.box(X0 + 3.0 * DX, CY - 1.2 * DX, X0 + W - 3.0 * DX, CY + 1.2 * DX),
            shapely.box(X0 + 3.5 * DX, CY - 0.6 * DX, X0 + W - 3.5 * DX, CY + 0.6 * DX),
            shapely.box(X0 + 4.0 * DX, CY - 20.0, X0 + 6.0 * DX, CY + 20.0),
        ],
        crs=f"EPSG:{EPSG}",
    )


def _sample(path: Path, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Pixel values at points, through the (ROTATED) affine — CLAUDE.md §5."""
    with rasterio.open(path) as d:
        a = d.read(1)
        col, row = ~d.transform * (x, y)
    r, c = np.floor(row).astype(int), np.floor(col).astype(int)
    inside = (r >= 0) & (r < a.shape[0]) & (c >= 0) & (c < a.shape[1])
    out = np.full(x.shape, np.nan, dtype="float64")
    out[inside] = a[r[inside], c[inside]]
    return out


def _frame_uv(x, y, lev: int = 0):
    """Points in the grid frame, in units of level-``lev`` cells from the origin."""
    th, d = np.deg2rad(ROT), DX / 2**lev
    u = np.cos(th) * (x - X0) + np.sin(th) * (y - Y0)
    v = -np.sin(th) * (x - X0) + np.cos(th) * (y - Y0)
    return u / d, v / d


def _face_points(xc, yc, size, fu, fv):
    """The point (fu, fv) face-widths from each face centre, along the rotated frame."""
    th = np.deg2rad(ROT)
    ex, ey = np.cos(th), np.sin(th)  # the frame's x axis; its y axis is (-ey, ex)
    return xc + size * (fu * ex - fv * ey), yc + size * (fu * ey + fv * ex)


def _bits_equal(a: np.ndarray, b: np.ndarray) -> bool:
    a, b = np.ascontiguousarray(a), np.ascontiguousarray(b)
    if a.shape != b.shape or a.dtype != b.dtype:
        return False
    if a.dtype.kind == "f":
        u = {4: np.uint32, 8: np.uint64}[a.dtype.itemsize]
        return bool(np.array_equal(a.view(u), b.view(u)))
    return bool(np.array_equal(a, b))


class TestToyFiveLevels(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from hydromt_sfincs import SfincsModel

        from nj_sfincs import subgrid_parallel as sp
        from nj_sfincs.validate import core

        cls.tmp = tempfile.TemporaryDirectory()
        root = cls.root = Path(cls.tmp.name)
        dem = root / "dem.tif"
        _write_dem(dem)
        elev = [{"elevation": str(dem)}]

        mesh = root / "mesh"
        sf = SfincsModel(root=str(mesh), mode="w+", write_gis=False)
        sf.quadtree_grid.create(
            x0=X0,
            y0=Y0,
            nmax=NMAX,
            mmax=MMAX,
            dx=DX,
            dy=DX,
            rotation=ROT,
            epsg=EPSG,
            refinement_polygons=_refinement(),
        )
        sf.quadtree_elevation.create(elevation_list=elev, buffer_cells=0)
        sf.quadtree_mask.create_active(zmin=-100.0, zmax=3.0)
        sf.write()
        g = sf.quadtree_grid.data
        cls.level = np.asarray(g["level"].values).astype(int) - 1  # 1-based in file
        cls.mask = np.asarray(g["mask"].values).astype(int)
        cls.xc, cls.yc = (np.asarray(v) for v in g.ugrid.grid.face_coordinates.T)
        cls.grid = g.ugrid.grid
        params = sp.BuildParams(nr_subgrid_pixels=PX, nrmax=NRMAX)

        # serial: hydromt's own builder, with the BuildParams the parallel one uses
        ser = cls.ser = root / "serial"
        shutil.copytree(mesh, ser)
        sf = SfincsModel(root=str(ser), mode="r+", write_gis=False)
        sf.quadtree_grid.read()
        p = params.as_dict()
        for k in ("roughness_type", "write_dep_tif", "write_man_tif"):
            p.pop(k)
        sf.quadtree_subgrid.create(
            elevation_list=elev,
            roughness_list=[],
            write_dep_tif=True,
            write_man_tif=True,
            **p,
        )
        sf.quadtree_subgrid.write()
        # before any merge: lev3 is not this mesh's finest bed
        try:
            core.subgrid_dep(ser)
            cls.unmerged_raised = None
        except FileNotFoundError as e:
            cls.unmerged_raised = str(e)

        # parallel: as scripts/rebuild_subgrid_parallel.py drives it
        par = cls.par = root / "parallel"
        par.mkdir()
        for f in ("sfincs.nc", "sfincs.inp"):
            shutil.copy2(mesh / f, par / f)
        b = sp.ParallelSubgridBuilder(
            root=par,
            data_libs=[],
            elevation_list=elev,
            roughness_list=[],
            params=params,
            work_dir=root / "work",
            workers=2,
            install_overlay=False,
            timing=False,
            tif_threads=1,
            log=lambda *a, **k: None,
        )
        sf = b.open_model()
        arr = b.build(sf)
        (par / "subgrid").mkdir()
        for t in (root / "work" / "subgrid").glob("*_subgrid_lev*.tif"):
            shutil.copy2(t, par / "subgrid" / t.name)
        sf.quadtree_subgrid._data = b.dataset(arr)
        sf.quadtree_subgrid.write()
        del sf, arr

        cls.merged = build_merged(ser / "subgrid", base_level=BASE)
        cls.merged_par = sp.build_merged_parallel(
            par / "subgrid", workers=2, base_level=BASE, log=lambda *a, **k: None
        )

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_five_quadtree_levels(self):
        import netCDF4

        from nj_sfincs.validate import core

        with netCDF4.Dataset(self.ser / "sfincs.nc") as d:
            self.assertEqual(int(d.getncattr("nr_levels")), 5)
        self.assertEqual(sorted(set(self.level)), [0, 1, 2, 3, 4])
        self.assertEqual(levels_in(self.ser / "subgrid"), (4, 3, 2, 1, 0))
        self.assertEqual(core.finest_subgrid_level(self.ser), 4)

    def test_tifs_nest_and_cover_their_faces(self):
        sg = self.ser / "subgrid"
        with rasterio.open(sg / "dep_subgrid_lev0.tif") as lev0:
            for lev in range(1, 5):
                with rasterio.open(sg / f"dep_subgrid_lev{lev}.tif") as d:
                    _check_aligned(d, lev0, 0, base_level=lev)  # exits if not nested
                    _finer_offset(lev0, d, 2**lev)  # exits if not on whole pixels
        for lev in range(5):
            sel = self.level == lev
            # a quarter in from the lower-left corner: clear of the half-cell edge gap
            x, y = _face_points(self.xc[sel], self.yc[sel], DX / 2**lev, -0.25, -0.25)
            z = _sample(sg / f"dep_subgrid_lev{lev}.tif", x, y)
            self.assertTrue(np.isfinite(z).all(), f"lev{lev}: NaN under its own faces")
        # block-sparse: the lev4 tif has data only in blocks holding a level-4 cell
        with rasterio.open(sg / "dep_subgrid_lev4.tif") as d:
            frac = np.isfinite(d.read(1)).mean()
        self.assertLess(frac, 0.5)

    def test_hydromt_tif_half_cell_canary(self):
        """lev0's tif holds frame cells [-0.5, MMAX - 0.5) x [-0.5, NMAX - 0.5): the
        UV-pass window minus its last ``refi`` pixels (module docstring). If hydromt
        changes this, this test says so — then drop the edge exclusion below."""
        with rasterio.open(self.ser / "subgrid" / "dep_subgrid_lev0.tif") as d:
            a, T = d.read(1), d.transform
        r, c = np.nonzero(np.isfinite(a))
        u, v = _frame_uv(*(T * (c + 0.5, r + 0.5)))
        half_px = 0.5 / PX
        np.testing.assert_allclose(
            [u.min(), u.max(), v.min(), v.max()],
            [
                -0.5 + half_px,
                MMAX - 0.5 - half_px,
                -0.5 + half_px,
                NMAX - 0.5 - half_px,
            ],
            atol=1e-6,
        )

    def test_parallel_equals_serial(self):
        import xarray as xr

        with (
            xr.open_dataset(self.ser / "sfincs_subgrid.nc") as a,
            xr.open_dataset(self.par / "sfincs_subgrid.nc") as b,
        ):
            self.assertEqual(dict(a.sizes), dict(b.sizes))
            self.assertEqual(set(a.data_vars), set(b.data_vars))
            for k in a.data_vars:
                self.assertTrue(_bits_equal(a[k].values, b[k].values), k)
        names = sorted(p.name for p in (self.ser / "subgrid").glob("*_lev*.tif"))
        self.assertEqual(len(names), 10)  # dep + manning, 5 levels
        for n in names:
            with (
                rasterio.open(self.ser / "subgrid" / n) as a,
                rasterio.open(self.par / "subgrid" / n) as b,
            ):
                self.assertEqual(a.transform, b.transform, n)
                self.assertTrue(_bits_equal(a.read(1), b.read(1)), n)

    def test_subgrid_dep_raises_without_the_merged_bed(self):
        from nj_sfincs.validate import core

        self.assertIsNotNone(self.unmerged_raised, "lev3 fallback on a 5-level mesh")
        self.assertIn("build_merged_subgrid_dep", self.unmerged_raised)
        self.assertEqual(core.subgrid_dep(self.ser), self.merged)

    def test_merged_is_finite_under_every_active_face(self):
        act = self.mask > 0
        size = DX / 2.0 ** self.level[act]
        n_edge = 0
        for fu, fv in ((0, 0), (-0.4, -0.4), (0.4, -0.4), (-0.4, 0.4), (0.4, 0.4)):
            x, y = _face_points(self.xc[act], self.yc[act], size, fu, fv)
            z = _sample(self.merged, x, y)
            u, v = _frame_uv(x, y)
            edge = (u >= MMAX - 0.5 - 1e-6) | (v >= NMAX - 0.5 - 1e-6)  # the canary's
            n_edge += int(edge.sum())
            bad = ~np.isfinite(z) & ~edge
            self.assertFalse(bad.any(), (fu, fv, int(bad.sum())))
        self.assertGreater(n_edge, 0)  # the exclusion is exercised, not vacuous

    def test_merged_keeps_the_level4_channel(self):
        sel = self.level == 4
        z = _sample(self.merged, self.xc[sel], self.yc[sel])
        # strip faces on the channel axis read the carved bed, not the -1 m plane
        on_axis = np.abs(self.yc[sel] - CY) < 6.0
        self.assertTrue(on_axis.any())
        np.testing.assert_allclose(z[on_axis], CHANNEL_Z, atol=0.05)

    def test_merged_parallel_equals_serial(self):
        with rasterio.open(self.merged) as a, rasterio.open(self.merged_par) as b:
            self.assertEqual(a.transform, b.transform)
            self.assertTrue(_bits_equal(a.read(1), b.read(1)))

    def test_downscale_native_on_the_merged_bed(self):
        import xarray as xr
        import xugrid as xu

        from nj_sfincs.validate import core

        zs = np.where(self.mask > 0, 0.5, np.nan).astype("float32")
        zsmax = xu.UgridDataArray(
            xr.DataArray(zs, dims=(self.grid.face_dimension,)), self.grid
        )
        out = self.root / "floodmap_hmax_lev3.tif"
        core.downscale_floodmap_native(zsmax, self.merged, out, hmin=0.05, nrmax=64)
        self.assertTrue(core.floodmap_is_native(out, self.merged))
        sel = (self.level == 4) & (np.abs(self.yc - CY) < 6.0)
        h = _sample(out, self.xc[sel], self.yc[sel])
        np.testing.assert_allclose(h, 0.5 - CHANNEL_Z, atol=0.05)
        with rasterio.open(out) as f:
            a = f.read(1)
        self.assertGreater(np.isfinite(a).sum(), 1000)
        self.assertTrue((a[np.isfinite(a)] > 0.05).all())


if __name__ == "__main__":
    unittest.main()
