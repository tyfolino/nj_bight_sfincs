"""Step 1a: the Model 3.0 active area by RULE (mesh Rule 2, user decision 2026-12-19).

    active = ground the sea reaches below the NACCS Sandy peak + 3 m (8-connected, from the forced line),
             stopped at the Table S1 lines, + a 500 m margin; sea side of the forced line inactive;
             holes filled; detached pieces dropped.

Bed: the per-pixel MINIMUM of the two current final beds (one mesh serves both beds), read from their MERGED
subgrid rasters (3.125 m, all levels; the per-level rasters hold only that level's cells; ROTATED frame -> read
through the affine via WarpedVRT), each resampled to 25 m north-up with Resampling.min so narrow channels survive
(an under-reaching fill is the dangerous direction), then the minimum of the two. Interim:
re-run on the 3.0 beds after step 2.

Table S1 lines (the six neighbour-water rows, nothing else): the two forced cuts (Hudson, Hell Gate), the C&D
Canal at 75.699 W, and the long axes of the three neighbour-basin walls (Jamaica Bay, Cape Henlopen, Henlopen
Atlantic), plus the divide with neighbour water (section 3b; replaced the hand NYC box 12-19). Until the Fable review (12-19) the fill also stopped at 14 inherited river-cut boxes (the 10-05
head-of-tide cut): dropped, rivers are carried by the catchment step and enter at their gauges. Read-only on the repo; outputs go beside this script.

    NJ_DOMAIN=nj3 PYTHONPATH=$PWD python logs/grid_rules_2026-12-20_rulebed/step1/flood_fill_domain.py
"""

from __future__ import annotations

import csv
import heapq
import json
import sys
from pathlib import Path

import nj_sfincs  # noqa: F401  (pyproj before hydromt)
import geopandas as gpd
import numba
import numpy as np
import pandas as pd
import pyproj
import rasterio
from rasterio.enums import Resampling
from rasterio.features import rasterize, shapes
from rasterio.transform import from_origin
from rasterio.vrt import WarpedVRT
from rasterio.warp import reproject
from scipy import ndimage
from scipy.spatial import cKDTree
from shapely.geometry import LineString, Polygon, box, shape
from shapely.ops import unary_union

from nj_sfincs import domain as D

sys.path.insert(0, str(Path(__file__).resolve().parent))
from forced_line_nj3 import nj3_domain  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent / ("out" if (sys.argv[1:] or ["dilate"])[0] == "dilate" else "out_close")
OUT.mkdir(exist_ok=True)
SCR = Path("/scratch/tpj8/grid_rules_2026-12-20_rulebed")
SCR.mkdir(parents=True, exist_ok=True)
CRS = 32618
RES = 25.0
SLR = 3.0
MARGIN = 500.0
MODE = sys.argv[1] if len(sys.argv) > 1 else "dilate"  # or "close": grow 2500 m, shrink 2000 m
GROW, SHRINK = 2500.0, 2000.0
# 12-20 Step 2 rerun: the rule-built beds (logs/bed_rules_2026-12-20), per-cell minimum of 2012 / 2026, 25 m
# min-pooled from 3.125 m; the same raster twice keeps the np.fmin below unchanged
_RULEBED = Path("/scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj3r/bed25/bed25_min_lower.tif")
BEDS = [_RULEBED, _RULEBED]
dom = nj3_domain()  # D.NJ3 with the 3.0 forced line (step1/forced_line_nj3.py)
S8 = np.ones((3, 3), bool)
log = open(OUT / "flood_fill_domain.txt", "w")


