#!/usr/bin/env python
"""ehydro_fill_v4: survey-based, LOWER-ONLY fix for the federal-channel sills the bed audit found (2026-11-05).

User decision 11-05: a survey-based channel fix goes INTO v1.1c wherever a survey exists. Input = the HIGH rows of
logs/bed_audit_2026-11-05/out/v1_1b/channel_depth.csv (12 tide-choking sills in 10 channel areas; the IW_10_174
crossing is left to nbi_open_v4).

Per channel area, candidate eHydro surveys = every survey of that area in the eHydro service (surveys_box.geojson,
queried 2026-11-05). For each sill, the surveys are tried EARLIEST FIRST (closest to Oct 2012: the 2012 bed's rule;
none of these channels was deepened after 2012) and the first whose gridded surface reaches the sill point is taken.
Most sills sit where soundings stop under a bridge; the 100 m distance cap of the 10-30 latest-eHydro build bridges
that from the soundings either side.

Conversion and gridding mirror logs/modern_bed_2026-10-30/ehydro/build_ehydro_latest.py exactly (its functions are
imported): CENAN thinned XYZ = elevation (ft), CENAP gdb SurveyPoint.Z_use = +depth (ft), median sign check; the
XML's plane honoured (MLLW -> NAVD88 from the local VDatum grids, nearest VDatum point / CO-OPS station outside them,
refused beyond 20 km); 5 m lattice in EPSG:32618, linear (Delaunay) interpolation, masked to the survey's own
Bathymetry_Vector coverage, cells > 100 m from a sounding left empty, water only (z < -1 m).

Painted (overlay value = the survey surface) only where ALL hold:
  * the survey surface is > 0.25 m below the v1.1 bed (stand-in: _subgrid_v1_1 + deck_fix_v4b as a min) — a fill,
    not survey noise (CENAP bins are shoal-biased by design);
  * no survey tier already in the 2012 recipe has data there (those are already the survey nearest Sandy);
  * the pixel is inside the chosen survey's coverage and within 100 m of a sounding.
Apply as `ehydro_fill_v4:min` (lower-only): the bed can only deepen, and never below the survey.

    python -I build_ehydro_fill.py            # select, download, build, write tiles + VRT + table
Outputs: data/elevation_v4/ehydro/ehydro_fill_v4/<sid>.tif, data/elevation_v4/ehydro/ehydro_fill_v4.vrt,
         chosen.csv, build.log beside this script. Raw zips: /scratch/tpj8/nj_bight_sfincs_data/ehydro_missing_2026-11-05/.
"""
from __future__ import annotations

import csv
import json
import os
import re
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = Path("/cache/home/tpj8/nj_bight_sfincs")
sys.path.insert(0, str(REPO / "logs/modern_bed_2026-10-30/ehydro"))
sys.path.insert(0, str(REPO / "logs/decks_2026-11-04"))

import build_ehydro_latest as B  # noqa: E402  (anchors, xml_info, MAX_FILL_M, RES, WATER_MAX)
import ehydro_lib as L  # noqa: E402
import numpy as np  # noqa: E402
import pyogrio  # noqa: E402
import rasterio  # noqa: E402
import shapely  # noqa: E402
from common import Bed  # noqa: E402
from rasterio.features import geometry_mask  # noqa: E402
from rasterio.transform import from_origin  # noqa: E402
from rasterio.warp import Resampling, reproject  # noqa: E402
from scipy.interpolate import griddata  # noqa: E402
from scipy.spatial import cKDTree  # noqa: E402

