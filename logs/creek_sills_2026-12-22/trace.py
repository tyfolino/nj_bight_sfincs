"""Where does the low tide stop draining on the way to four creek gauges? (2026-12-22, read-only, ~1 min)

Route: from the gauge's face over open mesh links, the cheapest in L / depth^2 (deep = cheap), to a fixed target
downstream (another gauge, or a point in open water). Along it: bed, link sill (uv_zmin, bed 2012c), low / range on 2012-10-16 (tide-only run, bed 2012b, same mesh), the
flow area of a link at 0 m NAVD88 (uv_havg x cell width). Writes route_<gauge>.csv, routes.txt.
"""
from pathlib import Path

import nj_sfincs  # noqa: F401
import netCDF4 as nc
import numpy as np
import pandas as pd
import xarray as xr
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra

from nj_sfincs.sea_level import uv_pairs

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SG = ROOT / "experiments/nj3r_bed2012c/_subgrid_nj3r_2012c"
RUN = ROOT / "experiments/nj3r_bed2012b/river-baseflow5+struct-registry2012+tide-0ft-noaacuts+weir-normalweather"
TARGET = {"usgs_tidal_greenwich": (464900.0, 4354500.0), "usgs_tidal_christina_newport": "usgs_tidal_christina_wilmington",
          "usgs_tidal_murderkill_frederica": "usgs_tidal_murderkill_bowers", "usgs_tidal_sluice_creek": (506900.0, 4336300.0)}
G = {"usgs_tidal_greenwich": 14e3, "usgs_tidal_christina_newport": 14e3, "usgs_tidal_murderkill_frederica": 14e3, "usgs_tidal_sluice_creek": 16e3}
g = nc.Dataset(SG / "sfincs.nc")
g.set_auto_mask(False)
x, y, lev, mask = (np.asarray(g[v][:]) for v in ("mesh2d_face_x", "mesh2d_face_y", "level", "mask"))
nm, nmu = uv_pairs(*(np.asarray(g[v][:]).astype("i8") - (0 if v in ("mu", "nu") else 1) for v in ("mu", "mu1", "mu2", "nu", "nu1", "nu2")))
s = nc.Dataset(SG / "sfincs_subgrid.nc")
s.set_auto_mask(False)
uvz, zmin = np.asarray(s["uv_zmin"][:]), np.asarray(s["z_zmin"][:])
sb = nc.Dataset(ROOT / "experiments/nj3r_bed2012b/_subgrid_nj3r_2012b/sfincs_subgrid.nc")
sb.set_auto_mask(False)
uvzb = np.asarray(sb["uv_zmin"][:])
assert len(nm) == len(uvz) == len(uvzb)
h = xr.open_dataset(RUN / "sfincs_his.nc")
st = [q.decode().strip() for q in h.station_name.values]
m = nc.Dataset(RUN / "sfincs_map.nc")
m.set_auto_mask(False)
t = np.array(nc.num2date(m["time"][:], m["time"].units, only_use_cftime_datetimes=False), "datetime64[s]")
k0 = int(np.searchsorted(t, np.datetime64("2012-10-16T00:00:00")))
box = {k: (np.abs(x - h.point_x.values[st.index(k)]) < r) & (np.abs(y - h.point_y.values[st.index(k)]) < r) & (mask > 0) for k, r in G.items()}
al = np.where(np.any(list(box.values()), axis=0))[0]
Z = np.stack([np.asarray(m["zs"][k0 + i])[al] for i in range(26)])
Z = np.where(np.abs(Z) > 50, np.nan, Z)
lo, hi = np.full(len(x), np.nan), np.full(len(x), np.nan)
with np.errstate(all="ignore"):
    lo[al], hi[al] = np.nanmin(Z, 0), np.nanmax(Z, 0)
out = open(HERE / "routes.txt", "w")
hav, uvmx = s["uv_havg"], np.asarray(s["uv_zmax"][:])


def area(uv):
    """Grid-mean depth of each link at 0 m NAVD88, from its own table (levels equally spaced zmin..zmax)."""
    out = []
    for u in uv:
        H = np.asarray(hav[int(u)])
        zl = np.linspace(uvz[u], uvmx[u], len(H) + 1)[1:] if len(H) else []
        out.append(np.interp(0.0, np.r_[uvz[u], zl], np.r_[0, H]))
    return np.array(out)


for k in G:
    f = np.where(box[k])[0]
    loc = np.full(len(x), -1)
    loc[f] = np.arange(len(f))
    e = np.where((loc[nm] >= 0) & (loc[nmu] >= 0) & (uvz < 0.6))[0]
    L = np.hypot(x[nm[e]] - x[nmu[e]], y[nm[e]] - y[nmu[e]])
    w = L / np.clip(0.3 - uvz[e], 0.05, 6) ** 2
    A = coo_matrix((w, (loc[nm[e]], loc[nmu[e]])), (len(f), len(f))).tocsr()
    p = st.index(k)
    d0 = np.hypot(x[f] - h.point_x.values[p], y[f] - h.point_y.values[p])
    a = int(np.argmin(d0 + 1e4 * (zmin[f] > -0.3)))
    D, P = dijkstra(A, directed=False, indices=a, return_predecessors=True)
    q = TARGET[k]
    q = (h.point_x.values[st.index(q)], h.point_y.values[st.index(q)]) if isinstance(q, str) else q
    dq = np.hypot(x[f] - q[0], y[f] - q[1]) + 1e5 * ~(np.isfinite(D) & (zmin[f] < -2))
    j = int(np.argmin(dq))
    print(k, "target reached within", round(float(dq[j])), "m")
    r = [j]
    while r[-1] != a:
        r.append(P[r[-1]])
    r = f[np.array(r)][::-1]
    link = {}
    for q in e:
        link[(min(nm[q], nmu[q]), max(nm[q], nmu[q]))] = q
    uv = [link[(min(i, o), max(i, o))] for i, o in zip(r[:-1], r[1:], strict=True)]
    dist = np.r_[0, np.cumsum(np.hypot(np.diff(x[r]), np.diff(y[r])))]
    R = pd.DataFrame({"km": dist / 1e3, "x": x[r], "y": y[r], "cell": 200 / 2.0 ** (lev[r] - 1), "bed": zmin[r], "sill_next": np.r_[uvz[uv], np.nan],
                      "sill_2012b": np.r_[uvzb[uv], np.nan], "low": lo[r], "range": hi[r] - lo[r],
                      "area0": np.r_[area(np.array(uv)), np.nan] * 200 / 2.0 ** (lev[r] - 1)})
    R.to_csv(HERE / f"route_{k}.csv", index=False)
    R["bin"] = (R.km / max(R.km.iloc[-1] / 28, 0.05)).astype(int)
    T = R.groupby("bin").agg(km=("km", "first"), x=("x", "first"), y=("y", "first"), cell=("cell", "median"), bed=("bed", "median"), top_sill=("sill_next", "max"),
                             top_2012b=("sill_2012b", "max"), low=("low", "median"), range=("range", "median"), area0=("area0", "min"))
    txt = f"\n{k}: {R.km.iloc[-1]:.1f} km, highest sill {R.sill_next.max():.2f} at km {R.km[R.sill_next.idxmax()]:.2f}\n" + T.round(2).to_string(index=False)
    print(txt)
    print(txt, file=out)
