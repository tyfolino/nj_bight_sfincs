"""Step 1b: the Model 3.0 computed area, option C (user decision 2026-12-19).

    active = the sea-reachable fill (NACCS Sandy peak + 3 m, + 500 m; `flood_fill_domain.py dilate`)
             + every NHDPlus HR catchment that drains into it,
             minus the CATCHMENTS upstream of the USGS inflow gauges (gauges_rule_nj3.py) (each river enters AT its gauge; the
             sea-reachable fill + 500 m always stays, user 12-19 after the Fable review);
             both upstream walks enter a minor-divergence flowline (NHDPlus Divergence = 2) but do not climb past it;
             harbour side of the NYC divide; landward of the forced line; holes filled; one piece.

Data: NHDPlus HR (Beta GDB, HU4 0203 + 0204, staged 2023-12-20; md5 in `../../dl` log), catchments keyed by
NHDPlusID, routed with NHDPlusFlow (From -> To). Gauges: USGS positions (`out_c/gauges_nj3.json`, by rule), snapped to the catchment
that holds them; the snap is checked against the USGS drainage area (VAA DivDASqKm, divergence-routed: TotDASqKm counts the D&R Canal as Delaware drainage, vs NWIS).
Read-only on the repo; outputs in `out_c/`.
"""

from __future__ import annotations

import json
from collections import defaultdict, deque
from pathlib import Path

import nj_sfincs  # noqa: F401
import geopandas as gpd
import numpy as np
import pandas as pd
import pyogrio
import rasterio
from rasterio.features import rasterize, shapes
from rasterio.transform import from_origin
from scipy import ndimage
from shapely.geometry import Polygon, shape

OUT = Path(__file__).resolve().parent / "out_c"
OUT.mkdir(exist_ok=True)
SCR = Path("/scratch/tpj8/grid_rules_2026-12-20_rulebed")
NHD = SCR / "dl/nhdplushr"
GDBS = [NHD / f"{h}/NHDPLUS_H_{h}_HU4_GDB.gdb" for h in ("0203", "0204")]
CRS, RES = 32618, 25.0
KM2 = RES * RES / 1e6
S8 = np.ones((3, 3), bool)
log = open(OUT / "build_c_domain.txt", "w")