RAW = Path("/scratch/tpj8/nj_bight_sfincs_data/ehydro_missing_2026-11-05")
D = REPO / "data"
OUT_DIR = D / "elevation_v4/ehydro/ehydro_fill_v4"
VRT = D / "elevation_v4/ehydro/ehydro_fill_v4.vrt"
AUDIT = REPO / "logs/bed_audit_2026-11-05/out/v1_1b/channel_depth.csv"
BED_V11 = REPO / "experiments/v4_refreeze_swz/_subgrid_v1_1/subgrid/dep_subgrid_merged.tif"
DECK_V4B = D / "elevation_v4/deck_fix/deck_fix_v4b.vrt"
#: survey tiers already in the 2012 recipe (the check's REF_2012 eHydro entries)
TIERS_2012 = [
    D / "elevation_v4/ehydro/ehydro_passaic_v4.tif",
    D / "elevation_v4/ehydro/ehydro_hackensack_v4.tif",
    D / "elevation_v3/ehydro_south_v3.tif",
    D / "elevation_v1_5/ehydro_raritan_ak.tif",
    D / "elevation/ehydro_nj.tif",
    D / "elevation/ehydro_south.tif",
    D / "elevation/shrewsbury_ehydro_2015.tif",
    D / "elevation_v4/ehydro/ehydro_harbour_v4.tif",
    D / "elevation_v4/ehydro/ehydro_refreeze_cenan_v4.tif",
]
SKIP_IDS = ("IW_10_174",)  # nbi_open_v4's (the ACE / rail crossing)
CAP_M = 100.0
TOL_M = 0.25
REACH_M = 5.0  # the gridded surface must exist at the sill cell itself (+- one 5 m cell)
GAP_M = 60.0  # the survey surface may continue across coverage gaps this wide INSIDE the NCF channel (bridges)
NCF = Path("/scratch/tpj8/nj_bight_sfincs_data/audit/channel_depth/raw/layer2_0.geojson")  # NCF ChannelReach
RES = B.RES
NODATA = np.float32(-9999.0)


def log(*a):
    print(*a, flush=True)


def high_rows():
    rows = []
    for r in csv.DictReader(open(AUDIT)):
        if r["severity"] != "high" or any(s in r["id"] for s in SKIP_IDS):
            continue
        m = re.match(r"(CEN[A-Z]{2}_[A-Z]{2}_\d{2}_[A-Z0-9]{3})_\d+:sill:(\d+):(\d+)", r["id"])
        rows.append(dict(id=r["id"], area=m.group(1), x=float(m.group(2)), y=float(m.group(3)),
                         lon=float(r["lon"]), lat=float(r["lat"]), crest=r["note"][:120]))
    return rows


def fetch(url):
    RAW.mkdir(parents=True, exist_ok=True)
    zp = RAW / url.rsplit("/", 1)[1]
    if not zp.exists() or zp.stat().st_size == 0:
        tmp = zp.with_suffix(".part")
        with urllib.request.urlopen(url, timeout=300) as r, open(tmp, "wb") as f:
            while True:
                b = r.read(1 << 20)
                if not b:
                    break
                f.write(b)
        os.replace(tmp, zp)
    return zp


def convert(zp, district, grids, anc):
    """Soundings (x, y UTM, z NAVD88 m), coverage (UTM), info — build_ehydro_latest.py pass 1, verbatim logic."""
    info = {}
    with tempfile.TemporaryDirectory() as tmp:
        x, y, zr, crs, how = L.read_soundings(zp, district, tmp)
    vd, box = B.xml_info(zp)
    lon, lat, xm, ym = L.to_ll_utm(x, y, crs)
    cover = pyogrio.read_dataframe(L.gdb_path(zp), layer="Bathymetry_Vector", columns=[]).to_crs(L.UTM)
    sign = 1.0 if district == "CENAN" else -1.0
    med = float(np.median(zr))
    if sign * med > 0:
        raise ValueError(f"median {med:+.2f} ft against the {district} sign")
    b = cover.total_bounds
    inb = (xm > b[0] - 50) & (xm < b[2] + 50) & (ym > b[1] - 50) & (ym < b[3] + 50)
    if inb.mean() < 0.9:
        raise ValueError(f"only {inb.mean():.0%} of soundings on coverage")
    if vd.upper().startswith("NAVD"):
        off, plane = np.zeros(len(zr)), "NAVD88 as stated"
    elif not vd.upper().startswith("MLLW"):
        raise ValueError(f"unknown plane {vd!r}")
    else:
        off, _ = L.mllw_navd88(grids, lon, lat)
        bad = ~np.isfinite(off)
        plane = "VDatum"
        info["vdatum_frac"] = round(float((~bad).mean()), 3)
        if bad.any():
            pool_ll = np.array([(q[0], q[1]) for q in anc])
            pool_v = np.array([q[2] for q in anc])
            _, _, ax, ay = L.to_ll_utm(pool_ll[:, 0], pool_ll[:, 1], "EPSG:4326")
            px, py, pv = np.r_[xm[~bad], ax], np.r_[ym[~bad], ay], np.r_[off[~bad], pool_v]
            dd, ii = cKDTree(np.c_[px, py]).query(np.c_[xm[bad], ym[bad]])
            off[bad] = pv[ii]
            plane = "VDatum+nearest" if (~bad).any() else "nearest CO-OPS"
            info["fill_max_km"] = round(float(dd.max()) / 1000, 2)
            if dd.max() > B.MAX_FILL_M:
                raise ValueError(f"no plane: nearest VDatum/CO-OPS {dd.max()/1000:.1f} km away")
        info["off_min"], info["off_max"] = round(float(off.min()), 3), round(float(off.max()), 3)
    z = sign * zr * L.FT + off
    info.update(crs=str(crs), how=how, vd=vd, plane=plane, n=len(z), z_p50=round(float(np.median(z)), 2))
    return xm, ym, z, cover, info, off


