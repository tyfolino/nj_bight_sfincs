"""Subgrid tables from the rule-bed COMPOSER (Model 3.0 ``nj3r``, Step 2 / S3).

WHAT. ``nj_sfincs.subgrid_parallel.ParallelSubgridBuilder`` with every block's bed and
roughness taken from the ONE ordered painter of ``nj_sfincs.bedrules`` /
``scripts/build_bed_rules.py``, evaluated on that block's own (ROTATED) pixel lattice:

* ``z``  = ``build_bed_rules.base_on`` (R1: the base tiers, first valid wins, bilinear —
  the same reader the 25 m beds use) then ``bedrules.compose_products`` (R2–R8 in
  ``PAINT_ORDER``, each product read NEAREST through the block's affine). hydromt's
  ``merge_multi_dataarrays`` is NOT called: no tier stacking, no forced bilinear on
  later tiers, no first-tier lattice (CLAUDE.md §5). The block lattice is hydromt's own
  (``utils.make_regular_grid``), so the tables are laid out exactly as the serial
  builder's;
* ``src`` = the winning source id per pixel (uint8, 0 = no data → hydromt's IDW fill),
  written per level as ``subgrid/src_subgrid_lev<L>.tif`` beside the dep / manning tifs
  (same lattice, same windows: the uv pass's, minus the last ``refi`` pixels);
* ``n``  = R9: the NLCD lookup product ``r9_manning.tif`` read NEAREST, then n 0.02
  wherever a water-bed source won the pixel (``bedrules.manning_from_src``, ``WATER_IDS``
  = soundings 30–33, R4 40, R5 50, R6 60). Where neither says anything (outside the R9
  frame) hydromt's own fallback applies: 0.04 where z ≥ ``manning_level`` (1 m), else
  0.02 (``run_uv_task``).

THE ROTATION TRAP (CLAUDE.md §5). nj3r's frame is rotated 320.833°; a block's
``raster.transform`` has b, d ≠ 0 and its rows run "up" (e > 0). Every read here goes
through GDAL's warper with that affine (``rasterio.warp.reproject``, which inverts the
full geotransform), and the water mask is rasterised with it too.
``build_bed_rules._polys_on`` cannot be used on such a lattice: it computes the vector
read's bbox as ``(T.c, T.f + h·T.e, T.c + w·T.a, T.f)``, which on this frame is
inverted and returns no polygons — every R3 sounding tier would silently vanish.
:func:`water_on` reads the bbox from the four corners. (A patch for ``_polys_on`` is in
``logs/s3_subgrid_2026-12-20/``.) :func:`lattice_transform` asserts that the transform
maps pixel (i, j)'s centre onto hydromt's ``xc`` / ``yc`` before a block is composed.

HOW IT HOOKS IN (no edit to ``subgrid_parallel``). The parallel builder's workers call
``bld.merge_multi_dataarrays`` for each block ("dep" on the cell and uv lattices, "man"
on the uv lattice; ``subgrid_parallel._CUR`` says which). :func:`compose_worker_init`
replaces that function in each spawned worker with :func:`composed_merge`, and
:class:`ComposedSubgridBuilder` swaps the pool's initializer / task function
(:func:`compose_run_task`, which stores each uv block's ``src`` window) for the duration
of its own ``run_pool`` only. Everything else — block partition, kernels, IDW fill,
table assembly, the dep / manning tif writer — is the parallel builder's, unchanged.

A ``box`` (x0, y0, x1, y1, EPSG:32618) restricts the build to the blocks meeting it (a
smoke build): tables are zero and tifs NaN elsewhere, and uv points at the box edge
whose neighbour cell lies in an unbuilt block see z_zmin = 0 there.

Driver: ``scripts/build_subgrid_compose.py``. Campaign log:
``logs/s3_subgrid_2026-12-20/README.md``.
"""

from __future__ import annotations

import contextlib
import importlib.util
import json
import os
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np

from nj_sfincs import bedrules as br
from nj_sfincs import subgrid_parallel as sp

REPO = Path(__file__).resolve().parents[1]
EPSG = 32618
SRC_TIF = "src_subgrid_lev{}.tif"


