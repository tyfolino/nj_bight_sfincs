#!/usr/bin/env python3
"""The ONE script that builds the rule-built Model 3.0 beds (goal 1, Step 2). Stages, in order:

    python scripts/build_bed_rules.py masks             # NHD water by type (vector, both beds)
    python scripts/build_bed_rules.py base25            # R1 base at 25 m (min), the datum + fill helper
    python scripts/build_bed_rules.py datums            # MHHW / MLLW (VDatum, carried up tidal water)
    python scripts/build_bed_rules.py products --date 2012|2026   # R2..R8 product rasters
    python scripts/build_bed_rules.py bed25 --date ...  # the composed bed, 3.125 m min-pooled to 25 m
    python scripts/build_bed_rules.py tables --date ... # subgrid tables on the frozen nj3r mesh
    python scripts/build_bed_rules.py checks --date ... # the one QA printout

The rules live in ``nj_sfincs/bedrules.py`` (the composer, source ids) and the plan in
``logs/bed_rules_2026-12-20/README.md``. Heavy stages run through an allocation (``srun --jobid … -n 1``),
never on the VS Code node. Outputs under ``/scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj3r/``; every
raster is EPSG:32618, written atomically.

Stage notes
-----------
masks   NHDPlus HR (HU4 0203 + 0204) polygons, by FType:
          water_all  = NHDArea StreamRiver 460, CanalDitch 336, SeaOcean 445, BayInlet 312, SubmergedStream 461
                       + NHDWaterbody LakePond 390, Reservoir 436, Estuary 493     (R3: "mapped water")
          stream     = NHDArea 460, 336, 461                                      (R4 / R5 act only here)
          lake       = NHDWaterbody 390, 436                                      (R6 candidates)
          sea        = NHDArea 445, 312 + NHDWaterbody 493                        (never dug by R4 / R5)
        SwampMarsh 466 and Foreshore 364 are NOT water (marsh platforms and flats keep their lidar).
base25  CUDEM 1/9" (NJ, Delaware) -> CUDEM 1/3" -> USGS 3DEP 1/3" -> GMRT, each resampled to 25 m with
        MINIMUM, first valid wins (R1's order). Used for the datum carry and as the fill's floor where
        nothing finer exists; the bed itself is composed at full resolution.
datums  MHHW / MLLW above NAVD88 = VDatum <datum>.gtx - tss.gtx, region priority as
        build_normal_surface_v4.py; then CARRIED up mapped water connected to VDatum's water, through
        pixels whose base surface lies below the carried MHHW + 0.25 m (a lidar water surface on a tidal
        reach sits at or below high water; a non-tidal river stands above it), nearest along water;
        then extended 2 km onto land by nearest neighbour. "Tidal" (R5's choice of section) = MLLW defined
        before the land extension.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
import nj_sfincs  # noqa: E402,F401  (pyproj before hydromt)

OUT = Path("/scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj3r")
NHD = REPO / "data/grid_rules_nj3/nhdplus_hr"
REGION = REPO / "data/nj3r_design/region_nj3r.geojson"
WAVE_BAND = REPO / "data/nj3r_design/wave_band_nj3r.geojson"
DATA = REPO / "data"
EPSG = 32618
RES25 = 25.0
PAD_M = 2000.0

MASKS = {
    "water_all": ({"NHDArea": (460, 336, 445, 312, 461), "NHDWaterbody": (390, 436, 493)}),
    "stream": ({"NHDArea": (460, 336, 461)}),
    "lake": ({"NHDWaterbody": (390, 436)}),
    "sea": ({"NHDArea": (445, 312), "NHDWaterbody": (493,)}),
}

#: R1 tiers, first valid wins (catalog-relative paths)
BASE_TIERS = (
    ("cudem19_nj", DATA / "elevation_v3/cudem_nj_v3.vrt"),
    ("cudem19_delaware", DATA / "elevation_v4/cudem_delaware_v4.vrt"),
    ("cudem19_md", OUT / "raw/cudem19/cudem19_md_nj3r.vrt"),  # the 2 index tiles the VRTs above lack (12-20)
    ("cudem13", DATA / "elevation_v3/cudem13_v3.vrt"),
    ("dep3_13", None),  # built: the v4 VRT + the two southern tiles (n39w075, n40w075)
    ("gmrt", DATA / "elevation_v4/gmrt_v4.tif"),
)
DEP3_EXTRA = (
    DATA / "normal_surface_v4/downloads/3dep_13_n39w075",
    DATA / "normal_surface_v4/downloads/3dep_13_n40w075",
)
TIDAL_TOL = 0.25  # m: a carried pixel is tidal when its base surface is below MHHW + this
EXT_M = 2000.0


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def frame_grid(res: float):
    """North-up EPSG:32618 grid over the computed area + the wave band, padded 2 km."""
    import geopandas as gpd
    from rasterio.transform import from_origin

    b = np.vstack([gpd.read_file(p).to_crs(EPSG).total_bounds for p in (REGION, WAVE_BAND)])
    x0 = np.floor((b[:, 0].min() - PAD_M) / res) * res
    y0 = np.floor((b[:, 1].min() - PAD_M) / res) * res
    x1 = np.ceil((b[:, 2].max() + PAD_M) / res) * res
    y1 = np.ceil((b[:, 3].max() + PAD_M) / res) * res
    w, h = int(round((x1 - x0) / res)), int(round((y1 - y0) / res))
    return from_origin(x0, y1, res, res), h, w


def write_tif(path: Path, a: np.ndarray, T, nodata, desc: str) -> None:
    import rasterio

    prof = dict(driver="GTiff", height=a.shape[0], width=a.shape[1], count=1, dtype=a.dtype,
                crs=f"EPSG:{EPSG}", transform=T, nodata=nodata, compress="deflate", tiled=True,
                blockxsize=512, blockysize=512, BIGTIFF="IF_SAFER")  # fmt: skip
    if a.dtype.kind == "f":
        prof["predictor"] = 3
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp.tif")
    with rasterio.open(tmp, "w", **prof) as dst:
        dst.write(a, 1)
        dst.update_tags(DESCRIPTION=desc, BUILT_BY="scripts/build_bed_rules.py")
    tmp.replace(path)


# ------------------------------------------------------------------------------------------ masks
def stage_masks(args) -> None:
    import geopandas as gpd
    import pandas as pd
    import pyogrio

    frame = gpd.GeoSeries.from_xy([0], [0], crs=EPSG)  # placeholder for bounds only
    T, h, w = frame_grid(RES25)
    bbox = (T.c, T.f - h * RES25, T.c + w * RES25, T.f)
    del frame
    out = OUT / "masks"
    out.mkdir(parents=True, exist_ok=True)
    parts: dict[str, list] = {k: [] for k in MASKS}
    for hu in ("0203", "0204"):
        gdb = f"/vsizip/{NHD}/NHDPLUS_H_{hu}_HU4_GDB.zip/NHDPLUS_H_{hu}_HU4_GDB.gdb"
        for layer in ("NHDArea", "NHDWaterbody"):
            df = pyogrio.read_dataframe(gdb, layer=layer, columns=["Permanent_Identifier", "FType", "GNIS_Name"])
            df = df.to_crs(EPSG)
            df = df[df.intersects(gpd.GeoSeries.from_wkt(
                [f"POLYGON(({bbox[0]} {bbox[1]},{bbox[2]} {bbox[1]},{bbox[2]} {bbox[3]},{bbox[0]} {bbox[3]},{bbox[0]} {bbox[1]}))"],
                crs=EPSG).iloc[0])]  # fmt: skip
            df = df.assign(layer=layer, hu4=hu)
            for k, spec in MASKS.items():
                if layer in spec:
                    parts[k].append(df[df.FType.isin(spec[layer])])
    for k, lst in parts.items():
        g = gpd.GeoDataFrame(pd.concat(lst, ignore_index=True), crs=EPSG)
        g = g.drop_duplicates("Permanent_Identifier")
        g["geometry"] = g.geometry.make_valid()
        p = out / f"{k}.gpkg"
        g.to_file(p.with_suffix(".tmp.gpkg"), driver="GPKG")
        p.with_suffix(".tmp.gpkg").replace(p)
        log(f"[masks] {k}: {len(g):,} polygons, {g.area.sum() / 1e6:,.1f} km2 -> {p}")


# ----------------------------------------------------------------------------------------- base25
def dep3_vrt() -> Path:
    import glob
    import subprocess

    out = OUT / "base" / "dep3_13_nj3r.vrt"
    if out.exists():  # built once (by base25); block workers only read it
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    files = sorted(glob.glob(str(DATA / "elevation_v4/3dep/USGS_13_*.tif")))
    for d in DEP3_EXTRA:
        files += sorted(glob.glob(str(d / "*.tif")))
    subprocess.run(["gdalbuildvrt", "-q", "-overwrite", str(out), *files], check=True)
    return out


def stage_base25(args) -> None:
    import rasterio
    from rasterio.warp import Resampling, reproject

    T, h, w = frame_grid(RES25)
    z = np.full((h, w), np.nan, np.float32)
    src = np.zeros((h, w), np.uint8)
    for k, (name, tier_path) in enumerate(BASE_TIERS, start=1):
        path = dep3_vrt() if tier_path is None else tier_path
        tier = np.full((h, w), np.nan, np.float32)
        with rasterio.open(path) as ds:
            nod = ds.nodata
            reproject(rasterio.band(ds, 1), tier, src_nodata=nod, dst_transform=T,
                      dst_crs=f"EPSG:{EPSG}", dst_nodata=np.nan, resampling=Resampling.min,
                      num_threads=max(1, (os.cpu_count() or 2) - 1), warp_mem_limit=4096)  # fmt: skip
        tier[(tier < -1000) | (tier > 3000)] = np.nan
        take = np.isnan(z) & np.isfinite(tier)
        z[take] = tier[take]
        src[take] = k
        log(f"[base25] {name}: +{take.sum():,} px ({np.isfinite(z).mean():.1%} filled) from {path}")
    write_tif(OUT / "base/base25_min.tif", z, T, np.nan,
              "R1 base at 25 m, MINIMUM resampling, first valid of " + " > ".join(n for n, _ in BASE_TIERS))  # fmt: skip
    write_tif(OUT / "base/base25_src.tif", src, T, 0,
              "R1 tier index 1.." + str(len(BASE_TIERS)) + ": " + ",".join(n for n, _ in BASE_TIERS))  # fmt: skip


# ----------------------------------------------------------------------------------------- datums
def _nsv4():
    spec = importlib.util.spec_from_file_location("nsv4", REPO / "scripts/build_normal_surface_v4.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _vdatum(datum: str, T, h, w):
    """VDatum <datum> − tss (m NAVD88) on the frame grid; region priority, nearest-node pass first."""
    import rasterio
    from pyproj import Transformer
    from rasterio.features import rasterize
    from shapely.geometry import Polygon
    from shapely.ops import transform as stransform

    ns = _nsv4()
    to_ll = Transformer.from_crs(EPSG, 4326, always_xy=True)
    to_utm = Transformer.from_crs(4326, EPSG, always_xy=True)
    grids = []
    for name in ns.GRIDS:
        d = ns.DL / f"vdatum_{name}" / "vdatum" / name
        with rasterio.open(d / f"{datum}.gtx") as s:
            f, Tf = s.read(1).astype("float64"), s.transform
        with rasterio.open(d / "tss.gtx") as s:
            t, Tt = s.read(1).astype("float64"), s.transform
        f = np.where(f > -80, f, np.nan)
        t = np.where((t > -80) & (np.abs(t) <= 0.5), t, np.nan)
        bnd = Polygon(np.loadtxt(d / f"{name}.bnd", usecols=(0, 1)))
        grids.append((name, f, Tf, t, Tt, stransform(to_utm.transform, bnd)))
    inreg = np.zeros((h, w), np.uint8)
    for k, g in enumerate(grids):
        inreg |= rasterize([(g[5], 1 << k)], out_shape=(h, w), transform=T, fill=0, dtype="uint8")
    out = np.full((h, w), np.nan, np.float32)
    xs = T.c + RES25 * (np.arange(w) + 0.5)
    for r0 in range(0, h, 400):
        r1 = min(h, r0 + 400)
        ys = T.f - RES25 * (np.arange(r0, r1) + 0.5)
        X, Y = np.meshgrid(xs, ys)
        lon, lat = to_ll.transform(X, Y)
        blk = out[r0:r1]
        samples = []
        for k, (_, f, Tf, t, Tt, _) in enumerate(grids):
            inside = (inreg[r0:r1] & (1 << k)) > 0
            if inside.any():
                v, core = ns._bilinear(f, Tf, lon[inside], lat[inside])
                tv, _ = ns._bilinear(t, Tt, lon[inside], lat[inside])
                samples.append((inside, v - tv, core))
        for edge in (False, True):
            for inside, val, core in samples:
                ok = np.isfinite(val) & (core if not edge else True)
                bi = blk[inside]
                take = ~np.isfinite(bi) & ok
                bi[take] = val[take]
                blk[inside] = bi
    return out


def _carry(raw_mhhw, raw_mllw, water, base):
    """Carry both datums up connected mapped water through tidal-looking pixels (nearest along water)."""
    from scipy import ndimage, sparse
    from scipy.sparse.csgraph import dijkstra

    h, w = raw_mhhw.shape
    raw = np.isfinite(raw_mhhw) & np.isfinite(raw_mllw)
    cand = water & ~raw & np.isfinite(base)
    out_h, out_l = raw_mhhw.copy(), raw_mllw.copy()
    for it in range(2):  # pass 1 carries, pass 2 drops non-tidal pixels and re-carries
        lab, _ = ndimage.label(cand, structure=np.ones((3, 3)))
        touch = np.unique(lab[ndimage.binary_dilation(raw, np.ones((3, 3))) & (lab > 0)])
        keep = np.isin(lab, touch[touch > 0])
        seeds = raw & ndimage.binary_dilation(keep, np.ones((3, 3)))
        nodes = keep | seeds
        idx = np.full((h, w), -1, np.int64)
        rr, cc = np.nonzero(nodes)
        idx[rr, cc] = np.arange(rr.size)
        rows, cols, wts = [], [], []
        for dr, dc in ((0, 1), (1, 0), (1, 1), (1, -1)):
            r2, c2 = rr + dr, cc + dc
            ok = (r2 >= 0) & (r2 < h) & (c2 >= 0) & (c2 < w)
            j = np.full(rr.size, -1, np.int64)
            j[ok] = idx[r2[ok], c2[ok]]
            ok = j >= 0
            both = seeds[rr[ok], cc[ok]] & seeds[r2[ok], c2[ok]]
            rows.append(np.arange(rr.size)[ok][~both])
            cols.append(j[ok][~both])
            wts.append(np.full(int((~both).sum()), RES25 * np.hypot(dr, dc)))
        G = sparse.coo_matrix((np.concatenate(wts), (np.concatenate(rows), np.concatenate(cols))),
                              shape=(rr.size, rr.size)).tocsr()  # fmt: skip
        _, _, s = dijkstra(G, directed=False, indices=idx[seeds], min_only=True, return_predecessors=True)
        sr, sc = rr[np.maximum(s, 0)], cc[np.maximum(s, 0)]
        vh = np.where(s >= 0, raw_mhhw[sr, sc], np.nan)
        vl = np.where(s >= 0, raw_mllw[sr, sc], np.nan)
        kr, kc = np.nonzero(keep)
        ki = idx[kr, kc]
        tidal = base[kr, kc] <= vh[ki] + TIDAL_TOL
        if it == 0:
            cand = np.zeros_like(cand)
            cand[kr[tidal], kc[tidal]] = True
            log(f"[datums] carry pass 1: {keep.sum():,} connected water px, {tidal.sum():,} tidal-looking")
            continue
        out_h[kr, kc] = vh[ki]
        out_l[kr, kc] = vl[ki]
        log(f"[datums] carried up tidal water: {keep.sum():,} px")
    return out_h, out_l


def stage_datums(args) -> None:
    import geopandas as gpd
    import rasterio
    from rasterio.features import rasterize
    from scipy import ndimage

    T, h, w = frame_grid(RES25)
    with rasterio.open(OUT / "base/base25_min.tif") as ds:
        if ds.transform != T or ds.shape != (h, w):
            raise SystemExit("base25 grid differs from the frame grid: re-run base25")
        base = ds.read(1)
    water_g = gpd.read_file(OUT / "masks/water_all.gpkg")
    water = rasterize([(g, 1) for g in water_g.geometry], out_shape=(h, w), transform=T,
                      dtype="uint8", all_touched=True).astype(bool)  # fmt: skip
    raw = {}
    for d in ("mhhw", "mllw"):
        raw[d] = _vdatum(d, T, h, w)
        log(f"[datums] VDatum {d}: {np.isfinite(raw[d]).sum():,} px")
    mh, ml = _carry(raw["mhhw"], raw["mllw"], water, base)
    tidal = np.isfinite(ml)
    for d, a in (("mhhw", mh), ("mllw", ml)):
        have = np.isfinite(a)
        dist, (ir, ic) = ndimage.distance_transform_edt(~have, sampling=RES25, return_indices=True)
        ext = ~have & (dist <= EXT_M)
        a[ext] = a[ir[ext], ic[ext]]
        write_tif(OUT / f"datums/{d}_navd88_nj3r.tif", a.astype(np.float32), T, np.nan,
                  f"{d.upper()} (NTDE 1983-2001) m NAVD88: VDatum {d}.gtx - tss.gtx, carried up connected "
                  f"tidal water (base < MHHW + {TIDAL_TOL} m), nearest <= {EXT_M:.0f} m onto land")  # fmt: skip
        log(f"[datums] {d}: {np.isfinite(a).sum():,} px after the land extension")
    write_tif(OUT / "datums/tidal_nj3r.tif", tidal.astype(np.uint8), T, 0,
              "1 = tidal water or VDatum area (MLLW defined before the land extension): R5 tidal section")


# --------------------------------------------------------------------------------------- products
P_BLOCK = 4000  # product block, pixels (12 km at 3 m)
SMOKE_BOX = (548000.0, 4473000.0, 560000.0, 4485000.0)  # Raritan mouth / Sayreville, UTM 18N


def product_grid(res: float, box=None):
    """North-up grid at ``res`` over the frame (or ``box`` = x0, y0, x1, y1 for a smoke run)."""
    from rasterio.transform import from_origin

    if box is None:
        T25, h25, w25 = frame_grid(RES25)
        box = (T25.c, T25.f - h25 * RES25, T25.c + w25 * RES25, T25.f)
    x0, y0 = np.floor(box[0] / res) * res, np.floor(box[1] / res) * res
    x1, y1 = np.ceil(box[2] / res) * res, np.ceil(box[3] / res) * res
    return from_origin(x0, y1, res, res), int(round((y1 - y0) / res)), int(round((x1 - x0) / res))


def source_vrts(sources, vdir: Path) -> list[dict]:
    """One VRT per lidar source + its footprint (UTM). Sources with no file on disk are reported, skipped."""
    import glob
    import subprocess
    import zipfile

    import rasterio
    from rasterio.warp import transform_bounds

    vdir.mkdir(parents=True, exist_ok=True)
    out = []
    for s in sources:
        files = []
        for pat in s.files:
            if pat.startswith("/vsizip/"):
                z = pat[len("/vsizip/"):]
                with zipfile.ZipFile(z) as zf:
                    files += [f"/vsizip/{z}/{n}" for n in zf.namelist() if n.lower().endswith(".img")]
            else:
                files += sorted(glob.glob(pat))
        if s.name == "usgs_south_nj":
            files = [f for f in files if "_FEMA" not in f]
        files = sorted(set(files))
        if not files:
            log(f"[r2] {s.name}: NO FILES on disk, skipped")
            continue
        vrt, lst = vdir / f"{s.name}.vrt", vdir / f"{s.name}.txt"
        lst.write_text("\n".join(files) + "\n")
        subprocess.run(["gdalbuildvrt", "-q", "-overwrite", "-input_file_list", str(lst), str(vrt)], check=True)
        with rasterio.open(vrt) as ds:
            b = transform_bounds(ds.crs, f"EPSG:{EPSG}", *ds.bounds)
        out.append(dict(name=s.name, year=s.year, vrt=str(vrt), factor=s.factor, topobathy=s.topobathy,
                        geoid=s.geoid, bounds=b, n=len(files)))  # fmt: skip
        log(f"[r2] {s.name} ({s.year}, {s.geoid}{', topobathy' if s.topobathy else ''}): {len(files)} files")
    return out


GEOID_GRIDS = {
    "GEOID03": OUT / "raw/geoid/us_noaa_geoid03_conus.tif",
    "GEOID09": OUT / "raw/geoid/us_noaa_geoid09_conus.tif",
    "GEOID12B": OUT / "raw/geoid/us_noaa_g2012bu0.tif",
}


def _read_on(path, shape, T, resampling, nodata_out=np.nan, crs=None):
    import rasterio
    from rasterio.warp import reproject

    a = np.full(shape, nodata_out, np.float32)
    with rasterio.open(path) as ds:
        reproject(rasterio.band(ds, 1), a, src_nodata=ds.nodata, dst_transform=T, dst_crs=crs or f"EPSG:{EPSG}",
                  dst_nodata=nodata_out, resampling=resampling)  # fmt: skip
    return a


def _polys_on(gpkg: Path, shape, T, where=None):
    import geopandas as gpd
    from rasterio.features import rasterize

    h, w = shape
    # bbox from the four outer corners: correct for any affine (a rotated subgrid lattice has b, d != 0
    # and may run "up", e > 0, where (T.c, T.f + h*T.e, T.c + w*T.a, T.f) is inverted -> no polygons)
    xs, ys = zip(*(T * (c, r) for c, r in ((0, 0), (w, 0), (0, h), (w, h))))
    bb = (min(xs), min(ys), max(xs), max(ys))
    g = gpd.read_file(gpkg, bbox=bb)
    if where is not None and len(g):
        g = g[where(g)]
    if not len(g):
        return np.zeros(shape, bool)
    return rasterize([(x, 1) for x in g.geometry], out_shape=shape, transform=T, dtype="uint8").astype(bool)


def r2_block(job):
    """R2 on one block: newest source first, each accepted pixel taken once."""
    from rasterio.enums import Resampling

    from nj_sfincs import bedrules as br

    r0, c0, h, w, T0, srcs = job
    import rasterio

    T = rasterio.Affine(T0.a, 0, T0.c + c0 * T0.a, 0, T0.e, T0.f + r0 * T0.e)
    x0, y1 = T.c, T.f
    x1, y0 = x0 + w * T.a, y1 + h * T.e
    near = [(i, s) for i, s in enumerate(srcs)
            if s["bounds"][0] < x1 and s["bounds"][2] > x0 and s["bounds"][1] < y1 and s["bounds"][3] > y0]  # fmt: skip
    if not near:
        return r0, c0, None, None, {}
    mhhw = _read_on(OUT / "datums/mhhw_navd88_nj3r.tif", (h, w), T, Resampling.bilinear)
    water = _polys_on(OUT / "masks/water_all.gpkg", (h, w), T)
    shore = _polys_on(OUT / "masks/sea.gpkg", (h, w), T, where=lambda g: g.FType == 445)
    z = np.full((h, w), np.nan, np.float32)
    who = np.zeros((h, w), np.uint8)
    tally = {}
    n12 = None
    seen = np.zeros((h, w), bool)  # pixels a higher-priority source already decided (bedrules.r2_take)
    for i, s in near:
        new = _read_on(s["vrt"], (h, w), T, Resampling.bilinear) * s["factor"]
        new[(new < -100) | (new > 2000)] = np.nan
        fin = np.isfinite(new)
        if not fin.any():
            continue
        if s["geoid"] != "GEOID12B":  # H_12B = H_A + N_A - N_12B
            if n12 is None:
                n12 = _read_on(GEOID_GRIDS["GEOID12B"], (h, w), T, Resampling.bilinear)
            new = new + _read_on(GEOID_GRIDS[s["geoid"]], (h, w), T, Resampling.bilinear) - n12
        trimmed = br.trim_edges(fin)
        ok = br.r2_accept(new, mhhw, water, shore, s["topobathy"])
        take, seen = br.r2_take(ok, trimmed, seen, water)
        z[take] = new[take]
        who[take] = i + 1
        tally[s["name"]] = dict(valid=int(fin.sum()), refused=int((trimmed & ~ok).sum()), taken=int(take.sum()))
    if not (who > 0).any():
        return r0, c0, None, None, tally
    return r0, c0, z, who, tally


def run_blocks(fn, srcs, T, H, W, name: str, outdir: Path, workers: int, region_only=True, res=None):
    """Run a block worker over the grid, write ``<name>.tif`` (float32) + ``<name>_src.tif`` (uint8)."""
    from concurrent.futures import ProcessPoolExecutor

    import geopandas as gpd
    import rasterio
    from rasterio.windows import Window
    from shapely.geometry import box as sbox

    reg = gpd.read_file(REGION).to_crs(EPSG).union_all() if region_only else None
    jobs = []
    for r in range(0, H, P_BLOCK):
        for c in range(0, W, P_BLOCK):
            h, w = min(P_BLOCK, H - r), min(P_BLOCK, W - c)
            bx = sbox(T.c + c * T.a, T.f + (r + h) * T.e, T.c + (c + w) * T.a, T.f + r * T.e)
            if reg is None or reg.intersects(bx):
                jobs.append((r, c, h, w, T, srcs))
    log(f"[{name}] {W} x {H} px at {T.a} m, {len(jobs)} blocks on the computed area, {workers} workers")
    prof = dict(driver="GTiff", width=W, height=H, count=1, crs=f"EPSG:{EPSG}", transform=T, tiled=True,
                blockxsize=512, blockysize=512, compress="DEFLATE", BIGTIFF="YES")  # fmt: skip
    outdir.mkdir(parents=True, exist_ok=True)
    tif, stif = outdir / f"{name}.tif", outdir / f"{name}_src.tif"
    tmp, stmp = tif.with_suffix(".partial.tif"), stif.with_suffix(".partial.tif")
    totals: dict[str, dict] = {}
    with (rasterio.open(tmp, "w", dtype="float32", nodata=np.nan, predictor=3, **prof) as dz,
          rasterio.open(stmp, "w", dtype="uint8", nodata=0, **prof) as ds,
          ProcessPoolExecutor(workers) as pool):  # fmt: skip
        for k, (r0, c0, z, who, tally) in enumerate(pool.map(fn, jobs), 1):
            for nm, t in tally.items():
                tt = totals.setdefault(nm, dict.fromkeys(t, 0))
                for kk, v in t.items():
                    tt[kk] += v
            if z is not None:
                win = Window(c0, r0, z.shape[1], z.shape[0])
                dz.write(z, 1, window=win)
                ds.write(who, 1, window=win)
            if k % 25 == 0 or k == len(jobs):
                log(f"[{name}] {k}/{len(jobs)} blocks")
    tmp.replace(tif)
    stmp.replace(stif)
    return totals


# ------------------------------------------------------------------------------------- R3 eHydro
EHYDRO_DIR = REPO / "logs/modern_bed_2026-10-30/ehydro"  # the house survey reader (12-ehydro_lib)
EHYDRO_RES = 5.0
EHYDRO_CAP_M = 100.0


def _ehydro_mods():
    sys.path.insert(0, str(EHYDRO_DIR))
    import build_ehydro_latest as bel  # noqa: PLC0415
    import ehydro_lib as L  # noqa: PLC0415

    spec = importlib.util.spec_from_file_location("dlbed", REPO / "scripts/download_bed_sources_nj3r.py")
    dl = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(dl)
    return bel, L, dl


def ehydro_pick(date: str):
    """The R3 date rule for one bed: per channel area, the newest survey on or before D, else the nearest
    after D. Returns rows (sid, district, survey date, channel area, zip path or None)."""
    import datetime as dt
    import re

    _, _, dl = _ehydro_mods()
    d = dl.BED_DATES[date]
    zips = {}
    for root in [*dl.EHYDRO_LOCAL, OUT / "raw/ehydro"]:
        for z in Path(root).glob("*.[Zz][Ii][Pp]"):
            m = re.search(r"([A-Z]{2}_\d{2}_[A-Z0-9]{3}_\d{8})", z.name)
            if m:
                zips.setdefault(m.group(1), z)
    feats = json.loads(dl.EHYDRO_INDEX.read_text())["features"]
    by: dict[str, list] = {}
    for f in feats:
        p = f["properties"]
        p["_date"] = dt.datetime.fromtimestamp(p["surveydatestart"] / 1000, dt.UTC).date()
        by.setdefault(p["channelareaidfk"], []).append(p)
    rows = []
    for ca, ps in sorted(by.items()):
        before = [p for p in ps if p["_date"] <= d]
        p = max(before, key=lambda p: p["_date"]) if before else min(ps, key=lambda p: abs((p["_date"] - d).days))
        core = re.search(r"([A-Z]{2}_\d{2}_[A-Z0-9]{3}_\d{8})", p["surveyjobidpk"]).group(1)
        rows.append((core, p["usacedistrictcode"], p["_date"], ca, zips.get(core)))
    return rows


def _soundings_navd88(bel, L, grids, anc, zp: Path, district: str):
    """(x, y UTM, z m NAVD88, coverage gdf, info) for one survey: the house chain of build_ehydro_latest."""
    import tempfile

    import pyogrio
    from scipy.spatial import cKDTree

    with tempfile.TemporaryDirectory() as tmp:
        x, y, zr, crs, how = L.read_soundings(zp, district, tmp)
    vd, _ = bel.xml_info(zp)
    lon, lat, xm, ym = L.to_ll_utm(x, y, crs)
    cover = pyogrio.read_dataframe(L.gdb_path(zp), layer="Bathymetry_Vector", columns=[]).to_crs(L.UTM)
    # sign by the median: soundings in water are below the plane, so a positive median means depths
    # (CENAP ships depths; CENAN elevations, except some older CENAN files, e.g. HD_01_HUD_20120213)
    med = float(np.median(zr))
    sign = -1.0 if med > 0 else 1.0
    assumed = False
    if not vd.strip():  # pre-2014 gdb-only zips carry no datum anywhere: USACE navigation surveys are
        vd, assumed = "MLLW", True  # referenced to MLLW (EM 1110-2-1003); checked against CUDEM below
    if vd.upper().startswith("NAVD"):
        off = np.zeros(len(zr))
    elif vd.upper().startswith("MLLW"):
        off, _ = L.mllw_navd88(grids, lon, lat)
        bad = ~np.isfinite(off)
        if bad.any():
            pool = np.array([(q[0], q[1]) for q in anc])
            pv = np.array([q[2] for q in anc])
            _, _, ax, ay = L.to_ll_utm(pool[:, 0], pool[:, 1], "EPSG:4326")
            px, py, pval = np.r_[xm[~bad], ax], np.r_[ym[~bad], ay], np.r_[off[~bad], pv]
            dd, ii = cKDTree(np.c_[px, py]).query(np.c_[xm[bad], ym[bad]])
            if dd.max() > bel.MAX_FILL_M:
                raise ValueError(f"no plane: nearest VDatum / CO-OPS {dd.max() / 1000:.1f} km away")
            off[bad] = pval[ii]
    else:
        raise ValueError(f"unknown vertical datum {vd!r}")
    z = sign * zr * L.FT + off
    return xm, ym, z, cover, dict(vd=vd, vd_assumed=assumed, sign=int(sign), how=how, n=len(zr),
                                  dz_cudem_p50=_median_vs_base(xm, ym, z))  # fmt: skip


def _median_vs_base(x, y, z, nmax=20000):
    """Median (survey - R1 base at 25 m) at up to nmax soundings: the per-source datum check."""
    import rasterio

    if len(z) > nmax:
        k = np.random.default_rng(0).choice(len(z), nmax, replace=False)
        x, y, z = x[k], y[k], z[k]
    with rasterio.open(OUT / "base/base25_min.tif") as ds:
        b = np.array([v[0] for v in ds.sample(zip(x, y))], float)
    d = z - b
    d = d[np.isfinite(d)]
    return round(float(np.median(d)), 3) if len(d) else None


def build_r3_ehydro(date: str, outdir: Path) -> None:
    import csv

    import shapely
    from rasterio.enums import Resampling
    from rasterio.features import geometry_mask
    from rasterio.transform import from_origin
    from scipy.interpolate import griddata
    from scipy.spatial import cKDTree

    bel, L, dl = _ehydro_mods()
    d = dl.BED_DATES[date]
    grids, anc = L.load_grids(), bel.anchors()
    rows = ehydro_pick(date)
    miss = [r for r in rows if r[4] is None]
    log(f"[r3e] {date}: {len(rows)} channel areas, {len(miss)} survey zips missing on disk")
    surveys, table = [], []
    for sid, dist, sdate, ca, zp in rows:
        rec = dict(sid=sid, district=dist, date=str(sdate), channel_area=ca, days_from_D=(sdate - d).days)
        if zp is None:
            rec["skip"] = "zip not on disk"
            table.append(rec)
            continue
        try:
            xm, ym, z, cover, info = _soundings_navd88(bel, L, grids, anc, zp, dist)
            rec.update(info)
            surveys.append(dict(rec=rec, xm=xm, ym=ym, z=z, cover=cover))
        except Exception as e:  # noqa: BLE001
            rec["skip"] = f"{type(e).__name__}: {e}"[:160]
            log(f"  SKIP {sid}: {rec['skip']}")
        table.append(rec)
    # the survey nearest D is painted LAST
    surveys.sort(key=lambda s: -abs(s["rec"]["days_from_D"]))
    bs = np.array([s["cover"].total_bounds for s in surveys])
    R = EHYDRO_RES
    x0, y1 = np.floor(bs[:, 0].min() / R) * R - R, np.ceil(bs[:, 3].max() / R) * R + R
    nx = int(np.ceil((bs[:, 2].max() - x0) / R)) + 1
    ny = int(np.ceil((y1 - bs[:, 1].min()) / R)) + 1
    T = from_origin(x0, y1, R, R)
    grid = np.full((ny, nx), np.nan, np.float32)
    who = np.zeros((ny, nx), np.uint8)
    for idx, s in enumerate(surveys, start=1):
        rec, xm, ym, z, cover = s["rec"], s["xm"], s["ym"], s["z"], s["cover"]
        rec["idx"] = idx if idx < 256 else 255
        b = cover.total_bounds
        c0, c1 = max(int((b[0] - x0) // R), 0), min(int((b[2] - x0) // R) + 1, nx)
        r0, r1 = max(int((y1 - b[3]) // R), 0), min(int((y1 - b[1]) // R) + 1, ny)
        wtr = from_origin(x0 + c0 * R, y1 - r0 * R, R, R)
        inside = geometry_mask(shapely.make_valid(cover.geometry.values), out_shape=(r1 - r0, c1 - c0),
                               transform=wtr, invert=True)  # fmt: skip
        rr, cc = np.where(inside)
        gx, gy = x0 + (c0 + cc + 0.5) * R, y1 - (r0 + rr + 0.5) * R
        keep = cKDTree(np.c_[xm, ym]).query(np.c_[gx, gy], k=1)[0] <= EHYDRO_CAP_M
        gx, gy, rr, cc = gx[keep], gy[keep], rr[keep], cc[keep]
        if len(gx) == 0 or len(z) < 3:
            continue
        ox, oy = xm.mean(), ym.mean()
        g = griddata((xm - ox, ym - oy), z, (gx - ox, gy - oy), method="linear").astype(np.float32)
        fin = np.isfinite(g)
        grid[r0 + rr[fin], c0 + cc[fin]] = g[fin]
        who[r0 + rr[fin], c0 + cc[fin]] = rec["idx"]
        rec["gridded_km2"] = round(int(fin.sum()) * R * R / 1e6, 4)
    # below MHHW only (bank points above high water are not "in the water")
    mh = _read_on(OUT / "datums/mhhw_navd88_nj3r.tif", grid.shape, T, Resampling.bilinear)
    with np.errstate(invalid="ignore"):
        above = np.isfinite(grid) & np.isfinite(mh) & (grid >= mh)
    grid[above] = np.nan
    who[above] = 0
    outdir.mkdir(parents=True, exist_ok=True)
    write_tif(outdir / "r3_ehydro.tif", grid, T, np.nan,
              f"R3 eHydro for D={d}: per channel area the newest survey on or before D, else the nearest after; "
              f"Delaunay 5 m, cap {EHYDRO_CAP_M:.0f} m, coverage polygons, below MHHW")  # fmt: skip
    write_tif(outdir / "r3_ehydro_src.tif", who, T, 0, "survey index (r3_ehydro_surveys.csv idx)")
    keys = sorted({k for r in table for k in r})
    with (outdir / "r3_ehydro_surveys.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        w.writerows(table)
    used = [r for r in table if "idx" in r]
    pre = sum(1 for r in used if r["days_from_D"] <= 0)
    na = sum(1 for r in used if r.get("vd_assumed"))
    log(f"[r3e] {date}: {na} of them on an ASSUMED MLLW plane (blank datum); dz vs CUDEM p50 of those: "
        f"{sorted(r.get('dz_cudem_p50') for r in used if r.get('vd_assumed') and r.get('dz_cudem_p50') is not None)}")
    log(f"[r3e] {date}: {len(used)} surveys gridded ({pre} on or before D), "
        f"{np.isfinite(grid).sum() * R * R / 1e6:,.1f} km2 below MHHW")  # fmt: skip


# ------------------------------------------------------------------------------------- R3 BlueTopo
BLUETOPO_RAW = Path("/scratch/tpj8/nj_bight_sfincs_data/modern_2026/raw/bluetopo")
BLUETOPO_CORE = (1, 2, 3, 4, 5, 6)  # VDatum core region codes: no MLLW fix there
BT_ND = -9999.0


def _bt_mods():
    spec = importlib.util.spec_from_file_location("btn", REPO / "logs/modern_inputs_2026-11-04/bluetopo_newer.py")
    btn = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(btn)  # its main() is __main__-guarded
    sys.path.insert(0, str(REPO / "logs/bluetopo_mllw_2026-11-06"))
    import sep_lib  # noqa: PLC0415

    return btn, sep_lib


def bluetopo_keep_values(t, date_iso: str):
    """R3 BlueTopo date rule on one tile's attribute table: NAMED surveys (not 0, not a generalisation)
    whose survey ended on or before D. Returns the kept contributor values and the MLLW-native subset."""
    sid = t.source_survey_id.fillna("")
    inst = t.source_institution.fillna("")
    named = (t.value != 0) & ~sid.str.contains("Generaliz", case=False)
    dated = t.survey_date_end.fillna("9999-99-99") <= date_iso
    keep = t.value[named & dated].astype(int)
    mllw = (inst.str.contains("Corps of Engineers") & ~inst.str.contains("JALBTCX")) | sid.str.startswith("E00214")
    return set(keep), set(t.value[named & dated & mllw].astype(int))


def r3_bluetopo_tile(job):
    """One BlueTopo tile -> (z, vintage year - 1900) on its own grid: kept surveys, below MHHW, MLLW fix."""
    import pyproj
    import rasterio
    from rasterio.enums import Resampling

    tif, date_iso, outdir = job
    btn, sep_lib = _bt_mods()
    tile = Path(tif).name.split("_")[1]
    with rasterio.open(tif) as ds:
        z = ds.read(1, masked=True)
        c = ds.read(3)
        T, shp, crs, res = ds.transform, (ds.height, ds.width), ds.crs, ds.res[0]
    zz = np.where(~np.ma.getmaskarray(z), z.filled(np.nan), np.nan).astype(np.float32)
    t = btn.rat(tif + ".aux.xml")
    keepv, mllwv = bluetopo_keep_values(t, date_iso)
    keep = np.isfinite(zz) & np.isin(c, list(keepv))
    if not keep.any():
        return dict(tile=tile, km2=0.0)
    mh = _read_on(OUT / "datums/mhhw_navd88_nj3r.tif", shp, T, Resampling.bilinear, crs=crs)
    out = np.where(keep, zz, np.nan).astype(np.float32)
    nfix = 0
    cand = keep & np.isin(c, list(mllwv)) if mllwv else np.zeros(shp, bool)
    if cand.any():
        rr, cc = np.where(cand)
        xs, ys = rasterio.transform.xy(T, rr, cc)
        lon, lat = pyproj.Transformer.from_crs(crs, 4326, always_xy=True).transform(np.array(xs), np.array(ys))
        sep, code = sep_lib.separation(lon, lat, "pooled_nearest")
        f = (code != 0) & ~np.isin(code, BLUETOPO_CORE) & np.isfinite(sep)
        out[rr[f], cc[f]] += sep[f]
        nfix = int(f.sum())
    with np.errstate(invalid="ignore"):
        out[np.isfinite(mh) & (out >= mh)] = np.nan
    ok = np.isfinite(out)
    if not ok.any():
        return dict(tile=tile, km2=0.0)
    year = dict(zip(t.value.astype(int), t.survey_date_end.fillna("1900").str[:4].astype(int)))
    lut = np.vectorize(lambda v: max(min(year.get(int(v), 1900) - 1900, 255), 1), otypes=[np.uint8])
    vint = np.zeros(shp, np.uint8)
    uv, inv = np.unique(c[ok], return_inverse=True)
    vint[ok] = lut(uv)[inv]
    prof = dict(driver="GTiff", height=shp[0], width=shp[1], count=1, crs=crs, transform=T, tiled=True,
                blockxsize=256, blockysize=256, compress="DEFLATE")  # fmt: skip
    for name, a, dt, nd in ((f"bt_{tile}.tif", np.where(ok, out, BT_ND), "float32", BT_ND),
                            (f"bt_{tile}_vint.tif", vint, "uint8", 0)):  # fmt: skip
        dst = outdir / name
        tmp = dst.with_suffix(".partial.tif")
        with rasterio.open(tmp, "w", dtype=dt, nodata=nd, **prof) as d:
            d.write(a.astype(dt), 1)
        os.replace(tmp, dst)
    a1 = res * res / 1e6
    return dict(tile=tile, res=res, km2=float(ok.sum() * a1), km2_mllw_fixed=float(nfix * a1),
                file=f"bt_{tile}.tif")  # fmt: skip


def build_r3_bluetopo(date: str, outdir: Path, workers: int, box=None) -> None:
    """R3 BlueTopo for D: tiles at native 4 / 8 / 16 m + two VRTs (z, vintage), finest painted last."""
    import glob
    import subprocess
    from concurrent.futures import ProcessPoolExecutor

    import rasterio
    from rasterio.warp import transform_bounds

    _, _, dl = _ehydro_mods()
    d = dl.BED_DATES[date]
    tdir = outdir / "r3_bluetopo_tiles"
    tdir.mkdir(parents=True, exist_ok=True)
    for f in tdir.glob("bt_*.tif"):
        f.unlink()
    T25, h25, w25 = frame_grid(RES25)
    fb = box or (T25.c, T25.f - h25 * RES25, T25.c + w25 * RES25, T25.f)
    tifs = []
    for t in sorted(glob.glob(str(BLUETOPO_RAW / "BlueTopo_*.tiff"))):
        with rasterio.open(t) as ds:
            b = transform_bounds(ds.crs, f"EPSG:{EPSG}", *ds.bounds)
        if b[0] < fb[2] and b[2] > fb[0] and b[1] < fb[3] and b[3] > fb[1]:
            tifs.append(t)
    log(f"[r3b] {date}: {len(tifs)} BlueTopo tiles meet the {'smoke box' if box else 'frame'}; surveys ending <= {d}")
    with ProcessPoolExecutor(workers) as ex:
        recs = list(ex.map(r3_bluetopo_tile, [(t, d.isoformat(), tdir) for t in tifs]))
    res_of = {r["file"]: r["res"] for r in recs if r.get("file")}
    files = sorted(res_of, key=lambda f: -res_of[f])  # coarse first: finer tiles paint last
    for name, suf, nd in (("r3_bluetopo", "", BT_ND), ("r3_bluetopo_vint", "_vint", 0)):
        lst = tdir / f"{name}.txt"
        lst.write_text("\n".join(str(tdir / f.replace(".tif", f"{suf}.tif")) for f in files) + "\n")
        subprocess.run(["gdalbuildvrt", "-q", "-overwrite", "-srcnodata", str(nd), "-vrtnodata", str(nd),
                        "-resolution", "highest", "-input_file_list", str(lst), str(outdir / f"{name}.vrt")],
                       check=True)  # fmt: skip
    tot = dict(tiles=len(files), km2=round(sum(r.get("km2", 0) for r in recs), 1),
               km2_mllw_fixed=round(sum(r.get("km2_mllw_fixed", 0) for r in recs), 2))  # fmt: skip
    (outdir / "r3_bluetopo_summary.json").write_text(json.dumps(dict(date=str(d), total=tot, tiles=recs), indent=1))
    log(f"[r3b] {date}: {tot}")


# ------------------------------------------------------------------------------------- R3 ENC
ENC_RES = 10.0


def build_r3_enc_vectors(outdir: Path) -> Path:
    """Every DEPARE / DRGARE polygon with a DRVAL1 from the NOAA state ENC zips that meets the frame -> one
    GeoParquet (UTM) with drval1 / drval2 (m below MLLW), the cell's compilation scale and kind, and an ``area_no``;
    every SOUNDG point -> ``r3_enc_soundings.parquet`` with the id of each same-band area that holds it.
    Updates applied."""
    import zipfile

    os.environ["OGR_S57_OPTIONS"] = (
        "SPLIT_MULTIPOINT=ON,ADD_SOUNDG_DEPTH=ON,RETURN_PRIMITIVES=OFF,UPDATES=APPLY,LNAM_REFS=OFF")
    import geopandas as gpd
    import pandas as pd
    import pyogrio
    import shapely
    from rasterio.warp import transform_bounds

    raw = OUT / "raw/enc"
    ext = raw / "extracted"
    for z in sorted(raw.glob("*_ENCs.zip")):
        with zipfile.ZipFile(z) as zf:
            for m in zf.namelist():
                if "/../" in m or m.startswith("/"):
                    raise SystemExit(f"unsafe member {m} in {z}")
            zf.extractall(ext / z.stem)
    T25, h25, w25 = frame_grid(RES25)
    bb = transform_bounds(f"EPSG:{EPSG}", 4326, T25.c, T25.f - h25 * RES25, T25.c + w25 * RES25, T25.f)
    cells = {}
    for f in sorted(ext.rglob("*.000")):
        cells.setdefault(f.stem, f)  # a cell in two state zips is the same cell
    parts, snds, meta = [], [], []
    for cell, f in sorted(cells.items()):
        try:
            q = pyogrio.read_dataframe(f, layer="DSID", read_geometry=False).iloc[0]
        except Exception as e:  # noqa: BLE001
            meta.append(dict(cell=cell, skip=str(e)[:80]))
            continue
        cscale = int(q.get("DSPM_CSCL") or 0)
        for layer in ("DEPARE", "DRGARE"):
            try:
                v = pyogrio.read_dataframe(f, layer=layer, bbox=bb, columns=["DRVAL1", "DRVAL2", "SORDAT"])
            except Exception:  # noqa: BLE001, S112
                continue
            v = v[v.geom_type.isin(["Polygon", "MultiPolygon"])].copy()
            v["drval1"] = pd.to_numeric(v.DRVAL1, errors="coerce")
            v["drval2"] = pd.to_numeric(v.DRVAL2, errors="coerce")
            v = v[v.drval1.notna()]
            if not len(v):
                continue
            v["cell"], v["cscale"], v["kind"], v["band"] = cell, cscale, layer, int(cell[2])
            parts.append(
                v[["drval1", "drval2", "SORDAT", "cell", "cscale", "kind", "band", "geometry"]])
        if "SOUNDG" in {n for n, _ in pyogrio.list_layers(f)}:
            s = pyogrio.read_dataframe(f, layer="SOUNDG", bbox=bb, columns=["DEPTH"])
            s = s[s.DEPTH.notna()]
            if len(s):
                snds.append(gpd.GeoDataFrame(dict(depth=s.DEPTH.astype(float), band=int(cell[2])),
                                             geometry=shapely.force_2d(s.geometry.values), crs=4326))  # fmt: skip
        meta.append(dict(cell=cell, cscale=cscale, edition=q.get("DSID_EDTN"), update=q.get("DSID_UPDN"),
                         issued=q.get("DSID_ISDT")))  # fmt: skip
    g = gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=4326).to_crs(EPSG)
    g["SORDAT"] = g.SORDAT.astype(str)
    g["area_no"] = np.arange(len(g))
    s = gpd.GeoDataFrame(pd.concat(snds, ignore_index=True), crs=4326).to_crs(EPSG)
    s["x"], s["y"] = s.geometry.x, s.geometry.y
    s = s.drop_duplicates(["x", "y", "band"]).reset_index(drop=True)
    # polygons are the query side (shapely prepares them once); a sounding goes to EVERY same-band area holding it
    # (neighbouring cells overlap: each copy of an area must know its soundings)
    ia, ip = shapely.STRtree(s.geometry.values).query(g.geometry.values, predicate="intersects")
    same = g.band.values[ia] == s.band.values[ip]
    sj = s.loc[ip[same], ["x", "y", "depth", "band"]].assign(area=ia[same])
    outdir.mkdir(parents=True, exist_ok=True)
    sj.to_parquet(outdir / "r3_enc_soundings.parquet", index=False)
    dst = outdir / "r3_enc_polys.parquet"
    outdir.mkdir(parents=True, exist_ok=True)
    g.to_parquet(dst, write_covering_bbox=True)
    pd.DataFrame(meta).to_csv(outdir / "r3_enc_cells.csv", index=False)
    log(f"[r3n] {len(cells)} ENC cells, {len(g):,} DEPARE / DRGARE polygons with DRVAL1, {len(s):,} soundings "
        f"({sj.area.nunique():,} areas hold one) meet the frame")
    return dst


def enc_block(job):
    """ENC on one block: the depth area of the largest-scale chart at each pixel, its depth from the soundings it
    holds (``bedrules.chart_depth``); z = MLLW - depth, below MHHW. With ``limit`` set: the area's shallow limit
    MLLW - DRVAL1 instead, which the composer tests the DEM against (``bedrules.chart_acts``)."""
    import geopandas as gpd
    import pandas as pd
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.features import rasterize

    from nj_sfincs import bedrules as br

    r0, c0, h, w, T0, src = job
    T = rasterio.Affine(T0.a, 0, T0.c + c0 * T0.a, 0, T0.e, T0.f + r0 * T0.e)
    bb = (T.c, T.f + h * T.e, T.c + w * T.a, T.f)
    g = gpd.read_parquet(src["polys"], bbox=bb)
    if not len(g):
        return r0, c0, None, None, {}
    g = g.sort_values(["band", "kind"], ascending=[True, False])  # DRGARE after DEPARE within a band
    g = g.reset_index(drop=True)
    row = rasterize(((p, i) for i, p in enumerate(g.geometry)), out_shape=(h, w), transform=T, fill=-1, dtype="int32")
    if not (row >= 0).any():
        return r0, c0, None, None, {}
    band = np.where(row >= 0, g.band.values[np.maximum(row, 0)], 0).astype(np.uint8)
    ml = _read_on(OUT / "datums/mllw_navd88_nj3r.tif", (h, w), T, Resampling.bilinear)
    if src.get("limit"):
        z = np.where(row >= 0, ml - g.drval1.values[np.maximum(row, 0)], np.nan).astype(np.float32)
        return r0, c0, z, band, {"limit": dict(px=int(np.isfinite(z).sum()))}
    s = pd.read_parquet(src["soundings"], filters=[("area", "in", [int(a) for a in np.unique(g.area_no)])])
    s["row"] = s.area.map(dict(zip(g.area_no, g.index)))
    ii, jj = np.nonzero(row >= 0)
    if src.get("range_only"):
        far = br.chart_range_only(row[ii, jj], T.c + (jj + 0.5) * T.a, T.f + (ii + 0.5) * T.e,
                                  (g.kind == "DRGARE").values, s.row, s.x, s.y, s.depth)  # fmt: skip
        if not far.any():
            return r0, c0, None, None, {}
        z = np.full((h, w), np.nan, np.float32)
        z[ii[far], jj[far]] = 1.0
        return r0, c0, z, np.isfinite(z).astype(np.uint8), {"range_only": dict(px=int(far.sum()))}
    dr = np.full((h, w), np.nan, np.float32)
    dr[ii, jj] = br.chart_depth(row[ii, jj], T.c + (jj + 0.5) * T.a, T.f + (ii + 0.5) * T.e, g.drval1.values,
                                g.drval2.values, (g.kind == "DRGARE").values, s.row, s.x, s.y, s.depth)  # fmt: skip
    mh = _read_on(OUT / "datums/mhhw_navd88_nj3r.tif", (h, w), T, Resampling.bilinear)
    z = ml - dr
    with np.errstate(invalid="ignore"):
        bad = ~np.isfinite(z) | (np.isfinite(mh) & (z >= mh))
    z[bad], band[bad] = np.nan, 0
    n = int(np.isfinite(z).sum())
    if not n:
        return r0, c0, None, None, {}
    return r0, c0, z, band, {"enc": dict(px=n, no_mllw=int((np.isfinite(dr) & ~np.isfinite(ml)).sum()))}


def build_r3_enc(outdir: Path, workers: int, box=None) -> None:
    polys = build_r3_enc_vectors(outdir)
    T, H, W = product_grid(ENC_RES, box)
    src = {"polys": str(polys), "soundings": str(outdir / "r3_enc_soundings.parquet")}
    lim = run_blocks(enc_block, src | {"limit": True}, T, H, W, "r3_enc_limit", outdir, workers, region_only=box is None)
    tot = run_blocks(enc_block, src, T, H, W, "r3_enc", outdir, workers, region_only=box is None) | lim
    log(f"[r3n] ENC raster at {ENC_RES:.0f} m: {tot}")
    build_r3_enc_range(outdir, workers, box)


def build_r3_enc_range(outdir: Path, workers: int, box=None) -> None:
    """Where the chart gives a RANGE only (no sounding near, not dredged): 1. The sloping R5 does not take that for a depth."""
    T, H, W = product_grid(ENC_RES, box)
    src = {"polys": str(outdir / "r3_enc_polys.parquet"), "soundings": str(outdir / "r3_enc_soundings.parquet"), "range_only": True}
    tot = run_blocks(enc_block, src, T, H, W, "r3_enc_range", outdir, workers, region_only=box is None)
    log(f"[r3n] chart range only: {tot}")


# ------------------------------------------------------------------------------------- R3 lower-only
def dem_lower_block(job):
    """R3's last clause on one block: inside NHD stream / canal polygons only (never bay or sea: the
    over-digging guard), the lowest of every R1 base tier and every lidar flown by D (geoid-shifted)."""
    import rasterio
    from rasterio.enums import Resampling

    r0, c0, h, w, T0, srcs = job
    T = rasterio.Affine(T0.a, 0, T0.c + c0 * T0.a, 0, T0.e, T0.f + r0 * T0.e)
    x0, y1 = T.c, T.f
    x1, y0 = x0 + w * T.a, y1 + h * T.e
    stream = _polys_on(OUT / "masks/stream.gpkg", (h, w), T)
    if not stream.any():
        return r0, c0, None, None, {}
    z = np.full((h, w), np.nan, np.float32)
    who = np.zeros((h, w), np.uint8)
    n12 = None
    tally = {}
    for i, s in enumerate(srcs):
        b = s.get("bounds")
        if b and not (b[0] < x1 and b[2] > x0 and b[1] < y1 and b[3] > y0):
            continue
        a = _read_on(s["vrt"], (h, w), T, Resampling.bilinear) * s.get("factor", 1.0)
        a[~stream | (a < -100) | (a > 2000)] = np.nan
        if not np.isfinite(a).any():
            continue
        if s.get("geoid", "GEOID12B") != "GEOID12B":
            if n12 is None:
                n12 = _read_on(GEOID_GRIDS["GEOID12B"], (h, w), T, Resampling.bilinear)
            a = a + _read_on(GEOID_GRIDS[s["geoid"]], (h, w), T, Resampling.bilinear) - n12
        with np.errstate(invalid="ignore"):
            win = np.isfinite(a) & ~(a >= z)  # NaN z: first source wins; ties keep the earlier source
        z[win], who[win] = a[win], i + 1
        tally[s["name"]] = dict(won=int(win.sum()))
    if not (who > 0).any():
        return r0, c0, None, None, tally
    return r0, c0, z, who, tally


def build_r3_dem_lower(date: str, outdir: Path, workers: int, box=None) -> None:
    import rasterio
    from rasterio.warp import transform_bounds

    from nj_sfincs import bedrules as br

    srcs = []
    for name, tier_path in BASE_TIERS:
        if name == "gmrt":
            continue  # a 50 m grid is no evidence of a lower channel bed
        path = dep3_vrt() if tier_path is None else tier_path
        with rasterio.open(path) as ds:
            b = transform_bounds(ds.crs, f"EPSG:{EPSG}", *ds.bounds)
        srcs.append(dict(name=name, vrt=str(path), bounds=b))
    srcs += source_vrts(br.lidar_sources(date, after=False), outdir / "vrt_r2")  # strictly flown by D
    (outdir / "r3_dem_lower_sources.json").write_text(json.dumps(
        [{k: v for k, v in s.items() if k != "bounds"} | {"src_value": i + 1} for i, s in enumerate(srcs)], indent=1))
    T, H, W = product_grid(br.R2_RES, box)
    tot = run_blocks(dem_lower_block, srcs, T, H, W, "r3_dem_lower", outdir, workers, region_only=box is None)
    log(f"[r3d] {date}: " + ", ".join(f"{k} {v['won']:,}" for k, v in tot.items()))


# ------------------------------------------------------------------------------------- R6 lakes
LAKE_COVER_MIN = 0.5  # a lidar source must cover half a lake polygon to set its pool
LAKE_TIDAL_MAX = 0.5  # a lake with more than half its area in the tidal raster AND its pool <= MHHW + TIDAL_TOL is tidal: no R6
LAKE_CHUNK = 50  # lakes per pass-1 task
_DS_CACHE: dict = {}  # path -> open rasterio dataset, one per R6 worker process


def _r6_worker_init() -> None:
    """R6 pass-1 worker: bound GDAL's block cache (default 5 % of the NODE's RAM, per process; the datasets
    now stay open, so their blocks would stay cached) and let the VRT source pool hold every tile a worker
    touches. Neither changes a value read."""
    from rasterio.env import set_gdal_config

    set_gdal_config("GDAL_CACHEMAX", 512 * 1024 * 1024)
    set_gdal_config("GDAL_MAX_DATASET_POOL_SIZE", "450")


def _read_on_cached(path, shape, T, resampling, nodata_out=np.nan, crs=None):
    """``_read_on`` with the dataset kept open in this process (the identical reproject call). Re-opening
    a VRT per lake re-opened its tiles, and a NED 1/9" tile is a deflated .img inside a zip (/vsizip/):
    every re-open decompressed it from the start, ~0.2-1 s a read (logs/r6_speed_2026-12-20)."""
    import rasterio
    from rasterio.warp import reproject

    ds = _DS_CACHE.get(str(path))
    if ds is None:
        ds = _DS_CACHE[str(path)] = rasterio.open(path)
    a = np.full(shape, nodata_out, np.float32)
    reproject(rasterio.band(ds, 1), a, src_nodata=ds.nodata, dst_transform=T, dst_crs=crs or f"EPSG:{EPSG}",
              dst_nodata=nodata_out, resampling=resampling)  # fmt: skip
    return a


def lake_pool_rows(job):
    """Pass 1 of R6 for a chunk of lakes: pool = the polygon-median surface of the newest lidar flown by D
    that covers >= half the polygon (geoid-shifted); tidal fraction from the datum stage's tidal raster."""
    from rasterio.enums import Resampling
    from rasterio.features import rasterize
    from rasterio.transform import from_origin

    lakes, srcs, res = job
    rows = []
    for pid, geom in lakes:
        x0, y0, x1, y1 = geom.bounds
        x0, y1 = np.floor(x0 / res) * res, np.ceil(y1 / res) * res
        w = max(int(np.ceil((x1 - x0) / res)), 1)
        h = max(int(np.ceil((y1 - y0) / res)), 1)
        T = from_origin(x0, y1, res, res)
        inside = rasterize([(geom, 1)], out_shape=(h, w), transform=T, dtype="uint8", all_touched=w * h < 9).astype(bool)
        n = int(inside.sum())
        row = dict(pid=pid, px=n, pool=np.nan, source="", cover=0.0, mhhw=np.nan)
        if not n:
            rows.append(row)
            continue
        tid = _read_on_cached(OUT / "datums/tidal_nj3r.tif", (h, w), T, Resampling.nearest, nodata_out=0)
        row["tidal_frac"] = round(float((tid[inside] == 1).mean()), 3)
        hw = _read_on_cached(OUT / "datums/mhhw_navd88_nj3r.tif", (h, w), T, Resampling.nearest)[inside]
        row["mhhw"] = float(np.nanmedian(hw)) if np.isfinite(hw).any() else np.nan
        n12 = None
        for s in srcs:
            b = s["bounds"]
            if not (b[0] < x0 + w * res and b[2] > x0 and b[1] < y1 and b[3] > y1 - h * res):
                continue
            a = _read_on_cached(s["vrt"], (h, w), T, Resampling.bilinear) * s["factor"]
            a[(a < -100) | (a > 2000)] = np.nan
            v = a[inside]
            cov = float(np.isfinite(v).mean())
            if cov < LAKE_COVER_MIN:
                continue
            if s["geoid"] != "GEOID12B":
                if n12 is None:
                    n12 = _read_on_cached(GEOID_GRIDS["GEOID12B"], (h, w), T, Resampling.bilinear)
                a = a + _read_on_cached(GEOID_GRIDS[s["geoid"]], (h, w), T, Resampling.bilinear) - n12
                v = a[inside]
            row.update(pool=float(np.nanmedian(v)), source=s["name"], cover=round(cov, 3))
            break
        rows.append(row)
    return rows


