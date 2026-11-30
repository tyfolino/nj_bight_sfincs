"""Seawall / dune notch fix for the 2.0 2012 bed (user 2026-11-22: "neighbour cap").

The USACE 2010 1 m topobathy tier dives to ~0 m over its last ~30 m before NoData; where that edge lies on the
dune / seawall line the merged bed has a notch (logs/shrewsbury_waves_2026-11-18/README.md §5;
logs/seawall_crest_scan_2026-11-22/README.md: kind "NOTCH: 2010 edge dive").

Rule, per NOTCH stretch on the 2012 bed (the Edgewater Beach & Cabana Club frontage in Sea Bright EXCLUDED — a real
gap, user imagery 11-22):
  cap   = median merged crest (buildings excluded) of the INTACT transects (status ok, no 2010 dive) within 300 m
          alongshore on either side (600 m if fewer than 6) — the 2010 tier's own pre-Sandy crest
  zone  = each transect from 10 m seaward of the beach top to 120 m landward (the scan's ridge zone), the stretch
          padded by one transect each side
  paint = where merged < CUDEM − 0.5 m (the artefact) AND min(CUDEM, cap) > merged + 0.05:  value min(CUDEM, cap)
          — RAISE ONLY; CUDEM (2015 CoNED, post-Sandy) never sets a height above the 2010 neighbours' crest.
Output: a raster on a 1.5 m UTM 18N grid, NaN = no paint, used as a plain (replace) overlay painted LAST; replace on
painted pixels = raise-only, because every painted value is above the merged bed there.

Usage: python build_overlay.py <out.tif>   (writes overlay_report.csv + overlay_crests.csv beside this script)
"""

import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from pyproj import Transformer
from rasterio.features import rasterize
from rasterio.transform import from_origin
from rasterio.warp import Resampling, reproject
from shapely.geometry import Polygon

HERE = Path(__file__).parent
SCAN = Path("logs/seawall_crest_scan_2026-11-22")
MERGED = Path(
    "experiments/nj2w_bed2012/p4-premier+rain-off+struct-cohansey-checkvalve+weir-dikes-levees/subgrid/"
    "dep_subgrid_merged.tif"
)
CUDEM = Path("data/elevation_v3/cudem_nj_v3.vrt")
EXCLUDE = [("Edgewater Beach & Cabana Club, Sea Bright (real gap, user 11-22)", 40.3498, 40.3522, -73.975, -73.969)]
RES = 1.5
out_tif = Path(sys.argv[1])

t = pd.read_csv(SCAN / "transects_bed2012.csv")
s = pd.read_csv(SCAN / "stretches_bed2012_sandy_relevant.csv")
s = s[s.kind.str.startswith("NOTCH")].sort_values("s_km").reset_index(drop=True)
to_utm = Transformer.from_crs(4326, 32618, always_xy=True)

M = rasterio.open(MERGED)
C = rasterio.open(CUDEM)
rows, crest_rows, paints = [], [], []
notch_idx = set()
for _, st in s.iterrows():
    notch_idx |= set(range(int(st.idx0), int(st.idx1) + 1))
