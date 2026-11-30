"""The three bed fixes of the 11-29 Fable audit (logs/bed_audit_fable_2026-11-29/README.md), as NEW lower-only overlay
files (apply as <key>:min, LAST). The v1 files are never touched (final_cooper and its runs record them).

    python -I logs/bed_fixes_2026-11-29/build_overlays_v2.py [--force]       (compute node; ~1 min)

A  raritan_upper_channel_v2.tif   (beside v1, /scratch/.../hackensack_bed_2026-11-23/overlay/; v1's grid, = v1 + 2 bridges)
   gap 1 (Sayreville bend, 446 m between the Crab Island Reach and Northwest Reach DRGARE polygons): a CHART gap, not the
     builder's — the ENC (US5NYCAB) has no dredged area through the bend; it charts the bend as DEPARE 2-5 m (one
     connected 12.5 ha polygon touching both reaches; the fairway object does not cross it either). Bridge = the shortest
     pixel path from the Crab Island paint to the Northwest paint INSIDE that DEPARE (>= 2 m) and the NHD river polygon,
     buffered to 60 m (the reach ends are 61 m wide), at the shallower adjoining reach floor, -4.76 m NAVD88 (3.8 m below
     MLLW: inside the chart's 2-5 m band). Bracket NOT built: the DEPARE's lower bound, 2.0 m below MLLW = -2.91 m.
   gap 2 (132 m at the slot start): the BUILDER's — s5_build_overlay.py starts the 40 m slot at chain s = 18,300 m, but
     the "Raritan River" DRGARE ends ~130 m before it along the chain. Bridge = the same 40 m slot from 100 m inside the
     polygon's upstream end to s = 18,350 m, at the polygon's floor -3.97 m.
B  hackensack_drgare1971_v2.tif   (beside v1; a grid extended south, = v1 + the extension)
   The S2 paint stops at the DRGARE's south edge (lat 40.8487); the engine's link at 40.8483-40.8486 takes the higher of
   the two half-window minima (hydromt subgrid_q_table: zmin = max(zmin_a, zmin_b)), and the downstream face's north
   half holds no deep pixel -> a -1.97 m lip. Extension = the chart's DEPARE (>= 2 m) inside the NHD Hackensack polygon,
   within 140 m south of the DRGARE's end, at v1's own rule (3.3 m below MLLW, -4.38 m); v1's guards (z < -1, the 2012
   bed < 0 and > 0.25 m above the paint) + the same against the final 2026 bed.
C  bigtimber_clements_slot_v1.tif (/scratch/.../bed_fixes_2026-11-29/overlay/)
   Big Timber Creek at Clements Bridge Rd (39.8334, -75.0704): riverbed_hier_bigtimber_v4 paints the creek at -3.8 m on
   both sides and stops 67 m apart across the crossing; under it the beds hold the 2020s lidar deck (2.4-9.7 m, 2026)
   and a flat ~0 m water surface (both beds). deck_fix_v4b's rule (deck pixels to their own bank) would leave that ~0 m
   flat; so: a 16 m slot on the line joining the two reach thalwegs (the deepest painted pixel within 30 m of each end),
   10 m into each reach, floor linear between the two ends' p10 (-3.80 / -3.78 m). Lower-only; no bed guard (the deck
   must go), confined to the slot.
4 m, EPSG:32618, float32, nodata -9999, m NAVD88. Prints a summary; writes build_overlays_v2.log beside this file.
"""
import json
import os
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from pyproj import Transformer
from rasterio.features import rasterize
from rasterio.transform import from_origin
from scipy import ndimage
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
from shapely.geometry import LineString, Point, box, shape
from shapely.ops import substring, unary_union
from shapely.ops import transform as shp_transform