def lake_block(job):
    """Pass 2 of R6: rasterize every non-tidal lake at its pool, large lakes first (a pond inside wins)."""
    import geopandas as gpd
    import rasterio
    from rasterio.features import rasterize

    r0, c0, h, w, T0, src = job
    T = rasterio.Affine(T0.a, 0, T0.c + c0 * T0.a, 0, T0.e, T0.f + r0 * T0.e)
    bb = (T.c, T.f + h * T.e, T.c + w * T.a, T.f)
    g = gpd.read_parquet(src["lakes"], bbox=bb)
    if not len(g):
        return r0, c0, None, None, {}
    g = g.sort_values("area", ascending=False)
    z = rasterize(zip(g.geometry, g.pool), out_shape=(h, w), transform=T, fill=np.nan, dtype="float32")
    ok = np.isfinite(z)
    if not ok.any():
        return r0, c0, None, None, {}
    who = np.where(ok, 1, 0).astype(np.uint8)
    return r0, c0, z, who, {"lakes": dict(px=int(ok.sum()))}


def build_r6_lakes(date: str, outdir: Path, workers: int, box=None) -> None:
    from concurrent.futures import ProcessPoolExecutor

    import geopandas as gpd
    import pandas as pd

    from nj_sfincs import bedrules as br

    srcs = source_vrts(br.lidar_sources(date), outdir / "vrt_r2")  # R2 priority: newest by D, then earliest after
    T, H, W = product_grid(br.R2_RES, box)
    bb = (T.c, T.f + H * T.e, T.c + W * T.a, T.f)
    lk = gpd.read_file(OUT / "masks/lake.gpkg", bbox=bb)
    lk = lk[lk.geometry.notna() & ~lk.geometry.is_empty].reset_index(drop=True)
    items = list(zip(lk.Permanent_Identifier, lk.geometry))
    # Chunks along a Hilbert curve, so a worker's lakes share lidar tiles (each lake's pool is computed alone:
    # the order changes no value); the rows go back to the NHD order before anything is written.
    order = np.argsort(lk.geometry.hilbert_distance().to_numpy(), kind="stable")
    walk = [items[k] for k in order]
    chunks = [(walk[i : i + LAKE_CHUNK], srcs, br.R2_RES) for i in range(0, len(walk), LAKE_CHUNK)]
    log(f"[r6] {date}: {len(items):,} NHD lake / reservoir polygons, {len(chunks)} chunks")
    with ProcessPoolExecutor(workers, initializer=_r6_worker_init) as ex:
        done = [r for part in ex.map(lake_pool_rows, chunks) for r in part]  # one row per lake, walk order
    rows = [None] * len(items)
    for k, r in zip(order, done, strict=True):
        rows[k] = r
    t = pd.DataFrame(rows)
    lk = lk.merge(t, left_on="Permanent_Identifier", right_on="pid")
    lk["area"] = lk.geometry.area
    paint_r6_lakes(lk, date, outdir, workers, box)