# --------------------------------------------------------------------------------------
# the composer's inputs
# --------------------------------------------------------------------------------------
@dataclass(frozen=True)
class ComposeSources:
    """Everything the composer reads, as plain paths (picklable; recorded in the
    manifest). ``base_tiers``: R1, first valid wins, bilinear. ``product_files``: product
    name → path (missing files say nothing, as in ``compose_tile``)."""

    date: str
    base_tiers: tuple
    product_files: dict
    water_gpkg: str
    manning_tif: str | None
    products: tuple = br.PRODUCTS
    n_water: float = 0.02
    crs: str = f"EPSG:{EPSG}"
    extra: dict = field(default_factory=dict)


def load_build_bed_rules():
    """``scripts/build_bed_rules.py`` as a module (read-only use: its constants and its
    ``_read_on`` / ``base_on`` / ``compose_tile``)."""
    name = "build_bed_rules"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, REPO / "scripts/build_bed_rules.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def rule_sources(date: str, pdir: str | Path | None = None) -> ComposeSources:
    """The rule bed of ``date`` ("2012" / "2026") as ``build_bed_rules`` defines it."""
    b = load_build_bed_rules()
    if date not in br.BED_DATES:
        raise ValueError(f"date {date!r} not in {sorted(br.BED_DATES)}")
    pdir = Path(pdir) if pdir else b.OUT / "products" / date
    tiers = []
    for _name, tier in b.BASE_TIERS:
        path = b.dep3_vrt() if tier is None else Path(tier)
        if Path(path).exists():
            tiers.append(str(path))
    return ComposeSources(
        date=date,
        base_tiers=tuple(tiers),
        product_files={k: str(pdir / v) for k, v in b.PRODUCT_FILES.items()},
        water_gpkg=str(b.OUT / "masks/water_all.gpkg"),
        manning_tif=str(pdir / "r9_manning.tif"),
    )


# --------------------------------------------------------------------------------------
# reading onto an arbitrary (rotated) lattice
# --------------------------------------------------------------------------------------
def read_on(path, shape, T, resampling, crs=f"EPSG:{EPSG}") -> np.ndarray:
    """``build_bed_rules._read_on`` (the same call): ``path`` band 1 warped onto the
    lattice (T, shape) with ``resampling``; NaN where it has no value. GDAL inverts the
    full affine, so a rotated T is read correctly (tests/test_subgrid_compose.py)."""
    import rasterio
    from rasterio.warp import reproject

    a = np.full(shape, np.nan, np.float32)
    with rasterio.open(path) as ds:
        reproject(rasterio.band(ds, 1), a, src_nodata=ds.nodata, dst_transform=T, dst_crs=crs,
                  dst_nodata=np.nan, resampling=resampling)  # fmt: skip
    return a


def lattice_bounds(T, shape) -> tuple:
    """(xmin, ymin, xmax, ymax) of the lattice's four outer corners (any rotation)."""
    h, w = shape
    xs, ys = zip(*(T * (c, r) for c, r in ((0, 0), (w, 0), (0, h), (w, h))))
    return min(xs), min(ys), max(xs), max(ys)


def water_on(gpkg, shape, T) -> np.ndarray:
    """Mapped water (pixel CENTRE inside a polygon) on any lattice. The vector read's
    bbox comes from the four corners (``_polys_on``'s does not survive a rotation)."""
    import geopandas as gpd
    from rasterio.features import rasterize

    if not gpkg or not Path(gpkg).exists():
        return np.zeros(shape, bool)
    g = gpd.read_file(gpkg, bbox=lattice_bounds(T, shape))
    if not len(g):
        return np.zeros(shape, bool)
    return rasterize([(x, 1) for x in g.geometry], out_shape=shape, transform=T,
                     dtype="uint8").astype(bool)  # fmt: skip