REPO = Path("/cache/home/tpj8/nj_bight_sfincs")
HERE = REPO / "logs/bed_fixes_2026-11-29"
OV = Path("/scratch/tpj8/nj_bight_sfincs_data/hackensack_bed_2026-11-23/overlay")
OVB = Path("/scratch/tpj8/nj_bight_sfincs_data/bed_fixes_2026-11-29/overlay")
RB = REPO / "data/elevation_v4/riverbeds"
RT = REPO / "logs/raritan_tide_2026-11-27"
HK = REPO / "logs/hackensack_fable_2026-11-23/bed"
BED = {"2012": REPO / "experiments/nj2w_bed2012/_subgrid_nj2_2012/subgrid/dep_subgrid_merged.tif",
       "2026f": REPO / "experiments/nj2w_bed2026/_subgrid_nj2_2026_final_cooper/subgrid/dep_subgrid_merged.tif"}
ND, RES = -9999.0, 4.0
T = Transformer.from_crs(4326, 32618, always_xy=True)
TI = Transformer.from_crs(32618, 4326, always_xy=True)
FORCE = "--force" in sys.argv
LOG = []


def say(s=""):
    print(s, flush=True)
    LOG.append(str(s))


def to_utm(g):
    return shp_transform(lambda x, y, z=None: T.transform(x, y), g)


def bed_at(path, X, Y):
    """Sample a (rotated) merged bed through its affine (CLAUDE.md §5: never x0 + col*res)."""
    with rasterio.open(path) as r:
        v = np.array([q[0] for q in r.sample(zip(X, Y))], "f4")
    v[(v < -900) | (v > 9000)] = np.nan
    return v


def pixel_xy(tr, shape_):
    cc, rr = np.meshgrid(np.arange(shape_[1]) + 0.5, np.arange(shape_[0]) + 0.5)
    X, Y = tr * (cc, rr)
    return np.asarray(X), np.asarray(Y)


def write(path, z, tr, note):
    if path.exists() and not FORCE:
        raise SystemExit(f"🔴 {path} exists — refusing (pass --force to rebuild)")
    path.parent.mkdir(parents=True, exist_ok=True)
    a = np.where(np.isfinite(z), z, ND).astype("f4")
    tmp = path.with_suffix(".tif.tmp")
    with rasterio.open(tmp, "w", driver="GTiff", height=a.shape[0], width=a.shape[1], count=1, dtype="float32",
                       crs="EPSG:32618", transform=tr, nodata=ND, compress="deflate", tiled=True) as w:
        w.write(a, 1)
        w.update_tags(SOURCE=note, UNIT="m+NAVD88", SCRIPT=str(Path(__file__).relative_to(REPO)),
                      APPLY="--overlay <key>:min (lower-only), LAST")
    os.replace(tmp, path)
    return path


def components(paint, dil_m=8.0):
    k = max(1, int(round(dil_m / RES)))
    lab, n = ndimage.label(ndimage.binary_dilation(paint, iterations=k), structure=np.ones((3, 3)))
    return n


# ── A. Raritan ─────────────────────────────────────────────────────────────────────────────────────────────────────
say("== A. raritan_upper_channel_v2")
with rasterio.open(OV / "raritan_upper_channel_v1.tif") as r:
    v1 = r.read(1).astype("f4")
    trA = r.transform
v1[v1 == ND] = np.nan
X, Y = pixel_xy(trA, v1.shape)
chan = to_utm(unary_union([shape(f["geometry"]) for nm in ("nhd_area_raritan_h05647.geojson",
                                                         "nhd_area_raritan_above_new_brunswick.geojson")
                           for f in json.load(open(RB / nm))["features"]])).buffer(10)
