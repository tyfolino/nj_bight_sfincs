#!/usr/bin/env python
"""The 166 latest eHydro condition surveys -> one 5 m "latest channels" bed overlay.

    python -I build_ehydro_latest.py [--cap-m 100] [--only SUBSTR] [--no-write]

METHOD (house chain of scripts/download_ehydro_v4.py + build_ehydro_south.py):
  soundings -> UTM18N, MLLW ft -> NAVD88 m by a spatially varying field, Delaunay-linear onto
  5 m, masked to the survey's Bathymetry_Vector polygons, newest painted last, then the
  water-only clip (z < -1 m) on the merged result.
DIFFERENCES FROM THE OLD TIERS, each forced by these files (inventory.py):
  * CRS read per survey from the gdb: 28 CENAN are EPSG:2263, 11 CENAP 2235, 5 CENAP 2272;
    the old hard-wired 3424 is right for only 122 of 166.
  * MLLW field from the LOCAL VDatum grids (mllw.gtx - tss.gtx, the grids and priority rule
    of build_normal_surface_v4.py) instead of the web API; check_datum.txt: within 2 mm of 23
    cached web-API files, within 2 cm of 15 CO-OPS stations. No CO-OPS-by-latitude needed.
  * The XML's plane is honoured: NJ_22_SBM says NAVD88, no MLLW offset there.
  * The old sign refusal (CENAP > 5 % negative) would reject surveys with bank points, so
    the check is on the MEDIAN, and the sign is cross-checked with the DAT in inventory.csv.
  * A distance cap: a 5 m cell more than cap_m from a sounding stays NoData, so a long Delaunay
    triangle inside a coverage polygon cannot span a gap.
Nothing is extracted to disk except a temp XYZ per survey ($TMPDIR, deleted at once).
"""
import argparse
import os
import re
import sys
import tempfile
import time
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pyogrio  # noqa: E402
import rasterio  # noqa: E402
import shapely  # noqa: E402
from rasterio.features import geometry_mask  # noqa: E402
from rasterio.transform import from_origin  # noqa: E402
from scipy.interpolate import griddata  # noqa: E402
from scipy.spatial import cKDTree  # noqa: E402

import ehydro_lib as L  # noqa: E402

DERIVED = L.RAW.parent.parent / "derived"
DST = DERIVED / "ehydro_latest_2026.tif"
DST_SRC = DERIVED / "ehydro_latest_2026_source.tif"
BED = (
    L.REPO
    / "experiments/v4_refreeze/_subgrid_refreeze_lakes_min_nobuildings_creeks_cohansey"
    / "subgrid/dep_subgrid_merged.tif"
)
RES = 5.0
WATER_MAX = -1.0
NODATA = -9999.0
N_SAMPLE = 5000
OUTLIER_M = 1.5
MAX_FILL_M = 20000.0
RNG = np.random.default_rng(20261030)
# CO-OPS stations with both MLLW and NAVD88 published, for soundings VDatum does not reach
STATION_DIR = L.bns.DL


def anchors():
    import json

    rows = []
    for f in sorted((STATION_DIR / "coops_datums").glob("*.json")):
        try:
            v = {
                x["name"]: x["value"]
                for x in json.loads(f.read_text()).get("datums") or []
            }
            st = json.loads((STATION_DIR / "coops_stations" / f.name).read_text())
            st = st["stations"][0]
        except Exception:
            continue
        if "MLLW" in v and "NAVD88" in v:
            rows.append((float(st["lng"]), float(st["lat"]), v["MLLW"] - v["NAVD88"], f.stem))
    return rows


def xml_info(zp):
    z = zipfile.ZipFile(zp)
    xs = [n for n in z.namelist() if "/" not in n and n.lower().endswith(".xml")]
    t = z.read(xs[0]).decode(errors="replace") if xs else ""
    m = re.search(r"<VerticalDatum>(.*?)<|Vertical Reference Datum:\s*(.*)", t)
    vd = next((g.strip() for g in m.groups() if g), "") if m else ""
    box = None
    b = [
        re.search(rf"{k} Longitude:\s*([-+0-9.]+)|{k} Latitude:\s*([-+0-9.]+)", t)
        for k in ("West", "East", "South", "North")
    ]
    if all(b):
        box = [float(next(g for g in x.groups() if g)) for x in b]
    return vd, box