def paint_r6_lakes(lk, date: str, outdir: Path, workers: int, box=None) -> None:
    """R6's rule on the lake table (pool, tidal_frac, mhhw per lake) and its raster."""
    from nj_sfincs import bedrules as br

    T, H, W = product_grid(br.R2_RES, box)
    lk["r6"] = br.r6_holds_pool(lk.pool, lk.tidal_frac, lk.mhhw, TIDAL_TOL, LAKE_TIDAL_MAX)
    lk.drop(columns="geometry").to_csv(outdir / "r6_lakes.csv", index=False)
    keep = lk[lk.r6][["Permanent_Identifier", "pool", "area", "geometry"]]
    pq = outdir / "r6_lakes.parquet"
    keep.to_parquet(pq, write_covering_bbox=True)
    log(f"[r6] {date}: {int(lk.r6.sum()):,} non-tidal lakes get a pool ({keep.area.sum() / 1e6:,.1f} km2); "
        f"{int((lk.tidal_frac.gt(LAKE_TIDAL_MAX) & ~lk.r6).sum()):,} tidal, {int((lk.tidal_frac.gt(LAKE_TIDAL_MAX) & lk.r6).sum()):,} "
        f"in the tidal raster but standing above high water, {int(lk.pool.isna().sum()):,} without lidar cover")  # fmt: skip
    run_blocks(lake_block, {"lakes": str(pq)}, T, H, W, "r6_lakes", outdir, workers, region_only=box is None)


