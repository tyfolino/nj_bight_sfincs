"""Two bed QA checks for the rule-built beds (READ-ONLY; warn, never gate).

Born of the Shark River throat that the first nj3r 2012 bed paved shut (logs/shark_river_2026-12-21/,
logs/inlet_throats_2026-12-21/, logs/shark_rule_review_2026-12-21/REPORT.md "Checks to add" 1 and 3).

(1) THROAT  For each inlet axis in data/nj3r_design/qa/inlet_axes.csv (a hand-drawn checking list, not
    a build input): transects every 10 m along the axis, +-half_m wide, sampled every 2 m. Per transect
    the flow area below 0 m NAVD88 (A0) and below +2.5 m (A25). The smallest A0 / A25 along the axis in
    the BED (a subgrid ``dep_subgrid_merged.tif``; ROTATED frame, sampled through its affine, never
    x0 + col * res) beside the same in an independent REFERENCE = the deeper of the R3 eHydro product
    for that date and CUDEM 1/9". Ratio bed / reference; FLAG under 0.5.
(2) UNPAVE  Where R2 TOPOBATHY lidar is the pixel's source in mapped water (NHD water_all) and stands
    > 1 m above a CUDEM bed that is below -1 m. Scanned on the NORTH-UP products (r2_lidar_src,
    r2_lidar; 3 m), so it is fast and needs no subgrid: "lidar won" is the products' rule
    (topobathy lidar in water, minus the pixels where an eHydro value lies more than
    ``--gap`` m below it: bedrules.LIDAR_SURFACE_GAP_M, rule C-T; ``--gap inf`` = the pre-C-T F2 rule).
    Pixels are clustered (connected on a 15 m grid). Per cluster: area, median lidar, FLATNESS (std of
    the lidar over the cluster; a column to read, no threshold. Per transect the review read Shark's plug
    at 0.03-0.17 m and Hereford's shoals at 0.3-1.1 m; pooled over a whole cluster, edges and slopes add
    to it, so read it beside lidar_med (a plug sits near 0 m, the water surface) and ehydro_med), median CUDEM, and the BED's own median there (sampled through its
    affine) so one can see whether the built bed holds the lidar.

Usage:
  python scripts/bed_inlet_checks.py --date 2012 --bed experiments/nj3r/_subgrid_nj3r_2012/subgrid/dep_subgrid_merged.tif
      [--products DIR] [--axes CSV] [--gap M|inf] [--only throat|unpave] [--min-cluster-m2 900] [--csv PREFIX]
Minutes on a compute node; memory stays at a few GB (windows around each axis / 12 km block).
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
import pyproj  # noqa: E402
import rasterio  # noqa: E402
from rasterio.windows import Window  # noqa: E402

import nj_sfincs  # noqa: E402,F401  (pyproj before anything native)

PRODUCTS = Path("/scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj3r/products")
MASKS = PRODUCTS.parent / "masks"
AXES = REPO / "data/nj3r_design/qa/inlet_axes.csv"
CUDEMS = (
    REPO / "data/elevation_v3/cudem_nj_v3.vrt",
    REPO / "data/elevation_v4/cudem_delaware_v4.vrt",
)
UTM = 32618
STEP, DX = 10.0, 2.0
WIN = 4096
R2_ID = 20  # bedrules source id of r2_lidar


# ------------------------------------------------------------------ sampling
def sample_affine(path, x, y, nodata_le=None):
    """Nearest sample of any raster (rotated or not) at UTM points: points -> (row, col) through the
    inverse affine, ONE non-boundless window read clipped to the raster. NaN outside / nodata."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    out = np.full(x.shape, np.nan)
    with rasterio.open(path) as s:
        c, r = (~s.transform) * (x, y)
        r, c = np.floor(r).astype(np.int64), np.floor(c).astype(np.int64)
        ok = (r >= 0) & (r < s.height) & (c >= 0) & (c < s.width)
        if not ok.any():
            return out
        r0, r1, c0, c1 = r[ok].min(), r[ok].max() + 1, c[ok].min(), c[ok].max() + 1
        a = s.read(1, window=Window(c0, r0, c1 - c0, r1 - r0)).astype(float)
        nd = s.nodata
        if nd is not None and np.isfinite(nd):
            a[a == nd] = np.nan
        if nodata_le is not None:
            a[a <= nodata_le] = np.nan
        out[ok] = a[r[ok] - r0, c[ok] - c0]
    return out


