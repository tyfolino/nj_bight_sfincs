"""S1 fix: the Route 3 sill on the Hackensack, as a LOWER-ONLY design overlay (apply LAST as <path>:min).

    python logs/hackensack_s2_test_2026-11-27/build_route3_overlay.py        (login-light: a few MB)

Writes /scratch/tpj8/nj_bight_sfincs_data/hackensack_bed_2026-11-23/overlay/hackensack_route3_enc_v1.tif, the same
conventions as that dir's other overlays (logs/hackensack_fable_2026-11-23/bed/build_overlay.py): EPSG:32618, 4 m,
origin on a 4 m lattice, float32, nodata -9999, m NAVD88, the same three guards.

What it paints (logs/hackensack_sills_2026-11-27/README.md, S1): the bed between the H03725 overlay's upstream end
(lat 40.7986) and lat ~40.803 is chart soundings painted bank to bank at -3.2 / -3.5 / -3.8 m NAVD88 (link crest -3.16 m
on the V1 bed), while the ENC's deepest soundings per 250 m there are -14.2 / -8.7 / -5.9 m NAVD88 (Chart 12337,
CATZOC D). The overlay sets a FLAT floor at Z_FLOOR = -6.0 m (the shallowest of those three thalweg soundings, rounded)
over the NHD Hackensack area polygon, between chain stations S0 and S1 (m along the NHD centreline from Kearny Point,
logs/hackensack_fable_2026-11-23/bed/xsec_stations.csv; nearest station).

Bank to bank is deliberate (the caller's spec): the flank soundings there (0.3-2.1 m below MLLW at 40.7985-40.8013) say
the real channel is narrower, so this is an upper bound on what removing S1 can do, not a bed estimate.

Guards (as the 11-23 overlays): z < -1 m; only where the CURRENT bed pixel is below 0 m NAVD88 (never carves a bank);
only where z is > 0.25 m below the current bed. The bed checked is the V1 bed (_subgrid_nj2_2026_hack1915
dep_subgrid_merged.tif, sampled through its affine: it is ROTATED, CLAUDE.md §5) and also the 2012 bed (reported).
"""
import os
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from pyproj import Transformer
from rasterio.features import rasterize
from rasterio.transform import from_origin
from scipy.spatial import cKDTree

REPO = Path("/cache/home/tpj8/nj_bight_sfincs")
HERE = Path(__file__).resolve().parent
O = Path("/scratch/tpj8/nj_bight_sfincs_data/hackensack_bed_2026-11-23/overlay")
NAME = "hackensack_route3_enc_v1"
Z_FLOOR = -6.0
S0, S1 = 11450.0, 12250.0       # chain m: the H03725 overlay ends at ~s 11.4 km (lat 40.7986); S1's crest bins 11.5-12.2 km
BED = {"V1 (2026 + h1915)": REPO / "experiments/nj2w_bed2026/_subgrid_nj2_2026_hack1915/subgrid/dep_subgrid_merged.tif",
       "2012": REPO / "experiments/nj2w_bed2012/_subgrid_nj2_2012/subgrid/dep_subgrid_merged.tif"}
T = Transformer.from_crs(4326, 32618, always_xy=True)
TI = Transformer.from_crs(32618, 4326, always_xy=True)
log = []


def say(*a):
    s = " ".join(str(x) for x in a)
    log.append(s)
    print(s, flush=True)


def bed_at(path, X, Y):
    with rasterio.open(path) as r:   # r.sample goes through the affine (rotated raster)
        v = np.array([q[0] for q in r.sample(zip(X, Y))], "f4")
    v[(v < -900) | (v > 9000)] = np.nan
    return v