def grid_survey(xm, ym, z, cover, ncf, off):
    """5 m lattice on the global 5 m grid over the coverage; build_ehydro_latest.py pass 2 logic."""
    b = cover.total_bounds
    x0 = np.floor(b[0] / RES) * RES
    y1 = np.ceil(b[3] / RES) * RES
    nx = int(np.ceil((b[2] - x0) / RES)) + 1
    ny = int(np.ceil((y1 - b[1]) / RES)) + 1
    tr = from_origin(x0, y1, RES, RES)
    cov = shapely.union_all(shapely.make_valid(cover.geometry.values))
    # coverage + the federal channel outline within GAP_M of it (the channel continues under a bridge)
    near = ncf[ncf.intersects(cov.buffer(GAP_M))]
    ext = shapely.intersection(shapely.union_all(near.geometry.values), cov.buffer(GAP_M)) if len(near) else cov
    geoms = [shapely.union(cov, ext)]
    inside = geometry_mask(geoms, out_shape=(ny, nx), transform=tr, invert=True)
    rr, cc = np.where(inside)
    gx, gy = x0 + (cc + 0.5) * RES, y1 - (rr + 0.5) * RES
    dn, ii = cKDTree(np.c_[xm, ym]).query(np.c_[gx, gy], k=1)
    keep = dn <= CAP_M
    rr, cc, gx, gy, ii = rr[keep], cc[keep], gx[keep], gy[keep], ii[keep]
    ox, oy = xm.mean(), ym.mean()
    g = griddata((xm - ox, ym - oy), z, (gx - ox, gy - oy), method="linear").astype("float32")
    arr = np.full((ny, nx), np.nan, "float32")
    arr[rr, cc] = g
    # water only (the house clip, z < -1 m). Tried 11-05: also keeping z < local MLLW + 0.5 m did NOT open the
    # Woodbridge Ck crest and only added 151 land->water px at Coney Island Ck, so the house rule stands.
    arr[~(arr < B.WATER_MAX)] = np.nan
    _ = (off, ii)  # kept for the record of that test
    return arr, tr


def at(arr, tr, x, y, r=REACH_M):
    """min of the grid within r of (x, y), NaN if none."""
    c0, r0 = ~tr * (x - r, y + r)
    c1, r1 = ~tr * (x + r, y - r)
    c0, r0 = max(int(np.floor(c0)), 0), max(int(np.floor(r0)), 0)
    c1, r1 = min(int(np.ceil(c1)) + 1, arr.shape[1]), min(int(np.ceil(r1)) + 1, arr.shape[0])
    w = arr[r0:r1, c0:c1]
    return float(np.nanmin(w)) if w.size and np.isfinite(w).any() else np.nan


