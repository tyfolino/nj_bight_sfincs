"""t2012's tables with the values of a --box rebuild put in within R m of the cape. usage: splice.py BOXDIR OUT.nc R"""
import shutil, sys, netCDF4, numpy as np
from pyproj import Transformer
S = "/scratch/tpj8/rebuild_nj30_2026-12-22/t2012"; X, Y = Transformer.from_crs(4326, 32618, always_xy=True).transform(-75.0880, 38.8010)
box, out, R = sys.argv[1], sys.argv[2], float(sys.argv[3]); shutil.copyfile(S + "/sfincs_subgrid.nc", out)
sys.path.insert(0, "/cache/home/tpj8/nj_bight_sfincs/logs/refreeze_2026-10-06/structures")
from weir_on_mesh import uv_links
with netCDF4.Dataset(S + "/sfincs.nc") as g: G = {k: np.asarray(g[k][:]) for k in ("n", "m", "level", "mask", "mu", "mu1", "mu2", "nu", "nu1", "nu2", "mesh2d_face_x", "mesh2d_face_y")}
nm, nmu, _ = uv_links(G); fx, fy = G["mesh2d_face_x"], G["mesh2d_face_y"]; c = np.hypot(fx - X, fy - Y) < R; u = c[nm] & c[nmu]
with netCDF4.Dataset(out, "a") as o, netCDF4.Dataset(box + "/sfincs_subgrid.nc") as b:
    for v in o.variables:
        sh = o[v].shape; ax = [i for i, q in enumerate(sh) if q in (c.size, u.size)]
        if not ax: print("skip", v, sh); continue
        sel = np.flatnonzero(c if sh[ax[0]] == c.size else u); lo, hi = sel.min(), sel.max() + 1; ix = (slice(lo, hi),) if len(sh) == 1 else ((slice(None), slice(lo, hi)) if ax[0] == 1 else (slice(lo, hi), slice(None)))
        a, n = o[v][ix], b[v][ix]; k = sel - lo; a, n = (np.ma.filled(q.astype(float), np.nan) for q in (a, n)); t = (k,) if len(sh) == 1 else ((slice(None), k) if ax[0] == 1 else (k, slice(None)))
        bad = ~np.isfinite(n[t]) & np.isfinite(a[t]); d = np.abs(n[t] - a[t]); 
        if v in ("z_zmin", "z_zmax", "uv_zmin"): print(v, "cells", k.size, "changed > 0.25 m", int((d > .25).sum()), "max", round(float(np.nanmax(d)), 2), "missing in box", int(bad.sum()))
        assert not bad.any(), v
        a[t] = n[t]; o[v][ix] = a