# ------------------------------------------------------------------------------------- the north-up composer
PRODUCT_FILES = {
    "r2_lidar": "r2_lidar.tif",
    "r3_ehydro": "r3_ehydro.tif",
    "r3_bluetopo": "r3_bluetopo.vrt",
    "r3_enc": "r3_enc.tif",
    "r3_enc_limit": "r3_enc_limit.tif",  # bedrules.CHART_LIMIT: read with r3_enc, never painted
    "r3_dem_lower": "r3_dem_lower.tif",
    "r6_lakes": "r6_lakes.tif",
    "r4_continuity": "r4_continuity.tif",
    "r5_sections": "r5_sections.tif",
    "r7_crossings": "r7_crossings.tif",
    "r8_buildings": "r8_buildings.tif",
}


def base_on(T, shape, crs=None):
    """R1 on a north-up lattice: the first valid of the base tiers (bilinear), src = BASE_ID."""
    from rasterio.enums import Resampling

    from nj_sfincs import bedrules as br

    z = np.full(shape, np.nan, np.float32)
    for _name, tier_path in BASE_TIERS:
        path = dep3_vrt() if tier_path is None else tier_path
        if not Path(path).exists():
            continue
        a = _read_on(path, shape, T, Resampling.bilinear, crs=crs)
        a[(a < -1000) | (a > 3000)] = np.nan
        take = np.isnan(z) & np.isfinite(a)
        z[take] = a[take]
        if np.isfinite(z).all():
            break
    return z, np.where(np.isfinite(z), br.BASE_ID, 0).astype(np.uint8)