inside = rasterize([(chan, 1)], out_shape=v1.shape, transform=trA, fill=0).astype(bool)
dr = gpd.read_file(RT / "enc/drgare.geojson").to_crs(32618)
G = {o: unary_union(list(dr[dr.OBJNAM == o].geometry)) for o in ("Crab Island Reach", "Northwest Reach", "Raritan River")}
dep = gpd.read_file(RT / "enc/depare.geojson").to_crs(32618)
bend = to_utm(box(-74.362, 40.474, -74.348, 40.488))
deep = unary_union([g for g, d1 in zip(dep.geometry, dep.DRVAL1) if d1 is not None and float(d1) >= 2.0]).intersection(bend)
pieces = [p for p in getattr(deep, "geoms", [deep]) if p.buffer(2).intersects(G["Crab Island Reach"])
          and p.buffer(2).intersects(G["Northwest Reach"])]
assert len(pieces) == 1, f"expected ONE DEPARE >= 2 m piece joining both reaches, got {len(pieces)}"
deepm = rasterize([(pieces[0], 1)], out_shape=v1.shape, transform=trA, fill=0).astype(bool) & inside
say(f"   gap 1: ENC DEPARE >= 2 m piece joining Crab Island <-> Northwest: {pieces[0].area / 1e4:.2f} ha "
    f"({deepm.sum() * RES * RES / 1e4:.2f} ha inside the NHD polygon); "
    f"polygon gap {G['Crab Island Reach'].distance(G['Northwest Reach']):.0f} m")
crab = np.isfinite(v1) & rasterize([(G["Crab Island Reach"], 1)], out_shape=v1.shape, transform=trA, fill=0).astype(bool)
nw = np.isfinite(v1) & rasterize([(G["Northwest Reach"], 1)], out_shape=v1.shape, transform=trA, fill=0).astype(bool)
walk = deepm | crab | nw
ii = -np.ones(v1.shape, int)
ii[walk] = np.arange(walk.sum())
rr, cc = np.nonzero(walk)
rows, cols, wts = [], [], []
for dr_, dc_ in ((0, 1), (1, 0), (1, 1), (1, -1)):
    r2, c2 = rr + dr_, cc + dc_
    ok = (r2 >= 0) & (r2 < v1.shape[0]) & (c2 >= 0) & (c2 < v1.shape[1])
    ok[ok] &= walk[r2[ok], c2[ok]]
    rows += [ii[rr[ok], cc[ok]]]
    cols += [ii[r2[ok], c2[ok]]]
    wts += [np.full(ok.sum(), np.hypot(dr_, dc_))]
gph = csr_matrix((np.concatenate(wts), (np.concatenate(rows), np.concatenate(cols))), shape=(walk.sum(),) * 2)
src = ii[crab]
dist, pred, srcs = dijkstra(gph, directed=False, indices=src, min_only=True, return_predecessors=True)
tgt = ii[nw]
t = tgt[np.argmin(dist[tgt])]
assert np.isfinite(dist[t]), "no path inside the DEPARE >= 2 m piece"
path = [t]
while pred[path[-1]] >= 0:
    path.append(pred[path[-1]])
pr, pc = rr[path], cc[path]
pxy = np.c_[X[pr, pc], Y[pr, pc]]
# the bridge: the stretch of the path OUTSIDE both DRGARE paints, + 30 m into each, as a 60 m corridor
out_i = np.flatnonzero(~(crab[pr, pc] | nw[pr, pc]))
k0, k1 = max(out_i.min() - int(30 / RES), 0), min(out_i.max() + int(30 / RES), len(path) - 1)
bline = LineString(pxy[k0:k1 + 1])
corr = bline.buffer(30.0)
cm = rasterize([(corr, 1)], out_shape=v1.shape, transform=trA, fill=0).astype(bool) & deepm
Z1 = float(np.nanmax([np.nanmin(v1[crab]), np.nanmin(v1[nw])]))   # the shallower adjoining floor
assert abs(Z1 + 4.76) < 0.02, Z1
br1 = np.where(cm, Z1, np.nan)
la_ = TI.transform(*pxy[out_i[[0, -1]]].T)
say(f"   gap 1 bridge: path {len(out_i) * RES:.0f}+ m outside the DRGARE paints "
    f"({la_[1][0]:.5f},{la_[0][0]:.5f} -> {la_[1][1]:.5f},{la_[0][1]:.5f}), corridor 60 m ∩ DEPARE ∩ NHD: "
    f"{np.isfinite(br1).sum() * RES * RES / 1e4:.2f} ha at {Z1:+.2f} m (new pixels "
    f"{(np.isfinite(br1) & ~np.isfinite(v1)).sum()})")
