"""S1 of the barrier sweep: the graph, the weir sets, the connection levels and the levels, per bed.

    python -I s1_graph.py        (compute node; ~15 min, < 40 G)

Writes out/faces.npz (per-face attributes shared by both beds: x, y, lon, lat, area, county, Sandy level, MHHW, W),
out/bed_<bed>.npz (mean ground, normally dry, z_zmin) and out/conn_<set>.npz (C, bottleneck link, kept weir links).
Self-check: the engine u/v counts of C1 / C2 / C3 must equal the 12-14 counts (3999 / 4296 / 4286).
"""

import sys

sys.path.insert(
    0, "/cache/home/tpj8/nj_bight_sfincs/logs/bed_sweep_2026-12-18/barriers"
)
import time

import netCDF4
import numpy as np
from blib import OUT, SANDY_RUN, TO_LL, WEIRSET, Graph, Mesh, county_labels, log
from scipy.spatial import cKDTree

sys.path.insert(0, "/cache/home/tpj8/nj_bight_sfincs")
from nj_sfincs import normal_surface as NS  # noqa: E402

EXPECT = {"2012_storm": 3999, "2026_storm": 4296, "2026_inund": 4286}
OUT.mkdir(exist_ok=True)
t0 = time.time()
meshes = {b: Mesh(b) for b in ("2012", "2026")}
m12 = meshes["2012"]
assert np.array_equal(m12.mask, meshes["2026"].mask)
graph = Graph(m12)
log(
    f"mesh {m12.mask.size:,} faces, {m12.nm.size:,} links, {graph.seeds.size} forced faces ({time.time() - t0:.0f}s)"
)

# ---------------------------------------------------------------- per bed
for b, m in meshes.items():
    W = NS.usual_water_surface(m.fx, m.fy, "v4")
    nd = np.where(np.isfinite(W), m.mean_ground >= W, m.mean_ground >= 0.0) & m.active
    np.savez_compressed(
        OUT / f"bed_{b}.npz",
        mean_ground=m.mean_ground.astype("f4"),
        nd=nd,
        z_zmin=m.z_zmin,
        uvz=m.uvz,
    )
    log(
        f"bed {b}: normally-dry active faces {nd.sum():,} ({m.area[nd].sum() / 1e6:.0f} km2)"
    )
    if b == "2012":
        Wsave = W

# ---------------------------------------------------------------- connection levels per weir set
res = {}
for key, (b, wf) in WEIRSET.items():
    m = meshes[b]
    kept, names = m.engine_weirs(wf)
    log(
        f"{key}: engine u/v kept {len(kept)} (12-14 count {EXPECT[key]}) "
        f"{'OK' if len(kept) == EXPECT[key] else 'DIFFERS'}"
    )
    C, bott = graph.connect(m.sill(kept))
    u = np.fromiter(kept.keys(), np.int64)
    np.savez_compressed(
        OUT / f"conn_{key}.npz",
        C=C.astype("f4"),
        bott=bott.astype(np.int32),
        weir_u=u,
        weir_h=np.fromiter(kept.values(), "f4"),
        weir_name=np.array([names[i] for i in u]),
    )
    res[key] = C
    log(f"   connect done ({time.time() - t0:.0f}s)")
    # also the bare bed (no weirs) for the 2012 / 2026 storm sets: what the structures do
    if key in ("2012_storm", "2026_storm"):
        C0, b0 = graph.connect(m.sill(None))
        np.savez_compressed(
            OUT / f"conn_{b}_noweir.npz", C=C0.astype("f4"), bott=b0.astype(np.int32)
        )

# ---------------------------------------------------------------- Sandy level (2012 waves-off run)
with netCDF4.Dataset(SANDY_RUN / "sfincs_map.nc") as nc:
    v = nc["zsmax"]
    zs = np.full(m12.mask.size, -np.inf, "f4")
    for t in range(v.shape[0]):
        a = np.asarray(
            v[t, :].filled(np.nan) if hasattr(v[t, :], "filled") else v[t, :], "f4"
        )
        a[~np.isfinite(a) | (a < -9000)] = -np.inf
        zs = np.maximum(zs, a)
zs[~np.isfinite(zs)] = np.nan
C12 = res["2012_storm"]
wet = m12.active & np.isfinite(zs) & (zs - m12.z_zmin >= 0.10) & (C12 <= zs + 0.01)
log(f"Sandy wet + sea-connected faces {wet.sum():,}")
tree = cKDTree(np.c_[m12.fx[wet], m12.fy[wet]])
d, j = tree.query(np.c_[m12.fx, m12.fy], distance_upper_bound=2000.0, workers=8)
L = np.full(m12.mask.size, np.nan, "f4")
okj = np.isfinite(d)
L[okj] = zs[wet][j[okj]]
L[wet] = zs[wet]
mhhw = NS.sample_raster(NS.mhhw_path("v4"), m12.fx, m12.fy)
lon, lat = TO_LL.transform(m12.fx, m12.fy)
lab = county_labels(lon, lat)
np.savez_compressed(
    OUT / "faces.npz",
    x=m12.fx,
    y=m12.fy,
    lon=lon,
    lat=lat,
    area=m12.area.astype("f4"),
    level=m12.lev.astype("i1"),
    mask=m12.mask.astype("i1"),
    zsmax=zs,
    sandy_wet=wet,
    L_sandy=L,
    mhhw=mhhw.astype("f4"),
    W=Wsave.astype("f4"),
    county=lab.astype("U24"),
    nm=m12.nm.astype(np.int32),
    nmu=m12.nmu.astype(np.int32),
)
log(f"done ({time.time() - t0:.0f}s)")