def compose_tile(T, shape, pdir: Path, products, crs=None):
    """The ONE paint order (bedrules.compose_products) on a north-up lattice, products read NEAREST."""
    from rasterio.enums import Resampling

    from nj_sfincs import bedrules as br

    z, src = base_on(T, shape, crs)
    water = _polys_on(OUT / "masks/water_all.gpkg", shape, T)

    def read(prod):
        f = pdir / PRODUCT_FILES[prod]
        if not f.exists():
            return None
        a = _read_on(f, shape, T, Resampling.nearest, crs=crs)
        return a if np.isfinite(a).any() else None

    return br.compose_products(z, src, read, water, products)


# ------------------------------------------------------------------------------------- pass 1
PASS1_BUF_M = 30.0  # pass 1 is kept within this distance of a stream / canal polygon or a deck


def pass1_block(job):
    """Pass 1 (R1-R3, R6 composed) on one block, kept only where R4 / R5 / R7 act (+ a margin)."""
    import geopandas as gpd
    import rasterio
    from rasterio.features import rasterize

    from nj_sfincs import bedrules as br

    r0, c0, h, w, T0, src = job
    T = rasterio.Affine(T0.a, 0, T0.c + c0 * T0.a, 0, T0.e, T0.f + r0 * T0.e)
    bb = (T.c, T.f + h * T.e, T.c + w * T.a, T.f)
    geoms = []
    for f in (OUT / "masks/stream.gpkg", src["decks"]):
        if not Path(f).exists():
            continue
        g = gpd.read_parquet(f, bbox=bb) if str(f).endswith(".parquet") else gpd.read_file(f, bbox=bb)
        geoms += list(g.geometry.buffer(PASS1_BUF_M))
    if not geoms:
        return r0, c0, None, None, {}
    keep = rasterize([(x, 1) for x in geoms], out_shape=(h, w), transform=T, dtype="uint8").astype(bool)
    if not keep.any():
        return r0, c0, None, None, {}
    z, s = compose_tile(T, (h, w), Path(src["pdir"]), br.PASS1)
    z = z.astype(np.float32)
    z[~keep] = np.nan
    s[~keep] = 0
    return r0, c0, z, s, {"pass1": dict(px=int(np.isfinite(z).sum()))}


def build_pass1(date: str, outdir: Path, workers: int, box=None) -> None:
    from nj_sfincs import bedrules as br

    T, H, W = product_grid(br.R2_RES, box)
    src = {"pdir": str(outdir), "decks": str(OUT / "r7/decks.parquet")}
    tot = run_blocks(pass1_block, src, T, H, W, "pass1", outdir, workers, region_only=box is None)
    log(f"[pass1] {date}: {tot}")


# ------------------------------------------------------------------------------------- R5 prep
R5_DIR = OUT / "r5"
NHD_GDB = REPO / "data/grid_rules_nj3/nhdplus_hr"
PHYSIO = Path("/scratch/tpj8/grid_rules_2026-12-19/dl/physio/shp/physio.shp")  # Fenneman & Johnson 1946
INFLOWS = REPO / "data/nj3r_design/inflows_nj3r.csv"
GAUGE_DEPTHS_A12 = REPO / "logs/bed_sweep_2026-12-18/water/out/a12_gauge_depths.csv"
R5_STEP = 12.5
R5_TIDAL_BELOW_MLLW = 1.2  # m (user default 12-19)