def warp_window(path, shape, tr):
    """The raster at `path` (any CRS, north-up) on the target 5 m grid, reading only the window it needs."""
    from rasterio.warp import transform_bounds
    from rasterio.windows import from_bounds

    dst = np.full(shape, np.nan, "float32")
    b = rasterio.transform.array_bounds(shape[0], shape[1], tr)  # (south, west, north, east)
    with rasterio.open(path) as s:
        bb = transform_bounds("EPSG:32618", s.crs, b[1], b[0], b[3], b[2], densify_pts=21)
        w = from_bounds(*bb, transform=s.transform).round_offsets().round_lengths()
        w = w.intersection(rasterio.windows.Window(0, 0, s.width, s.height)) if True else w
        if w.width <= 0 or w.height <= 0:
            return dst
        a = s.read(1, window=w, masked=True).filled(np.nan).astype("float32")
        reproject(a, dst, src_transform=s.window_transform(w), src_crs=s.crs, dst_transform=tr,
                  dst_crs="EPSG:32618", resampling=Resampling.nearest, src_nodata=np.nan, dst_nodata=np.nan)
    return dst


def window(arr, tr, x, y, r):
    """A sub-array of `arr` within r of (x, y) and its transform, or (None, None)."""
    c0, r0 = ~tr * (x - r, y + r)
    c1, r1 = ~tr * (x + r, y - r)
    c0, r0 = max(int(np.floor(c0)), 0), max(int(np.floor(r0)), 0)
    c1, r1 = min(int(np.ceil(c1)) + 1, arr.shape[1]), min(int(np.ceil(r1)) + 1, arr.shape[0])
    if c1 <= c0 or r1 <= r0:
        return None, None
    return arr[r0:r1, c0:c1], tr * rasterio.Affine.translation(c0, r0)


def tier_mask(shape, tr):
    """True where any 2012-recipe survey tier has data."""
    m = np.zeros(shape, bool)
    for t in TIERS_2012:
        try:
            m |= np.isfinite(warp_window(t, shape, tr))
        except rasterio.errors.WindowError:
            pass
    return m


def bed_on(shape, tr, bed, deck):
    rr, cc = np.indices(shape)
    xs, ys = rasterio.transform.xy(tr, rr.ravel(), cc.ravel())
    z = bed.sample(np.asarray(xs), np.asarray(ys)).astype("float32").reshape(shape)
    try:
        dk = warp_window(deck, shape, tr)
    except rasterio.errors.WindowError:
        return z
    return np.where(np.isfinite(dk), np.fmin(z, dk), z)