xs = pd.read_csv(REPO / "logs/hackensack_fable_2026-11-23/bed/xsec_stations.csv")[["s", "lon", "lat"]]
cx, cy = T.transform(xs.lon.values, xs.lat.values)
tree = cKDTree(np.c_[cx, cy])
nhd = gpd.read_file(REPO / "data/elevation_v4/riverbeds/nhd_area_hackensack_charted.geojson").to_crs(32618)
poly = nhd.geometry.union_all()
sel = xs[(xs.s >= S0 - 300) & (xs.s <= S1 + 300)]
sx, sy = T.transform(sel.lon.values, sel.lat.values)
x0, x1 = np.floor((sx.min() - 400) / 4) * 4, np.ceil((sx.max() + 400) / 4) * 4
y0, y1 = np.floor((sy.min() - 400) / 4) * 4, np.ceil((sy.max() + 400) / 4) * 4
W, H = int((x1 - x0) / 4), int((y1 - y0) / 4)
tr = from_origin(x0, y1, 4, 4)
inpoly = rasterize([(poly, 1)], out_shape=(H, W), transform=tr, fill=0, dtype="uint8").astype(bool)
cc, rr = np.meshgrid(np.arange(W) + 0.5, np.arange(H) + 0.5)
X, Y = tr * (cc.ravel(), rr.ravel())
X, Y = np.asarray(X), np.asarray(Y)
d, j = tree.query(np.c_[X, Y])
s = xs.s.values[j].reshape(H, W)
m = inpoly & (s >= S0) & (s <= S1)
say(f"window {W}x{H} at 4 m, origin ({x0:.0f}, {y1:.0f}); NHD polygon in s {S0:.0f}-{S1:.0f} m: {m.sum() * 16 / 1e6:.4f} km2")
k = m.ravel()
beds = {}
for lab, p in BED.items():
    b = np.full(X.size, np.nan, "f4")
    b[k] = bed_at(p, X[k], Y[k])
    beds[lab] = b.reshape(H, W)
zf = np.where(m, Z_FLOOR, np.nan).astype("f4")


def guard(zz, bed):
    return np.where((zz < -1.0) & (bed < 0.0) & (zz < bed - 0.25), zz, np.nan)


g = guard(zf, beds["V1 (2026 + h1915)"])
g12 = guard(zf, beds["2012"])
b = beds["V1 (2026 + h1915)"]
inside = b[m]
say(f"V1 bed inside the polygon: p10/50/90/max {np.nanpercentile(inside, 10):.2f}/{np.nanmedian(inside):.2f}/"
    f"{np.nanpercentile(inside, 90):.2f}/{np.nanmax(inside):.2f} m; share already <= {Z_FLOOR + 0.25:.2f}: "
    f"{np.nanmean(inside <= Z_FLOOR + 0.25):.1%}; share >= 0 m (bank, never carved): {np.nanmean(inside >= 0):.1%}")
dd = (b - g)[np.isfinite(g)]
say(f"{NAME}: painted {np.isfinite(g).sum() * 16 / 1e6:.4f} km2 (2012-bed guard would paint {np.isfinite(g12).sum() * 16 / 1e6:.4f}); "
    f"lowering p10/50/90/max {np.percentile(dd, 10):.2f}/{np.median(dd):.2f}/{np.percentile(dd, 90):.2f}/{dd.max():.2f} m; "
    f"volume below the V1 bed {dd.sum() * 16 / 1e6:.3f} Mm3")
rr_, cc_ = np.nonzero(np.isfinite(g))
px, py = tr * (cc_ + 0.5, rr_ + 0.5)
lo, la = TI.transform(np.asarray(px), np.asarray(py))
say(f"   extent lon {lo.min():.4f}..{lo.max():.4f} lat {la.min():.4f}..{la.max():.4f}")
# crop to the painted pixels and write (atomic)
r0, r1, c0, c1 = rr_.min(), rr_.max() + 1, cc_.min(), cc_.max() + 1
gc = g[r0:r1, c0:c1]
tr2 = tr * tr.translation(c0, r0)
p = O / f"{NAME}.tif"
tmp = Path(str(p) + ".tmp")
a = np.where(np.isfinite(gc), gc, -9999.0).astype("f4")
with rasterio.open(tmp, "w", driver="GTiff", height=a.shape[0], width=a.shape[1], count=1, dtype="float32",
                   crs="EPSG:32618", transform=tr2, nodata=-9999.0, compress="deflate", tiled=True) as w:
    w.write(a, 1)
    w.update_tags(SOURCE=f"Flat floor {Z_FLOOR} m NAVD88 over the NHD Hackensack area polygon, chain s {S0:.0f}-{S1:.0f} m "
                  "(Route 3, lat ~40.799-40.803): ENC Chart 12337 thalweg soundings -14.2/-8.7/-5.9 m NAVD88 (CATZOC D)",
                  UNIT="m+NAVD88", SCRIPT="logs/hackensack_s2_test_2026-11-27/build_route3_overlay.py",
                  APPLY="--overlay <path>:min (lower-only), LAST")
os.replace(tmp, p)
say(f"file {p} ({os.path.getsize(p) / 1e3:.0f} kB), {a.shape[1]}x{a.shape[0]}, origin ({tr2.c:.0f}, {tr2.f:.0f})")
(HERE / "out/build_route3_overlay.log").write_text("\n".join(log) + "\n")