def bieger_depth(da, ahi):
    """Bieger et al. 2015 Table 3 bankfull depth (m) on drainage area (km2): Appalachian Highlands
    0.26 DA^0.287, Atlantic Plain 0.24 DA^0.323."""
    da = np.asarray(da, float)
    return np.where(ahi, 0.26 * da**0.287, 0.24 * da**0.323)


def _nhd_tables():
    import geopandas as gpd
    import pandas as pd
    import pyogrio
    import shapely

    R5_DIR.mkdir(parents=True, exist_ok=True)
    f_fl, f_vaa = R5_DIR / "nhd_flowlines.parquet", R5_DIR / "nhd_vaa.parquet"
    if not f_vaa.exists():
        T25, h25, w25 = frame_grid(RES25)
        from rasterio.warp import transform_bounds

        bb = transform_bounds(f"EPSG:{EPSG}", 4269, T25.c, T25.f - h25 * RES25, T25.c + w25 * RES25, T25.f)
        fl, vaa = [], []
        for hu in ("0203", "0204"):
            gdb = f"/vsizip/{NHD_GDB}/NHDPLUS_H_{hu}_HU4_GDB.zip/NHDPLUS_H_{hu}_HU4_GDB.gdb"
            x = pyogrio.read_dataframe(gdb, layer="NHDFlowline", bbox=bb, columns=["NHDPlusID", "GNIS_Name", "FType"])
            x["geometry"] = shapely.force_2d(x.geometry.values)
            fl.append(x.to_crs(EPSG))
            vaa.append(pyogrio.read_dataframe(gdb, layer="NHDPlusFlowlineVAA", read_geometry=False, columns=[
                "NHDPlusID", "TotDASqKm", "Divergence", "LevelPathI", "HydroSeq", "DnHydroSeq"]))  # fmt: skip
        fl = gpd.GeoDataFrame(pd.concat(fl, ignore_index=True), crs=EPSG)
        fl["NHDPlusID"] = fl.NHDPlusID.astype("int64")
        fl.drop_duplicates("NHDPlusID").to_parquet(f_fl, write_covering_bbox=True)
        v = pd.concat(vaa, ignore_index=True)
        v["NHDPlusID"] = v.NHDPlusID.astype("int64")
        v.drop_duplicates("NHDPlusID").to_parquet(f_vaa)
    return gpd.read_parquet(f_fl), pd.read_parquet(f_vaa)


def gauge_depths():
    """The 65 rule gauges' mean measured depth (the 12-18 S2 method, imported), else Bieger at the gauge."""
    import pandas as pd

    sys.path.insert(0, str(REPO / "logs/bed_sweep_2026-12-18/water"))
    import s2_gauge_depths as s2  # noqa: PLC0415

    inf = pd.read_csv(INFLOWS, dtype={"site": str})
    known = pd.read_csv(GAUGE_DEPTHS_A12, dtype={"site": str}).set_index("site")
    rows = []
    for site in inf.site:
        if site in known.index and pd.notna(known.loc[site, "depth_med_m"]):
            rows.append(dict(site=site, depth_m=float(known.loc[site, "depth_med_m"]), how="measured",
                             n=int(known.loc[site, "n"])))  # fmt: skip
            continue
        try:
            d = s2.fetch(site)
            P = pd.DataFrame([f["properties"] for f in d.get("features", [])])
            for c in ("channel_flow", "channel_width", "channel_area"):
                P[c] = pd.to_numeric(P.get(c), errors="coerce")
            P["year"] = pd.to_datetime(P.time, utc=True, errors="coerce").dt.year
            P = P[(P.year >= 1990) & (P.channel_width > 0) & (P.channel_area > 0) & (P.channel_flow > 0)]
            P = P[P.channel_width_unit.eq("ft") & P.channel_area_unit.eq("ft^2")]
            if len(P) >= 3:
                q25, q75 = P.channel_flow.quantile([0.25, 0.75])
                Q = P[(P.channel_flow >= q25) & (P.channel_flow <= q75)]
                rows.append(dict(site=site, depth_m=float((Q.channel_area / Q.channel_width * s2.FT).median()),
                                 how="measured", n=len(Q)))  # fmt: skip
                continue
        except Exception as e:  # noqa: BLE001
            log(f"[r5] gauge {site}: measurements unavailable ({type(e).__name__})")
        rows.append(dict(site=site, depth_m=np.nan, how="bieger", n=0))
    return pd.DataFrame(rows)