def base_on(T, shape, cs: ComposeSources):
    """R1 as ``build_bed_rules.base_on``: first valid tier wins, bilinear, |z| sanity."""
    from rasterio.enums import Resampling

    z = np.full(shape, np.nan, np.float32)
    for path in cs.base_tiers:
        a = read_on(path, shape, T, Resampling.bilinear, cs.crs)
        a[(a < -1000) | (a > 3000)] = np.nan
        take = np.isnan(z) & np.isfinite(a)
        z[take] = a[take]
        if np.isfinite(z).all():
            break
    return z, np.where(np.isfinite(z), br.BASE_ID, 0).astype(np.uint8)


def compose_on(T, shape, cs: ComposeSources, timers: dict | None = None):
    """``build_bed_rules.compose_tile`` on any lattice: (z float64, src uint8)."""
    from rasterio.enums import Resampling

    t = time.perf_counter()
    z, src = base_on(T, shape, cs)
    t1 = time.perf_counter()
    water = water_on(cs.water_gpkg, shape, T)
    t2 = time.perf_counter()

    def read(prod):
        f = cs.product_files.get(prod)
        if not f or not Path(f).exists():
            return None
        a = read_on(f, shape, T, Resampling.nearest, cs.crs)
        return a if np.isfinite(a).any() else None

    z, src = br.compose_products(z, src, read, water, cs.products)
    if timers is not None:
        for k, v in (("compose_base", t1 - t), ("compose_water", t2 - t1),
                     ("compose_products", time.perf_counter() - t2)):  # fmt: skip
            timers[k] = timers.get(k, 0.0) + v
    return z, src


def manning_on(T, shape, src: np.ndarray, cs: ComposeSources) -> np.ndarray:
    """R9 per pixel: the NLCD-lookup n (nearest), n_water where a water-bed source won;
    NaN where neither applies (hydromt's land / water fallback fills it)."""
    from rasterio.enums import Resampling

    if cs.manning_tif and Path(cs.manning_tif).exists():
        man = read_on(cs.manning_tif, shape, T, Resampling.nearest, cs.crs).astype(np.float64)
    else:
        man = np.full(shape, np.nan)
    return br.manning_from_src(man, src, cs.n_water)


def lattice_transform(da_like, atol: float = 1e-3):
    """The block's affine, checked against hydromt's pixel-centre coordinates.

    Pixel (i, j) of every block array is the point (xc[i, j], yc[i, j]) the builder made;
    the composer reads through ``T`` — so ``T * (j + 0.5, i + 0.5)`` must be that point
    (corners checked; the lattice is affine). Raises if not."""
    T = da_like.raster.transform
    h, w = da_like.shape[-2:]
    if "xc" in da_like.coords:
        X, Y = da_like["xc"].values, da_like["yc"].values
        pick = [(0, 0), (0, w - 1), (h - 1, 0), (h - 1, w - 1)]
        for i, j in pick:
            x, y = T * (j + 0.5, i + 0.5)
            if abs(x - X[i, j]) > atol or abs(y - Y[i, j]) > atol:
                raise AssertionError(
                    f"block affine does not land on hydromt's pixel centre ({i},{j}): "
                    f"{(x, y)} vs {(X[i, j], Y[i, j])}"
                )
    return T


# --------------------------------------------------------------------------------------
# the hook (runs inside each spawned worker)
# --------------------------------------------------------------------------------------
_C: dict = {}  # sources, the last block's src per kind
LAST: dict = {}


def composed_merge(da_list=None, gdf_list=None, da_like=None, **kw):
    """Stand-in for hydromt's ``merge_multi_dataarrays``: ``da_list`` is ignored (the
    workers carry no elevation list); the bed ("dep") or R9 n ("man") of the composer on
    ``da_like``'s lattice, as a DataArray on that lattice with nodata NaN."""
    cs: ComposeSources = _C["sources"]
    kind = sp._CUR[0] or "dep"
    T = lattice_transform(da_like)
    shape = da_like.shape[-2:]
    if kind == "dep":
        z, src = compose_on(T, shape, cs, sp._TIMERS)
        LAST["dep"] = src
        data = z
    elif kind == "man":
        src = LAST.get("dep")
        if src is None or src.shape != shape:
            raise RuntimeError("manning block without the dep block of the same lattice")
        t = time.perf_counter()
        data = manning_on(T, shape, src, cs)
        sp._tick("compose_manning", time.perf_counter() - t)
    else:
        raise ValueError(f"unknown merge kind {kind!r}")
    out = da_like.copy(data=data.astype(np.float64, copy=False))
    out.raster.set_nodata(np.nan)
    return out