# landward unit normal per transect: rotate the beach-top line tangent (idx ± 3), sign toward the crest
tl = t.set_index("idx")
for _, st in s.iterrows():
    ex = [e[0] for e in EXCLUDE if e[1] <= st.centre_lat <= e[2] and e[3] <= st.centre_lon <= e[4]]
    base = dict(town=st.town, centre_lat=st.centre_lat, centre_lon=st.centre_lon, length_m=st.length_m,
                merged_p50=st.merged_p50, cudem_p50=st.cudem_p50)
    if ex:
        rows.append(base | dict(status="EXCLUDED: " + ex[0]))
        continue
    i0, i1 = int(st.idx0) - 1, int(st.idx1) + 1
    seg = t[(t.idx >= i0) & (t.idx <= i1) & t.beachtop_lon.notna()]
    s0, s1 = seg.s_km.min(), seg.s_km.max()
    # intact = the 2012 bed's crest agrees with CUDEM's (no lost ridge), outside every NOTCH stretch
    intact = t[(t.status == "ok") & t.crest_merged.notna() & (t.crest_merged >= t.crest_cudem - 0.5) & ~t.idx.isin(notch_idx)]
    for w in (0.3, 0.6):
        nb = intact[((intact.s_km >= s0 - w) & (intact.s_km < s0)) | ((intact.s_km > s1) & (intact.s_km <= s1 + w))]
        if len(nb) >= 6:
            break
    cap = float(np.median(nb.crest_merged)) if len(nb) else np.nan
    if not np.isfinite(cap):
        rows.append(base | dict(status="no intact neighbours within 600 m - NOT painted"))
        continue
    # zone polygon: per transect, beach top − 10 m (seaward) → + 120 m (landward), along line point → beach top
    bx, by = to_utm.transform(seg.beachtop_lon.values, seg.beachtop_lat.values)
    ux, uy = np.empty(len(seg)), np.empty(len(seg))
    for k, i in enumerate(seg.idx.values):
        a_, b_ = tl.loc[max(i - 3, 0)], tl.loc[min(i + 3, tl.index.max())]
        ax_, ay_ = to_utm.transform(a_.line_lon, a_.line_lat)
        bx_, by_ = to_utm.transform(b_.line_lon, b_.line_lat)
        tx, ty = bx_ - ax_, by_ - ay_
        nx, ny = -ty, tx  # rotate +90
        cr = seg.iloc[k]
        if np.isfinite(cr.merged_crest_lon):
            cx, cy = to_utm.transform(cr.merged_crest_lon, cr.merged_crest_lat)
            if (cx - bx[k]) * nx + (cy - by[k]) * ny < 0:
                nx, ny = -nx, -ny
        elif nx > 0:  # the NJ ocean coast faces east: landward has a westward component
            nx, ny = -nx, -ny
        nn = np.hypot(nx, ny)
        ux[k], uy[k] = nx / nn, ny / nn
    a = np.c_[bx - 10 * ux, by - 10 * uy]
    b = np.c_[bx + 120 * ux, by + 120 * uy]
    poly = Polygon(np.r_[a, b[::-1]]).buffer(3)
    if not poly.is_valid or poly.area == 0:
        rows.append(base | dict(status="bad polygon"))
        continue
    x0, y0, x1, y1 = poly.bounds
    W, H = int(np.ceil((x1 - x0) / RES)), int(np.ceil((y1 - y0) / RES))
    tr = from_origin(x0, y1, RES, RES)
    inside = rasterize([(poly, 1)], out_shape=(H, W), transform=tr, fill=0).astype(bool)
    cud = np.full((H, W), np.nan, np.float32)
    reproject(rasterio.band(C, 1), cud, dst_transform=tr, dst_crs="EPSG:32618", resampling=Resampling.bilinear,
              dst_nodata=np.nan)
    cud[(cud < -100) | (cud > 1e4)] = np.nan
    yy, xx = np.nonzero(inside)
    px, py = rasterio.transform.xy(tr, yy, xx)
    mz = np.array([v[0] for v in M.sample(zip(px, py))], np.float32)  # through the affine (rotated raster)
    if M.nodata is not None:
        mz[mz == M.nodata] = np.nan
    mz[(mz < -100) | (mz > 1e4)] = np.nan
    merged = np.full((H, W), np.nan, np.float32)
    merged[yy, xx] = mz
    fill = np.fmin(cud, cap)
    paint = inside & (merged < cud - 0.5) & (fill > merged + 0.05)
    ov = np.where(paint, fill, np.nan).astype(np.float32)
    paints.append((tr, ov))
    raise_m = (fill - merged)[paint]
    rows.append(base | dict(status="painted", cap_m=cap, n_neighbours=len(nb), pixels=int(paint.sum()),
                            area_m2=float(paint.sum() * RES * RES),
                            raise_p50=float(np.median(raise_m)) if raise_m.size else np.nan,
                            raise_max=float(raise_m.max()) if raise_m.size else np.nan))
    # crest after the paint, per transect (same zone, nearest pixel of the painted grid)
    after = np.where(paint, fill, merged)
    for k in range(len(seg)):
        d = np.arange(0, 121, RES)
        qx, qy = bx[k] + d * ux[k], by[k] + d * uy[k]
        r, c = rasterio.transform.rowcol(tr, qx, qy)
        r, c = np.clip(r, 0, H - 1), np.clip(c, 0, W - 1)
        crest_rows.append(dict(town=st.town, idx=int(seg.idx.iloc[k]),
                               crest_before=float(np.nanmax(np.where(merged[r, c] < 6, merged[r, c], np.nan))),
                               crest_after=float(np.nanmax(np.where(after[r, c] < 6, after[r, c], np.nan))),
                               crest_cudem=float(np.nanmax(np.where(cud[r, c] < 6, cud[r, c], np.nan))), cap=cap))

rep = pd.DataFrame(rows)
rep.to_csv(HERE / "overlay_report.csv", index=False, float_format="%.3f")
cr = pd.DataFrame(crest_rows)
cr.to_csv(HERE / "overlay_crests.csv", index=False, float_format="%.3f")
pd.set_option("display.width", 250)
print(rep.drop(columns=["centre_lon"]).to_string(index=False, float_format=lambda v: f"{v:.2f}"))
print("\ncrest per stretch (p50 over transects, buildings excluded): before / after / CUDEM / cap")
print(cr.groupby("town", sort=False)[["crest_before", "crest_after", "crest_cudem", "cap"]].median()
      .to_string(float_format=lambda v: f"{v:.2f}"))

# one small GeoTIFF per stretch + a VRT over them (the coast-wide extent at 1.5 m would be ~8e9 px)

tiles_dir = out_tif.with_suffix("")  # <out>/ beside <out>.vrt
tiles_dir.mkdir(parents=True, exist_ok=True)
for f in tiles_dir.glob("*.tif"):
    f.unlink()
tiles = []
for k, (tr, ov) in enumerate(paints):
    if not np.isfinite(ov).any():
        continue
    f = tiles_dir / f"notch_{k:02d}.tif"
    with rasterio.open(f, "w", driver="GTiff", width=ov.shape[1], height=ov.shape[0], count=1, dtype="float32",
                       crs="EPSG:32618", transform=tr, nodata=np.nan, compress="lzw") as dst:
        dst.write(ov, 1)
    tiles.append(str(f.resolve()))
vrt = out_tif.with_suffix(".vrt")
tmp = vrt.with_suffix(".tmp.vrt")
subprocess.run(["gdalbuildvrt", "-q", "-srcnodata", "nan", "-vrtnodata", "nan", str(tmp), *tiles], check=True)
tmp.replace(vrt)
print(f"\nwrote {vrt} over {len(tiles)} tiles in {tiles_dir}; painted "
      f"{int(sum(np.isfinite(ov).sum() for _, ov in paints)):,} px at {RES} m")