# gap 2
st = pd.read_csv(RT / "stations.csv")
line = LineString(np.c_[st.x, st.y])
rv = G["Raritan River"]
s_end = max(line.project(Point(p)) for p in rv.exterior.coords)
s_a = s_end - 100.0
br2 = np.full(v1.shape, np.nan, "f4")
Z2 = float(np.nanmin(v1[np.isfinite(v1) & rasterize([(rv, 1)], out_shape=v1.shape, transform=trA, fill=0).astype(bool)]))
for s_ in np.arange(s_a, 18350.0, 25.0):
    seg = substring(line, s_, min(s_ + 25.0, 18350.0)).buffer(20.0, cap_style=2)
    m = rasterize([(seg, 1)], out_shape=v1.shape, transform=trA, fill=0).astype(bool) & inside
    br2[m] = np.fmin(br2[m], Z2)
say(f"   gap 2 bridge: the 'Raritan River' DRGARE ends at chain s {s_end:.0f} m; the v1 slot starts at 18300 -> slot "
    f"{s_a:.0f} -> 18350 m at {Z2:+.2f} m, 40 m wide ∩ NHD: new pixels {(np.isfinite(br2) & ~np.isfinite(v1)).sum()}")
v2 = np.fmin(np.fmin(v1, br1), br2)
xs_edge = T.transform(-74.3295, 40.49)[0]
v2[X > xs_edge] = np.nan          # v1's guard: nothing east of the surveyed reach
v2[v2 >= -1.5] = np.nan           # v1's guard
assert np.array_equal(np.isfinite(v1), np.isfinite(v1) & np.isfinite(v2)) and np.allclose(v1[np.isfinite(v1)], v2[np.isfinite(v1)]), \
    "v2 must equal v1 wherever v1 paints"
n1, n2 = components(np.isfinite(v1)), components(np.isfinite(v2))
say(f"   paint components (8 m dilation): v1 {n1} -> v2 {n2}   (one = the channel is continuous in the overlay)")
pA = write(OV / "raritan_upper_channel_v2.tif", v2, trA,
           "raritan_upper_channel_v1 + 2 bridges (logs/bed_fixes_2026-11-29/build_overlays_v2.py): gap 1 = ENC US5NYCAB "
           "DEPARE 2-5 m at the Sayreville bend, 60 m corridor at -4.76 m (Crab Island Reach floor); gap 2 = the 40 m slot "
           "extended into the 'Raritan River' DRGARE at -3.97 m")
say(f"   wrote {pA}: {np.isfinite(v2).sum() * RES * RES / 1e4:.1f} ha (v1 {np.isfinite(v1).sum() * RES * RES / 1e4:.1f} ha)")

# ── B. Hackensack S2 ───────────────────────────────────────────────────────────────────────────────────────────────
say("\n== B. hackensack_drgare1971_v2")
with rasterio.open(OV / "hackensack_drgare1971_v1.tif") as r:
    h1 = r.read(1).astype("f4")
    trB1 = r.transform