def say(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    log.write(s + "\n")


# ── 1. min bed: each merged raster -> 25 m north-up with Resampling.min, then the minimum ────────────────
with rasterio.open(BEDS[0]) as s:  # rotated frame: take all four corners through the affine
    cx, cy = zip(*[s.transform * (c, r_) for c, r_ in ((0, 0), (s.width, 0), (0, s.height), (s.width, s.height))])
    l, bt, r, t = min(cx), min(cy), max(cx), max(cy)
x0, y1 = np.floor(l / 1e3) * 1e3, np.ceil(t / 1e3) * 1e3
W, H = int((np.ceil(r / 1e3) * 1e3 - x0) / RES), int((y1 - np.floor(bt / 1e3) * 1e3) / RES)
T = from_origin(x0, y1, RES, RES)
zc = SCR / "minbed_merged_25m.npy"
if zc.exists():
    z = np.load(zc)
else:
    zs = []
    for b in BEDS:
        with rasterio.open(b) as s, WarpedVRT(
            s, crs=s.crs, transform=T, width=W, height=H, resampling=Resampling.min, nodata=np.nan, dtype="float32"
        ) as v:
            zs.append(v.read(1))
        say("read", b.parent.parent.name)
    z = np.fmin(zs[0], zs[1])
    np.save(zc, z)
inframe = np.isfinite(z)
zf = np.where(inframe, z, 99.0).astype("float32")  # outside the frame = never wet
say(f"grid {W} x {H} at {RES:.0f} m; in-frame {inframe.mean():.3f}")

# ── 2. NACCS Sandy peak (NAVD88) at the nearest wet save point ───────────────────────────────────────────
nz = np.load(ROOT / "data/nj2_design/naccs/_sandy_parsed_nj2.npz", allow_pickle=True)
wl = nz["wl"].astype("float64")
wl[wl < -9000] = np.nan
tt = pd.to_datetime(nz["times"], format="%Y%m%d%H%M")
win = (tt >= "2012-10-28") & (tt <= "2012-10-31")
pk = np.nanmax(np.where(np.isnan(wl[:, win]), -np.inf, wl[:, win]), axis=1)
off = pd.read_csv(ROOT / "data/nj2_design/naccs/vdatum_lmsl_navd88_nj2.csv", comment="#")
om = dict(zip(off.sp_id, off.offset_navd88_m))
tf = pyproj.Transformer.from_crs(4326, CRS, always_xy=True)
px, py = tf.transform(nz["lon"], nz["lat"])
xo = np.array([om.get(int(s_), np.nan) for s_ in nz["sp"]])
have = np.isfinite(xo)
_, i0 = cKDTree(np.c_[px[have], py[have]]).query(np.c_[px, py])
pkn = pk + np.where(have, xo, xo[have][i0])
ok = np.isfinite(pkn) & (pkn > -50)
tree = cKDTree(np.c_[px[ok], py[ok]])
WL = np.empty((H, W), "float32")
xc = x0 + (np.arange(W) + 0.5) * RES
for r0 in range(0, H, 400):
    rr = np.arange(r0, min(H, r0 + 400))
    X, Y = np.meshgrid(xc, y1 - (rr + 0.5) * RES)
    _, idx = tree.query(np.c_[X.ravel(), Y.ravel()], workers=8)
    WL[rr] = pkn[ok][idx].reshape(len(rr), W)
say(f"NACCS points {ok.sum()} wet; peak NAVD88 p5/p50/p95 {np.percentile(pkn[ok], [5, 50, 95]).round(2)}")


def ll_poly(coords):
    xs, ys = tf.transform([c[0] for c in coords], [c[1] for c in coords])
    return Polygon(zip(xs, ys))


def ll_line(coords):
    xs, ys = tf.transform([c[0] for c in coords], [c[1] for c in coords])
    return LineString(zip(xs, ys))


# ── 3. Table S1 lines + the sea side ─────────────────────────────────────────────────────────────────────
NEIGH_WALLS = ("wall_jamaica_bay", "wall_cape_henlopen", "wall_henlopen_atlantic")  # Table S1 neighbour rows
s1 = []
for o in dom.mask_overrides:
    if o.name not in NEIGH_WALLS:
        continue  # leak walls -> the edge rule; river cuts -> the catchment step (12-19)
    bx0, by0, bx1, by1 = o.box
    if bx1 - bx0 >= by1 - by0:
        ln = LineString([(bx0, (by0 + by1) / 2), (bx1, (by0 + by1) / 2)])
    else:
        ln = LineString([((bx0 + bx1) / 2, by0), ((bx0 + bx1) / 2, by1)])
    s1.append((o.name.removeprefix("wall_"), ln))
for nm, f in (("hudson_cut", "cut_hudson_nj2.csv"), ("hell_gate_cut", "cut_hell_gate_nj2.csv")):
    v = D.read_waterlevel_line(ROOT / "data/nj2_design" / f)
    s1.append((nm, ll_line([(lo, la) for _n, lo, la in v])))
s1.append(("cd_canal", ll_line([(-75.699, 39.50), (-75.699, 39.60)])))
s1bar = rasterize([(g.buffer(40), 1) for _n, g in s1], out_shape=(H, W), transform=T, fill=0, dtype="uint8").astype(bool)
sea = D.sea_polygon(dom)
seap = ll_poly(sea[1]).buffer(0)
seam = rasterize([(seap, 1)], out_shape=(H, W), transform=T, fill=0, dtype="uint8").astype(bool)
fline = ll_line([(lo, la) for _n, lo, la in D.read_waterlevel_line(dom.waterlevel_line)])
seed = rasterize([(fline.buffer(150), 1)], out_shape=(H, W), transform=T, fill=0, dtype="uint8").astype(bool) & ~seam


# ── 3b. the divide with neighbour water (user 12-19; replaces the hand NYC box; nyc_divide_rule/REPORT.md) ────
# Where the fill reaches water beyond a Table S1 line, the ground is split between that water and the computed sea
# along the bed's own divide: a marker watershed (priority flood) of the fill's bed, seeded from harbour water (bed
# below -1 m connected to the forced line without crossing a line) and neighbour water (bed below -1 m the fill
# reaches, touching a line, not harbour). Binds only in NYC (Jamaica Bay, East River past Hell Gate, Harlem River,
# Long Island Sound, the Hudson above its cut).
@numba.njit(cache=False)
def priority_flood(zz, lab, ok):
    Hh, Ww = zz.shape
    heap = [(np.float32(0.0), np.int64(0), np.int64(0))]
    heap.pop()
    cnt = 0
    for r_ in range(Hh):
        for c_ in range(Ww):
            if lab[r_, c_] > 0:
                heapq.heappush(heap, (zz[r_, c_], np.int64(cnt), np.int64(r_ * Ww + c_)))
                cnt += 1
    while len(heap) > 0:
        pp, _, idx = heapq.heappop(heap)
        r_, c_ = idx // Ww, idx % Ww
        L_ = lab[r_, c_]
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                rr_, cc_ = r_ + dr, c_ + dc
                if (dr == 0 and dc == 0) or rr_ < 0 or cc_ < 0 or rr_ >= Hh or cc_ >= Ww:
                    continue
                if lab[rr_, cc_] == 0 and ok[rr_, cc_]:
                    lab[rr_, cc_] = L_
                    q_ = zz[rr_, cc_] if zz[rr_, cc_] > pp else pp
                    heapq.heappush(heap, (q_, np.int64(cnt), np.int64(rr_ * Ww + cc_)))
                    cnt += 1
    return lab


WATER_Z = -1.0
reach0 = (zf < WL + SLR) & ~s1bar & ~seam
lab, _ = ndimage.label(reach0, structure=S8)
ids = np.unique(lab[seed & reach0])
fill0 = np.isin(lab, ids[ids > 0])  # pass 1: the fill with no divide
water = (zf < WATER_Z) & ~s1bar & ~seam
lab, _ = ndimage.label(water | seed, structure=S8)
hid = np.unique(lab[seed])
harbour = np.isin(lab, hid[hid > 0])
touch = ndimage.binary_dilation(s1bar, structure=S8, iterations=2)
nid = np.unique(lab[touch & water & ~harbour & fill0])
neigh = np.isin(lab, nid[nid > 0]) & fill0
del lab
mk = np.zeros((H, W), np.int8)
mk[harbour] = 1
mk[neigh] = 2
excl = priority_flood(zf.astype(np.float32), mk, inframe & ~s1bar & ~seam) == 2
say(f"divide: neighbour water reached {neigh.sum() * RES * RES / 1e6:,.1f} km2; ground on its side "
    f"{excl.sum() * RES * RES / 1e6:,.1f} km2 (left out of fill, margin and catchments)")
bar = s1bar | excl
gpd.GeoDataFrame({"name": [n for n, _ in s1]}, geometry=[g for _, g in s1], crs=CRS).to_file(
    OUT / "table_s1_lines_firstpass.geojson", driver="GeoJSON")
say(f"Table S1 lines (first pass): {len(s1)}")

# ── 4. the fill ──────────────────────────────────────────────────────────────────────────────────────────
reach = (zf < WL + SLR) & ~bar & ~seam
lab, _ = ndimage.label(reach, structure=S8)
ids = np.unique(lab[seed & reach])
fill = np.isin(lab, ids[ids > 0])
say(f"fill (+{SLR:.0f} m, from the forced line): {fill.sum() * RES * RES / 1e6:,.0f} km2")

# ── 5. margin, cut at the lines again, holes, largest piece ──────────────────────────────────────────────
if MODE == "close":
    grown = ndimage.distance_transform_edt(~fill) * RES <= GROW
    near = ndimage.distance_transform_edt(grown) * RES > SHRINK
    near |= ndimage.distance_transform_edt(~fill) * RES <= MARGIN
else:
    near = ndimage.distance_transform_edt(~fill) * RES <= MARGIN
cand = near & ~bar & ~seam & inframe
lab, _ = ndimage.label(cand, structure=S8)
ids = np.unique(lab[fill & cand])
act = np.isin(lab, ids[ids > 0])
act = ndimage.binary_fill_holes(act | seam) & ~seam
lab, n = ndimage.label(act, structure=S8)
sz = ndimage.sum(np.ones_like(lab), lab, range(1, n + 1))
big = int(np.argmax(sz)) + 1
say(f"pieces {n}; dropped {(sz.sum() - sz[big - 1]) * RES * RES / 1e6:.2f} km2 outside the largest")
act = lab == big
say(f"ACTIVE (fill + {MARGIN:.0f} m): {act.sum() * RES * RES / 1e6:,.0f} km2")

# ── 6. checks ────────────────────────────────────────────────────────────────────────────────────────────
edge_frame = act & ~ndimage.binary_erosion(inframe, iterations=2)
say(f"active cells touching the bed frame edge: {edge_frame.sum()} ({edge_frame.sum() * RES * RES / 1e6:.2f} km2)")
ring = gpd.read_file(dom.region).to_crs(CRS).geometry.union_all()
ringm = rasterize([(ring, 1)], out_shape=(H, W), transform=T, fill=0, dtype="uint8").astype(bool) & ~seam
say(f"today's ring (land side of the line): {ringm.sum() * RES * RES / 1e6:,.0f} km2; "
    f"new-not-old {(act & ~ringm).sum() * RES * RES / 1e6:,.1f} km2; old-not-new {(ringm & ~act).sum() * RES * RES / 1e6:,.1f} km2")


def blobs(m, label, k=15):
    lab, n = ndimage.label(m, structure=S8)
    if n == 0:
        return
    sz = ndimage.sum(np.ones_like(lab), lab, range(1, n + 1)) * RES * RES / 1e6
    com = ndimage.center_of_mass(m, lab, range(1, n + 1))
    inv = pyproj.Transformer.from_crs(CRS, 4326, always_xy=True)
    say(f"  {label}: {n} pieces, largest:")
    for i in np.argsort(sz)[::-1][:k]:
        r_, c_ = com[i]
        lo, la = inv.transform(x0 + (c_ + 0.5) * RES, y1 - (r_ + 0.5) * RES)
        say(f"    {sz[i]:7.2f} km2  ({lo:.4f}, {la:.4f})")


blobs(act & ~ringm, "NEW (in rule, not in today's ring)")
blobs(ringm & ~act, "DROPPED (in today's ring, not in rule)")

with rasterio.open(dom.motf_tif) as s, WarpedVRT(s, crs=s.crs, transform=T, width=W, height=H,
                                                resampling=Resampling.max) as v:
    mo = v.read(1)  # 1 wet, 0 dry, 255 no data
motf = (mo == 1) & (zf > 0) & (zf < 90)
say(f"MOTF wet land {motf.sum() * RES * RES / 1e6:,.0f} km2: outside rule {(motf & ~act).sum() * RES * RES / 1e6:.2f} km2, "
    f"outside today's ring {(motf & ~ringm).sum() * RES * RES / 1e6:.2f} km2")
blobs(motf & ~act, "MOTF wet land OUTSIDE the rule", k=10)
hw = gpd.read_file(dom.hwm_geojson).to_crs(CRS)
rr = np.clip(((y1 - hw.geometry.y) / RES).astype(int), 0, H - 1)
cc = np.clip(((hw.geometry.x - x0) / RES).astype(int), 0, W - 1)
say(f"HWMs {len(hw)}: inside rule {act[rr, cc].sum()}, inside today's ring {ringm[rr, cc].sum()}")
for i in np.where(~act[rr, cc])[0]:
    g = hw.iloc[i]
    ll = gpd.GeoSeries([g.geometry], crs=CRS).to_crs(4326).iloc[0]
    say(f"    HWM outside rule: ({ll.x:.4f}, {ll.y:.4f}) {dict((k, g[k]) for k in list(hw.columns)[:3] if k != 'geometry')}")

# ── 7. outputs ───────────────────────────────────────────────────────────────────────────────────────────
prof = dict(driver="GTiff", width=W, height=H, count=1, dtype="uint8", crs=f"EPSG:{CRS}", transform=T, compress="deflate")
cls = np.zeros((H, W), "uint8")
cls[act] = 2
cls[fill] = 1
with rasterio.open(OUT / "active_rule.tif", "w", **prof) as d:
    d.write(cls, 1)
geoms = [shape(g) for g, v in shapes(act.astype("uint8"), mask=act, transform=T) if v == 1]
P = Polygon(max(geoms, key=lambda g: g.area).exterior)
gpd.GeoDataFrame(geometry=[P.simplify(RES)], crs=CRS).to_crs(4326).to_file(OUT / "active_rule.geojson", driver="GeoJSON")
np.savez_compressed(SCR / f"flood_fill_arrays_{MODE}.npz", act=act, fill=fill, zf=zf, WL=WL, seam=seam, bar=bar, excl=excl, inframe=inframe,
                    T=np.array(T)[:6], shape=np.array([H, W]))
say(f"wrote {OUT / 'active_rule.tif'} (1 fill, 2 margin) and active_rule.geojson ({len(P.exterior.coords)} vertices before simplify)")
log.close()