def install_compose_merge(cs: ComposeSources) -> None:
    """Replace the builder module's merge with :func:`composed_merge` (this process)."""
    from hydromt_sfincs.components.quadtree import (  # noqa: PLC0415
        subgrid_quadtree_builder as bld,
    )

    _C["sources"] = cs
    bld.merge_multi_dataarrays = composed_merge
    return bld


def compose_worker_init(spec: dict) -> None:
    """``subgrid_parallel.worker_init`` for the composer: the same environment, no
    hydromt elevation / roughness parsing (the composer reads its own sources)."""
    t0 = time.time()
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    os.environ.setdefault("NUMBA_NUM_THREADS", "1")
    os.environ["GDAL_CACHEMAX"] = str(spec.get("gdal_cachemax_mb", 512))
    for p in spec.get("sys_path", []):
        if p not in sys.path:
            sys.path.insert(0, p)
    import dask  # noqa: PLC0415
    import pyproj  # noqa: F401,PLC0415  (before hydromt_sfincs: native double-free)

    dask.config.set(scheduler="synchronous")
    cs = ComposeSources(**spec["compose_sources"])
    bld = install_compose_merge(cs)
    nlev = len(spec["levels"])
    sp._W.update(
        bld=bld,
        elev=[[] for _ in range(nlev)],  # ignored by composed_merge
        rough=["r9"],  # non-empty: run_uv_task asks for the "man" block
        crs=spec["crs"],
        attrs=spec["attrs"],
        params=sp.BuildParams(**spec["params"]),
        levels=spec["levels"],
        work_dir=Path(spec["work_dir"]),
        timing=bool(spec.get("timing")),
        init_s=time.time() - t0,
        sf=None,
    )


def src_path(work_dir: Path, ilev: int, ib: int) -> Path:
    return Path(work_dir) / f"lev{ilev}" / f"src_{ib:05d}{sp._EXT}"


def compose_run_task(task: dict) -> dict:
    """``subgrid_parallel.run_task`` + each uv block's ``src`` window saved beside it.

    The src file is saved after the block's result file; ``_pending`` counts a uv block
    without its src file as not done, so a kill between the two re-runs the block."""
    import traceback

    LAST.clear()
    try:
        if task["kind"] == "cells":
            return sp.run_cell_task(task)
        r = sp.run_uv_task(task)
        src = LAST["dep"]
        refi = sp._W["params"].nr_subgrid_pixels
        bn0, _bn1, bm0, _bm1 = task["bounds"]
        win = (bm0 * refi, bn0 * refi, src.shape[1] - refi, src.shape[0] - refi)
        r["bytes"] += sp._save(
            src_path(sp._W["work_dir"], task["ilev"], task["ib"]),
            dict(window=win, src=sp._shuffle(np.ascontiguousarray(src[:-refi, :-refi]))),
        )
        return r
    except Exception:  # noqa: BLE001  (surface the worker traceback in the parent)
        raise RuntimeError(
            f"task {task['kind']} lev{task['ilev']} block {task['ib']}:\n"
            + traceback.format_exc()
        ) from None


# --------------------------------------------------------------------------------------
# block selection (smoke boxes)
# --------------------------------------------------------------------------------------
def block_polygon(attrs: dict, li, bounds):
    """The block's cell rectangle [bm0, bm1) x [bn0, bn1) in map coordinates."""
    import shapely

    bn0, bn1, bm0, bm1 = bounds
    th = np.deg2rad(attrs["rotation"])
    c, s = np.cos(th), np.sin(th)
    pts = []
    for m, n in ((bm0, bn0), (bm1, bn0), (bm1, bn1), (bm0, bn1)):
        u, v = m * li.dx, n * li.dy
        pts.append((attrs["x0"] + c * u - s * v, attrs["y0"] + s * u + c * v))
    return shapely.Polygon(pts)


