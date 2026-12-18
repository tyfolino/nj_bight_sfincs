"""S3b: held pockets (normally-dry ground below the nearby water, statically cut off) grouped by the bottleneck link.

    python -I s3_pockets.py      (compute node, after s1_graph.py; ~10 min, < 40 G)

held = normally dry & mean ground < L - 0.10 & C > L + 0.05 (L: Sandy level for the storm sets, MHHW + 0.6 for the
2026 inundation set). Group by the bottleneck link (out/conn_<set>.npz 'bott'). Per bottleneck with >= 0.05 km2 held:
sill, level, class (weir link / within 30 m of an NLD route / on NHD mapped water / none), pixel sill of a straight
crossing (link rectangle, 1.5 m lattice, through the affine), MOTF wet share inside (2012 set), power sites / HWMs
within 500 m, and the consequence of lowering the bottleneck link to max(z_zmin of its faces) (re-walk).
Writes out/pockets_<set>.csv.
"""

import sys

sys.path.insert(
    0, "/cache/home/tpj8/nj_bight_sfincs/logs/bed_sweep_2026-12-18/barriers"
)
import time

import geopandas as gpd
import numpy as np
import pandas as pd
from blib import (
    NLD,
    OUT,
    RASTER,
    REPO,
    TO_LL,
    WEIRSET,
    Graph,
    Mesh,
    Pixels,
    log,
    s4_bank,
)
from scipy.spatial import cKDTree

sys.path.insert(0, str(REPO))
from nj_sfincs import normal_surface as NS  # noqa: E402

t0 = time.time()
F = dict(np.load(OUT / "faces.npz", allow_pickle=False))
x, y, area = F["x"], F["y"], F["area"].astype("f8")
county = F["county"]
meshes = {b: Mesh(b) for b in ("2012", "2026")}
graph = Graph(meshes["2012"])

routes = (
    gpd.read_file(NLD / "layer_15.geojson")
    .set_crs(4326, allow_override=True)
    .to_crs(32618)
)
emb = (
    gpd.read_file(NLD / "layer_11.geojson")
    .set_crs(4326, allow_override=True)
    .to_crs(32618)
)
fw = (
    gpd.read_file(NLD / "layer_12.geojson")
    .set_crs(4326, allow_override=True)
    .to_crs(32618)
)
nld_lines = list(routes.geometry) + list(emb.geometry) + list(fw.geometry)
nld_pts = []
for g in nld_lines:
    for part in [g] if g.geom_type == "LineString" else list(getattr(g, "geoms", [])):
        if part.length == 0:
            continue
        s = np.arange(0, part.length, 5.0)
        nld_pts.append(np.array([part.interpolate(v).coords[0][:2] for v in s]))
nld_tree = cKDTree(np.vstack(nld_pts))

# power sites (polygon centroids) and scored HWMs
pw = []
for f in ("plant_polygons.geojson", "substation_polygons.geojson"):
    g = gpd.read_file(REPO / "data/power_infra" / f).to_crs(32618)
    pw.append(
        pd.DataFrame(
            {
                "name": g.get("name", pd.Series([""] * len(g))).fillna("").astype(str),
                "x": g.geometry.centroid.x,
                "y": g.geometry.centroid.y,
                "kind": f.split("_")[0],
            }
        )
    )
pw = pd.concat(pw, ignore_index=True)
pw_tree = cKDTree(pw[["x", "y"]].to_numpy())
hwm = gpd.read_file(REPO / "data/validation_nj2/sandy_hwms_nj2.geojson").to_crs(32618)
hwm_tree = cKDTree(np.c_[hwm.geometry.x, hwm.geometry.y])
wmask = NS.water_mask_path("v4")
motf = REPO / "data/validation_v4/sandy_motf_extent_v4.tif"
motf_px = Pixels(motf)


def crossing_sill(px, m, e):
    """Pixel sill of a straight crossing of link e: over lateral lines (1.5 m apart, across the link width),
    the max along the line between the two face centres; return (min over lines, its ridge-top x, y, width of the
    ridge above the sill - 0.10 m along that line, the ground at either end)."""
    a, b = m.nm[e], m.nmu[e]
    xa, ya, xb, yb = x[a], y[a], x[b], y[b]
    L = np.hypot(xb - xa, yb - ya)
    t = np.array([xb - xa, yb - ya]) / L
    nrm = np.array([-t[1], t[0]])
    half = 0.5 * min(m.size[a], m.size[b])
    s = np.arange(0, L + 0.01, 1.5)
    o = np.arange(-half, half + 0.01, 1.5)
    X = xa + t[0] * s[None, :] + nrm[0] * o[:, None]
    Y = ya + t[1] * s[None, :] + nrm[1] * o[:, None]
    P = px.sample(X, Y).reshape(X.shape)
    if not np.isfinite(P).any():
        return (np.nan,) * 6
    mx = np.nanmax(np.where(np.isfinite(P), P, -99), axis=1)
    i = int(np.argmin(mx))
    row = P[i]
    k = int(np.nanargmax(row))
    width = 1.5 * np.sum(row > mx[i] - 0.10)
    return (
        float(mx[i]),
        float(X[i, k]),
        float(Y[i, k]),
        float(width),
        float(np.nanmin(row[: max(k, 1)])),
        float(np.nanmin(row[k:])),
    )