def sample_bed(bed, xs, ys):
    """rasterio.sample through the bed's rotated affine. NaN = no bed / outside."""
    r, c = rasterio.transform.rowcol(bed.transform, xs, ys)
    order = np.lexsort((np.asarray(c) // 512, np.asarray(r) // 512))
    out = np.full(len(xs), np.nan)
    vals = np.fromiter(
        (v[0] for v in bed.sample(zip(np.asarray(xs)[order], np.asarray(ys)[order]))),
        float,
        count=len(xs),
    )
    out[order] = vals
    return out


def atomic_tif(path, arr, tr, nodata, dtype, tags):
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tif")
    os.close(fd)
    prof = dict(
        driver="GTiff",
        height=arr.shape[0],
        width=arr.shape[1],
        count=1,
        dtype=dtype,
        crs="EPSG:32618",
        transform=tr,
        nodata=nodata,
        compress="DEFLATE",
        tiled=True,
        blockxsize=512,
        blockysize=512,
        BIGTIFF="IF_SAFER",
    )
    if dtype == "float32":
        prof["predictor"] = 3
    with rasterio.open(tmp, "w", **prof) as ds:
        ds.write(arr, 1)
        ds.update_tags(**tags)
    os.chmod(tmp, 0o644)
    os.replace(tmp, path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cap-m", type=float, default=100.0)
    ap.add_argument("--only", default=None)
    ap.add_argument("--no-write", action="store_true")
    a = ap.parse_args()
    t0 = time.time()
    grids = L.load_grids()
    anc = anchors()
    print("CO-OPS anchors", len(anc), flush=True)

    # ── pass 1: every survey to (x, y, z NAVD88), coverage polygons ──────────────────
    surveys, rows = [], []
    for name, district in L.survey_list():
        if a.only and not re.search(a.only, name):
            continue
        zp = L.RAW / name
        m = re.search(r"_(\d{8})", name)
        r = dict(zip=name, district=district, date=m.group(1) if m else "")
        sid = re.sub(r"^CEN[A-Z]{2}_DIS_", "", name).rsplit(".", 1)[0]
        r["sid"] = sid
        try:
            with tempfile.TemporaryDirectory() as tmp:
                x, y, zr, crs, how = L.read_soundings(zp, district, tmp)
            vd, box = xml_info(zp)
            lon, lat, xm, ym = L.to_ll_utm(x, y, crs)
            cover = pyogrio.read_dataframe(
                L.gdb_path(zp), layer="Bathymetry_Vector", columns=[]
            )
            cov_crs = cover.crs
            cover = cover.to_crs(L.UTM)
            r.update(crs=str(crs), how=how, vd=vd, n=len(zr))
            r["bv_crs"] = str(cov_crs)
            # sign: CENAN XYZ = elevation, CENAP Z_use = +depth
            sign = 1.0 if district == "CENAN" else -1.0
            med = float(np.median(zr))
            r["raw_p50_ft"] = round(med, 2)
            r["raw_neg_frac"] = round(float((zr < 0).mean()), 3)
            if sign * med > 0:
                raise ValueError(f"median {med:+.2f} ft against the {district} sign")
            # the CRS is right if the soundings fall on their own coverage
            b = cover.total_bounds
            inb = (xm > b[0] - 50) & (xm < b[2] + 50) & (ym > b[1] - 50) & (ym < b[3] + 50)
            r["in_bv_bounds"] = round(float(inb.mean()), 3)
            if inb.mean() < 0.9:
                raise ValueError(f"only {inb.mean():.0%} of soundings on coverage")
            if box is not None:
                inx = (
                    (lon > box[0] - 0.01)
                    & (lon < box[1] + 0.01)
                    & (lat > box[2] - 0.01)
                    & (lat < box[3] + 0.01)
                )
                r["in_xml_box"] = round(float(inx.mean()), 3)
            # plane
            if vd.upper().startswith("NAVD"):
                off = np.zeros(len(zr))
                r["plane"] = "NAVD88 as stated"
            elif not vd.upper().startswith("MLLW"):
                raise ValueError(f"unknown plane {vd!r}")
            else:
                off, s = L.mllw_navd88(grids, lon, lat)
                bad = ~np.isfinite(off)
                r["vdatum_frac"] = round(float((~bad).mean()), 3)
                r["plane"] = "VDatum"
                if bad.any():
                    # nearest of: this survey's own VDatum points, CO-OPS stations
                    pool_ll = np.array([(q[0], q[1]) for q in anc])
                    pool_v = np.array([q[2] for q in anc])
                    _, _, ax, ay = L.to_ll_utm(pool_ll[:, 0], pool_ll[:, 1], "EPSG:4326")
                    px = np.r_[xm[~bad], ax]
                    py = np.r_[ym[~bad], ay]
                    pv = np.r_[off[~bad], pool_v]
                    dd, ii = cKDTree(np.c_[px, py]).query(np.c_[xm[bad], ym[bad]])
                    off[bad] = pv[ii]
                    r["plane"] = "VDatum+nearest" if (~bad).any() else "nearest CO-OPS"
                    r["fill_max_km"] = round(float(dd.max()) / 1000, 2)
                    if dd.max() > MAX_FILL_M:
                        # JI_01_INL: no VDatum grid held here reaches Jones Inlet and the
                        # nearest station is across Long Island; no defensible plane
                        raise ValueError(
                            f"no plane: nearest VDatum/CO-OPS {dd.max()/1000:.1f} km away"
                        )
                r["off_min"] = round(float(off.min()), 3)
                r["off_max"] = round(float(off.max()), 3)
            z = sign * zr * L.FT + off
            r["z_p01"] = round(float(np.percentile(z, 1)), 2)
            r["z_p50"] = round(float(np.median(z)), 2)
            r["z_p99"] = round(float(np.percentile(z, 99)), 2)
            surveys.append(dict(r=r, xm=xm, ym=ym, z=z, cover=cover))
        except Exception as e:
            r["skip"] = f"{type(e).__name__}: {e}"[:200]
            print("  SKIP", name, r["skip"], flush=True)
        rows.append(r)
    print(f"pass 1 done, {len(surveys)} usable, {time.time()-t0:.0f}s", flush=True)
    if not surveys:
        raise SystemExit("nothing usable")

    # newest painted LAST (date, then name)
    surveys.sort(key=lambda s: (s["r"]["date"], s["r"]["sid"]))

    # ── canvas ───────────────────────────────────────────────────────────────────────
    bs = np.array([s["cover"].total_bounds for s in surveys])
    x0 = np.floor(bs[:, 0].min() / RES) * RES - RES
    y1 = np.ceil(bs[:, 3].max() / RES) * RES + RES
    nx = int(np.ceil((bs[:, 2].max() - x0) / RES)) + 1
    ny = int(np.ceil((y1 - bs[:, 1].min()) / RES)) + 1
    print(f"canvas {ny} x {nx} = {ny*nx*5/1e9:.1f} GB", flush=True)
    grid = np.full((ny, nx), np.nan, "float32")
    who = np.zeros((ny, nx), "uint8")
    tr = from_origin(x0, y1, RES, RES)

    bed = rasterio.open(BED)
    print("bed", bed.crs, bed.transform, "nodata", bed.nodata, flush=True)

    # affine self-check: the bed carries these tiers pixel for pixel where they won
    for tier in ("ehydro/ehydro_harbour_v4.tif", "littleegg_channel/littleegg_channel_v4.tif"):
        with rasterio.open(L.REPO / "data/elevation_v4" / tier) as t:
            arr = t.read(1)
            rr, cc = np.where(arr != t.nodata)
            k = RNG.choice(len(rr), min(3000, len(rr)), replace=False)
            xs, ys = rasterio.transform.xy(t.transform, rr[k], cc[k])
            d = sample_bed(bed, np.array(xs), np.array(ys)) - arr[rr[k], cc[k]]
            print(
                f"affine check {tier}: bed-tier median {np.nanmedian(d):+.3f} m, "
                f"p10 {np.nanpercentile(d,10):+.3f} p90 {np.nanpercentile(d,90):+.3f}, "
                f"|d|<0.25 m {np.nanmean(np.abs(d)<0.25):.2f}, n={np.isfinite(d).sum()}",
                flush=True,
            )

    # ── pass 2: grid each on its own window of the lattice ───────────────────────────
    for idx, s in enumerate(surveys, start=1):
        r, xm, ym, z, cover = s["r"], s["xm"], s["ym"], s["z"], s["cover"]
        r["idx"] = idx
        t1 = time.time()
        try:
            b = cover.total_bounds
            c0 = max(int((b[0] - x0) // RES), 0)
            c1 = min(int((b[2] - x0) // RES) + 1, nx)
            r0 = max(int((y1 - b[3]) // RES), 0)
            r1 = min(int((y1 - b[1]) // RES) + 1, ny)
            wtr = from_origin(x0 + c0 * RES, y1 - r0 * RES, RES, RES)
            shape = (r1 - r0, c1 - c0)
            geoms = shapely.make_valid(cover.geometry.values)
            inside = geometry_mask(geoms, out_shape=shape, transform=wtr, invert=True)
            rr, cc = np.where(inside)
            r["cover_km2"] = round(len(rr) * RES**2 / 1e6, 4)
            gx = x0 + (c0 + cc + 0.5) * RES
            gy = y1 - (r0 + rr + 0.5) * RES
            tree = cKDTree(np.c_[xm, ym])
            dn = tree.query(np.c_[gx, gy], k=1)[0]
            for lim in (20, 40, 60, 100, 200):
                r[f"frac_within_{lim}m"] = round(float((dn <= lim).mean()), 3)
            keep = dn <= a.cap_m
            gx, gy, rr, cc = gx[keep], gy[keep], rr[keep], cc[keep]
            ox, oy = xm.mean(), ym.mean()
            g = griddata(
                (xm - ox, ym - oy), z, (gx - ox, gy - oy), method="linear"
            ).astype("float32")
            fin = np.isfinite(g)
            rr, cc, g, gx, gy = rr[fin], cc[fin], g[fin], gx[fin], gy[fin]
            r["gridded_km2"] = round(len(g) * RES**2 / 1e6, 4)
            water = g < WATER_MAX
            r["water_km2"] = round(int(water.sum()) * RES**2 / 1e6, 4)
            r["g_p50"] = round(float(np.median(g)), 2) if len(g) else np.nan

            grid[r0 + rr, c0 + cc] = g
            who[r0 + rr, c0 + cc] = idx
            # CHECK on this survey's own water cells, whoever wins them later
            if water.sum():
                k = np.where(water)[0]
                k = RNG.choice(k, min(N_SAMPLE, len(k)), replace=False)
                b_ = sample_bed(bed, gx[k], gy[k])
                ok = np.isfinite(b_)
                r["n_check"] = int(ok.sum())
                r["n_check_nobed"] = int((~ok).sum())
                if ok.any():
                    d = g[k][ok] - b_[ok]
                    r["med_new_minus_bed"] = round(float(np.median(d)), 3)
                    r["p10"] = round(float(np.percentile(d, 10)), 3)
                    r["p90"] = round(float(np.percentile(d, 90)), 3)
                    r["bed_p50"] = round(float(np.median(b_[ok])), 2)
                    r["new_p50"] = round(float(np.median(g[k][ok])), 2)
                    # slope of d on depth: a datum error is flat, a missing trench is not
                    if ok.sum() > 50:
                        r["d_vs_bed_slope"] = round(
                            float(np.polyfit(b_[ok], d, 1)[0]), 2
                        )
                    r["flag"] = abs(r["med_new_minus_bed"]) > OUTLIER_M
        except Exception as e:
            r["skip"] = f"grid {type(e).__name__}: {e}"[:200]
            print("  SKIP(grid)", r["sid"], r["skip"], flush=True)
        print(
            f"[{idx:3d}/{len(surveys)}] {r['sid'][:34]:34s} {r['date']} n={r.get('n')} "
            f"cov={r.get('cover_km2')} grid={r.get('gridded_km2')} wat={r.get('water_km2')} "
            f"d={r.get('med_new_minus_bed')} {time.time()-t1:.0f}s",
            flush=True,
        )

    n_cov = int(np.isfinite(grid).sum())
    land = np.isfinite(grid) & (grid >= WATER_MAX)
    grid[land] = np.nan
    who[land] = 0
    n_wat = int(np.isfinite(grid).sum())
    print(
        f"merged: surveyed {n_cov*RES**2/1e6:.2f} km2 -> water {n_wat*RES**2/1e6:.2f} km2 "
        f"(clip z >= {WATER_MAX} m removed {(n_cov-n_wat)*RES**2/1e6:.2f} km2)",
        flush=True,
    )
    u, cnt = np.unique(who[who > 0], return_counts=True)
    win = dict(zip(u.tolist(), cnt.tolist()))
    for s in surveys:
        s["r"]["winner_km2"] = round(win.get(s["r"].get("idx"), 0) * RES**2 / 1e6, 4)

    df = pd.DataFrame(rows).sort_values(["date", "sid"])
    df.to_csv(HERE / "survey_table.csv", index=False)
    print("wrote survey_table.csv", flush=True)

    if a.no_write:
        print("--no-write")
        return 0
    fin = np.isfinite(grid)
    print(
        f"final z min {np.nanmin(grid):.2f} p50 {np.nanmedian(grid[fin]):.2f} "
        f"max {np.nanmax(grid):.2f}",
        flush=True,
    )
    grid[~fin] = NODATA
    atomic_tif(
        DST, grid, tr, NODATA, "float32",
        dict(
            source=f"USACE eHydro latest condition survey per channel area, {len(surveys)} "
            "surveys, built by logs/modern_bed_2026-10-30/ehydro/build_ehydro_latest.py",
            units="m NAVD88",
            water_only_clip=str(WATER_MAX),
            distance_cap_m=str(a.cap_m),
            datum="MLLW to NAVD88 by local VDatum mllw.gtx - tss.gtx",
        ),
    )
    atomic_tif(
        DST_SRC, who, tr, 0, "uint8",
        dict(meaning="1-based idx column of survey_table.csv; 0 = no data"),
    )
    print(f"wrote {DST} {DST.stat().st_size/1e6:.0f} MB; {time.time()-t0:.0f}s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