def main():
    t0 = time.time()
    rows = high_rows()
    log(f"{len(rows)} high sills (excluding {SKIP_IDS}) in {len({r['area'] for r in rows})} channel areas")
    cands = json.load(open(HERE / "candidates_areas.json"))  # (area, date_ms, sid, url), from surveys_box.geojson
    grids, anc = L.load_grids(), B.anchors()
    bed = Bed(BED_V11)
    import geopandas as gpd
    ncf = gpd.read_file(NCF).to_crs(32618)
    ncf["geometry"] = shapely.make_valid(ncf.geometry.values)
    box = gpd.read_file(HERE / "surveys_box.geojson").to_crs(32618)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    cache, chosen, notes = {}, {}, []
    for r in rows:
        area_c = sorted([c for c in cands if c[0] == r["area"]], key=lambda c: c[1] or 0)
        # fallback: surveys of OTHER channel areas whose footprint is within 25 m of the sill, earliest first
        d = box.geometry.distance(shapely.Point(r["x"], r["y"]))
        oth = box[(d <= 25) & (box.channelareaidfk != r["area"])].sort_values("surveydatestart")
        area_c += [(o.channelareaidfk, o.surveydatestart, o.surveyjobidpk, o.sourcedatalocation) for o in oth.itertuples()]
        pick = None
        for area, dms, sid, url in area_c:
            if sid not in cache:
                try:
                    zp = fetch(url)
                    district = url.split("/")[-2]
                    xm, ym, z, cover, info, off = convert(zp, district, grids, anc)
                    if np.min(np.hypot(xm - r["x"], ym - r["y"])) > 2 * CAP_M:
                        cache[sid] = ("far", None)
                        continue
                    arr, tr = grid_survey(xm, ym, z, cover, ncf, off)
                    cache[sid] = ("ok", dict(arr=arr, tr=tr, info=info, district=district, url=url))
                except Exception as e:  # noqa: BLE001 — a bad survey is logged and skipped
                    cache[sid] = ("skip", f"{type(e).__name__}: {e}"[:160])
                    log("   SKIP", sid, cache[sid][1])
                    continue
            st, d = cache[sid]
            if st != "ok":
                continue
            # accept the earliest survey that would actually PAINT within one cell of the sill: deeper than the bed
            # by > TOL_M and outside every 2012-recipe survey tier (a survey that merely ends at the sill does not)
            wa, wt = window(d["arr"], d["tr"], r["x"], r["y"], 3 * REACH_M)
            if wa is None or not np.isfinite(wa).any():
                continue
            wb = bed_on(wa.shape, wt, bed, DECK_V4B)
            ok = np.isfinite(wa) & np.isfinite(wb) & (wa < wb - TOL_M) & ~tier_mask(wa.shape, wt)
            if ok.any():
                pick = (sid, float(np.nanmin(np.where(ok, wa, np.nan))), float(np.nanmax(np.where(ok, wb, np.nan))))
                break
        if pick is None:
            notes.append(dict(r, sid="", survey_z="", bed_z="", status="NO SURVEY reaches the sill -> 1.2 list"))
            log(f"  {r['id'][:44]:44s} no survey reaches it")
            continue
        sid, zs, zb = pick
        chosen.setdefault(sid, []).append(r["id"])
        notes.append(dict(r, sid=sid, survey_z=round(zs, 2), bed_z=round(zb, 2), status="survey paints at the sill"))
        log(f"  {r['id'][:44]:44s} <- {sid}  survey {zs:+.2f} vs bed {zb:+.2f} m")

    # paint: earliest-dated surveys last so they win any overlap in the VRT
    tiles, stats = [], []
    for sid in sorted(chosen, key=lambda s: re.search(r"_(\d{8})", s).group(1), reverse=True):
        d = cache[sid][1]
        arr, tr = d["arr"], d["tr"]
        zb = bed_on(arr.shape, tr, bed, DECK_V4B)
        have = tier_mask(arr.shape, tr)
        paint = np.isfinite(arr) & np.isfinite(zb) & (arr < zb - TOL_M) & ~have
        out = np.where(paint, arr, NODATA).astype("float32")
        p = OUT_DIR / f"{sid}.tif"
        tmp = p.with_suffix(".tmp.tif")
        with rasterio.open(tmp, "w", driver="GTiff", height=out.shape[0], width=out.shape[1], count=1,
                           dtype="float32", crs="EPSG:32618", transform=tr, nodata=float(NODATA),
                           compress="deflate", tiled=True) as w:
            w.write(out, 1)
            w.update_tags(source=d["url"], plane=d["info"]["plane"], built="2026-11-05",
                          rule=f"survey < bed - {TOL_M} m, outside 2012 survey tiers, cap {CAP_M} m, z < {B.WATER_MAX}")
        os.replace(tmp, p)
        tiles.append(p)
        dz = (zb - arr)[paint]
        stats.append(dict(sid=sid, sills=" ".join(chosen[sid]), district=d["district"], **d["info"],
                          painted_px=int(paint.sum()), painted_km2=round(paint.sum() * RES * RES / 1e6, 4),
                          deepen_p50=round(float(np.median(dz)), 2) if dz.size else "",
                          deepen_max=round(float(dz.max()), 2) if dz.size else "",
                          skipped_in_2012_tier=int((np.isfinite(arr) & have).sum()),
                          deepen_gt3m_px=int((dz > 3).sum()),
                          land_to_water_px=int((paint & (zb > 0.9)).sum())))
        log(f"  tile {sid}: {paint.sum()} px painted, deepen p50 {stats[-1]['deepen_p50']} max {stats[-1]['deepen_max']} m, "
            f"plane {d['info']['plane']}")
    import subprocess

    tmpv = str(VRT) + ".tmp.vrt"
    gbv = Path(sys.executable).parent / "gdalbuildvrt"
    subprocess.run([str(gbv), "-q", "-srcnodata", str(NODATA), "-vrtnodata", str(NODATA), tmpv,
                    *[str(t) for t in tiles]], check=True)
    os.replace(tmpv, VRT)
    with open(HERE / "chosen.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(notes[0].keys()))
        w.writeheader()
        w.writerows(notes)
    keys = sorted({k for s in stats for k in s})
    with open(HERE / "tiles.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(stats)
    log(f"wrote {len(tiles)} tiles + {VRT.name} in {time.time()-t0:.0f}s")


if __name__ == "__main__":
    raise SystemExit(main())
