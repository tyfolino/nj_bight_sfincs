"""Step 1 (after flood_fill_domain.py, before build_c_domain.py): the inflow gauges, BY RULE (user 12-19 evening).

    Rivers enter at every USGS stream gauge (NWIS site type ST) that published daily mean discharge (00060) on each
    day of 27-31 Oct 2012 and whose NHDPlus HR flowline, followed downstream along the main path, reaches the
    sea-reachable fill without crossing a Table S1 line or the divide with neighbour water; on each river only the
    most downstream such gauge is kept.

Snap = build_c_domain.py's tiered nearest-flowline rule. Candidates: data/grid_rules_nj3/nwis_2012-10/candidates_nwis.csv
(NWIS site + dv services, NJ PA DE NY MD; parsed by gauges_rule/parse_nwis.py). Developed and tested in
../gauges_rule/ (apply_rule.py, REPORT.md: 65 gauges, 57 of the inherited 61). Writes out_c/gauges_nj3.json
(site, name, glon, glat, da_mi2) and out_c/gauges_nj3_candidates.csv.

    PYTHONPATH=$PWD python logs/grid_rules_2026-12-20_rulebed/step1/gauges_rule_nj3.py
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

import nj_sfincs  # noqa: F401  (pyproj before hydromt; harmless here)
import geopandas as gpd
import numpy as np
import pandas as pd
import pyogrio
import rasterio
import shapely
from rasterio.features import rasterize

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
STEP1 = HERE
NWIS = REPO / "data/grid_rules_nj3/nwis_2012-10"
NHD = Path("/scratch/tpj8/grid_rules_2026-12-20_rulebed/dl/nhdplushr")
GDBS = [NHD / f"{h}/NHDPLUS_H_{h}_HU4_GDB.gdb" for h in ("0203", "0204")]
CRS = 32618
SNAP_M, DA_TOLS = 500.0, (1.10, 1.25)
log = open(HERE / "out_c/gauges_rule_nj3.txt", "w")


def say(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    log.write(s + "\n")


# ── the sea-reachable fill and the divide (flood_fill_domain.py) ────────────────────────────────────────────────
dff = np.load("/scratch/tpj8/grid_rules_2026-12-20_rulebed/flood_fill_arrays_dilate.npz")
T = rasterio.Affine(*dff["T"])
H, W = (int(v) for v in dff["shape"])
cls = np.where(dff["fill"], 1, 0).astype("uint8")
excl = dff["excl"]
x0, x1, y1, y0 = T.c, T.c + W * T.a, T.f, T.f + H * T.e
say(f"fill grid {W} x {H}; fill cells {int((cls == 1).sum()):,}")

# ── NHDPlus HR ───────────────────────────────────────────────────────────────────────────────────────────────
fl, vaa, cat = [], [], []
for g in GDBS:
    f = pyogrio.read_dataframe(g, layer="NHDFlowline", columns=["NHDPlusID", "FType", "GNIS_Name", "ReachCode"])
    fl.append(f.to_crs(CRS))
    vaa.append(pyogrio.read_dataframe(g, layer="NHDPlusFlowlineVAA",
                                      columns=["NHDPlusID", "HydroSeq", "DnHydroSeq", "DivDASqKm", "TotDASqKm",
                                               "Divergence", "StreamOrde"], read_geometry=False))
    cat.append(pyogrio.read_dataframe(g, layer="NHDPlusCatchment", columns=["NHDPlusID"]).to_crs(CRS))
fl = pd.concat(fl, ignore_index=True).dropna(subset=["NHDPlusID"])
fl = gpd.GeoDataFrame(fl, geometry=fl.geometry, crs=CRS)
fl["NHDPlusID"] = fl.NHDPlusID.astype("int64")
vaa = pd.concat(vaa, ignore_index=True).dropna(subset=["NHDPlusID"]).drop_duplicates("NHDPlusID")
vaa["NHDPlusID"] = vaa.NHDPlusID.astype("int64")
vaa = vaa.set_index("NHDPlusID")
fl = fl[fl.NHDPlusID.isin(vaa.index)].reset_index(drop=True)
fl["da"] = fl.NHDPlusID.map(vaa.DivDASqKm)
say(f"flowlines with VAA {len(fl):,}")

# flowline -> touches the fill (class 1), on points every 12.5 m
geom = shapely.force_2d(shapely.segmentize(fl.geometry.values, 12.5))
xy, idx = shapely.get_coordinates(geom, return_index=True)
col = np.floor((xy[:, 0] - x0) / T.a).astype(np.int64)
row = np.floor((xy[:, 1] - y1) / T.e).astype(np.int64)
ok = (col >= 0) & (col < W) & (row >= 0) & (row < H)
hit = np.zeros(len(xy), bool)
hit[ok] = cls[row[ok], col[ok]] == 1
in_fill = np.zeros(len(fl), bool)
np.logical_or.at(in_fill, idx, hit)
fill_ids = set(fl.NHDPlusID[in_fill])
say(f"flowlines touching the fill: {len(fill_ids):,}")

# neighbour lines -> catchments crossing them (exactly as build_c_domain.py:176-181)
NEIGH = ["hudson_cut", "hell_gate_cut", "cd_canal", "jamaica_bay", "cape_henlopen", "henlopen_atlantic"]
nl = gpd.read_file(STEP1 / "out/table_s1_lines_firstpass.geojson").to_crs(CRS)
nl = nl[nl.name.isin(NEIGH)]
cat = pd.concat(cat, ignore_index=True).dropna(subset=["NHDPlusID"])
cat = gpd.GeoDataFrame(cat, geometry=cat.geometry, crs=CRS)
cat["NHDPlusID"] = cat.NHDPlusID.astype("int64")
nb = gpd.GeoDataFrame(geometry=[x.buffer(40) for x in nl.geometry], crs=CRS)
cross = gpd.sjoin(cat, nb, predicate="intersects", how="inner")
cross_ids = set(cross.NHDPlusID)
# the far side of the divide with neighbour water (flood_fill_domain.py 3b) ends the walk like a neighbour line
mid = shapely.line_interpolate_point(shapely.force_2d(fl.geometry.values), 0.5, normalized=True)
mc = np.floor((shapely.get_x(mid) - x0) / T.a).astype(np.int64)
mr = np.floor((shapely.get_y(mid) - y1) / T.e).astype(np.int64)
mok = (mc >= 0) & (mc < W) & (mr >= 0) & (mr < H)
beyond = np.zeros(len(fl), bool)
beyond[mok] = excl[mr[mok], mc[mok]]
cross_ids |= set(fl.NHDPlusID[beyond])
say(f"neighbour lines {len(nl)}; catchments crossing them + flowlines beyond the divide {len(cross_ids):,}")
del cat

# main-path routing
hs2id = dict(zip(vaa.HydroSeq.astype("int64"), vaa.index))
dn = {i: hs2id.get(int(d)) for i, d in zip(vaa.index, vaa.DnHydroSeq.fillna(0).astype("int64"))}


def walk(i0):
    """Main path downstream from i0: list of ids up to (incl.) the first fill / neighbour flowline, and the outcome."""
    path, i, seen = [], i0, set()
    while i is not None and i not in seen:
        seen.add(i)
        path.append(i)
        if i in cross_ids:
            return path, "neighbour"
        if i in fill_ids:
            return path, "fill"
        i = dn.get(i)
    return path, "sea_or_end"


def full_down(i0):
    """The whole main path downstream (for nesting)."""
    out, i, seen = [], dn.get(i0), {i0}
    while i is not None and i not in seen:
        seen.add(i)
        out.append(i)
        i = dn.get(i)
    return out


# ── candidates: snap ─────────────────────────────────────────────────────────────────────────────────────────
c = pd.read_csv(NWIS / "candidates_nwis.csv", dtype={"site": str, "huc_cd": str})
c["lat"] = c.dec_lat_va.fillna(c.lat)
c["lon"] = c.dec_long_va.fillna(c.lon)
gg = gpd.GeoDataFrame(c, geometry=gpd.points_from_xy(c.lon, c.lat), crs=4326).to_crs(CRS)
say(f"candidates {len(gg)} (no position filter: the snap and the downstream walk decide; Fable re-check 12-19)")
gg = gg.copy()
gg["usgs_da_km2"] = gg.drain_area_va * 2.58999
sidx = fl.sindex
nid, dsnap, tier = [], [], []
for gp, da in zip(gg.geometry, gg.usgs_da_km2):
    near = fl.iloc[sidx.query(gp.buffer(SNAP_M))].copy()
    near["d"] = near.geometry.distance(gp)
    near = near[(near.d <= SNAP_M) & np.isfinite(near.da)]
    pick, t = None, ""
    if np.isfinite(da) and da > 0:
        for tol in DA_TOLS:
            okk = near[(near.da / da <= tol) & (da / near.da <= tol)]
            if len(okk):
                pick, t = okk.loc[okk.d.idxmin()], f"da{int(round((tol - 1) * 100))}"
                break
        if pick is None and len(near):
            pick, t = near.loc[(np.log(near.da / da)).abs().idxmin()], "best_da"
    elif len(near):
        pick, t = near.loc[near.d.idxmin()], "nearest_no_da"
    nid.append(None if pick is None else int(pick.NHDPlusID))
    dsnap.append(np.nan if pick is None else round(float(pick.d), 0))
    tier.append(t if pick is not None else "no_flowline")
gg["nhdplusid"], gg["snap_m"], gg["snap_tier"] = nid, dsnap, tier
gg["nhd_da_km2"] = gg.nhdplusid.map(vaa.DivDASqKm)
gg["da_ratio"] = gg.nhd_da_km2 / gg.usgs_da_km2
gg["gnis"] = gg.nhdplusid.map(dict(zip(fl.NHDPlusID, fl.GNIS_Name)))

# ── route ────────────────────────────────────────────────────────────────────────────────────────────────────
outc, steps, km, ent = [], [], [], []
lenkm = dict(zip(fl.NHDPlusID, fl.geometry.length / 1000))
first_fill_pt = {}  # flowline id -> first point on it that lies on a fill cell (lon/lat)
for i in gg.nhdplusid:
    if i is None or pd.isna(i):
        outc.append("no_flowline"); steps.append(np.nan); km.append(np.nan); ent.append(None)
        continue
    p, o = walk(int(i))
    outc.append(o); steps.append(len(p) - 1); km.append(round(sum(lenkm.get(j, 0) for j in p[:-1]), 1))
    ent.append(p[-1])
gg["route"], gg["route_steps"], gg["route_km"], gg["end_flowline"] = outc, steps, km, ent
rowof = dict(zip(fl.NHDPlusID, fl.index))
import pyproj  # noqa: E402

to_ll = pyproj.Transformer.from_crs(CRS, 4326, always_xy=True)
elon, elat = [], []
for e, o in zip(gg.end_flowline, gg.route):
    if e is None or o != "fill":
        elon.append(np.nan); elat.append(np.nan)
        continue
    k = rowof[e]
    sel = np.where((idx == k) & hit)[0]
    lo, la = to_ll.transform(xy[sel[0], 0], xy[sel[0], 1])
    elon.append(round(lo, 5)); elat.append(round(la, 5))
gg["fill_entry_lon"], gg["fill_entry_lat"] = elon, elat
gg["reaches_fill"] = gg.route == "fill"

# ── the 61 ───────────────────────────────────────────────────────────────────────────────────────────────────
g61 = json.load(open(REPO / "data/grid_rules_nj3/gauges61.json"))
s61 = {x["site"] for x in g61}
gg["in61"] = gg.site.isin(s61)
missing61 = s61 - set(gg.site)
say(f"of the 61: {len(s61 & set(gg.site))} found among the candidates; missing: {sorted(missing61)}")


# ── apply rule variants ──────────────────────────────────────────────────────────────────────────────────────
def apply(mask, label):
    q = gg[mask & gg.reaches_fill].copy()
    ids = defaultdict(list)
    for s, i in zip(q.site, q.nhdplusid.astype("int64")):
        ids[i].append(s)
    nested_by = {}
    for s, i in zip(q.site, q.nhdplusid.astype("int64")):
        # another gauge on the SAME flowline: the one with the larger drainage area is downstream
        same = [t for t in ids[i] if t != s]
        down = [t for j in full_down(i) for t in ids.get(j, [])]
        if same:
            da_s = float(q.loc[q.site == s, "usgs_da_km2"].iloc[0])
            down += [t for t in same if float(q.loc[q.site == t, "usgs_da_km2"].iloc[0]) > da_s]
        nested_by[s] = down[0] if down else ""
    q["nested_by"] = q.site.map(nested_by)
    keep = set(q.site[q.nested_by == ""])
    add, drop = keep - s61, s61 - keep
    say(f"\n[{label}] qualifying {len(q)}; rule output {len(keep)}; overlap with the 61 {len(keep & s61)}; "
        f"adds {len(add)}; drops {len(drop)}")
    return keep, q.set_index("site").nested_by


keep, nested = apply(gg.site_tp_cd.eq("ST") & (gg.n_dv >= 5), "rule: ST, daily values all 5 days")
gg["rule"] = gg.site.isin(keep)
gg["nested_by"] = gg.site.map(nested).fillna("")
sel = gg[gg.rule].sort_values("site")
json.dump([{"site": r.site, "name": r["name"], "glon": round(float(r.lon), 6), "glat": round(float(r.lat), 6),
            "da_mi2": float(r.drain_area_va)} for _, r in sel.iterrows()],
          open(HERE / "out_c/gauges_nj3.json", "w"), indent=1)
cols = ["site", "name", "state_q", "site_tp_cd", "drain_area_va", "n_dv", "lat", "lon", "nhdplusid", "snap_m",
        "snap_tier", "da_ratio", "route", "route_km", "reaches_fill", "nested_by", "in61", "rule"]
gg[cols].sort_values("site").to_csv(HERE / "out_c/gauges_nj3_candidates.csv", index=False)
say(f"wrote out_c/gauges_nj3.json ({len(sel)} gauges; in the inherited 61: {int(sel.in61.sum())}; "
    f"added {sorted(set(sel.site) - s61)}; dropped {sorted(s61 - set(sel.site))})")
log.close()