def _filtered(fn, geo_box):
    """``cell_blocks`` / ``uv_blocks`` keeping only blocks that meet the box."""

    def inner(geo, ilev):
        out = fn(geo, ilev)
        keep = geo_box.get(ilev)
        return {ib: v for ib, v in out.items() if ib in keep}

    return inner


# --------------------------------------------------------------------------------------
# the builder
# --------------------------------------------------------------------------------------
def _sha(p) -> str:
    return sp._file_sha(Path(p))


def _stat(p) -> list | None:
    """Products are GB-sized: identified by size + mtime (+ path), not hashed."""
    p = Path(p)
    if not p.exists():
        return None
    st = p.stat()
    return [st.st_size, int(st.st_mtime)]


class ComposedSubgridBuilder(sp.ParallelSubgridBuilder):
    """``ParallelSubgridBuilder`` whose blocks come from the rule-bed composer.

    ``root`` holds the frozen ``sfincs.nc``; ``sources`` from :func:`rule_sources`.
    ``build()`` returns the tables (as the parent's) and writes
    ``work_dir/subgrid/{dep,manning,src}_subgrid_lev<L>.tif``."""

    def __init__(self, root, sources: ComposeSources, params: sp.BuildParams, work_dir,
                 box=None, **kw):  # fmt: skip
        kw.setdefault("install_overlay", False)
        super().__init__(root=root, data_libs=[], elevation_list=[], roughness_list=[],
                         params=params, work_dir=work_dir, **kw)  # fmt: skip
        self.sources = sources
        self.box = tuple(box) if box is not None else None
        self._box_blocks = None

    # -- inputs ----------------------------------------------------------------------
    def manifest(self, sf) -> dict:
        import hydromt_sfincs  # noqa: PLC0415

        bfile = Path(hydromt_sfincs.__file__).parents[1] / sp.BUILDER_FILE
        cs = self.sources
        files = {p: _stat(p) for p in (*cs.base_tiers, *cs.product_files.values(),
                                       cs.water_gpkg, cs.manning_tif) if p}  # fmt: skip
        return {
            "mesh_sha256": _sha(self.root / "sfincs.nc"),
            "compose_sources": json.loads(json.dumps(asdict(cs))),
            "source_files_size_mtime": files,
            "params": self.params.as_dict(),
            "builder_sha256": _sha(bfile),
            "code_sha256": {
                f: _sha(REPO / f)
                for f in ("nj_sfincs/subgrid_compose.py", "nj_sfincs/bedrules.py",
                          "nj_sfincs/subgrid_parallel.py", "scripts/build_bed_rules.py")
            },  # fmt: skip
            "box": self.box,
        }

    def spec(self) -> dict:
        s = super().spec()
        s["compose_sources"] = asdict(self.sources)
        return s

    def prepare(self, sf) -> None:
        super().prepare(sf)
        if self.box is not None:
            import shapely

            bx = shapely.box(*self.box)
            self._box_blocks = {}
            for li in self.geo.levels:
                if li is None:
                    continue
                keep = set()
                for ib in set(sp.cell_blocks(self.geo, li.ilev)) | set(sp.uv_blocks(self.geo, li.ilev)):
                    ii, jj = divmod(ib, li.nrbn)
                    if block_polygon(self.geo.attrs, li, sp._block_bounds(li, ii, jj)).intersects(bx):
                        keep.add(ib)
                self._box_blocks[li.ilev] = keep
            self.log(f"    box {self.box}: blocks per level "
                     f"{ {k: len(v) for k, v in self._box_blocks.items()} }")  # fmt: skip

    # -- patching the pool for the duration of a build ---------------------------------
    @contextlib.contextmanager
    def _patched(self):
        saved = {k: getattr(sp, k) for k in ("worker_init", "run_task", "cell_blocks", "uv_blocks")}
        try:
            sp.worker_init = compose_worker_init
            sp.run_task = compose_run_task
            if self._box_blocks is not None:
                sp.cell_blocks = _filtered(saved["cell_blocks"], self._box_blocks)
                sp.uv_blocks = _filtered(saved["uv_blocks"], self._box_blocks)
            yield
        finally:
            for k, v in saved.items():
                setattr(sp, k, v)

    def _pending(self, tasks):
        out = []
        for t in tasks:
            done = sp.task_path(self.work_dir, t["kind"], t["ilev"], t["ib"]).exists()
            if done and t["kind"] == "uv":
                done = src_path(self.work_dir, t["ilev"], t["ib"]).exists()
            if not done:
                out.append(t)
        return out

    def build(self, sf=None, resume: bool = True):
        if sf is None:
            sf = self.open_model()
        # geometry + the box's block list BEFORE the block functions are patched
        self.prepare(sf)
        orig_prepare = self.prepare
        self.prepare = lambda _sf: None  # the parent's build() would redo it (~1 min)
        try:
            with self._patched():
                arr = super().build(sf, resume=resume)
                t = time.time()
                # no dep tif (a tables-only build): nothing reads the src raster either
                self.src_results = (
                    self.write_src_tifs(self.work_dir / "subgrid") if self.params.write_dep_tif else {}
                )
                self.timings["src_tif_s"] = round(time.time() - t)
        finally:
            self.prepare = orig_prepare
        return arr

    # -- src tifs ----------------------------------------------------------------------
    def write_src_tifs(self, out_dir: Path) -> dict:
        """One uint8 tif per level on the dep tif's lattice (nodata 0, sparse, overviews by
        mode), the levels in parallel writer processes. Returns pixel counts per source id
        over the written block windows (0 = no data, i.e. hydromt's IDW fill)."""
        from concurrent.futures import ProcessPoolExecutor
        from multiprocessing import get_context

        out_dir.mkdir(parents=True, exist_ok=True)
        specs = []
        for li in self.geo.levels:
            if li is None:
                continue
            prof = self.tif_profile(li.ilev)
            prof.update(dtype=np.uint8, nodata=0, SPARSE_OK="TRUE")
            specs.append(dict(ilev=li.ilev, fn=str(out_dir / SRC_TIF.format(li.ilev)), profile=prof,
                              blocks=sorted(sp.uv_blocks(self.geo, li.ilev)), work_dir=str(self.work_dir),
                              threads=self.tif_threads))  # fmt: skip
        with ProcessPoolExecutor(max_workers=min(len(specs), 5), mp_context=get_context("spawn")) as ex:
            res = dict(zip((s["ilev"] for s in specs), ex.map(write_src_level, specs)))
        for s in specs:
            for ib in s["blocks"]:
                src_path(self.work_dir, s["ilev"], ib).unlink(missing_ok=True)
        self.log(f"    src tifs (pixel counts per source id over the written windows): {res}")
        return res


