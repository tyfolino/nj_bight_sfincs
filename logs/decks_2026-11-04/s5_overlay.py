"""Build the deck overlay (deck_fix_v4): one small north-up GeoTIFF per PAINT site, 1.5 m,
EPSG:32618, nodata -9999, + a VRT over them (relative paths, so the folder can be moved).

Per painted station (a wet or viaduct station of a PAINT way, dilated by 2 stations = 6 m,
active faces only), with deck half-width h (s3's run-out, clamped 9..30 m):
  vd, vu = median v4d bed at s in -(h+12)..-(h+6) and +(h+6)..+(h+12) (just outside the deck);
           at a VIADUCT station (dry ground) the 25th percentile over h+6..h+36 instead, so a
           parallel structure beside the deck does not set the ground
  under the deck (|s| <= h + 3): linear from vd at s = -(h+9) to vu at s = +(h+9)  ("sides")
  or CUDEM 1/9" at the pixel where the way's fix is "cudem" (the USACE 2010 lidar holds the
  deck and CUDEM is open under it)
A pixel is written only where the v4d bed stands >= 0.3 m above that value, and never where a
SURVEYED or hand-built river tier is valid (eHydro, riverbeds_v4, the v4d hierarchy, Little Egg,
Shrewsbury, Sayreville margins): those beds measured or set the channel on purpose; nor on a
burned building footprint (bed_buildings_v4_cap10: the buildings stay, by the 1.0.0 decision). The overlay
is applied LOWER-ONLY (`deck_fix_v4:min`), so the bed is never raised.
Writes the tiles + VRT under SCR/deck_fix_v4/, out/painted_ways.csv (before/after crest per way).
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from rasterio.transform import from_origin
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import BED_100, BED_V4D, SCR, TIERS, O, Bed, Tier  # noqa: E402

RES = 1.5
ND = -9999.0
PROTECT = ["ehydro_passaic_v4", "ehydro_hackensack_v4", "ehydro_south_v3", "ehydro_raritan_ak", "ehydro_nj",
           "ehydro_south", "shrewsbury_ehydro_2015", "riverbeds_v4", "ehydro_harbour_v4", "ehydro_refreeze_cenan_v4",
           "riverbed_sayreville_v4", "littleegg_channel_v4", "riverbeds_hierarchy_v4d", "bed_buildings_v4_cap10"]
#: per-way overrides from the eye check (s4 EYE): Normandy Rd's road trestle has the rail line
#: ~20 m west, so paint +-12 m only and flat at the lower side (the rail must not set the ground)
OVR = {"513302976": dict(hmax=9.0, flat_low=True)}
OUT = SCR / "deck_fix_v4"
OUT.mkdir(parents=True, exist_ok=True)
for f in OUT.glob("deck_*.tif"):
    f.unlink()

A = pd.read_csv(O / "ways_selected.csv")
A = A[A.decision == "PAINT"]
st = pd.read_parquet(O / "sweep_stations.parquet")
at = pd.read_parquet(O / "attrib_stations.parquet")[["part", "st", "hw"]]
st = st[st.part.isin(A.part)].merge(at, on=["part", "st"], how="left")
B4, B1 = Bed(BED_V4D), Bed(BED_100)
T = {k: Tier(TIERS[k]) for k in PROTECT}
CU = [Tier(TIERS["cudem_nj_v3"]), Tier(TIERS["cudem_delaware_v4"])]


def cudem(x, y):
    a = CU[0].sample(x, y)
    b = CU[1].sample(x, y)
    return np.where(np.isfinite(a), a, b)


PIX = {}  # (i, j) -> value, min over ways
rows = []
for part, g in st.groupby("part"):
    w = A[A.part == part].iloc[0]
    g = g.sort_values("st").reset_index(drop=True)
    flag = (g.wet | g.via).values
    paint = np.zeros(len(g), bool)
    for k in np.flatnonzero(flag):
        paint[max(k - 2, 0): k + 3] = True
    paint &= g.act.values
    if not paint.any():
        continue
    hw = g.hw.values.astype(float)
    ok = np.isfinite(hw)
    if not ok.any():
        hw[:] = 9.0
    else:
        idx = np.flatnonzero(ok)
        hw = hw[idx[np.abs(np.arange(len(g))[:, None] - idx[None, :]).argmin(1)]]
    h = np.clip(hw, 9.0, 30.0)
    ovr = OVR.get(str(w.osm_id), {})
    if "hmax" in ovr:
        h = np.minimum(h, ovr["hmax"])
    P = g[paint].copy()
    P["h"] = h[paint]
    off = np.arange(6.0, 36.01, 1.5)
    near = off <= 12.0
    SD = -(P.h.values[:, None] + off[None, :])
    SU = P.h.values[:, None] + off[None, :]
    zd = B4.sample(P.x.values[:, None] + SD * P.nx.values[:, None], P.y.values[:, None] + SD * P.ny.values[:, None])
    zu = B4.sample(P.x.values[:, None] + SU * P.nx.values[:, None], P.y.values[:, None] + SU * P.ny.values[:, None])
    isvia = ~P.wet.values
    with np.errstate(all="ignore"):
        vd = np.where(isvia, np.nanpercentile(zd, 25, 1), np.nanmedian(zd[:, near], 1))
        vu = np.where(isvia, np.nanpercentile(zu, 25, 1), np.nanmedian(zu[:, near], 1))
    P["vd"], P["vu"] = vd, vu
    P = P[np.isfinite(vd) & np.isfinite(vu)]
    if P.empty:
        continue
    # candidate pixels: the deck strip around the painted stations
    tx, ty = P.ny.values, -P.nx.values  # tangent (n = (-ty, tx) in s2)
    R = P.h.values.max() + 3
    x0, x1 = P.x.min() - R, P.x.max() + R
    y0, y1 = P.y.min() - R, P.y.max() + R
    i0, i1 = int(np.floor(x0 / RES)), int(np.ceil(x1 / RES))
    j0, j1 = int(np.floor(y0 / RES)), int(np.ceil(y1 / RES))
    I, J = np.meshgrid(np.arange(i0, i1), np.arange(j0, j1))
    I, J = I.ravel(), J.ravel()
    px, py = (I + 0.5) * RES, (J + 0.5) * RES
    d, k = cKDTree(np.c_[P.x, P.y]).query(np.c_[px, py])
    dx, dy = px - P.x.values[k], py - P.y.values[k]
    s = dx * P.nx.values[k] + dy * P.ny.values[k]
    a = dx * tx[k] + dy * ty[k]
    hk = P.h.values[k]
    m = (np.abs(a) <= 1.6) & (np.abs(s) <= hk + 3)
    I, J, px, py, s, k, hk = I[m], J[m], px[m], py[m], s[m], k[m], hk[m]
    frac = np.clip((s + hk + 9) / (2 * (hk + 9)), 0, 1)
    val = P.vd.values[k] + frac * (P.vu.values[k] - P.vd.values[k])
    if ovr.get("flat_low"):
        val = np.fmin(P.vd.values[k], P.vu.values[k])
    if w.fix == "cudem":
        c = cudem(px, py)
        val = np.where(np.isfinite(c), c, val)
    z = B4.sample(px, py)
    keep = np.isfinite(val) & np.isfinite(z) & (z - val >= 0.3)
    for kk, t in T.items():
        if keep.any():
            v = np.full(len(px), np.nan, np.float32)
            v[keep] = t.sample(px[keep], py[keep])
            keep &= ~np.isfinite(v)
    for ii, jj, vv in zip(I[keep], J[keep], val[keep]):
        key = (ii, jj)
        PIX[key] = min(PIX.get(key, np.inf), float(vv))
    rows.append(dict(part=part, site=w.site, n_paint_st=len(P), n_px=int(keep.sum()),
                     area_m2=keep.sum() * RES * RES, removed_m3=float(np.sum((z - val)[keep])) * RES * RES,
                     val_med=float(np.nanmedian(val[keep])) if keep.any() else np.nan))
    if len(rows) % 100 == 0:
        print(len(rows), len(PIX), flush=True)

pw = pd.DataFrame(rows)
print("ways painted", int((pw.n_px > 0).sum()), "pixels", len(PIX), "area km2", len(PIX) * RES * RES / 1e6, flush=True)

# tiles: one per site (bbox of its pixels)
key = np.array(list(PIX.keys()))
val = np.array(list(PIX.values()), np.float32)
site_of_part = dict(zip(A.part, A.site))
# assign each pixel to a site by re-deriving from the ways (pixels are rebuilt per way above);
# simpler: tile by 500 m blocks of the global grid (sparse, few hundred files)
blk = 334  # pixels per tile side (~500 m)
bi, bj = key[:, 0] // blk, key[:, 1] // blk
tiles = []
for (a, b) in sorted(set(zip(bi, bj))):
    m = (bi == a) & (bj == b)
    ii, jj = key[m, 0], key[m, 1]
    ci0, cj1 = ii.min(), jj.max()
    W_, H_ = ii.max() - ci0 + 1, cj1 - jj.min() + 1
    arr = np.full((H_, W_), ND, np.float32)
    arr[cj1 - jj, ii - ci0] = val[m]
    tr = from_origin(ci0 * RES, (cj1 + 1) * RES, RES, RES)
    f = OUT / f"deck_{a}_{b}.tif"
    with rasterio.open(f, "w", driver="GTiff", width=W_, height=H_, count=1, dtype="float32", crs="EPSG:32618",
                       transform=tr, nodata=ND, compress="deflate", tiled=W_ >= 256 and H_ >= 256) as dst:
        dst.write(arr, 1)
    tiles.append(f.name)
(OUT / "tiles.txt").write_text("\n".join(tiles) + "\n")
subprocess.run(["gdalbuildvrt", "-overwrite", "-srcnodata", str(ND), "-vrtnodata", str(ND), "-input_file_list",
                "tiles.txt", "deck_fix_v4.vrt"], cwd=OUT, check=True)
print(len(tiles), "tiles ->", OUT / "deck_fix_v4.vrt", flush=True)
np.savez_compressed(O / "overlay_pixels.npz", key=key, val=val)


# after: crest per way on min(v4d, overlay) at the same transects as s2
def after(x, y):
    z = B4.sample(x, y)
    ii, jj = np.floor(x / RES).astype(np.int64), np.floor(y / RES).astype(np.int64)
    o = np.array([PIX.get((p, q), np.nan) for p, q in zip(ii.ravel(), jj.ravel())]).reshape(x.shape)
    return np.fmin(z, o)


S2 = np.arange(-60, 60.1, 3.0)
DECK = np.abs(S2) <= 9
res = []
for part, g in st.groupby("part"):
    X = g.x.values[:, None] + S2[None, :] * g.nx.values[:, None]
    Y = g.y.values[:, None] + S2[None, :] * g.ny.values[:, None]
    za = after(X, Y)
    z1 = B1.sample(X, Y)
    with np.errstate(all="ignore"):
        ca = np.nanmax(za[:, DECK], 1)
        c1 = np.nanmax(z1[:, DECK], 1)
        side = np.fmax(np.nanmin(za[:, S2 >= 15], 1), np.nanmin(za[:, S2 <= -15], 1))
        sidem = np.fmax(np.nanmedian(za[:, S2 >= 15], 1), np.nanmedian(za[:, S2 <= -15], 1))
    wet, via = g.wet.values, g.via.values
    r = dict(part=part)
    if wet.any():
        r.update(crossing_after=float(np.nanmin(ca[wet])), crossing_100b=float(np.nanmin(c1[wet])),
                 channel_after=float(np.nanmin(side[wet])), crest_wet_med_100=float(np.nanmedian(c1[wet])),
                 crest_wet_med_after=float(np.nanmedian(ca[wet])))
    if via.any():
        r.update(via_crest_100=float(np.nanmedian(c1[via])), via_crest_after=float(np.nanmedian(ca[via])),
                 via_side_after=float(np.nanmedian(sidem[via])))
    res.append(r)
pw = pw.merge(pd.DataFrame(res), on="part", how="left")
pw.to_csv(O / "painted_ways.csv", index=False, float_format="%.3f")
print(pw[["n_px", "area_m2", "removed_m3"]].sum().round(0).to_string())