h1[h1 == ND] = np.nan
drh = gpd.read_file(HK / "enc_DRGARE.geojson")
drh = drh[drh.SORDAT.astype(str).str.startswith("1971")].to_crs(32618)
D71 = unary_union(list(drh.geometry))
depH = gpd.read_file(HK / "enc_DEPARE.geojson").to_crs(32618)
nhdH = to_utm(unary_union([shape(f["geometry"]) for f in json.load(open(RB / "nhd_area_hackensack_charted.geojson"))["features"]]))
ymin = D71.bounds[1]
south = to_utm(box(-74.05, 40.840, -74.02, 40.8495)).intersection(D71.buffer(140.0))
south = south.difference(D71)
south = south.intersection(box(D71.bounds[0] - 500, ymin - 200, D71.bounds[2] + 500, ymin + 5))
deepH = unary_union([g for g, d1 in zip(depH.geometry, depH.DRVAL1) if d1 is not None and float(d1) >= 2.0])
ext = south.intersection(deepH).intersection(nhdH)
say(f"   extension zone (DEPARE >= 2 m ∩ NHD, <= 140 m south of the DRGARE end at y {ymin:.0f}): {ext.area / 1e4:.2f} ha")
# a grid that holds v1 + the extension (v1's origin kept, rows added at the south)
x0, y1 = trB1.c, trB1.f
y0 = min(y1 - h1.shape[0] * RES, np.floor((ext.bounds[1] - 20) / RES) * RES)
H2 = int(round((y1 - y0) / RES))
trB = from_origin(x0, y1, RES, RES)
hb = np.full((H2, h1.shape[1]), np.nan, "f4")
hb[: h1.shape[0]] = h1
XB, YB = pixel_xy(trB, hb.shape)
em = rasterize([(ext, 1)], out_shape=hb.shape, transform=trB, fill=0).astype(bool) & ~np.isfinite(hb)
ml = pd.read_csv(REPO / "data/elevation_v4/riverbeds/vdatum_mllw_hackensack_charted.csv").dropna()
lat = TI.transform(XB[em], YB[em])[1]
zf = (-3.3 + np.interp(lat, ml.lat, ml.mllw_navd88_m)).astype("f4")
b12 = bed_at(BED["2012"], XB[em], YB[em])
b26 = bed_at(BED["2026f"], XB[em], YB[em])
g = (zf < -1.0) & (b12 < 0.0) & (zf < b12 - 0.25) & (b26 < 0.0)
vals = np.where(g, zf, np.nan)
hb[em] = vals
say(f"   extension: {em.sum()} candidate px, {int(np.isfinite(vals).sum())} painted ({np.isfinite(vals).sum() * 16 / 1e4:.2f} ha), "
    f"floor {np.nanmin(vals):+.2f}..{np.nanmax(vals):+.2f}; guard drops {int((~g).sum())} "
    f"(of them 2026-bed >= 0: {int(((b26 >= 0) | ~np.isfinite(b26)).sum())}); "
    f"lowering vs the final 2026 bed p50 {np.nanmedian((b26 - vals)[g]):.2f} m")
la2 = TI.transform(XB[em][g], YB[em][g])[1]
say(f"   extension lat {la2.min():.5f}..{la2.max():.5f} (v1 starts at {TI.transform(D71.centroid.x, ymin)[1]:.5f})")
pB = write(OV / "hackensack_drgare1971_v2.tif", hb, trB,
           "hackensack_drgare1971_v1 + its extension <= 140 m south into the ENC DEPARE 2-5 m (logs/bed_fixes_2026-11-29/"
           "build_overlays_v2.py): the same 3.3 m below MLLW rule and v1's guards, + the final 2026 bed < 0")
say(f"   wrote {pB}: {np.isfinite(hb).sum() * 16 / 1e4:.2f} ha (v1 {np.isfinite(h1).sum() * 16 / 1e4:.2f} ha)")

# ── C. Big Timber Creek slot ───────────────────────────────────────────────────────────────────────────────────────
say("\n== C. bigtimber_clements_slot_v1")
bx, by = T.transform(-75.0704, 39.8334)
with rasterio.open(RB / "riverbed_hier_bigtimber_v4.tif") as r:
    rc, cc0 = r.index(bx, by)
    N = 60
    w = rasterio.windows.Window(cc0 - N, rc - N, 2 * N + 1, 2 * N + 1)
    a = r.read(1, window=w)
    trw = r.window_transform(w)
