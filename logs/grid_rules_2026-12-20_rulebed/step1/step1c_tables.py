"""Step 1c: Table S1, the inflow points, the SnapWave area and the 3.0 forced line (user decisions 2026-12-19).

1. Table S1 = where the model ends on water: the USGS inflow gauges by rule (gauges_rule_nj3.py; rivers enter AT the gauge) + the
   neighbour-water lines (forced: Hudson 40.860 N, Hell Gate, C&D Canal; closed: Jamaica Bay, Cape Henlopen -
   Rehoboth); beyond the lines the ground is split along the bed's divide (flood_fill_domain.py 3b).
2. Inflow point = where the gauge's NHDPlus HR flowline (and its downstream path) first enters the computed area.
3. SnapWave area = the ocean-connected water (bed below 0 m NAVD88, connected to the forced line) of the computed
   area, grown 1 km over the computed area (no wave lines since 12-19). The offshore band: wave_band_nj3.py.
4. (the forced line is written first by forced_line_nj3.py; this script reads it). The C&D second support point is a
   rule for the boundary-set builder ("within 2 km of a forced cell, and at least the two nearest per arm").
Read-only on the repo; outputs in `out_c/`.
"""

from __future__ import annotations

import sys

import csv
from pathlib import Path

import nj_sfincs  # noqa: F401
import geopandas as gpd
import numpy as np
import pandas as pd
import pyogrio
import pyproj
import rasterio
from rasterio.features import rasterize, shapes
from scipy import ndimage
from shapely.geometry import LineString, Point, shape

from nj_sfincs import domain as D

sys.path.insert(0, str(Path(__file__).resolve().parent))
from forced_line_nj3 import nj3_domain  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = HERE / "out_c"
SCR = Path("/scratch/tpj8/grid_rules_2026-12-20_rulebed")
NHD = SCR / "dl/nhdplushr"
ROOT = HERE.parents[2]
CRS, RES = 32618, 25.0
S8 = np.ones((3, 3), bool)
tf = pyproj.Transformer.from_crs(4326, CRS, always_xy=True)
inv = pyproj.Transformer.from_crs(CRS, 4326, always_xy=True)
log = open(OUT / "step1c.txt", "w")