def prep_r5() -> None:
    """Channel samples for R5: every NHD flowline inside a stream / canal polygon, every 12.5 m, with the
    depth it gets if non-tidal: its gauge's measured depth when it lies on a gauge's downstream path
    (the largest-DA gauge when paths join), else Bieger bankfull depth on its own drainage area."""
    import geopandas as gpd
    import pandas as pd
    import shapely

    fl, vaa = _nhd_tables()
    V = vaa.set_index("NHDPlusID")
    tda, hs2id, dnhs = V.TotDASqKm.to_dict(), dict(zip(V.HydroSeq, V.index)), V.DnHydroSeq.to_dict()
    inf = pd.read_csv(INFLOWS, dtype={"site": str})
    gd = gauge_depths().set_index("site")
    ph = gpd.read_file(PHYSIO).to_crs(EPSG)
    ph = ph[ph.DIVISION.isin(["ATLANTIC PLAIN", "APPALACHIAN HIGHLANDS"])].reset_index(drop=True)
    tree = shapely.STRtree(ph.geometry.values)

    def ahi_at(pts):
        _, j = tree.query_nearest(pts, all_matches=False)
        return (ph.DIVISION.values[j] == "APPALACHIAN HIGHLANDS")

    # gauge paths (the VAA's main path, DnHydroSeq), the largest-DA gauge owns a shared flowline
    owner: dict[int, str] = {}
    for _, g in inf.sort_values("usgs_da_km2").iterrows():
        i, seen = int(g.nhdplusid), 0
        while i in V.index and seen < 5000:
            owner[i] = g.site
            i = hs2id.get(dnhs.get(i, 0), None)
            seen += 1
            if i is None:
                break
    gpt = gpd.points_from_xy(inf.gauge_lon, inf.gauge_lat, crs=4326).to_crs(EPSG)
    g_ahi = dict(zip(inf.site, ahi_at(np.array(gpt))))
    g_da = dict(zip(inf.site, inf.usgs_da_km2))
    for site in gd.index:
        if not np.isfinite(gd.loc[site, "depth_m"]):
            gd.loc[site, "depth_m"] = float(bieger_depth(g_da[site], g_ahi[site]))
    gd.reset_index().to_csv(R5_DIR / "gauge_depths_nj3r.csv", index=False, float_format="%.3f")
    st = gpd.read_file(OUT / "masks/stream.gpkg")
    sel = fl[fl.FType.isin([460, 558, 336]) & fl.intersects(st.union_all())]
    rows = []
    for nid, geom in zip(sel.NHDPlusID.values, sel.geometry.values):
        n = max(int(geom.length // R5_STEP), 1)
        pts = shapely.line_interpolate_point(geom, np.linspace(0, geom.length, n + 1))
        rows.append(pd.DataFrame(dict(nid=nid, x=shapely.get_x(pts), y=shapely.get_y(pts))))
    S = pd.concat(rows, ignore_index=True)
    S["da"] = S.nid.map(tda).fillna(1.0).clip(lower=0.1)
    S["ahi"] = ahi_at(gpd.points_from_xy(S.x, S.y))
    S["site"] = S.nid.map(owner).fillna("")
    S["depth_m"] = np.where(S.site != "", S.site.map(gd.depth_m.to_dict()).astype(float),
                            bieger_depth(S.da.values, S.ahi.values))  # fmt: skip
    S["depth_src"] = np.where(S.site != "", S.site.map(gd.how.to_dict()).fillna("") + ":" + S.site, "bieger:da")
    S.to_parquet(R5_DIR / "channel_samples.parquet")
    log(f"[r5 prep] {len(inf)} gauges ({int((gd.how == 'measured').sum())} measured), {len(owner):,} path "
        f"flowlines; {len(S):,} channel samples ({(S.site != '').mean():.0%} on a gauge path)")  # fmt: skip


R5_HALO_PX = 110  # 330 m: a channel section is read whole across a block edge
R5_REACH_M = 300.0  # a channel pixel belongs to the nearest flowline sample within this
R5_MEASURED_MIN = 0.25  # a section is measured when at least this share of its pixels is


def _r5_section_window(job, samples):
    """What the sloping R5 needs on one block + halo: pass 1, its source, masks, datums and each stream pixel's nearest
    flowline sample. ``samples``: columns idx, x, y, ... Returns None where no stream or no sample is near."""
    import rasterio
    from rasterio.enums import Resampling
    from scipy import ndimage
    from scipy.spatial import cKDTree

    from nj_sfincs import bedrules as br

    r0, c0, h, w, T0, src = job
    hp = R5_HALO_PX
    T = rasterio.Affine(T0.a, 0, T0.c + (c0 - hp) * T0.a, 0, T0.e, T0.f + (r0 - hp) * T0.e)
    sh = (h + 2 * hp, w + 2 * hp)
    x0, y1 = T.c, T.f
    m = (samples[:, 1] >= x0) & (samples[:, 1] < x0 + sh[1] * T.a) & (samples[:, 2] <= y1) & (samples[:, 2] > y1 + sh[0] * T.e)
    if not m.any():
        return None
    stream = _polys_on(OUT / "masks/stream.gpkg", sh, T)
    p1 = Path(src["pdir"])
    z = _read_on(p1 / "pass1.tif", sh, T, Resampling.nearest)
    rr, cc = np.where(stream & np.isfinite(z))
    if not len(rr):
        return None
    G = samples[m]
    d, i = cKDTree(G[:, 1:3]).query(np.c_[x0 + (cc + 0.5) * T.a, y1 + (rr + 0.5) * T.e], distance_upper_bound=R5_REACH_M)
    ok = np.isfinite(d)
    rr, cc, G = rr[ok], cc[ok], G[i[ok]]
    s1 = _read_on(p1 / "pass1_src.tif", sh, T, Resampling.nearest, nodata_out=0)[rr, cc]
    rng = _read_on(p1 / "r3_enc_range.tif", sh, T, Resampling.nearest)[rr, cc] == 1
    mllw = _read_on(OUT / "datums/mllw_navd88_nj3r.tif", sh, T, Resampling.bilinear)[rr, cc]
    mhhw = _read_on(OUT / "datums/mhhw_navd88_nj3r.tif", sh, T, Resampling.bilinear)[rr, cc]
    tid = _read_on(OUT / "datums/tidal_nj3r.tif", sh, T, Resampling.nearest, nodata_out=0)[rr, cc] == 1
    zz = z[rr, cc]
    return dict(r=rr - hp, c=cc - hp, G=G, z=zz, mllw=mllw, tidal=br.r5_tidal(tid, zz, mhhw, TIDAL_TOL) & np.isfinite(mllw),
                sounding=np.isin(s1, (30, 31, 32)) & ~((s1 == 32) & rng), range_only=(s1 == 32) & rng,
                bank=ndimage.distance_transform_edt(stream)[rr, cc] * T.a)  # fmt: skip


def r5_sample_block(job):
    """Per flowline sample inside the block: (idx, measured mid-channel depth below MLLW or NaN, 1 sounding / 2 real DEM
    bed / 0 none, half width, tidal). The mid-channel depth is the deepest 10 % of the section's measured pixels."""
    from nj_sfincs import bedrules as br

    r0, c0, h, w, T0, src = job
    v = _r5_section_window(job, src["samples"])
    if v is None:
        return []
    x, y = v["G"][:, 1], v["G"][:, 2]
    X0, Y1 = T0.c + c0 * T0.a, T0.f + r0 * T0.e
    core = (x >= X0) & (x < X0 + w * T0.a) & (y <= Y1) & (y > Y1 + h * T0.e)
    if not core.any():
        return []
    k = v["G"][core, 0].astype(np.int64)
    z, ml, snd = v["z"][core], v["mllw"][core], v["sounding"][core]
    with np.errstate(invalid="ignore"):
        dem = ~snd & ~v["range_only"][core] & v["tidal"][core] & (z < ml - br.R5_REAL_BED_M)
    ids, k = np.unique(k, return_inverse=True)
    n = np.bincount(k)
    half = np.zeros(len(ids))
    np.maximum.at(half, k, v["bank"][core])
    tid = np.bincount(k, v["tidal"][core]) >= 0.5 * n
    ns, nd = np.bincount(k, snd), np.bincount(k, dem)
    good = (snd | dem) & np.isfinite(ml)
    depth = np.full(len(ids), np.nan)
    kk, dd = k[good], (ml - z)[good]
    o = np.lexsort((-dd, kk))
    kk, dd = kk[o], dd[o]
    u, first, cnt = np.unique(kk, return_index=True, return_counts=True)
    depth[u] = dd[first + (0.1 * (cnt - 1)).round().astype(int)]
    kind = br.r5_measured(depth, ns, nd, n, R5_MEASURED_MIN)
    depth[kind == 0] = np.nan
    return list(zip(ids, depth, kind, half, tid))


def r5_profiles(date: str, outdir: Path, workers: int, mode: str, box=None):
    """The assumed mid-channel depth at every flowline sample (``bedrules.r5_profile`` along each NHD level path)."""
    from concurrent.futures import ProcessPoolExecutor

    import pandas as pd

    from nj_sfincs import bedrules as br

    S = pd.read_parquet(R5_DIR / "channel_samples.parquet", columns=["nid", "x", "y"])
    _, vaa = _nhd_tables()
    V = vaa.set_index("NHDPlusID")
    S["lp"], S["hs"], S["k"] = S.nid.map(V.LevelPathI), S.nid.map(V.HydroSeq), np.arange(len(S))
    T, H, W = product_grid(br.R2_RES, box)
    S = S[(S.x >= T.c) & (S.x < T.c + W * T.a) & (S.y > T.f + H * T.e) & (S.y <= T.f)].reset_index(drop=True)
    arr = np.c_[np.arange(len(S)), S.x.values, S.y.values]
    jobs = [(r, c, min(P_BLOCK, H - r), min(P_BLOCK, W - c), T, {"pdir": str(outdir), "samples": arr})
            for r in range(0, H, P_BLOCK) for c in range(0, W, P_BLOCK)]  # fmt: skip
    with ProcessPoolExecutor(workers) as ex:
        got = [v for part in ex.map(r5_sample_block, jobs) for v in part]
    S["measured"], S["kind"], S["half"], S["tidal"] = np.nan, 0, np.nan, False
    if got:
        i, d, kd, hf, td = (np.array(q) for q in zip(*got))
        S.loc[i, "measured"], S.loc[i, "kind"], S.loc[i, "half"], S.loc[i, "tidal"] = d, kd, hf, td
    S = S.sort_values(["lp", "hs", "k"], ascending=[True, True, False])  # from each path's mouth upstream
    nr = int(br.R5_SMOOTH_M / R5_STEP) | 1
    out = []
    for _, g in S.groupby("lp", sort=False):
        s = np.r_[0.0, np.cumsum(np.hypot(np.diff(g.x), np.diff(g.y)))]
        half = g.half.rolling(nr, center=True, min_periods=1).median().ffill().bfill().fillna(0.0).to_numpy()
        ax = br.r5_profile(s, g.measured.to_numpy(), g.tidal.to_numpy(), br.r5_floor_axis(2 * half, mode))
        out.append(pd.DataFrame(dict(s=s, half_sm=half, axis=ax), index=g.index))
    S = S.join(pd.concat(out)).sort_index()
    S.to_parquet(outdir / "r5_profile.parquet")
    log(f"[r5 {mode}] {date}: {int(S.tidal.sum()):,} tidal samples; measured {int((S.kind == 1).sum()):,} by soundings, "
        f"{int((S.kind == 2).sum()):,} by a real DEM bed")  # fmt: skip
    return S[["x", "y", "axis", "half_sm", "kind"]].to_numpy(np.float64)


def r5_slope_tidal(job, z):
    """The sloping R5's tidal part on one block: the bed it wants (NaN = says nothing). ``z`` = pass 1 with R4."""
    from nj_sfincs import bedrules as br

    r0, c0, h, w, _, src = job
    out = np.full((h, w), np.nan, np.float32)
    P = src["profile"]
    v = _r5_section_window(job, np.c_[np.arange(len(P)), P])
    if v is None:
        return out
    core = (v["r"] >= 0) & (v["r"] < h) & (v["c"] >= 0) & (v["c"] < w)
    r, c, G = v["r"][core], v["c"][core], v["G"][core]
    axis, half, kind, ml = G[:, 3], G[:, 4], G[:, 5], v["mllw"][core]
    zz = z[r, c]
    tgt = ml - axis * br.r5_shape(v["bank"][core] / np.maximum(half, 3.0))
    rng, dem_px = v["range_only"][core], ~v["sounding"][core] & ~v["range_only"][core]
    with np.errstate(invalid="ignore"):
        # a DEM water surface: at or above MLLW beside a survey; any DEM pixel where nothing is measured (lower-only: a deeper
        # one stays); a section whose DEM bed is real (kind 2) keeps its flats
        surface = dem_px & (((kind == 1) & (zz >= ml)) | (kind == 0))
        hit = v["tidal"][core] & (surface | rng) & (tgt < zz)
    out[r[hit], c[hit]] = tgt[hit]
    return out


def r5_block(job):
    """R5 on one block of pass 1: inside stream / canal polygons, an UNSURVEYED tidal bed still at or
    above MLLW goes to MLLW - 1.2 m; an unsurveyed non-tidal bed (R1, or R3's DEM-lower minimum, both DEM
    surfaces) goes down by the channel's depth (prep_r5). Lower-only; src 50 marks it ASSUMED."""
    import rasterio
    from rasterio.enums import Resampling
    from scipy.spatial import cKDTree

    from nj_sfincs import bedrules as br

    r0, c0, h, w, T0, src = job
    T = rasterio.Affine(T0.a, 0, T0.c + c0 * T0.a, 0, T0.e, T0.f + r0 * T0.e)
    p1 = Path(src["pdir"])
    z = _read_on(p1 / "pass1.tif", (h, w), T, Resampling.nearest)
    if (p1 / "r4_continuity.tif").exists():  # R5 tests the bed AFTER channel continuity
        z = np.where(np.isfinite(z), np.fmin(z, _read_on(p1 / "r4_continuity.tif", (h, w), T, Resampling.nearest)), z)
    stream = _polys_on(OUT / "masks/stream.gpkg", (h, w), T)
    act = np.isfinite(z) & stream
    if not act.any():
        return r0, c0, None, None, {}
    s1 = _read_on(p1 / "pass1_src.tif", (h, w), T, Resampling.nearest, nodata_out=0)
    tidal = _read_on(OUT / "datums/tidal_nj3r.tif", (h, w), T, Resampling.nearest, nodata_out=0) == 1
    mllw = _read_on(OUT / "datums/mllw_navd88_nj3r.tif", (h, w), T, Resampling.bilinear)
    mhhw = _read_on(OUT / "datums/mhhw_navd88_nj3r.tif", (h, w), T, Resampling.bilinear)
    tidal = br.r5_tidal(tidal, z, mhhw, TIDAL_TOL)  # per pixel, not the 25 m minimum (table QA 12-20)
    out = np.full((h, w), np.nan, np.float32)
    with np.errstate(invalid="ignore"):
        # unsurveyed only: a surveyed / charted bed (eHydro, BlueTopo, ENC) at or above MLLW is a
        # measurement, not a missing channel (12-20: 40 km2 of ENC 0-depth / drying areas were dug)
        t_hit = act & tidal & np.isfinite(mllw) & (z >= mllw) & ~np.isin(s1, (30, 31, 32))
    if src.get("profile") is None:
        out[t_hit] = mllw[t_hit] - R5_TIDAL_BELOW_MLLW
    else:
        out = r5_slope_tidal(job, z)
        t_hit = np.isfinite(out)
    # not a sounding (audit F1, 12-20): a DEM-lower pixel (33) is still a DEM water surface, not a bed
    n_hit = act & ~tidal & ~np.isin(s1, (30, 31, 32))
    nn = 0
    if n_hit.any():
        S = src["samples"]
        x0, y1 = T.c, T.f
        m = (S[:, 0] > x0 - 300) & (S[:, 0] < x0 + w * T.a + 300) & (S[:, 1] < y1 + 300) & (S[:, 1] > y1 + h * T.e - 300)
        if m.any():
            rr, cc = np.where(n_hit)
            dd, ii = cKDTree(S[m, :2]).query(np.c_[x0 + (cc + 0.5) * T.a, y1 + (rr + 0.5) * T.e], distance_upper_bound=300)
            ok = np.isfinite(dd)
            out[rr[ok], cc[ok]] = z[rr[ok], cc[ok]] - S[m, 2][ii[ok]]
            nn = int(ok.sum())
    ok = np.isfinite(out)
    if not ok.any():
        return r0, c0, None, None, {}
    who = np.where(t_hit & ok, 1, np.where(ok, 2, 0)).astype(np.uint8)  # 1 tidal, 2 non-tidal
    return r0, c0, out, who, {"r5": dict(tidal=int(t_hit.sum()), nontidal=nn)}


def build_r5(date: str, outdir: Path, workers: int, box=None, mode: str = "flat") -> None:
    import pandas as pd

    from nj_sfincs import bedrules as br

    if not (R5_DIR / "channel_samples.parquet").exists():
        prep_r5()
    S = pd.read_parquet(R5_DIR / "channel_samples.parquet", columns=["x", "y", "depth_m"]).to_numpy(np.float64)
    T, H, W = product_grid(br.R2_RES, box)
    prof = None if mode == "flat" else r5_profiles(date, outdir, workers, mode, box)
    tot = run_blocks(r5_block, {"pdir": str(outdir), "samples": S, "profile": prof}, T, H, W, "r5_sections", outdir, workers,
                     region_only=box is None)  # fmt: skip
    log(f"[r5] {date}: {tot}")


# ------------------------------------------------------------------------------------- R7 crossings
OSM_LINES = REPO / "logs/bed_sweep_2026-12-18/water/cache/osm_lines.gpkg"
R7_DIR = OUT / "r7"
R7_SPAN_MIN = 3.0  # m of the way over mapped water (the span proxy)
R7_RING_M = 15.0  # the channel beside a deck: within this distance of its footprint, in mapped water
R7_TOL = 0.3  # a deck pixel is "above the banks" when higher than the channel level + this
R7_NOT = ("no", "abandoned", "razed", "low_water_crossing", "aqueduct")


def _half_width(kind: str, lanes, width) -> float:
    try:
        if width and float(str(width).split()[0]) > 0:
            return float(str(width).split()[0]) / 2 + 1.0
    except ValueError:
        pass
    try:
        if lanes:
            return float(str(lanes).split(";")[0]) * 1.85 + 1.5
    except ValueError:
        pass
    return {"footway": 2.0, "path": 2.0, "cycleway": 2.0, "pedestrian": 2.0, "rail": 3.0, "pier": 3.0}.get(kind, 5.0)


def prep_r7() -> None:
    """Deck footprints: every OSM bridge / pier way, the part over mapped water (>= 3 m), buffered by its
    half-width (OSM width or lanes, else a default by kind); flat ends, so a deck never reaches past the
    water it spans."""
    import geopandas as gpd
    import pandas as pd
    import pyogrio
    import shapely

    R7_DIR.mkdir(parents=True, exist_ok=True)
    g = pyogrio.read_dataframe(OSM_LINES, columns=["osm_id", "name", "highway", "railway", "man_made", "other_tags"],
                               where="other_tags LIKE '%\"bridge\"=>%' OR man_made = 'pier'")  # fmt: skip
    ot = g.other_tags.fillna("")
    g["bridge"] = ot.str.extract(r'"bridge"=>"([^"]*)"')[0]
    g = g[~g.bridge.isin(R7_NOT) & ~g.railway.isin(["abandoned", "razed"])].copy()
    g["kind"] = np.where(g.man_made.eq("pier") & g.bridge.isna(), "pier",
                         np.where(g.railway.notna(), "rail", g.highway.fillna("other")))  # fmt: skip
    g["hw"] = [_half_width(k, la, wi) for k, la, wi in zip(g.kind, ot.str.extract(r'"lanes"=>"([^"]*)"')[0],
                                                           ot.str.extract(r'"width"=>"([^"]*)"')[0])]  # fmt: skip
    g = g.to_crs(EPSG)
    w = gpd.read_file(OUT / "masks/water_all.gpkg")
    tree = shapely.STRtree(w.geometry.values)
    rows = []
    for (_, r), geom in zip(g.iterrows(), g.geometry.values):
        idx = tree.query(geom, predicate="intersects")
        if not len(idx):
            continue
        part = shapely.intersection(geom, shapely.union_all(w.geometry.values[idx]))
        if part.is_empty or part.length < R7_SPAN_MIN:
            continue
        deck = shapely.buffer(part, r.hw, cap_style="flat")
        rows.append(dict(osm_id=r.osm_id, name=r["name"], kind=r.kind, hw=r.hw, span_m=part.length, geometry=deck))
    d = gpd.GeoDataFrame(pd.DataFrame(rows), crs=EPSG)
    d.to_parquet(R7_DIR / "decks.parquet", write_covering_bbox=True)
    log(f"[r7 prep] {len(g):,} OSM bridge / pier ways; {len(d):,} cross mapped water by >= {R7_SPAN_MIN:g} m "
        f"({d.kind.value_counts().head(6).to_dict()})")  # fmt: skip


def r7_block(job):
    """R7 on one block (+ halo) of pass 1: per deck, the channel level beside it = the 25th percentile of
    the bed within 15 m of the footprint, in mapped water; deck pixels above it + 0.3 m go to it."""
    import geopandas as gpd
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.features import rasterize

    r0, c0, h, w, T0, src = job
    hp = 40  # halo px (120 m): a deck's ring always lies inside the read window
    T = rasterio.Affine(T0.a, 0, T0.c + (c0 - hp) * T0.a, 0, T0.e, T0.f + (r0 - hp) * T0.e)
    H, W = h + 2 * hp, w + 2 * hp
    core = (T0.c + c0 * T0.a, T0.f + (r0 + h) * T0.e, T0.c + (c0 + w) * T0.a, T0.f + r0 * T0.e)
    d = gpd.read_parquet(R7_DIR / "decks.parquet", bbox=core)
    if not len(d):
        return r0, c0, None, None, {}
    p1 = Path(src["pdir"])
    z = _read_on(p1 / "pass1.tif", (H, W), T, Resampling.nearest)
    if src.get("final"):  # the channel beside the deck as R4 / R5 leave it, not the water surface they replace
        for f in ("r4_continuity.tif", "r5_sections.tif"):
            z = np.where(np.isfinite(z), np.fmin(z, _read_on(p1 / f, (H, W), T, Resampling.nearest)), z)
    water = _polys_on(OUT / "masks/water_all.gpkg", (H, W), T)
    out = np.full((H, W), np.nan, np.float32)
    n = 0
    for geom in d.geometry.values:
        deck = rasterize([(geom, 1)], out_shape=(H, W), transform=T, dtype="uint8").astype(bool)
        ring = rasterize([(geom.buffer(R7_RING_M), 1)], out_shape=(H, W), transform=T, dtype="uint8").astype(bool)
        ring &= ~deck & water & np.isfinite(z)
        if ring.sum() < 5 or not deck.any():
            continue
        lvl = float(np.percentile(z[ring], 25))
        with np.errstate(invalid="ignore"):
            hit = deck & np.isfinite(z) & (z > lvl + R7_TOL)
        out[hit] = np.fmin(out[hit], lvl)
        n += int(hit.any())
    out = out[hp:-hp, hp:-hp]
    ok = np.isfinite(out)
    if not ok.any():
        return r0, c0, None, None, {}
    return r0, c0, out, ok.astype(np.uint8), {"r7": dict(decks_lowered=n, px=int(ok.sum()))}


def build_r7(date: str, outdir: Path, workers: int, box=None, final: bool = False) -> None:
    from nj_sfincs import bedrules as br

    T, H, W = product_grid(br.R2_RES, box)
    tot = run_blocks(r7_block, {"pdir": str(outdir), "final": final}, T, H, W, "r7_crossings", outdir, workers, region_only=box is None)
    log(f"[r7] {date}: {tot}")


# ------------------------------------------------------------------------------------- R4 continuity
R4_TOL = 0.1  # m above the shallower anchor before a sample counts as a sill
R4_REACH_M = 60.0  # a channel pixel takes the target of the nearest profile sample within this


def r4_sample_block(job):
    """Thalweg (min within 7.5 m) and its source at the tidal channel samples inside one block of pass 1."""
    import rasterio
    from rasterio.enums import Resampling
    from scipy import ndimage

    r0, c0, h, w, T0, src = job
    T = rasterio.Affine(T0.a, 0, T0.c + c0 * T0.a, 0, T0.e, T0.f + r0 * T0.e)
    S = src["samples"]  # idx, x, y
    x0, y1 = T.c, T.f
    m = (S[:, 1] >= x0) & (S[:, 1] < x0 + w * T.a) & (S[:, 2] <= y1) & (S[:, 2] > y1 + h * T.e)
    if not m.any():
        return []
    p1 = Path(src["pdir"])
    z = _read_on(p1 / "pass1.tif", (h, w), T, Resampling.nearest)
    s1 = _read_on(p1 / "pass1_src.tif", (h, w), T, Resampling.nearest, nodata_out=0)
    zz = np.where(np.isfinite(z), z, np.inf)
    zmin = ndimage.minimum_filter(zz, size=5)
    # source of the minimum: the src where z equals the filtered min within the window
    sound = np.isin(s1, (30, 31, 32)) & np.isfinite(z)
    smin = ndimage.minimum_filter(np.where(sound, zz, np.inf), size=5)
    cc = ((S[m, 1] - x0) / T.a).astype(int)
    rr = ((S[m, 2] - y1) / T.e).astype(int)
    t = zmin[rr, cc]
    anchor = np.isfinite(smin[rr, cc]) & (smin[rr, cc] <= t + 1e-6)
    return list(zip(S[m, 0].astype(int), np.where(np.isfinite(t), t, np.nan), anchor))


def r4_paint_block(job):
    """Channel pixels (stream polygons, tidal) take the R4 target of the nearest sill sample (lower-only)."""
    import rasterio
    from rasterio.enums import Resampling
    from scipy.spatial import cKDTree

    r0, c0, h, w, T0, src = job
    T = rasterio.Affine(T0.a, 0, T0.c + c0 * T0.a, 0, T0.e, T0.f + r0 * T0.e)
    G = src["sills"]  # x, y, target
    x0, y1 = T.c, T.f
    pad = R4_REACH_M
    m = (G[:, 0] > x0 - pad) & (G[:, 0] < x0 + w * T.a + pad) & (G[:, 1] < y1 + pad) & (G[:, 1] > y1 + h * T.e - pad)
    if not m.any():
        return r0, c0, None, None, {}
    z = _read_on(Path(src["pdir"]) / "pass1.tif", (h, w), T, Resampling.nearest)
    stream = _polys_on(OUT / "masks/stream.gpkg", (h, w), T)
    tidal = _read_on(OUT / "datums/tidal_nj3r.tif", (h, w), T, Resampling.nearest, nodata_out=0) == 1
    act = stream & tidal & np.isfinite(z)
    if not act.any():
        return r0, c0, None, None, {}
    rr, cc = np.where(act)
    dd, ii = cKDTree(G[m, :2]).query(np.c_[x0 + (cc + 0.5) * T.a, y1 + (rr + 0.5) * T.e], distance_upper_bound=pad)
    ok = np.isfinite(dd)
    tgt = np.full(len(rr), np.nan)
    tgt[ok] = G[m, 2][ii[ok]]
    hit = ok & (z[rr, cc] > tgt)
    if not hit.any():
        return r0, c0, None, None, {}
    out = np.full((h, w), np.nan, np.float32)
    out[rr[hit], cc[hit]] = tgt[hit]
    return r0, c0, out, np.isfinite(out).astype(np.uint8), {"r4": dict(px=int(hit.sum()))}


def build_r4(date: str, outdir: Path, workers: int, box=None) -> None:
    """R4: along each tidal NHD level path inside stream / canal polygons, the thalweg between two
    surveyed / charted samples at most ``bedrules.R4_MAX_GAP_M`` apart that stands above BOTH is lowered
    to the shallower of the two."""
    from concurrent.futures import ProcessPoolExecutor

    import pandas as pd

    from nj_sfincs import bedrules as br

    if not (R5_DIR / "channel_samples.parquet").exists():
        prep_r5()
    S = pd.read_parquet(R5_DIR / "channel_samples.parquet")
    fl, vaa = _nhd_tables()
    V = vaa.set_index("NHDPlusID")
    S["lp"] = S.nid.map(V.LevelPathI.to_dict())
    S["hs"] = S.nid.map(V.HydroSeq.to_dict())
    S["k"] = np.arange(len(S))  # along-line order within a flowline (prep_r5 writes them in order)
    T, H, W = product_grid(br.R2_RES, box)
    x1, y0 = T.c + W * T.a, T.f + H * T.e
    S = S[(S.x >= T.c) & (S.x < x1) & (S.y > y0) & (S.y <= T.f)].reset_index(drop=True)
    arr = np.c_[np.arange(len(S)), S.x.values, S.y.values]
    jobs = [(r, c, min(P_BLOCK, H - r), min(P_BLOCK, W - c), T, {"pdir": str(outdir), "samples": arr})
            for r in range(0, H, P_BLOCK) for c in range(0, W, P_BLOCK)]  # fmt: skip
    with ProcessPoolExecutor(workers) as ex:
        got = [v for part in ex.map(r4_sample_block, jobs) for v in part]
    t = np.full(len(S), np.nan)
    anc = np.zeros(len(S), bool)
    for i, tv, a in got:
        t[i], anc[i] = tv, a
    S["t"], S["anchor"] = t, anc
    S = S[np.isfinite(S.t)]
    sills = []
    for _, g in S.sort_values(["lp", "hs", "k"], ascending=[True, False, True]).groupby("lp", sort=False):
        sel, tgt = br.r4_sills(g.t.values, g.anchor.values, g.x.values, g.y.values, R4_TOL)
        if len(sel):
            sills.append(np.c_[g.x.values[sel], g.y.values[sel], tgt])
    G = np.vstack(sills) if sills else np.zeros((0, 3))
    log(f"[r4] {date}: {len(S):,} tidal-channel samples with a bed, {int(S.anchor.sum()):,} surveyed / charted; "
        f"{len(G):,} sill samples between anchors")  # fmt: skip
    if not len(G):
        return
    tot = run_blocks(r4_paint_block, {"pdir": str(outdir), "sills": G}, T, H, W, "r4_continuity", outdir, workers,
                     region_only=box is None)  # fmt: skip
    log(f"[r4] {date}: {tot}")


def stage_products(args) -> None:
    from nj_sfincs import bedrules as br

    if not args.date:
        raise SystemExit("products needs --date")
    box = SMOKE_BOX if args.smoke else None
    tag = f"{args.date}{'_smoke' if args.smoke else ''}"
    outdir = OUT / "products" / tag
    only = set(args.only.split(",")) if args.only else {"r2", "r3e", "r3b", "r3n", "r3d", "r6", "pass1", "r4", "r5", "r7"}
    if "r3e" in only:
        build_r3_ehydro(args.date, outdir)
    if "r3b" in only:
        build_r3_bluetopo(args.date, outdir, args.workers, box)
    if "r3n" in only:
        build_r3_enc(outdir, args.workers, box)
    if "r3d" in only:
        build_r3_dem_lower(args.date, outdir, args.workers, box)
    if "r6" in only:
        build_r6_lakes(args.date, outdir, args.workers, box)
    if "r7prep" in only or ("pass1" in only and not (R7_DIR / "decks.parquet").exists()):
        prep_r7()
    if "pass1" in only:
        build_pass1(args.date, outdir, args.workers, box)
    if "r4" in only:
        build_r4(args.date, outdir, args.workers, box)
    if "r5" in only:
        build_r5(args.date, outdir, args.workers, box, args.r5_mode)
    if "r7" in only:
        build_r7(args.date, outdir, args.workers, box, final=args.r5_mode != "flat")
    if "r2" not in only:
        return
    srcs = source_vrts(br.lidar_sources(args.date), outdir / "vrt_r2")
    (outdir / "r2_sources.json").write_text(json.dumps(
        [{k: v for k, v in s.items() if k != "bounds"} | {"src_value": i + 1} for i, s in enumerate(srcs)], indent=1))
    T, H, W = product_grid(br.R2_RES, box)
    tot = run_blocks(r2_block, srcs, T, H, W, "r2_lidar", outdir, args.workers, region_only=not args.smoke)
    lines = [f"R2 {args.date}: {W} x {H} px at {br.R2_RES} m" + (" (smoke box)" if args.smoke else "")]
    for s in srcs:
        t = tot.get(s["name"], {})
        lines.append(f"  {s['name']:32s} {s['year']}  valid {t.get('valid', 0):>13,}  refused {t.get('refused', 0):>13,}"
                     f"  taken {t.get('taken', 0):>13,}")  # fmt: skip
    (outdir / "r2_report.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines), flush=True)


# ------------------------------------------------------------------------------------- S2: the 25 m beds
B25_SUB = 8  # 3.125 m sub-pixels per 25 m cell
B25_BLOCK = 500  # 25 m cells per block side


def bed25_block(job):
    """One block of the 25 m frame: compose EVERY product (bedrules.PAINT_ORDER) at 3.125 m, pool each
    25 m cell to its minimum and its mean, and the fraction of its pixels won by a water-bed source."""
    import warnings

    import rasterio

    from nj_sfincs import bedrules as br

    r0, c0, h, w, T25, pdir = job
    f = B25_SUB
    T = rasterio.Affine(T25.a / f, 0, T25.c + c0 * T25.a, 0, T25.e / f, T25.f + r0 * T25.e)
    z, src = compose_tile(T, (h * f, w * f), Path(pdir), br.PRODUCTS)
    zz = z.reshape(h, f, w, f)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        zmin = np.nanmin(zz, axis=(1, 3)).astype(np.float32)
        zmean = np.nanmean(zz, axis=(1, 3)).astype(np.float32)
    wet = np.isin(src, br.WATER_IDS).reshape(h, f, w, f).mean(axis=(1, 3)).astype(np.float32)
    return r0, c0, zmin, zmean, wet


def stage_bed25(args) -> None:
    """S2: the composed bed of one date at 25 m on the frame (min- and mean-pooled); with --date both,
    after both exist, also their per-cell minimum (the Step 1 gate bed)."""
    from concurrent.futures import ProcessPoolExecutor

    import rasterio
    from rasterio.windows import Window

    if args.date is None:
        raise SystemExit("bed25 needs --date 2012 | 2026 | lower")
    out = OUT / "bed25"
    out.mkdir(parents=True, exist_ok=True)
    T, H, W = frame_grid(RES25)
    if args.date == "lower":
        with rasterio.open(out / "bed25_min_2012.tif") as a, rasterio.open(out / "bed25_min_2026.tif") as b:
            low = np.fmin(a.read(1), b.read(1))
        write_tif(out / "bed25_min_lower.tif", low, T, np.nan,
                  "per-cell minimum of the 2012 and 2026 rule beds, each 25 m min-pooled from 3.125 m")  # fmt: skip
        log(f"[bed25] lower: {np.isfinite(low).mean():.1%} of the frame has a bed")
        return
    pdir = OUT / "products" / args.date
    jobs = [(r, c, min(B25_BLOCK, H - r), min(B25_BLOCK, W - c), T, str(pdir))
            for r in range(0, H, B25_BLOCK) for c in range(0, W, B25_BLOCK)]  # fmt: skip
    log(f"[bed25] {args.date}: {W} x {H} cells at 25 m from 3.125 m, {len(jobs)} blocks, {args.workers} workers")
    prof = dict(driver="GTiff", width=W, height=H, count=1, crs=f"EPSG:{EPSG}", transform=T, tiled=True,
                blockxsize=512, blockysize=512, compress="DEFLATE", dtype="float32", nodata=np.nan, predictor=3)  # fmt: skip
    names = [f"bed25_min_{args.date}", f"bed25_mean_{args.date}", f"bed25_wetsrc_{args.date}"]
    tmps = [out / f"{n}.partial.tif" for n in names]
    dss = [rasterio.open(t, "w", **prof) for t in tmps]
    try:
        with ProcessPoolExecutor(args.workers) as pool:
            for k, (r0, c0, *arrs) in enumerate(pool.map(bed25_block, jobs), 1):
                for ds, a in zip(dss, arrs):
                    ds.write(a, 1, window=Window(c0, r0, a.shape[1], a.shape[0]))
                if k % 25 == 0 or k == len(jobs):
                    log(f"[bed25] {args.date}: {k}/{len(jobs)} blocks")
    finally:
        for ds in dss:
            ds.close()
    for t, n in zip(tmps, names):
        t.replace(out / f"{n}.tif")
    log(f"[bed25] {args.date}: wrote {', '.join(names)}")


STAGES = {"masks": stage_masks, "base25": stage_base25, "datums": stage_datums, "products": stage_products,
          "bed25": stage_bed25}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stage", choices=sorted(STAGES))
    ap.add_argument("--date", choices=("2012", "2026", "lower"), help="lower: bed25 only (min of both)")
    ap.add_argument("--only", help="products: comma list of r2,r3e,r3b,r3n,r3d,r6,r7prep,pass1,r4,r5,r7 (default all built so far)")
    ap.add_argument("--r5-mode", choices=("flat", "slope", "slope_width"), default="flat",
                    help="tidal rivers without a survey: bedrules.R5_MODES (the sloping ones are under test, 12-22)")  # fmt: skip
    ap.add_argument("--smoke", action="store_true", help="products on the Raritan / Sayreville smoke box only")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    meta = OUT / "stage_log.jsonl"
    t0 = time.time()
    STAGES[args.stage](args)
    with meta.open("a") as fh:
        fh.write(json.dumps({"stage": args.stage, "date": args.date, "s": round(time.time() - t0),
                             "at": time.strftime("%Y-%m-%dT%H:%M:%S")}) + "\n")  # fmt: skip


if __name__ == "__main__":
    main()