def write_src_level(spec: dict) -> dict:
    """One level's src tif (a writer PROCESS: build_overviews holds the GIL)."""
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.windows import Window

    fn = Path(spec["fn"])
    tmp = fn.with_name(f".{fn.name}.partial.tif")
    counts = np.zeros(256, np.int64)
    with rasterio.Env(GDAL_NUM_THREADS=str(spec["threads"])):
        with rasterio.open(tmp, "w", **spec["profile"]) as dst:
            for ib in spec["blocks"]:
                r = sp._load(src_path(Path(spec["work_dir"]), spec["ilev"], ib))
                a = sp._unshuffle(r["src"])
                counts += np.bincount(a.ravel(), minlength=256)
                dst.write(a, 1, window=Window(*r["window"]))
            lad = [f for f in (2, 4, 8, 16, 32, 64, 128) if max(dst.width, dst.height) // f >= 256]
            if lad:
                dst.build_overviews(lad, Resampling.mode)
    tmp.replace(fn)
    return {int(k): int(v) for k, v in enumerate(counts) if v}


def source_shares(counts: dict) -> dict:
    """{level: {source name: fraction}} from ``write_src_tifs``' counts (0 = no data)."""
    out = {}
    for lev, c in counts.items():
        tot = sum(v for k, v in c.items() if k)
        out[lev] = {(br.BY_ID[k].name if k in br.BY_ID else f"id{k}"): round(v / tot, 5)
                    for k, v in sorted(c.items()) if k and tot}  # fmt: skip
    return out