a = np.where(a == ND, np.nan, a)
lab, n = ndimage.label(np.isfinite(a), structure=np.ones((3, 3)))
Xw, Yw = pixel_xy(trw, a.shape)
d_br = np.hypot(Xw - bx, Yw - by)
near = sorted({int(lab[i]) for i in zip(*np.nonzero((d_br < 80) & np.isfinite(a)))})
assert len(near) == 2, f"expected two painted reaches within 80 m of the bridge, got {near}"
pts = {k: (Xw[lab == k], Yw[lab == k], a[lab == k]) for k in near}
from scipy.spatial import cKDTree  # noqa: E402

kA, kB = near
tB = cKDTree(np.c_[pts[kB][0], pts[kB][1]])
dd, jj = tB.query(np.c_[pts[kA][0], pts[kA][1]])
j = int(np.argmin(dd))
endA = np.array([pts[kA][0][j], pts[kA][1][j]])
endB = np.array([pts[kB][0][jj[j]], pts[kB][1][jj[j]]])
ends, zs = [], []
for k, e in ((kA, endA), (kB, endB)):
    m = np.hypot(pts[k][0] - e[0], pts[k][1] - e[1]) < 30
    i = np.argmin(np.where(m, pts[k][2], np.inf))
    ends.append(np.array([pts[k][0][i], pts[k][1][i]]))
    zs.append(float(np.percentile(pts[k][2][m], 10)))
u = (ends[1] - ends[0]) / np.linalg.norm(ends[1] - ends[0])
p0, p1 = ends[0] - 10 * u, ends[1] + 10 * u
L = np.linalg.norm(p1 - p0)
slot = LineString([p0, p1]).buffer(8.0, cap_style=2)
x0, y0, x1, y1 = slot.bounds
x0, y1 = np.floor(x0 / RES) * RES - 8, np.ceil(y1 / RES) * RES + 8
Wc, Hc = int(np.ceil((x1 - x0 + 16) / RES)), int(np.ceil((y1 - y0 + 16) / RES))
trC = from_origin(x0, y1, RES, RES)
sm = rasterize([(slot, 1)], out_shape=(Hc, Wc), transform=trC, fill=0).astype(bool)
XC, YC = pixel_xy(trC, (Hc, Wc))
f = np.clip(((XC - p0[0]) * u[0] + (YC - p0[1]) * u[1]) / L, 0, 1)
zc = np.where(sm, zs[0] + f * (zs[1] - zs[0]), np.nan).astype("f4")
b26c = bed_at(BED["2026f"], XC[sm], YC[sm])
b12c = bed_at(BED["2012"], XC[sm], YC[sm])
say(f"   reaches {kA} / {kB}: gap {dd[j]:.0f} m between the paints; thalweg ends {TI.transform(*ends[0])[::-1]} / "
    f"{TI.transform(*ends[1])[::-1]}; slot {L:.0f} m x 16 m, floor {zs[0]:+.2f} -> {zs[1]:+.2f}")
say(f"   bed in the slot: final 2026 p50 {np.nanmedian(b26c):+.2f} max {np.nanmax(b26c):+.2f}; 2012 p50 {np.nanmedian(b12c):+.2f} "
    f"max {np.nanmax(b12c):+.2f}; pixels lowered (2026) {int((zc[sm] < b26c).sum())} of {sm.sum()}")
pC = write(OVB / "bigtimber_clements_slot_v1.tif", zc, trC,
           "Big Timber Creek at Clements Bridge Rd: a 16 m slot joining the two riverbed_hier_bigtimber_v4 reaches across "
           "the crossing (deck + flat water surface), floor linear between the reach ends' p10 (logs/bed_fixes_2026-11-29/"
           "build_overlays_v2.py)")
say(f"   wrote {pC}")

(HERE / "build_overlays_v2.log").write_text("\n".join(LOG) + "\n")