def say(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    log.write(s + "\n")


# ── the fill grid, padded to an extended grid on the same 25 m lattice ───────────────────────────────────────
d = np.load(SCR / "flood_fill_arrays_dilate.npz")
T0 = rasterio.Affine(*d["T"])
H0, W0 = d["shape"]
PAD_W, PAD_E, PAD_N, PAD_S = 1600, 200, 800, 1000  # cells (40 / 5 / 20 / 25 km): room for catchments beyond the bed frame
H, W = H0 + PAD_N + PAD_S, W0 + PAD_W + PAD_E
T = from_origin(T0.c - PAD_W * RES, T0.f + PAD_N * RES, RES, RES)


def pad(a, fillv):
    out = np.full((H, W), fillv, a.dtype)
    out[PAD_N:PAD_N + H0, PAD_W:PAD_W + W0] = a
    return out


fill, actA, seam, zf = pad(d["fill"], False), pad(d["act"], False), pad(d["seam"], False), pad(d["zf"], np.float32(99))
inframe = pad(d["inframe"], False)  # a bed exists (flood_fill_domain.py); zf < 90 also dropped ground above 90 m
nycm = pad(d["excl"], False)  # the divide with neighbour water (flood_fill_domain.py 3b; was the hand NYC box)
# the sea side of the forced line, extended over the pad (the fill's seam only covers the bed frame)
import sys  # noqa: E402

import pyproj  # noqa: E402

from nj_sfincs import domain as D  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from forced_line_nj3 import nj3_domain  # noqa: E402

tf = pyproj.Transformer.from_crs(4326, CRS, always_xy=True)
sea = D.sea_polygon(nj3_domain())
xs, ys = tf.transform([c[0] for c in sea[1]], [c[1] for c in sea[1]])
seam = rasterize([(Polygon(zip(xs, ys)).buffer(0), 1)], out_shape=(H, W), transform=T, fill=0, dtype="uint8").astype(bool)
say(f"extended grid {W} x {H} at {RES:.0f} m")

# ── catchments, flow table, VAA ──────────────────────────────────────────────────────────────────────────────
cat, flow, vaa = [], [], []
for g in GDBS:
    c = pyogrio.read_dataframe(g, layer="NHDPlusCatchment", columns=["NHDPlusID", "SourceFC", "AreaSqKm"])
    cat.append(c.to_crs(CRS))
    flow.append(pyogrio.read_dataframe(g, layer="NHDPlusFlow", columns=["FromNHDPID", "ToNHDPID"], read_geometry=False))
    vaa.append(pyogrio.read_dataframe(g, layer="NHDPlusFlowlineVAA", columns=["NHDPlusID", "TotDASqKm", "DivDASqKm", "StreamOrde", "Divergence"],
                                      read_geometry=False))
cat = pd.concat(cat, ignore_index=True)
flow = pd.concat(flow, ignore_index=True)
vaa = pd.concat(vaa, ignore_index=True).drop_duplicates("NHDPlusID").set_index("NHDPlusID")
n_nan = int(cat.NHDPlusID.isna().sum())
cat = cat.dropna(subset=["NHDPlusID"])
cat = cat.reset_index(drop=True)
cat["k"] = np.arange(1, len(cat) + 1, dtype="int32")
flow = flow.fillna(0)
say(f"catchments {len(cat):,} ({n_nan} without an NHDPlusID dropped); flow rows {len(flow):,}")
kr = rasterize([(g, k) for g, k in zip(cat.geometry, cat.k)], out_shape=(H, W), transform=T, fill=0, dtype="int32")
say("catchments rasterised")
id_of = dict(zip(cat.k, cat.NHDPlusID.astype("int64")))
k_of = {v: k for k, v in id_of.items()}

up = defaultdict(list)  # To -> [From]
for f_, t_ in zip(flow.FromNHDPID.astype("int64"), flow.ToNHDPID.astype("int64")):
    if f_ and t_:
        up[t_].append(f_)

# ── gauges: snap to the catchment holding them, check the drainage area ──────────────────────────────────────
gj = json.load(open(OUT / "gauges_nj3.json"))  # gauges_rule_nj3.py (the rule; was the inherited 61)
gg = gpd.GeoDataFrame(gj, geometry=gpd.points_from_xy([x["glon"] for x in gj], [x["glat"] for x in gj]), crs=4326).to_crs(CRS)
gr = ((T.f - gg.geometry.y) / RES).astype(int)
gc = ((gg.geometry.x - T.c) / RES).astype(int)
gg["usgs_da_km2"] = pd.to_numeric(gg.da_mi2, errors="coerce") * 2.58999
# Rule: the gauge snaps to the NEAREST NHDPlus HR flowline within 500 m whose divergence-routed drainage area matches
# the USGS area within 10 %; failing that within 25 %; failing that the closest area match within 500 m (the 10 % tier
# keeps a gauge just above a confluence on its own reach: Elizabeth at Ursino Lake). (12-19 first pass took the best area match in a 500 m catchment window,
# which put Great Egg at Folsom on a reach whose flowline starts 2.5 km downstream of the gauge.)
SNAP_M, DA_TOLS = 500.0, (1.10, 1.25)
fls = pd.concat([pyogrio.read_dataframe(g, layer="NHDFlowline", columns=["NHDPlusID"]) for g in GDBS], ignore_index=True)
fls = gpd.GeoDataFrame(fls, geometry=fls.geometry, crs=fls.crs).to_crs(CRS).dropna(subset=["NHDPlusID"])
fls["NHDPlusID"] = fls.NHDPlusID.astype("int64")
fls["da"] = fls.NHDPlusID.map(vaa.DivDASqKm)
# (A canal clause was tested 12-19 and DROPPED by the user: it also cut ~109 km2 of real drainage: PA behind the
# Delaware Canal, Pine Barrens bog canals. The D&R Canal's own drainage to the Raritan stays, as NHDPlus routes it.)
sidx = fls.sindex
ks, nid, dsnap = [], [], []
for gp, da in zip(gg.geometry, gg.usgs_da_km2):
    near = fls.iloc[sidx.query(gp.buffer(SNAP_M))].copy()
    near["d"] = near.geometry.distance(gp)
    near = near[(near.d <= SNAP_M) & np.isfinite(near.da)]
    pick = None
    for tol in DA_TOLS:
        ok = near[(near.da / da <= tol) & (da / near.da <= tol)]
        if len(ok):
            pick = ok.loc[ok.d.idxmin()]
            break
    if pick is None and len(near):
        pick = near.loc[(np.log(near.da / da)).abs().idxmin()]
    if pick is None:
        ks.append(0); nid.append(None); dsnap.append(np.nan)
        continue
    nid.append(int(pick.NHDPlusID)); ks.append(int(k_of.get(int(pick.NHDPlusID), 0))); dsnap.append(round(float(pick.d), 0))
gg["k"], gg["nhdplusid"], gg["snap_m"] = ks, nid, dsnap
say(f"gauge -> flowline snap distance m: p50 {np.nanmedian(dsnap):.0f}, max {np.nanmax(dsnap):.0f}; "
    f"{sum(1 for k in ks if not k)} without a catchment")
gg["nhd_da_km2"] = gg.nhdplusid.map(vaa.DivDASqKm)
gg["da_ratio"] = gg.nhd_da_km2 / gg.usgs_da_km2
say("gauge snaps (NHD total drainage area / USGS drainage area):")
for _, r in gg.sort_values("da_ratio").iterrows():
    flag = "" if 0.8 <= r.da_ratio <= 1.25 else "   <-- CHECK"
    say(f"  {r.site} {r['name'][:40]:40s} NHD {r.nhd_da_km2:9.1f}  USGS {r.usgs_da_km2:9.1f}  ratio {r.da_ratio:5.2f}{flag}")
gauge_ids = set(gg.nhdplusid.dropna().astype("int64"))

# ── neighbour-water lines (forced cuts + closures): routing stops there too ─────────────────────────────────
# Water from beyond a forced cut (the Hudson above 40.860, the East River past Hell Gate, Chesapeake via the C&D)
# already enters through the NACCS water level; Jamaica Bay and Rehoboth Bay are other basins.
NEIGH = ["hudson_cut", "hell_gate_cut", "cd_canal", "jamaica_bay", "cape_henlopen", "henlopen_atlantic"]
nl = gpd.read_file(Path(__file__).resolve().parent / "out/table_s1_lines_firstpass.geojson").to_crs(CRS)
nl = nl[nl.name.isin(NEIGH)]
nbar = rasterize([(x.buffer(40), 1) for x in nl.geometry], out_shape=(H, W), transform=T, fill=0, dtype="uint8").astype(bool)
cross_ids = {id_of[k] for k in np.unique(kr[nbar]) if k}
stop_ids = gauge_ids | cross_ids
say(f"neighbour lines {len(nl)}; catchments crossing them {len(cross_ids)} (routing stops there)")

# ── route: upstream from every catchment touching the fill, never past a gauge or a neighbour line ──────────
seeds = set(np.unique(kr[fill])) - {0}
seed_ids = {id_of[k] for k in seeds}
gauge_ids_all = gauge_ids
gauge_ids = stop_ids
# Both walks enter a minor-divergence flowline (NHDPlus Divergence = 2) but do not climb past it (the DivDA
# convention).
minor = set(vaa.index[vaa.Divergence == 2].astype("int64"))
keep, q = set(seed_ids), deque(seed_ids - gauge_ids)
while q:
    i = q.popleft()
    for j in up.get(i, ()):
        if j not in keep:
            keep.add(j)
            if j not in gauge_ids and j not in minor:
                q.append(j)
# strictly upstream of a gauge (also guards seeds lying above a gauge). The walk enters a minor-divergence flowline
# (NHDPlus Divergence = 2) but does not climb past it: the gauge's basin is its divergence-routed (DivDA) basin.
# Without this, the Oswego gauge's basin climbed a Harrisville bog channel into the West Branch Wading and cut that
# river's own reach - sea-reached fill included - out of the domain.
above = set()
q = deque(gauge_ids_all)  # ONLY gauges cut ground out; a neighbour-line stop only stops the climb (12-19 fix:
# starting here from the Cape Henlopen crossing catchments cut ~103 km2 of flood-fill ground at Lewes / the Broadkill)
while q:
    i = q.popleft()
    for j in up.get(i, ()):
        if j not in above and j not in gauge_ids:
            above.add(j)
            if j not in minor:
                q.append(j)
keep_k = np.array(sorted(k_of[i] for i in keep - above if i in k_of), dtype="int32")
above_k = np.array(sorted(k_of[i] for i in above if i in k_of), dtype="int32")
say(f"seed catchments {len(seeds):,}; kept upstream {len(keep):,}; above a gauge {len(above):,}")

# ── assemble ─────────────────────────────────────────────────────────────────────────────────────────────────
abovem = np.isin(kr, above_k)
# the gauge cut removes CATCHMENTS only: the sea-reachable fill + 500 m (actA) always stays (user 12-19)
cut = abovem & ~actA
m = ((np.isin(kr, keep_k) & ~abovem) | actA) & ~seam & ~nycm & ~nbar
lab, _ = ndimage.label(m, structure=S8)
ids = np.unique(lab[fill & m])
m = np.isin(lab, ids[ids > 0])
m = ndimage.binary_fill_holes(m | seam) & ~seam & ~cut & ~nycm & ~nbar
lab, n = ndimage.label(m, structure=S8)
sz = ndimage.sum(np.ones_like(lab), lab, range(1, n + 1))
m = lab == (int(np.argmax(sz)) + 1)
say(f"ACTIVE (C): {m.sum() * KM2:,.0f} km2 (A {actA.sum() * KM2:,.0f}); outside today's bed frame {(m & ~inframe).sum() * KM2:,.0f} km2")
g_in = m[gr, gc]
say(f"gauges inside the domain (on its edge cell): {int(g_in.sum())} of {len(gg)}")
low = m & inframe & (zf < 10)
cells = int(low.sum() * KM2 * 100 + (m & ~low).sum() * KM2 * 25)
cellsA = int((actA & (zf < 10)).sum() * KM2 * 100 + (actA & ~(zf < 10)).sum() * KM2 * 25)
say(f"land/water cells at 100 m (< 10 m) / 200 m (above or outside the frame): C ~{cells:,} vs A ~{cellsA:,} "
    f"(+{(cells - cellsA):,}, before the 50 / 25 / 12.5 m refinements, which are unchanged by the margin)")

cls = np.zeros((H, W), "uint8")
cls[m] = 3
cls[m & actA] = 2
cls[m & fill] = 1
with rasterio.open(OUT / "active_c.tif", "w", driver="GTiff", width=W, height=H, count=1, dtype="uint8",
                   crs=f"EPSG:{CRS}", transform=T, compress="deflate") as dst:
    dst.write(cls, 1)
geoms = [shape(g) for g, v in shapes(m.astype("uint8"), mask=m, transform=T) if v == 1]
P = max(geoms, key=lambda g: g.area)  # WITH its holes (the basins above gauges are holes)
gpd.GeoDataFrame(geometry=[P.simplify(RES)], crs=CRS).to_crs(4326).to_file(OUT / "active_c.geojson", driver="GeoJSON")
gg.drop(columns="geometry").to_csv(OUT / "gauges_snapped.csv", index=False)
np.savez_compressed(SCR / "c_domain.npz", m=m, fill=fill, actA=actA, T=np.array(T)[:6], shape=np.array([H, W]))
say("wrote out_c/active_c.tif (1 fill, 2 margin, 3 catchments), active_c.geojson, gauges_snapped.csv")
log.close()