def say(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    log.write(s + "\n")


c = np.load(SCR / "c_domain.npz")
m, fill = c["m"], c["fill"]
T = rasterio.Affine(*c["T"])
H, W = c["shape"]


def rc(x, y):
    return int((T.f - y) / RES), int((x - T.c) / RES)


# the min bed on the extended grid (outside the old frame = unknown -> treated as land)
d0 = np.load(SCR / "flood_fill_arrays_dilate.npz")
H0, W0 = d0["shape"]
T0 = rasterio.Affine(*d0["T"])
r_off, c_off = int(round((T.f - T0.f) / RES)), int(round((T0.c - T.c) / RES))
zf = np.full((H, W), 99.0, "float32")
zf[r_off:r_off + H0, c_off:c_off + W0] = d0["zf"]

# ── 1 + 2. gauges, flowlines, inflow points ──────────────────────────────────────────────────────────────────
g = pd.read_csv(OUT / "gauges_snapped.csv", dtype={"site": str})
ids = set(g.nhdplusid.astype("int64"))
down = {}
fl = []
for h in ("0203", "0204"):
    gdb = NHD / f"{h}/NHDPLUS_H_{h}_HU4_GDB.gdb"
    f = pyogrio.read_dataframe(gdb, layer="NHDPlusFlow", columns=["FromNHDPID", "ToNHDPID"], read_geometry=False).fillna(0)
    for a, b in zip(f.FromNHDPID.astype("int64"), f.ToNHDPID.astype("int64")):
        if a and b:
            down.setdefault(a, b)  # main path (first listed)
    fl.append(pyogrio.read_dataframe(gdb, layer="NHDFlowline", columns=["NHDPlusID", "GNIS_Name"]).to_crs(CRS))
fl = pd.concat(fl, ignore_index=True)
fl["NHDPlusID"] = fl.NHDPlusID.astype("int64")
geom = dict(zip(fl.NHDPlusID, fl.geometry))
rows = []
for _, r in g.iterrows():
    gid = int(r.nhdplusid)
    gp = Point(*tf.transform(r.glon, r.glat))
    path, i = [], gid
    for _k in range(60):  # walk down at most 60 flowlines
        if i in geom:
            path.append(geom[i])
        i = down.get(i)
        if not i:
            break
    hit = None
    first = path[0] if path else None
    if first is not None:
        s0 = first.project(gp)  # start at the gauge's position along its own flowline
        for j, ln in enumerate(path):
            ln2 = ln.geoms[0] if ln.geom_type.startswith("Multi") else ln
            n = max(2, int(ln2.length / 10))
            for t in np.linspace(s0 if j == 0 else 0.0, ln2.length, n):
                p = ln2.interpolate(t)
                rr, cc = rc(p.x, p.y)
                if 0 <= rr < H and 0 <= cc < W and m[rr, cc]:
                    hit = p
                    break
            if hit is not None:
                break
    lo, la = inv.transform(hit.x, hit.y) if hit is not None else (np.nan, np.nan)
    rows.append(dict(site=r.site, name=r["name"], gauge_lon=r.glon, gauge_lat=r.glat, usgs_da_km2=round(r.usgs_da_km2, 1),
                     nhdplusid=gid, nhd_divda_km2=round(r.nhd_da_km2, 1), inflow_lon=round(lo, 6), inflow_lat=round(la, 6),
                     gauge_to_inflow_m=round(gp.distance(hit), 0) if hit is not None else np.nan))
inf = pd.DataFrame(rows)
inf.to_csv(OUT / "inflows_nj3.csv", index=False)
bad = inf[inf.inflow_lon.isna()]
say(f"inflow points: {len(inf) - len(bad)} of {len(inf)} placed; gauge -> inflow m p50/p90/max "
    f"{np.nanpercentile(inf.gauge_to_inflow_m, [50, 90, 100]).round(0)}")
for _, r in bad.iterrows():
    say(f"   NOT PLACED: {r.site} {r['name']}")
for _, r in inf.sort_values("gauge_to_inflow_m", ascending=False).head(5).iterrows():
    say(f"   farthest: {r.site} {r['name'][:40]} {r.gauge_to_inflow_m:.0f} m")

# Table S1
nl = gpd.read_file(HERE / "out/table_s1_lines_firstpass.geojson").to_crs(4326)
neigh = {
    "hudson_cut": ("forced (NACCS)", "Hudson River at 40.860 N, above the George Washington Bridge"),
    "hell_gate_cut": ("forced (NACCS)", "East River at Hell Gate"),
    "cd_canal": ("forced (NACCS)", "Chesapeake and Delaware Canal at 75.699 W"),
    "jamaica_bay": ("closed", "Jamaica Bay; ground on its side of the bed's divide is left out (flood_fill_domain.py 3b)"),
    "cape_henlopen": ("closed", "Rehoboth Bay: the Lewes-Rehoboth lowland at 38.725 N"),
    "henlopen_atlantic": ("closed", "Cape Henlopen, Atlantic side (the Delaware ocean beach is outside)"),
}
with open(OUT / "table_s1.csv", "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["row", "kind", "name", "type", "where", "geometry_wkt_or_point", "source"])
    n = 0
    for nm, (typ, where) in neigh.items():
        n += 1
        geo = nl[nl.name == nm].geometry.iloc[0]
        w.writerow([n, "neighbour water", nm, typ, where, geo.wkt, "this study (deposited)"])
    for _, r in inf.iterrows():
        n += 1
        w.writerow([n, "river inflow", r.site, "USGS gauge discharge", r["name"],
                    f"POINT ({r.inflow_lon} {r.inflow_lat})", f"USGS {r.site}; NHDPlus HR {r.nhdplusid}"])
say(f"Table S1: {len(neigh)} neighbour-water rows + {len(inf)} gauge rows -> out_c/table_s1.csv")

# ── 3. SnapWave area ─────────────────────────────────────────────────────────────────────────────────────────
# No wave lines (user 12-19, after the 1d probe: +32 % SnapWave cells, ~+10 % runtime; waves die out upriver on
# their own). The three lines (Narrows, Arthur Kill mouth, Liston Point - Hope Creek) are in git history.
WAVE_LINES: dict = {}
wl = [LineString([tf.transform(*p) for p in v]) for v in WAVE_LINES.values()]
wbar = np.zeros((H, W), bool)
water = m & (zf < 0.0) & ~wbar
fline = LineString([tf.transform(lo, la) for _n, lo, la in D.read_waterlevel_line(nj3_domain().waterlevel_line)])
seed = rasterize([(fline.buffer(300), 1)], out_shape=(H, W), transform=T, fill=0, dtype="uint8").astype(bool)
lab, _ = ndimage.label(water, structure=S8)
keep = np.unique(lab[seed & water])
ocean_water = np.isin(lab, keep[keep > 0])
grown = (ndimage.distance_transform_edt(~ocean_water) * RES <= 1000) & m
lab, _ = ndimage.label(grown & ~wbar, structure=S8)
keep = np.unique(lab[ocean_water])
swave = np.isin(lab, keep[keep > 0])
say(f"SnapWave area: {swave.sum() * RES * RES / 1e6:,.0f} km2 of the computed area's {m.sum() * RES * RES / 1e6:,.0f}")
probe = {"Upper Bay": (-74.040, 40.670), "Newark Bay": (-74.130, 40.670), "Arthur Kill": (-74.215, 40.560),
         "Delaware above Liston": (-75.560, 39.600), "Raritan Bay": (-74.170, 40.470),
         "Delaware Bay below Liston": (-75.200, 39.100), "Barnegat Bay": (-74.120, 39.850),
         "Great Bay": (-74.360, 39.530), "Shrewsbury River": (-74.000, 40.390), "Maurice River mouth": (-75.030, 39.230)}
for k, (lo, la) in probe.items():
    rr, cc = rc(*tf.transform(lo, la))
    say(f"   {k:32s} -> {'IN' if swave[rr, cc] else 'out'}")
geoms = [shape(gm) for gm, v in shapes(swave.astype("uint8"), mask=swave, transform=T) if v == 1]
gpd.GeoDataFrame(geometry=[max(geoms, key=lambda x: x.area).simplify(RES)], crs=CRS).to_crs(4326).to_file(
    OUT / "snapwave_area_nj3.geojson", driver="GeoJSON")

# ── 4. the 3.0 forced line: written first by forced_line_nj3.py (read below through nj3_domain) ──────────────

# ── 5. the map (redrawn every run, so it cannot go stale) ────────────────────────────────────────────────────
import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import ListedColormap  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

actA = c["actA"]
k = 4  # plot at 100 m
cls = np.zeros((H, W), "uint8")
cls[m] = 3
cls[m & actA] = 2
cls[m & fill] = 1
cls = cls[::k, ::k].astype(float)
cls[cls == 0] = np.nan
ext = (T.c, T.c + W * RES, T.f - H * RES, T.f)
fig, ax = plt.subplots(figsize=(10, 12))
cmap = ListedColormap(["#2166ac", "#92c5de", "#f4a582"])  # ColorBrewer RdBu (colour-blind safe)
ax.imshow(cls, extent=ext, cmap=cmap, vmin=0.5, vmax=3.5, interpolation="nearest")
ax.contour(swave[::k, ::k], levels=[0.5], extent=ext, origin="upper", colors="k",
           linewidths=0.6, linestyles="--")
for x in wl:  # empty since 12-19
    ax.plot(*x.xy, color="#b2182b", lw=2.5)
ax.plot(*fline.xy, color="k", lw=1.5)
gx, gy = tf.transform(inf.gauge_lon.values, inf.gauge_lat.values)
ax.plot(gx, gy, "k^", ms=5)
ax.set_aspect("equal")
ax.set_xticks([])
ax.set_yticks([])
ax.set_title(f"Model 3.0 computed area (rule-built): {m.sum() * RES * RES / 1e6:,.0f} km$^2$; "
             f"SnapWave area {swave.sum() * RES * RES / 1e6:,.0f} km$^2$")
ax.legend(handles=[Patch(color="#2166ac", label="sea reaches below NACCS Sandy peak + 3 m"),
                   Patch(color="#92c5de", label="+ 500 m"),
                   Patch(color="#f4a582", label="+ NHDPlus HR catchments draining to it, below the gauges"),
                   Line2D([], [], color="k", ls="--", lw=0.6, label="SnapWave area"),
                   Line2D([], [], color="k", lw=1.5, label="forced sea line (NACCS)"),
                   Line2D([], [], color="k", marker="^", ls="", label=f"{len(inf)} USGS inflow gauges (rivers enter here)")],
          loc="lower right", fontsize=9)
fig.tight_layout()
fig.savefig(OUT / "active_c.png", dpi=110)
say("wrote out_c/active_c.png")
log.close()
