"""R8 (buildings) and R9 (Manning n, curve number) products for the rule-built nj3r beds.

    python scripts/bed_rules_landcover.py r8|r9 --date 2012|2026 [--smoke] [--workers 8]

Rules (``logs/grid_rules_2026-12-19/bed/REPORT.md`` §3; user decisions 12-19 in docs/STATUS.md):

* **R8** "Building footprints are raised 10 m above ground", ONE footprint dataset per bed, New Jersey
  only, no guards: 2012 = NJDEP Statewide Building Footprints derived from Impervious Surfaces
  (lidar 2007–2015, 71 % from the 2014–15 post-Sandy flights); 2026 = FEMA / ORNL USA Structures, NJ
  deliverable published 2025-09-13 (imagery 2004-05 … 2024-10). Product ``r8_buildings.tif`` = a HEIGHT
  (10.0 where a footprint covers the pixel CENTRE, NaN elsewhere) on a north-up EPSG:32618 3 m lattice;
  the composer ADDS it to the composed ground (``nj_sfincs.bedrules`` mode ``add``). No ground screen.
* **R9** Manning n = NLCD class by ``data/roughness/NLCD_CONUS_mapping.csv``, then NLCD 22–24 inside NJ
  → 0.04 (the one calibrated parameter; NJ only, as 1.1.0, because buildings are burned in NJ only);
  curve number = NLCD × SSURGO dominant-component hydrologic soil group by hydromt_sfincs'
  ``NLCD_HSG.csv`` (``scripts/build_cn_nj.py``'s method: no-HSG land → D, water / no class → CN 100).
  Annual NLCD Collection 1 v2: year 2012 for the 2012 bed, 2025 (newest released) for 2026; both on a
  30 m EPSG:32618 grid, read NEAREST from the native Albers grid. The water-bed n 0.02 override is the
  composer's (``bedrules.manning_from_src``) and is NOT applied here.

Products go to ``/scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj3r/products/<date>[_smoke]/`` with a
``r8_summary.json`` / ``r9_summary.json`` (sources, dates, coverage of the region's land per state).
The frame is ``build_bed_rules.frame_grid`` (region ∪ wave band + 2 km); work is restricted to blocks
meeting the computed region (``data/nj3r_design/region_nj3r.geojson``).
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import time
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "build_bed_rules", REPO / "scripts/build_bed_rules.py"
)
b = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b)  # also imports nj_sfincs (pyproj before hydromt)

OUT = b.OUT
EPSG = b.EPSG
RAW = OUT / "raw"
STATES_ZIP = REPO / "logs/power_exposure_2026-11-02/census/cb_2023_us_state_500k.zip"
STATES = {"34": "NJ", "36": "NY", "42": "PA", "10": "DE", "24": "MD"}

# ------------------------------------------------------------------------------------------------ R8
R8_RES = 3.0
R8_HEIGHT = 10.0
NJDEP_FGB = Path(
    "/scratch/tpj8/nj_bight_sfincs_data/buildings/raw/njdep_building_footprints_nj.fgb"
)
USA_ZIP = Path(
    "/scratch/tpj8/nj_bight_sfincs_data/modern_2026/buildings_usa_structures/Deliverable20250913NJ.zip"
)
USA_FGB = RAW / "buildings/usa_structures_nj_20250913_utm18.fgb"
FOOTPRINTS = {
    "2012": dict(name="NJDEP Statewide Building Footprints derived from Impervious Surfaces of New Jersey",
                 path=str(NJDEP_FGB), service="https://mapsdep.nj.gov/arcgis/rest/services/Features/Structures/MapServer/8",
                 source_date="lidar 2007-2015 per polygon (71 % 2014-15 post-Sandy); pulled 2026-09-03",
                 why="user 12-19: NJDEP for the 2012 bed (the 1.x / 2.0 2012 set); no pre-Sandy-dated NJ set on disk"),
    "2026": dict(name="USA Structures (FEMA / ORNL), New Jersey deliverable",
                 path=str(USA_FGB), source=str(USA_ZIP),
                 source_date="published 2025-09-13; imagery 2004-05-01 .. 2024-10-15 (IMAGE_DATE per polygon)",
                 why="user 12-19: USA Structures 2025 for the 2026 bed, no hybrid, no guards"),
}  # fmt: skip


def usa_cache() -> Path:
    """USA Structures NJ (gdb in the zip, EPSG:4326) → one UTM 18N FlatGeobuf with a spatial index."""
    import pyogrio

    if USA_FGB.exists():
        return USA_FGB
    b.log(f"[r8] converting {USA_ZIP.name} -> {USA_FGB}")
    g = pyogrio.read_dataframe(
        f"/vsizip/{USA_ZIP}/NJ_Structures.gdb",
        columns=["BUILD_ID", "PROP_ST", "IMAGE_DATE"],
    )
    g = g.to_crs(EPSG)
    USA_FGB.parent.mkdir(parents=True, exist_ok=True)
    tmp = USA_FGB.with_suffix(".partial.fgb")
    pyogrio.write_dataframe(g, tmp, driver="FlatGeobuf", SPATIAL_INDEX="YES")
    tmp.replace(USA_FGB)
    d = g["IMAGE_DATE"].dropna()
    (USA_FGB.with_suffix(".json")).write_text(json.dumps(dict(
        n=len(g), prop_st=g["PROP_ST"].value_counts().head(10).to_dict(),
        image_date_min=str(d.min()), image_date_max=str(d.max()),
        image_date_by_year=d.dt.year.value_counts().sort_index().to_dict()), indent=1, default=str))  # fmt: skip
    return USA_FGB


def states_cache() -> Path:
    """The five frame states (Census cb_2023 500k) in UTM 18N."""
    import geopandas as gpd

    f = RAW / "census/states_nj3r_utm18.gpkg"
    if not f.exists():
        st = gpd.read_file(f"zip://{STATES_ZIP}")
        st = st[st.STATEFP.isin(list(STATES))].to_crs(EPSG)[
            ["STATEFP", "STUSPS", "geometry"]
        ]
        f.parent.mkdir(parents=True, exist_ok=True)
        st.to_file(f, driver="GPKG")
    return f


def burn_footprints(geoms, shape, T, height: float = R8_HEIGHT):
    """Height raster: ``height`` where a footprint covers the pixel centre, NaN elsewhere."""
    from rasterio.features import rasterize

    out = np.full(shape, np.nan, np.float32)
    geoms = [g for g in geoms if g is not None and not g.is_empty]
    if not geoms:
        return out
    hit = rasterize(((g, 1) for g in geoms), out_shape=shape, transform=T, fill=0, dtype="uint8",
                    all_touched=False)  # fmt: skip
    out[hit == 1] = height
    return out


_REGION_CACHE: dict = {}


def _region_utm(path: str):
    """The region polygon(s) in UTM 18N (the geojson is EPSG:4326: a UTM bbox filter misses it)."""
    import geopandas as gpd

    if path not in _REGION_CACHE:
        _REGION_CACHE[path] = (
            gpd.read_file(path).to_crs(EPSG).explode(index_parts=False)
        )
    return _REGION_CACHE[path]


def _state_ids(shape, T, states_gpkg, region_path):
    """Per pixel: state index (1..5 in STATES order, 0 none) and inside-region flag."""
    import geopandas as gpd
    from rasterio.features import rasterize
    from shapely.geometry import box

    h, w = shape
    bb = (T.c, T.f + h * T.e, T.c + w * T.a, T.f)
    st = gpd.read_file(states_gpkg, bbox=bb)
    keys = list(STATES)
    sid = np.zeros(shape, np.uint8)
    if len(st):
        sid = rasterize(((g, keys.index(fp) + 1) for g, fp in zip(st.geometry, st.STATEFP)), out_shape=shape,
                        transform=T, fill=0, dtype="uint8")  # fmt: skip
    reg = _region_utm(str(region_path))
    reg = reg[reg.intersects(box(*bb))]
    inreg = np.zeros(shape, bool)
    if len(reg):
        inreg = rasterize(((g, 1) for g in reg.geometry), out_shape=shape, transform=T, fill=0,
                          dtype="uint8").astype(bool)  # fmt: skip
    return sid, inreg


def r8_block(job):
    import pyogrio

    r0, c0, h, w, T0, src = job
    T = T0 * T0.translation(c0, r0)
    bb = (T.c, T.f + h * T.e, T.c + w * T.a, T.f)
    g = pyogrio.read_dataframe(src["path"], bbox=bb, columns=[])
    z = burn_footprints(list(g.geometry), (h, w), T)
    painted = np.isfinite(z)
    tally = {
        "all": dict(
            footprints_read=len(g), painted=int(painted.sum()), painted_in_region=0
        )
    }
    if not painted.any():
        return r0, c0, None, None, tally
    sid, inreg = _state_ids((h, w), T, src["states"], src["region"])
    for i, ab in enumerate(STATES.values(), 1):
        m = painted & (sid == i)
        tally[ab] = dict(painted=int(m.sum()), painted_in_region=int((m & inreg).sum()))
    tally["all"]["painted_in_region"] = int((painted & inreg).sum())
    return r0, c0, z, painted.astype(np.uint8), tally


def build_r8(date: str, outdir: Path, workers: int, box=None) -> dict:
    fp = dict(FOOTPRINTS[date])
    path = Path(fp["path"]) if date == "2012" else usa_cache()
    T, H, W = b.product_grid(R8_RES, box)
    src = dict(path=str(path), states=str(states_cache()), region=str(b.REGION))
    tot = b.run_blocks(
        r8_block, src, T, H, W, "r8_buildings", outdir, workers, region_only=box is None
    )
    _tag(
        outdir / "r8_buildings.tif",
        f"R8 {date}: building height {R8_HEIGHT} m above ground (add), {fp['name']}",
    )
    px = R8_RES * R8_RES / 1e6
    km2 = {
        k: {
            kk: (round(v * px, 3) if kk.startswith("painted") else v)
            for kk, v in t.items()
        }
        for k, t in tot.items()
    }
    return dict(rule="R8", date=date, grid=dict(res=R8_RES, width=W, height=H, transform=list(T)[:6]),
                footprints=fp, height_m=R8_HEIGHT, painted_km2=km2)  # fmt: skip


def _tag(tif: Path, desc: str) -> None:
    import rasterio

    with rasterio.open(tif, "r+") as ds:
        ds.update_tags(DESCRIPTION=desc, BUILT_BY="scripts/bed_rules_landcover.py")


# ------------------------------------------------------------------------------------------------ R9
R9_RES = 30.0
N_DEV = (
    0.04  # developed (NLCD 22-24) inside NJ: the one calibrated parameter (user 12-19)
)
DEV_CLASSES = (22, 23, 24)
NLCD_NODATA = 250
NLCD_VERSION = "C1V2"
NLCD_YEAR = {"2012": 2012, "2026": 2025}
NLCD_BUNDLE = "https://www.mrlc.gov/downloads/sciweb1/shared/mrlc/data-bundles/Annual_NLCD_LndCov_{y}_CU_C1V2.zip"
MANNING_CSV = REPO / "data/roughness/NLCD_CONUS_mapping.csv"
#: HSG letter -> NLCD_HSG.csv column code (scripts/build_cn_nj.py); D and the dual groups share D's CN
HSG_CODE = {"A": 1, "B": 6, "C": 5, "D": 3, "A/D": 2, "B/D": 7, "C/D": 8, "D/D": 3}
DEFAULT_HSG_CODE = 3
SDA = "https://sdmdataaccess.sc.egov.usda.gov/Tabular/post.rest"
SSURGO_DIR = RAW / "ssurgo_hsg"
SSURGO_TILE_DEG = 0.25


def manning_table() -> dict[int, float]:
    import pandas as pd

    t = pd.read_csv(MANNING_CSV)
    return {int(c): float(n) for c, n in zip(t.NLCD, t.N)}


def manning_lookup(
    nlcd: np.ndarray, in_nj: np.ndarray, table: dict, n_dev: float = N_DEV
) -> np.ndarray:
    """NLCD class → n by ``table``; NLCD 22–24 inside NJ → ``n_dev``; unknown class / NoData → NaN."""
    n = np.full(nlcd.shape, np.nan, np.float32)
    for c, v in table.items():
        n[nlcd == c] = v
    n[np.isin(nlcd, DEV_CLASSES) & in_nj] = n_dev
    return n


def cn_table():
    import os

    import pandas as pd

    from hydromt_sfincs import DATADIR

    t = pd.read_csv(os.path.join(DATADIR, "lulc", "NLCD_HSG.csv"), index_col=0)
    t.columns = [int(c) for c in t.columns]
    return t


def hsg_code(letter) -> int:
    """SSURGO hydgrp letter → NLCD_HSG.csv column; missing / unknown → D (build_cn_nj.py)."""
    return HSG_CODE.get(letter, DEFAULT_HSG_CODE) if letter else DEFAULT_HSG_CODE


def cn_lookup(nlcd: np.ndarray, hsg: np.ndarray, table) -> np.ndarray:
    """CN II by NLCD class × HSG code; open water (11) and anything without a value → 100.

    ``hsg`` 0 = no SSURGO polygon → D (``DEFAULT_HSG_CODE``), as ``build_cn_nj.py`` fills.
    """
    hsg = np.where(hsg == 0, DEFAULT_HSG_CODE, hsg)
    cn = np.full(nlcd.shape, np.nan, np.float32)
    for cls in np.unique(nlcd):
        if int(cls) not in table.index:
            continue
        m = nlcd == cls
        for code in np.unique(hsg[m]):
            if int(code) not in table.columns:
                continue
            v = table.loc[int(cls), int(code)]
            if v == -9999:
                continue
            cn[m & (hsg == code)] = v
    water = (nlcd == 11) | ~np.isfinite(cn)
    return np.where(water, 100.0, cn).astype(np.float32)


def nlcd_frame(year: int) -> Path:
    """The Annual NLCD C1V2 window covering the frame, on its native Albers grid (no resampling), cached."""
    from math import ceil, floor

    import rasterio
    from rasterio.transform import Affine
    from rasterio.warp import transform_bounds
    from rasterio.windows import Window

    tif = RAW / f"nlcd/Annual_NLCD_LndCov_{year}_CU_{NLCD_VERSION}_nj3r.tif"
    if tif.exists():
        return tif
    url = NLCD_BUNDLE.format(y=year)
    srcp = f"/vsizip//vsicurl/{url}/Annual_NLCD_LndCov_{year}_CU_{NLCD_VERSION}.tif"
    env = dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".zip,.tif,.xml",
               GDAL_HTTP_MULTIRANGE="YES", GDAL_HTTP_MERGE_CONSECUTIVE_RANGES="YES", GDAL_HTTP_MAX_RETRY="5",
               GDAL_HTTP_RETRY_DELAY="5", VSI_CACHE="TRUE")  # fmt: skip
    T, H, W = b.product_grid(
        R9_RES
    )  # always the whole frame (a smoke run fills the same cache)
    utm = (T.c, T.f + H * T.e, T.c + W * T.a, T.f)
    b.log(f"[r9] reading NLCD {year} {NLCD_VERSION} window from {url}")
    with rasterio.Env(**env), rasterio.open(srcp) as src:
        assert src.nodata == NLCD_NODATA, src.nodata
        x0, bo, r, t = transform_bounds(f"EPSG:{EPSG}", src.crs, *utm, densify_pts=101)
        inv = ~src.transform
        c0, r0 = inv * (x0, t)
        c1, r1 = inv * (r, bo)
        c0, r0 = max(floor(c0) - 1, 0), max(floor(r0) - 1, 0)
        c1, r1 = min(ceil(c1) + 1, src.width), min(ceil(r1) + 1, src.height)
        win = Window(c0, r0, c1 - c0, r1 - r0)
        prof = dict(driver="GTiff", height=int(win.height), width=int(win.width), count=1, dtype="uint8",
                    crs=src.crs, transform=src.transform * Affine.translation(c0, r0), nodata=NLCD_NODATA,
                    compress="deflate", tiled=True, blockxsize=512, blockysize=512)  # fmt: skip
        tif.parent.mkdir(parents=True, exist_ok=True)
        tmp = tif.with_suffix(".partial.tif")
        with rasterio.open(tmp, "w", **prof) as dst:
            for rr in range(0, int(win.height), 2048):
                hh = min(2048, int(win.height) - rr)
                dst.write(
                    src.read(1, window=Window(c0, r0 + rr, win.width, hh)),
                    1,
                    window=Window(0, rr, win.width, hh),
                )
            try:
                dst.write_colormap(1, src.colormap(1))
            except ValueError:
                pass
            dst.update_tags(SOURCE=url, YEAR=str(year))
    tmp.replace(tif)
    return tif


def nlcd_on(year: int, T, H, W) -> np.ndarray:
    from rasterio.enums import Resampling

    a = b._read_on(
        nlcd_frame(year), (H, W), T, Resampling.nearest, nodata_out=NLCD_NODATA
    )
    return a.astype(np.uint8)


# ---- SSURGO (Soil Data Access), one cached parquet per 0.25° tile; soils are the same for both beds
def _sda_tile(bbox):
    import requests

    w, s, e, n = bbox
    poly = f"POLYGON(({w} {s}, {e} {s}, {e} {n}, {w} {n}, {w} {s}))"
    sql = ("SELECT mu.mukey, (SELECT TOP 1 hydgrp FROM component c WHERE c.mukey=mu.mukey AND hydgrp IS NOT NULL "
           "ORDER BY comppct_r DESC) AS hsg, g.mupolygongeo.STAsText() AS wkt FROM mupolygon g JOIN mapunit mu "
           f"ON g.mukey=mu.mukey WHERE g.mupolygongeo.STIntersects(geometry::STGeomFromText('{poly}',4326))=1")  # fmt: skip
    r = requests.post(SDA, json={"format": "JSON", "query": sql}, timeout=600)
    r.raise_for_status()
    return [row for row in r.json().get("Table", []) if row[2] is not None]


def ssurgo_tile(bbox, depth: int = 0):
    """One tile → cached GeoDataFrame (mukey, hsg letter, geometry 4326); splits in 4 on an SDA error."""
    import geopandas as gpd
    from shapely import wkt as swkt

    f = (
        SSURGO_DIR
        / f"hsg_{bbox[0]:+.4f}_{bbox[1]:+.4f}_{bbox[2] - bbox[0]:.4f}.parquet"
    )
    if f.exists():
        return gpd.read_parquet(f)
    try:
        rows = _sda_tile(bbox)
    except Exception as e:  # noqa: BLE001  (413 / 500 / timeout on a dense tile)
        if depth >= 3:
            raise
        b.log(
            f"[r9] SDA tile {bbox} failed ({type(e).__name__}: {str(e)[:80]}); splitting"
        )
        w, s, ee, n = bbox
        xm, ym = (w + ee) / 2, (s + n) / 2
        parts = [
            ssurgo_tile(q, depth + 1)
            for q in ((w, s, xm, ym), (xm, s, ee, ym), (w, ym, xm, n), (xm, ym, ee, n))
        ]
        import pandas as pd

        g = gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=4326)
    else:
        g = gpd.GeoDataFrame({"mukey": [r[0] for r in rows], "hsg": [r[1] for r in rows]},
                             geometry=[swkt.loads(r[2]) for r in rows], crs=4326)  # fmt: skip
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(".partial.parquet")
    g.to_parquet(tmp)
    tmp.replace(f)
    return g


def ssurgo_tiles_for(area_utm) -> list[tuple]:
    """0.25° tiles (on a fixed lattice) meeting ``area_utm`` (a shapely geometry in UTM 18N)."""
    import geopandas as gpd
    from shapely.geometry import box as sbox

    a4326 = gpd.GeoSeries([area_utm], crs=EPSG).to_crs(4326).iloc[0]
    w, s, e, n = a4326.bounds
    d = SSURGO_TILE_DEG
    out = []
    for x in np.arange(np.floor(w / d) * d, e, d):
        for y in np.arange(np.floor(s / d) * d, n, d):
            t = (round(x, 4), round(y, 4), round(x + d, 4), round(y + d, 4))
            if a4326.intersects(sbox(*t)):
                out.append(t)
    return out


def hsg_on(T, H, W, area_utm, workers: int = 4):
    """HSG code raster (0 = no polygon), has-hydgrp flag (1 with, 2 polygon without), fetched-tile mask."""
    from concurrent.futures import ThreadPoolExecutor

    import geopandas as gpd
    import pandas as pd
    from rasterio.features import rasterize
    from shapely.geometry import box as sbox

    tiles = ssurgo_tiles_for(area_utm)
    b.log(
        f"[r9] SSURGO: {len(tiles)} tiles of {SSURGO_TILE_DEG} deg, cache {SSURGO_DIR}"
    )
    with ThreadPoolExecutor(workers) as pool:
        parts = list(pool.map(ssurgo_tile, tiles))
    g = gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=4326).to_crs(EPSG)
    g = g[~g.geometry.is_empty & g.geometry.notna()]
    b.log(
        f"[r9] SSURGO: {len(g)} map-unit polygons (with tile duplicates), hsg {g.hsg.value_counts(dropna=False).to_dict()}"
    )
    codes = np.array([hsg_code(h) for h in g.hsg], np.uint8)
    hsg = rasterize(
        zip(g.geometry, codes), out_shape=(H, W), transform=T, fill=0, dtype="uint8"
    )
    has = rasterize(zip(g.geometry, np.where(g.hsg.notna(), 1, 2).astype(np.uint8)), out_shape=(H, W),
                    transform=T, fill=0, dtype="uint8")  # fmt: skip
    tg = gpd.GeoSeries([sbox(*t) for t in tiles], crs=4326).to_crs(EPSG)
    fetched = rasterize(
        ((t, 1) for t in tg), out_shape=(H, W), transform=T, fill=0, dtype="uint8"
    ).astype(bool)
    return hsg, has, fetched, dict(tiles=len(tiles), polygons=len(g))


def _region_land(T, H, W):
    """Region and land (region minus NHD mapped water) masks + state ids on a lattice."""
    sid, inreg = _state_ids((H, W), T, states_cache(), b.REGION)
    water = b._polys_on(OUT / "masks/water_all.gpkg", (H, W), T)
    return sid, inreg, inreg & ~water


def build_r9(date: str, outdir: Path, workers: int, box=None) -> dict:
    T, H, W = b.product_grid(R9_RES, box)
    year = NLCD_YEAR[date]
    t0 = time.time()
    nlcd = nlcd_on(year, T, H, W)
    sid, inreg, land = _region_land(T, H, W)
    in_nj = sid == list(STATES).index("34") + 1
    man = manning_lookup(nlcd, in_nj, manning_table())
    b.log(f"[r9] NLCD {year} on {W} x {H} px ({time.time() - t0:.0f} s)")

    import geopandas as gpd
    from shapely.geometry import box as sbox

    area = gpd.read_file(b.REGION).to_crs(EPSG).union_all().buffer(2000.0)
    if box is not None:
        area = (
            area.intersection(sbox(*box)) if area.intersects(sbox(*box)) else sbox(*box)
        )
    hsg, has, fetched, sinfo = hsg_on(T, H, W, area, workers=4)
    cn = cn_lookup(nlcd, hsg, cn_table())
    cn[~fetched] = np.nan

    outdir.mkdir(parents=True, exist_ok=True)
    b.write_tif(
        outdir / "r9_manning.tif",
        man,
        T,
        np.nan,
        f"R9 {date}: Manning n, Annual NLCD {year} {NLCD_VERSION} by NLCD_CONUS_mapping.csv, NJ developed 0.04",
    )
    b.write_tif(
        outdir / "r9_cn.tif",
        cn,
        T,
        np.nan,
        f"R9 {date}: curve number II, Annual NLCD {year} {NLCD_VERSION} x SSURGO HSG (NLCD_HSG.csv)",
    )
    b.write_tif(
        outdir / "r9_hsg.tif",
        hsg,
        T,
        0,
        "R9: SSURGO dominant-component HSG code (NLCD_HSG.csv columns), 0 none",
    )

    px = R9_RES * R9_RES / 1e6
    cov = {}
    for i, (fp, ab) in enumerate(STATES.items(), 1):
        L = land & (sid == i)
        if not L.any():
            continue
        cov[ab] = dict(region_land_km2=round(L.sum() * px, 1),
                       nlcd_valid=round(float((nlcd[L] != NLCD_NODATA).mean()), 5),
                       manning_valid=round(float(np.isfinite(man[L]).mean()), 5),
                       ssurgo_tile_fetched=round(float(fetched[L].mean()), 5),
                       ssurgo_polygon=round(float((has[L] > 0).mean()), 5),
                       ssurgo_polygon_with_hsg=round(float((has[L] == 1).mean()), 5),
                       cn_valid=round(float(np.isfinite(cn[L]).mean()), 5),
                       nlcd_dev_22_24_km2=round(float(np.isin(nlcd[L], DEV_CLASSES).sum() * px), 1),
                       n_set_0p04_dev_km2=round(float((np.isin(nlcd[L], DEV_CLASSES) & (man[L] == np.float32(N_DEV))).sum() * px), 1))  # fmt: skip
    L = land
    cov["region_land_all"] = dict(km2=round(L.sum() * px, 1), outside_5_states_km2=round((L & (sid == 0)).sum() * px, 1),
                                  manning_valid=round(float(np.isfinite(man[L]).mean()), 5),
                                  cn_valid=round(float(np.isfinite(cn[L]).mean()), 5),
                                  ssurgo_polygon_with_hsg=round(float((has[L] == 1).mean()), 5))  # fmt: skip
    cls, cnt = np.unique(nlcd[inreg], return_counts=True)
    return dict(rule="R9", date=date, grid=dict(res=R9_RES, width=W, height=H, transform=list(T)[:6]),
                nlcd=dict(product=f"Annual NLCD Land Cover {year}, Collection 1 v2 (USGS/MRLC, released 2026-04-20)",
                          url=NLCD_BUNDLE.format(y=year), resampling="nearest, native Albers 30 m -> UTM 18N 30 m"),
                manning=dict(table=str(MANNING_CSV.relative_to(REPO)), developed_nj=N_DEV, dev_classes=DEV_CLASSES,
                             nj_mask="Census cb_2023_us_state_500k STATEFP 34", water_override="NOT applied (composer)"),
                cn=dict(table="hydromt_sfincs DATADIR/lulc/NLCD_HSG.csv", ssurgo=f"USDA Soil Data Access {SDA}",
                        accessed=time.strftime("%Y-%m-%d"), method="scripts/build_cn_nj.py: dominant component hydgrp,"
                        " no HSG -> D, water/no class -> 100", **sinfo),
                region_nlcd_class_km2={int(c): round(n * px, 1) for c, n in zip(cls, cnt)},
                coverage_of_region_land=cov)  # fmt: skip


# ------------------------------------------------------------------------------------------------ main
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("rule", choices=("r8", "r9"))
    ap.add_argument("--date", required=True, choices=("2012", "2026"))
    ap.add_argument(
        "--smoke", action="store_true", help="the Raritan / Sayreville smoke box only"
    )
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args(argv)
    box = b.SMOKE_BOX if args.smoke else None
    outdir = OUT / "products" / f"{args.date}{'_smoke' if args.smoke else ''}"
    t0 = time.time()
    if args.rule == "r8":
        summ = build_r8(args.date, outdir, args.workers, box)
    else:
        summ = build_r9(args.date, outdir, args.workers, box)
    summ["seconds"] = round(time.time() - t0, 1)
    summ["smoke_box"] = box
    f = outdir / f"{args.rule}_summary.json"
    f.write_text(json.dumps(summ, indent=1, default=str) + "\n")
    b.log(f"[{args.rule}] {args.date}: done in {summ['seconds']} s -> {f}")
    print(
        json.dumps(
            {
                k: v
                for k, v in summ.items()
                if k in ("painted_km2", "coverage_of_region_land")
            },
            indent=1,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
