"""The rules' outputs -> data/nj30_design/, and what changed against nj3r. Exit 1 if an input nj30 shares with nj3r moved.
usage: design.py <dir with step1/ step1d/> <fill_level.tif> <design dir>"""
import hashlib
import shutil
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.enums import Resampling
from rasterio.features import rasterize
from rasterio.transform import Affine
from rasterio.vrt import WarpedVRT

import nj_sfincs  # noqa: F401

W, FILL, DD = (Path(a) for a in sys.argv[1:4])
OLD = Path("data/nj3r_design")
NEWBED = Path("/scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj30/bed25/bed25_min_lower.tif")
OLDRUN = Path("/scratch/tpj8/grid_rules_2026-12-20_rulebed")  # the bed nj3r's area was really computed on
OC = W / "step1/out_c"
bad = []


def data(f):
    """The file without its comment lines (they carry a folder name)."""
    return [t for t in f.read_text().splitlines() if not t.startswith("#")]


a, b = (pd.read_csv(f, dtype={"site": str}).set_index("site") for f in (OLD / "inflows_nj3r.csv", OC / "inflows_nj3.csv"))
if set(a.index) != set(b.index):
    bad.append(f"inflow gauges changed: gone {sorted(set(a.index) - set(b.index))}, new {sorted(set(b.index) - set(a.index))}")
c = a.index.intersection(b.index)
g = [gpd.GeoSeries(gpd.points_from_xy(q.loc[c].inflow_lon, q.loc[c].inflow_lat), crs=4326).to_crs(32618) for q in (a, b)]
d = g[0].distance(g[1])
print(f"inflows: {len(a)} -> {len(b)}; moved > 1 m: {(d > 1).sum()}, largest {d.max():.0f} m")
if d.max() > 100:
    bad.append(f"inflows moved > 100 m: {[f'{c[i]} {d[i]:.0f} m' for i in np.flatnonzero(d > 100)]}")
for new, old in ((OC / "waterlevel_line_nj3.csv", "waterlevel_line_nj3r.csv"), (OC / "wave_band_nj3.geojson", "wave_band_nj3r.geojson")):
    same = data(new) == data(OLD / old)
    print(f"{old}: {'identical' if same else 'DIFFERENT'}")
    if not same:
        bad.append(f"{old} is not nj3r's any more")

# area: every change > 0.25 km2, and how much the bed under it moved
R = [gpd.read_file(f).to_crs(32618).union_all() for f in (OLD / "region_nj3r.geojson", OC / "active_c.geojson")]
print(f"computed area: {R[0].area / 1e6:,.1f} -> {R[1].area / 1e6:,.1f} km2; added {R[1].difference(R[0]).area / 1e6:.2f}, removed {R[0].difference(R[1]).area / 1e6:.2f}")
if NEWBED.exists():
    z0 = np.load(OLDRUN / "minbed_merged_25m.npy")
    with np.load(OLDRUN / "flood_fill_arrays_dilate.npz") as q:
        T = Affine(*q["T"])
    with rasterio.open(NEWBED) as s, WarpedVRT(s, crs=s.crs, transform=T, width=z0.shape[1], height=z0.shape[0],
                                               resampling=Resampling.min, nodata=np.nan, dtype="float32") as v:  # fmt: skip
        dz = v.read(1) - z0
    n_un = 0
    for lab, P in (("added", R[1].difference(R[0])), ("removed", R[0].difference(R[1]))):
        s = gpd.GeoSeries([P], crs=32618).explode(index_parts=False).reset_index(drop=True)
        s = s[s.area > 0.25e6]
        ll = s.representative_point().to_crs(4326)
        for k in s.index:
            x0, y0, x1, y1 = s[k].buffer(500).bounds
            r0, r1, c0, c1 = int((T.f - y1) / 25), int((T.f - y0) / 25), int((x0 - T.c) / 25), int((x1 - T.c) / 25)
            w = dz[max(r0, 0):r1, max(c0, 0):c1]
            m = rasterize([s[k].buffer(500)], w.shape, transform=T * Affine.translation(max(c0, 0), max(r0, 0))) == 1
            ch = float((np.abs(w[m]) > 0.1).sum() * 625 / 1e6)
            n_un += ch == 0
            print(f"  {lab:8s}{s[k].area / 1e6:7.2f} km2 at {ll[k].y:.4f}, {ll[k].x:.4f}; bed changed > 0.1 m on {ch:.2f} km2 in and within 500 m" + (" ⚠️ bed the same" if ch == 0 else ""))
    print(f"area changes > 0.25 km2 with no bed change near them: {n_un}")

if bad:
    print("\n".join("🔴 " + t for t in bad))
    print("nj30 is registered on nj3r's inflows, line and band: nothing was copied. Decide by hand.")
    sys.exit(1)
DD.mkdir(parents=True, exist_ok=True)
for src, name in ((OC / "active_c.geojson", "region_nj30.geojson"), (OC / "snapwave_area_nj3.geojson", "snapwave_area_nj30.geojson"),
                  (OC / "table_s1.csv", "table_s1_nj30.csv"), (OC / "inflows_nj3.csv", "inflows_nj30.csv"), (FILL, "fill_level_nj30.tif"),
                  (W / "step1d/out/refinement_rules.geojson", "refinement_nj30.geojson")):  # fmt: skip
    shutil.copyfile(src, DD / name)
sums = "".join(f"{hashlib.md5(p.read_bytes()).hexdigest()}  {p.name}\n" for p in sorted(DD.iterdir()) if p.suffix in (".geojson", ".csv", ".tif"))
(DD / "MD5SUMS").write_text(sums)
print(sums, end="")
