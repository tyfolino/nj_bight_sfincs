"""Move four A+ inflows off banks / an island into their channels (re-freeze list §1).
Rule (the Maurice rule, generalised): candidate = an active face of the A+ dam-crest Sandy run
(experiments/v4_hot_plus/naccs-nowaves) that got WET (zsmax - zb > 0.15 m), inside the A+
ring and >= 40 m from its edge, within 600 m of the current point; ground = 3DEP 1/3" at the
centroid (covers NJ, PA, DE). Channel = ground <= (lowest candidate ground) + 0.5 m. Pick the
channel face NEAREST the current point. Flows unchanged; rewrites the .nc atomically.
Usage: python move_inflows.py [--apply]"""
import os
import sys
import tempfile

import numpy as np
import pandas as pd
import rasterio
import rasterio.warp
import xarray as xr
from pyproj import Transformer
from shapely.geometry import Point, Polygon

APPLY = "--apply" in sys.argv
SITES = [1463500, 1479000, 1395000, 1377000, 1377500]
to_utm = Transformer.from_crs(4326, 32618, always_xy=True).transform
to_ll = Transformer.from_crs(32618, 4326, always_xy=True).transform
v = pd.read_csv("data/v4_design/region_v4_hot_plus_vertices.csv", comment="#")
ring = Polygon(np.c_[to_utm(v.lon.values, v.lat.values)])

m = xr.open_dataset("experiments/v4_hot_plus/naccs-nowaves/sfincs_map.nc")
fn = m.mesh2d_face_nodes.values
valid = np.isfinite(fn) & (np.nan_to_num(fn, nan=-1) >= 0)
st = int(m.mesh2d_face_nodes.attrs.get("start_index", 0))
idx = np.where(valid, np.nan_to_num(fn) - st, 0).astype(np.int64)
cx = np.where(valid, m.mesh2d_node_x.values[idx], 0).sum(1) / valid.sum(1)
cy = np.where(valid, m.mesh2d_node_y.values[idx], 0).sum(1) / valid.sum(1)
zb = m.zb.values
zmax = np.nanmax(m.zsmax.values, 0)
wet = (m.msk.values == 1) & np.isfinite(zb) & np.isfinite(zmax) & (zmax - zb > 0.15)

P = "data/discharge_v4/usgs_sandy_discharge_v4_hot_plus_walls.nc"
d = xr.load_dataset(P)
lon, lat = d.lon.values.copy(), d.lat.values.copy()
note = []
with rasterio.open("data/elevation_v4/dep3_v4.vrt") as dem:
    for s in SITES:
        i = int(np.where(d["index"].values == s)[0][0])
        ox, oy = to_utm(float(lon[i]), float(lat[i]))
        near = np.where(wet & (np.hypot(cx - ox, cy - oy) < 600))[0]
        near = np.array([f for f in near if ring.contains(Point(cx[f], cy[f]))
                         and ring.exterior.distance(Point(cx[f], cy[f])) >= 40])
        lo_, la_ = to_ll(cx[near], cy[near])
        xs, ys = rasterio.warp.transform("EPSG:4326", dem.crs, list(lo_), list(la_))
        g = np.array([q[0] for q in dem.sample(zip(xs, ys))], float)
        g[g < -1e4] = np.nan
        ch = np.isfinite(g) & (g <= np.nanmin(g) + 0.5)
        k = np.where(ch)[0][np.argmin(np.hypot(cx[near][ch] - ox, cy[near][ch] - oy))]
        f = int(near[k])
        nlo, nla = to_ll(cx[f], cy[f])
        oxx, oyy = rasterio.warp.transform("EPSG:4326", dem.crs, [lon[i]], [lat[i]])
        og = [q for q in dem.sample(zip(oxx, oyy))]
        print(f"{s:08d} Q{float(d.discharge.max('time').values[i]) if 'discharge' in d else float('nan'):7.1f}: "
              f"({lon[i]:.5f},{lat[i]:.5f}) ground {og[0][0]:6.2f} -> face {f} ({nlo:.5f},{nla:.5f}) "
              f"ground {g[k]:6.2f} zb {zb[f]:6.2f} peak {zmax[f]:6.2f}, moved {np.hypot(cx[f]-ox, cy[f]-oy):.0f} m, "
              f"{len(near)} cand, min ground {np.nanmin(g):.2f}")
        note.append(f"{s:08d} ({lon[i]:.5f}, {lat[i]:.5f}) -> ({nlo:.5f}, {nla:.5f})")
        lon[i], lat[i] = round(nlo, 5), round(nla, 5)
if APPLY:
    d = d.assign_coords(lon=("index", lon), lat=("index", lat))
    d.attrs["note"] += " | 2026-10-05 (re-freeze list §1): inflows into their channels " + "; ".join(note) + " (logs/bedfix_2026-10-05/inflows/)."
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(P), suffix=".nc")
    os.close(fd)
    d.to_netcdf(tmp)
    os.replace(tmp, P)
    print("wrote", P)