def self_check(path, x, y):
    """rasterio.sample must agree with sample_affine (guards the affine use on rotated rasters)."""
    with rasterio.open(path) as s:
        ref = np.array([v[0] for v in s.sample(list(zip(x, y)))], float)
        if s.nodata is not None and np.isfinite(s.nodata):
            ref[ref == s.nodata] = np.nan
    got = sample_affine(path, x, y)
    if not np.allclose(ref, got, equal_nan=True):
        raise SystemExit(f"affine self-check FAILED on {path}")


def sample_cudem(x, y):
    """CUDEM 1/9'' (NJ, then Delaware tiles; EPSG:5498 geographic) at UTM points, windowed per tile group."""
    t = pyproj.Transformer.from_crs(UTM, 5498, always_xy=True)
    lo, la = t.transform(np.asarray(x, float), np.asarray(y, float))
    out = np.full(len(lo), np.nan)
    for f in CUDEMS:
        need = ~np.isfinite(out)
        if not need.any():
            break
        with rasterio.open(f) as s:
            c = np.floor((lo - s.transform.c) / s.transform.a).astype(np.int64)
            r = np.floor((la - s.transform.f) / s.transform.e).astype(np.int64)
            ok = need & (r >= 0) & (r < s.height) & (c >= 0) & (c < s.width)
            key = (r // 600) * 10**7 + c // 600
            for k in np.unique(key[ok]):
                m = ok & (key == k)
                r0, r1, c0, c1 = r[m].min(), r[m].max() + 1, c[m].min(), c[m].max() + 1
                a = s.read(1, window=Window(c0, r0, c1 - c0, r1 - r0)).astype(float)
                a[a <= -9998] = np.nan
                out[m] = a[r[m] - r0, c[m] - c0]
    return out


# ------------------------------------------------------------------ check 1: throats
def read_axes(path):
    rows = [
        ln
        for ln in Path(path).read_text().splitlines()
        if ln.strip() and not ln.startswith("#")
    ]
    return list(csv.DictReader(rows))


def transects(lon0, lat0, lon1, lat1, half):
    t = pyproj.Transformer.from_crs(4326, UTM, always_xy=True)
    A = np.array([t.transform(lon0, lat0), t.transform(lon1, lat1)])
    d = A[1] - A[0]
    L = math.hypot(*d)
    tx, ty = d / L
    s = np.arange(0, L + 0.1, STEP)
    off = np.arange(-half, half + 0.1, DX)
    PX = A[0, 0] + s[:, None] * tx - ty * off[None]
    PY = A[0, 1] + s[:, None] * ty + tx * off[None]
    return s, PX, PY


def area(z, lev):
    with np.errstate(invalid="ignore"):
        a = np.nansum(np.clip(lev - z, 0, None), axis=1) * DX
    a[~np.isfinite(z).any(axis=1)] = np.nan
    return a


def check_throats(bed, prod, axes_csv):
    rows = []
    first = True
    for ax in read_axes(axes_csv):
        s, PX, PY = transects(
            *(float(ax[k]) for k in ("lon0", "lat0", "lon1", "lat1")),
            float(ax["half_m"]),
        )
        x, y = PX.ravel(), PY.ravel()
        if first:
            self_check(bed, x[::997], y[::997])
            first = False
        zb = sample_affine(bed, x, y).reshape(PX.shape)
        eh = sample_affine(prod / "r3_ehydro.tif", x, y)
        zr = np.fmin(eh, sample_cudem(x, y)).reshape(PX.shape)
        b0, r0 = area(zb, 0.0), area(zr, 0.0)
        b25, r25 = area(zb, 2.5), area(zr, 2.5)
        kb = int(np.nanargmin(b0))
        row = dict(inlet=ax["name"], bed_A0=np.nanmin(b0), ref_A0=np.nanmin(r0), bed_A25=np.nanmin(b25),
                   ref_A25=np.nanmin(r25), s_bed_choke_m=s[kb], ehydro_cover=float(np.isfinite(eh).mean()))  # fmt: skip
        row["ratio_A0"] = row["bed_A0"] / row["ref_A0"] if row["ref_A0"] > 0 else np.nan
        row["ratio_A25"] = (
            row["bed_A25"] / row["ref_A25"] if row["ref_A25"] > 0 else np.nan
        )
        row["flag"] = (
            "FLAG" if (row["ratio_A0"] < 0.5 or row["ratio_A25"] < 0.5) else ""
        )
        rows.append(row)
    return rows


# ------------------------------------------------------------------ check 2: unpave
def _polys(gpkg, T, h, w):
    import pyogrio
    from rasterio.features import rasterize

    bb = (T.c, T.f + h * T.e, T.c + w * T.a, T.f)
    g = pyogrio.read_dataframe(gpkg, bbox=bb)
    if not len(g):
        return np.zeros((h, w), bool)
    return rasterize(
        [(gg, 1) for gg in g.geometry], out_shape=(h, w), transform=T, dtype="uint8"
    ).astype(bool)


def _read_on(path, T, h, w, rows, cols):
    """North-up raster at the centres of the given (row, col) pixels of the north-up window (T)."""
    xs = T.c + (cols + 0.5) * T.a
    ys = T.f + (rows + 0.5) * T.e
    return sample_affine(path, xs, ys)


def unpave_block(args):
    prod, r0, c0, ids, gap = args
    with rasterio.open(prod / "r2_lidar_src.tif") as s:
        h, w = min(WIN, s.height - r0), min(WIN, s.width - c0)
        src = s.read(1, window=Window(c0, r0, w, h))
        T = s.window_transform(Window(c0, r0, w, h))
    tb = np.isin(src, ids)
    if not tb.any():
        return None
    tb &= _polys(MASKS / "water_all.gpkg", T, h, w)
    if not tb.any():
        return None
    rr, cc = np.nonzero(tb)
    with rasterio.open(prod / "r2_lidar.tif") as s:
        lid = s.read(1, window=Window(c0, r0, w, h))[rr, cc].astype(float)
    eh = _read_on(prod / "r3_ehydro.tif", T, h, w, rr, cc)
    won = ~(
        eh < lid - gap
    )  # C-T: an eHydro value more than `gap` below the lidar wins instead
    x = T.c + (cc + 0.5) * T.a
    y = T.f + (rr + 0.5) * T.e
    cu = sample_cudem(x, y)
    with np.errstate(invalid="ignore"):
        m = won & (cu < -1.0) & (lid > cu + 1.0)
    if not m.any():
        return None
    return dict(x=x[m], y=y[m], lid=lid[m], cu=cu[m], eh=eh[m])


def axis_lines(axes_csv):
    """Each checking axis as a UTM segment, buffered by its half-width + 300 m (to tag clusters)."""
    import shapely

    t = pyproj.Transformer.from_crs(4326, UTM, always_xy=True)
    out = []
    for ax in read_axes(axes_csv):
        p0 = t.transform(float(ax["lon0"]), float(ax["lat0"]))
        p1 = t.transform(float(ax["lon1"]), float(ax["lat1"]))
        out.append(
            (ax["name"], shapely.LineString([p0, p1]).buffer(float(ax["half_m"]) + 300))
        )
    return out


def check_unpave(prod, bed, gap, workers, min_m2, axes_csv=AXES):
    import shapely
    from scipy import ndimage

    tags = axis_lines(axes_csv)

    ids = [
        s["src_value"]
        for s in json.loads((prod / "r2_sources.json").read_text())
        if s["topobathy"]
    ]
    with rasterio.open(prod / "r2_lidar_src.tif") as s:
        H, W = s.height, s.width
    jobs = [(prod, r, c, ids, gap) for r in range(0, H, WIN) for c in range(0, W, WIN)]
    parts = []
    with ProcessPoolExecutor(workers) as ex:
        parts = [p for p in ex.map(unpave_block, jobs) if p is not None]
    if not parts:
        return [], 0.0
    d = {k: np.concatenate([p[k] for p in parts]) for k in parts[0]}
    gx = ((d["x"] - d["x"].min()) // 15).astype(int)
    gy = ((d["y"] - d["y"].min()) // 15).astype(int)
    im = np.zeros((gy.max() + 1, gx.max() + 1), bool)
    im[gy, gx] = True
    lab, _ = ndimage.label(im, structure=np.ones((3, 3)))
    L = lab[gy, gx]
    tl = pyproj.Transformer.from_crs(UTM, 4326, always_xy=True)
    rows = []
    total = len(d["x"]) * 9.0
    order = np.argsort(L)
    bounds = np.searchsorted(L[order], np.unique(L))
    for i, b0 in enumerate(bounds):
        b1 = bounds[i + 1] if i + 1 < len(bounds) else len(order)
        idx = order[b0:b1]
        a = len(idx) * 9.0
        if a < min_m2:
            continue
        sub = idx[:: max(1, len(idx) // 4000)]
        lo, la = tl.transform(d["x"][idx].mean(), d["y"][idx].mean())
        zb = (
            sample_affine(bed, d["x"][sub], d["y"][sub])
            if bed
            else np.full(len(sub), np.nan)
        )
        hit = [
            n
            for n, poly in tags
            if shapely.contains_xy(poly, d["x"][sub], d["y"][sub]).any()
        ]
        rows.append(dict(inlet=hit[0] if hit else "", lon=round(lo, 4), lat=round(la, 4), area_m2=a, lidar_med=np.median(d["lid"][idx]),
                         flatness_std=np.std(d["lid"][idx]),
                         cudem_med=np.median(d["cu"][idx]),
                         ehydro_med=np.nanmedian(d["eh"][idx]) if np.isfinite(d["eh"][idx]).any() else np.nan,
                         bed_med=np.nanmedian(zb) if np.isfinite(zb).any() else np.nan))  # fmt: skip
    rows.sort(key=lambda r: -r["area_m2"])
    return rows, total


# ------------------------------------------------------------------ main
def fmt(rows, cols):
    out = ["  ".join(f"{c:>12s}" if c not in ("inlet",) else f"{c:32s}" for c in cols)]
    for r in rows:
        cells = []
        for c in cols:
            v = r.get(c, "")
            if c == "inlet":
                cells.append(f"{v:32s}")
            elif c in ("lon", "lat"):
                cells.append(f"{v:12.4f}")
            elif isinstance(v, float):
                cells.append(f"{v:12.3f}" if abs(v) < 10 else f"{v:12.1f}")
            else:
                cells.append(f"{v!s:>12s}")
        out.append("  ".join(cells))
    return "\n".join(out)


def write_csv(path, rows):
    if not rows:
        return
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main():
    from nj_sfincs import bedrules

    ap = argparse.ArgumentParser(
        description=__doc__.split("\n\n")[0],
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("--date", required=True, choices=("2012", "2026"))
    ap.add_argument(
        "--bed",
        required=True,
        help="a subgrid dir's subgrid/dep_subgrid_merged.tif (rotated; affine-sampled)",
    )
    ap.add_argument(
        "--products", help=f"bed-rule products dir (default {PRODUCTS}/<date>)"
    )
    ap.add_argument("--axes", default=str(AXES))
    ap.add_argument("--gap", default=str(getattr(bedrules, "LIDAR_SURFACE_GAP_M", math.inf)),
                    help="C-T gap (m) used for 'lidar won' in check 2; 'inf' = the pre-C-T F2 rule")  # fmt: skip
    ap.add_argument("--only", choices=("throat", "unpave"))
    ap.add_argument("--min-cluster-m2", type=float, default=900.0)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--csv", help="write <PREFIX>_throats.csv / <PREFIX>_unpave.csv")
    a = ap.parse_args()
    prod = Path(a.products) if a.products else PRODUCTS / a.date
    gap = float(a.gap)
    print(
        f"bed_inlet_checks  date={a.date}  bed={a.bed}\n  products={prod}  unpave gap={gap} m  (warn, never gate)"
    )
    if a.only in (None, "throat"):
        th = check_throats(a.bed, prod, a.axes)
        print(
            "\n(1) THROAT: smallest section along each axis, bed vs reference = deeper of (eHydro, CUDEM); m2"
        )
        print(
            fmt(
                th,
                [
                    "inlet",
                    "bed_A0",
                    "ref_A0",
                    "ratio_A0",
                    "bed_A25",
                    "ref_A25",
                    "ratio_A25",
                    "ehydro_cover",
                    "flag",
                ],
            )
        )
        nfl = sum(bool(r["flag"]) for r in th)
        print(f"  {nfl} of {len(th)} throats flagged (ratio < 0.5)")
        if a.csv:
            write_csv(f"{a.csv}_throats.csv", th)
    if a.only in (None, "unpave"):
        up, tot = check_unpave(prod, a.bed, gap, a.workers, a.min_cluster_m2, a.axes)
        print("\n(2) UNPAVE: R2 topobathy lidar won in mapped water, > 1 m above a CUDEM bed below -1 m"
              f"\n  total {tot / 1e6:.3f} km2; clusters >= {a.min_cluster_m2:.0f} m2: {len(up)} "
              "(flatness_std = std of the lidar over the cluster, a column to read, no threshold; a plug at ~0 m with a deep ehydro_med is the Shark signature)")  # fmt: skip
        cols = [
            "inlet",
            "lon",
            "lat",
            "area_m2",
            "lidar_med",
            "flatness_std",
            "cudem_med",
            "ehydro_med",
            "bed_med",
        ]
        at = [r for r in up if r["inlet"]]
        print(f"  clusters on a checked inlet throat ({len(at)}):")
        print(fmt(at, cols))
        print("  largest 25 clusters overall:")
        print(fmt(up[:25], cols))
        if len(up) > 25:
            print(f"  ... {len(up) - 25} more clusters (see --csv)")
        if a.csv:
            write_csv(f"{a.csv}_unpave.csv", up)


if __name__ == "__main__":
    main()