rows_all = []
for key, (b, wf) in WEIRSET.items():
    m = meshes[b]
    cz = np.load(OUT / f"conn_{key}.npz")
    weirs = dict(zip(cz["weir_u"].tolist(), cz["weir_h"].tolist()))
    wname = dict(zip(cz["weir_u"].tolist(), cz["weir_name"].tolist()))
    w = m.sill(weirs)
    C, bott = cz["C"].astype("f8"), cz["bott"].astype(np.int64)
    bd = np.load(OUT / f"bed_{b}.npz")
    nd, mg = bd["nd"], bd["mean_ground"].astype("f8")
    Lf = (
        F["mhhw"].astype("f8") + 0.6
        if key == "2026_inund"
        else F["L_sandy"].astype("f8")
    )
    held = (
        nd
        & np.isfinite(Lf)
        & (mg < Lf - 0.10)
        & np.isfinite(C)
        & (C > Lf + 0.05)
        & (bott >= 0)
    )
    log(f"{key}: held {held.sum():,} faces, {area[held].sum() / 1e6:.1f} km2")
    hb = bott[held]
    df = pd.DataFrame({"e": hb, "a": area[held], "f": np.flatnonzero(held)})
    G = df.groupby("e").agg(km2=("a", lambda v: v.sum() / 1e6), n=("a", "size"))
    G = G[G.km2 >= 0.05].sort_values("km2", ascending=False)
    log(f"   {len(G)} bottlenecks with >= 0.05 km2 ({G.km2.sum():.1f} km2)")
    px = Pixels(RASTER[b])
    out = []
    for e, r in G.iterrows():
        fs = df.f[df.e == e].to_numpy()
        a_, b_ = m.nm[e], m.nmu[e]
        ex, ey = 0.5 * (x[a_] + x[b_]), 0.5 * (y[a_] + y[b_])
        lon, lat = TO_LL.transform(ex, ey)
        cls = "none"
        if e in weirs:
            cls = "weir:" + wname[e]
        elif nld_tree.query([ex, ey])[0] <= 30:
            cls = "nld"
        onw = NS.sample_raster(wmask, np.array([ex]), np.array([ey]))[0] == 1
        ps, rx, ry, rw, g1, g2 = crossing_sill(px, m, e)
        mo = motf_px.sample(x[fs], y[fs]) if key == "2012_storm" else np.array([np.nan])
        motf_wet = (
            float(np.nansum(area[fs] * (mo == 1)) / area[fs].sum())
            if key == "2012_storm"
            else np.nan
        )
        # consequence: lower the bottleneck to its faces' z_zmin, re-walk
        if len(out) < 150:
            w2 = w.copy()
            w2[e] = max(m.z_zmin[a_], m.z_zmin[b_])
            C2, _ = graph.connect(w2)
            dC = C - C2
            mv = nd & np.isfinite(dC) & (dC > 0.10)
            sw = nd & np.isfinite(C2) & (C > Lf) & (C2 <= Lf)
        else:
            mv = sw = np.zeros(1, bool)
        dpw, ipw = pw_tree.query([ex, ey])
        nh = len(hwm_tree.query_ball_point([ex, ey], 500))
        out.append(
            dict(
                set=key,
                bed=b,
                e=int(e),
                lon=lon,
                lat=lat,
                held_km2=r.km2,
                held_faces=int(r.n),
                sill_m=w[e],
                uv_zmin=m.uvz[e],
                level_m=float(np.nanmedian(Lf[fs])),
                ground_p50=float(np.median(mg[fs])),
                cls=cls,
                on_mapped_water=bool(onw),
                pix_sill=ps,
                ridge_lon=TO_LL.transform(rx, ry)[0] if np.isfinite(rx) else np.nan,
                ridge_lat=TO_LL.transform(rx, ry)[1] if np.isfinite(ry) else np.nan,
                ridge_width_m=rw,
                ground_side1=g1,
                ground_side2=g2,
                motf_wet_share=motf_wet,
                lower_move_km2=area[mv].sum() / 1e6 if mv.size > 1 else np.nan,
                lower_switch_km2=area[sw].sum() / 1e6 if sw.size > 1 else np.nan,
                power_km=dpw / 1000,
                power_name=pw.name[ipw],
                power_kind=pw.kind[ipw],
                hwm_500m=nh,
                county=county[a_],
                bank=s4_bank(county[a_]),
            )
        )
    P = pd.DataFrame(out)
    P.to_csv(OUT / f"pockets_{key}.csv", index=False, float_format="%.4f")
    log(f"   written ({time.time() - t0:.0f}s)")
