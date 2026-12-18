"""S3a (a)+(b)+(c) on NLD lines: crest held lower than the NLD crest, gaps, flanks; consequence of the fix.

    python -I s2_nld.py      (compute node, after s1_graph.py; ~20 min, < 40 G)

Per weir set (2012_storm on the 2012 bed; 2026_storm and 2026_inund on the 2026 bed):
  crossings  = every active link an NLD route crosses (engine rule). NLD crest at the crossing = the engine's
               interpolation of the route Z (US ft -> m; Z <= 0.5 ft unknown -> nearest known vertex of the route).
               model crest = the link sill with the dated weirs. D = NLD - model.
  pixel      = every 5 m along the route, max of the bed raster over a +-12 m normal transect at 3 m (affine).
  leaks      = normally-dry faces inside the leveed area (shrunk 20 m) with C < NLD p10 - 0.10 and C < level;
               the bottleneck link that sets C, its distance to the system's routes.
  fix        = every crossing of the system's routes raised to max(model, NLD); C recomputed; normally-dry area
               with |dC| > 0.10 and area that switches at the level.
Writes out/nld_crossings_<set>.csv, out/nld_pixel_<bed>.csv, out/nld_systems_<set>.csv.
"""

import sys

sys.path.insert(
    0, "/cache/home/tpj8/nj_bight_sfincs/logs/bed_sweep_2026-12-18/barriers"
)
import time

import geopandas as gpd
import numpy as np
import pandas as pd
from blib import NLD, OUT, RASTER, TO_UTM, USFT, WEIRSET, Graph, Mesh, Pixels, log
from shapely.geometry import LineString, Point
from shapely.ops import unary_union

t0 = time.time()
F = dict(np.load(OUT / "faces.npz", allow_pickle=False))
routes = gpd.read_file(NLD / "layer_15.geojson")
areas = (
    gpd.read_file(NLD / "layer_16.geojson")
    .set_crs(4326, allow_override=True)
    .to_crs(32618)
)


def route_xyz(geom):
    parts = [geom] if geom.geom_type == "LineString" else list(geom.geoms)
    out = []
    for g in parts:
        c = np.asarray(g.coords)
        x, y = TO_UTM.transform(c[:, 0], c[:, 1])
        z = c[:, 2] * USFT if c.shape[1] > 2 else np.full(len(c), np.nan)
        z = np.where(c[:, 2] > 0.5, z, np.nan) if c.shape[1] > 2 else z
        if np.isfinite(z).any() and not np.isfinite(z).all():
            k = np.flatnonzero(np.isfinite(z))
            s = np.r_[0, np.cumsum(np.hypot(np.diff(x), np.diff(y)))]
            z = np.interp(
                s, s[k], z[k]
            )  # fill unknown from the known vertices along the route
        out.append((np.asarray(x), np.asarray(y), z))
    return out


R = []
for i, r in routes.iterrows():
    for k, (x, y, z) in enumerate(route_xyz(r.geometry)):
        R.append(
            dict(
                rid=f"{r.ROUTE_ID}_{k}",
                system_id=int(r.SYSTEM_ID),
                system=r.SYSTEM_NAME,
                states=r.STATES,
                x=x,
                y=y,
                z=z,
            )
        )
log(
    f"{len(R)} route parts; {sum(np.isfinite(p['z']).all() for p in R)} with a full crest Z"
)

meshes = {b: Mesh(b) for b in ("2012", "2026")}
graph = Graph(meshes["2012"])
x, y, area = F["x"], F["y"], F["area"].astype("f8")

# ------------------------------------------------------------------ pixel crest along every route, per bed
for b in ("2012", "2026"):
    px = Pixels(RASTER[b])
    rows = []
    for p in R:
        ls = LineString(np.c_[p["x"], p["y"]])
        if ls.length < 5:
            continue
        s = np.arange(0, ls.length, 5.0)
        pts = np.array([ls.interpolate(v).coords[0] for v in s])
        zN = (
            np.interp(
                s,
                np.r_[0, np.cumsum(np.hypot(np.diff(p["x"]), np.diff(p["y"])))],
                p["z"],
            )
            if np.isfinite(p["z"]).all()
            else np.full(s.size, np.nan)
        )
        t = np.gradient(pts, axis=0)
        t /= np.maximum(np.hypot(t[:, 0], t[:, 1]), 1e-9)[:, None]
        nrm = np.c_[-t[:, 1], t[:, 0]]
        off = np.arange(-12, 12.1, 3.0)
        X = pts[:, 0, None] + nrm[:, 0, None] * off
        Y = pts[:, 1, None] + nrm[:, 1, None] * off
        P = px.sample(X, Y).reshape(X.shape)
        Pmax = np.nanmax(np.where(np.isfinite(P), P, -99), axis=1)
        Pmax[Pmax < -98] = np.nan
        for j in range(s.size):
            rows.append(
                (
                    p["rid"],
                    p["system"],
                    p["system_id"],
                    s[j],
                    pts[j, 0],
                    pts[j, 1],
                    zN[j],
                    Pmax[j],
                )
            )
    df = pd.DataFrame(
        rows,
        columns=["rid", "system", "system_id", "s", "x", "y", "nld_m", "pixel_crest_m"],
    )
    df.to_csv(OUT / f"nld_pixel_{b}.csv", index=False, float_format="%.3f")
    log(f"pixel {b}: {len(df):,} samples ({time.time() - t0:.0f}s)")

# ------------------------------------------------------------------ crossings, leaks, fixes per weir set
for key, (b, wf) in WEIRSET.items():
    m = meshes[b]
    cz = np.load(OUT / f"conn_{key}.npz")
    weirs = dict(zip(cz["weir_u"].tolist(), cz["weir_h"].tolist()))
    w = m.sill(weirs)
    C, bott = cz["C"].astype("f8"), cz["bott"]
    nd = np.load(OUT / f"bed_{b}.npz")["nd"]
    if key == "2026_inund":
        Lf = F["mhhw"].astype("f8") + 0.6
    else:
        Lf = F["L_sandy"].astype("f8")
    rows = []
    for p in R:
        if not np.isfinite(p["z"]).all():
            continue
        xp, yp, zp = p["x"].astype("f4"), p["y"].astype("f4"), p["z"].astype("f4")
        for u, irow in m.find_uv(xp, yp).items():
            h, xu, yu = m.crest_at(u, xp, yp, zp, irow)
            a_, b_ = m.nm[u], m.nmu[u]
            lvl = (
                np.nanmax([Lf[a_], Lf[b_]])
                if np.isfinite([Lf[a_], Lf[b_]]).any()
                else np.nan
            )
            rows.append(
                (
                    p["rid"],
                    p["system"],
                    p["system_id"],
                    p["states"],
                    u,
                    xu,
                    yu,
                    h,
                    w[u],
                    m.uvz[u],
                    weirs.get(u, np.nan),
                    lvl,
                    max(C[a_], C[b_]) if np.isfinite([C[a_], C[b_]]).all() else np.nan,
                )
            )
    X = pd.DataFrame(
        rows,
        columns=[
            "rid",
            "system",
            "system_id",
            "states",
            "uv",
            "x",
            "y",
            "nld_m",
            "model_m",
            "uv_zmin",
            "weir_m",
            "level_m",
            "C_m",
        ],
    )
    X = X.drop_duplicates("uv")
    X["deficit"] = X.nld_m - X.model_m
    X["used"] = X.level_m > X.model_m + 0.05
    X["flag"] = (X.deficit > 0.30) & X.used
    X.to_csv(OUT / f"nld_crossings_{key}.csv", index=False, float_format="%.3f")
    log(
        f"{key}: {len(X):,} crossings, {X.flag.sum():,} flagged ({time.time() - t0:.0f}s)"
    )

    S = []
    for sid, g in X.groupby("system_id"):
        name = g.system.iloc[0]
        rl = [
            LineString(np.c_[p["x"], p["y"]])
            for p in R
            if p["system_id"] == sid and len(p["x"]) > 1
        ]
        rline = unary_union(rl)
        nldp10 = float(np.nanpercentile(g.nld_m, 10))
        # leaks: normally-dry faces inside the leveed area(s)
        A = areas[areas.SYSTEM_ID == sid]
        leak_km2 = inside_km2 = 0.0
        bx = by = bs = bd = np.nan
        if len(A):
            poly = A.geometry.union_all().buffer(-20)
            if not poly.is_empty:
                x0, y0, x1, y1 = poly.bounds
                cand = np.flatnonzero((x > x0) & (x < x1) & (y > y0) & (y < y1) & nd)
                from shapely import contains_xy

                ins = cand[contains_xy(poly, x[cand], y[cand])]
                inside_km2 = area[ins].sum() / 1e6
                lk = ins[(C[ins] < nldp10 - 0.10) & (C[ins] < Lf[ins])]
                leak_km2 = area[lk].sum() / 1e6
                if lk.size:
                    e = bott[lk]
                    e = e[e >= 0]
                    if e.size:
                        vals, cnt = np.unique(e, return_counts=True)
                        e0 = vals[np.argmax(cnt)]
                        bx = 0.5 * (x[m.nm[e0]] + x[m.nmu[e0]])
                        by = 0.5 * (y[m.nm[e0]] + y[m.nmu[e0]])
                        bs = w[e0]
                        bd = rline.distance(Point(bx, by))
        # fix: raise every crossing to the NLD crest
        u = g.uv.to_numpy()
        w2 = w.copy()
        w2[u] = np.maximum(w2[u], g.nld_m.to_numpy())
        if (w2[u] > w[u] + 1e-6).any():
            C2, _ = graph.connect(w2)
            dC = C2 - C
            mv = nd & np.isfinite(dC) & (np.abs(dC) > 0.10)
            sw = nd & np.isfinite(C2) & (C <= Lf) & (C2 > Lf)
            mv_km2, sw_km2 = area[mv].sum() / 1e6, area[sw].sum() / 1e6
            # where does the switched land lie (centroid)?
            cx = float(np.average(x[sw], weights=area[sw])) if sw.any() else np.nan
            cy = float(np.average(y[sw], weights=area[sw])) if sw.any() else np.nan
        else:
            mv_km2 = sw_km2 = 0.0
            cx = cy = np.nan
        S.append(
            dict(
                system_id=sid,
                system=name,
                states=g.states.iloc[0],
                n_cross=len(g),
                n_weir=int(np.isfinite(g.weir_m).sum()),
                nld_p10=nldp10,
                nld_p50=float(g.nld_m.median()),
                model_p50=float(g.model_m.median()),
                deficit_p50=float(g.deficit.median()),
                n_used=int(g.used.sum()),
                n_flag=int(g.flag.sum()),
                level_p50=float(np.nanmedian(g.level_m))
                if g.level_m.notna().any()
                else np.nan,
                leveed_dry_km2=inside_km2,
                leak_km2=leak_km2,
                leak_bott_x=bx,
                leak_bott_y=by,
                leak_bott_sill=bs,
                leak_bott_dist_m=bd,
                fix_move_km2=mv_km2,
                fix_switch_km2=sw_km2,
                switch_cx=cx,
                switch_cy=cy,
            )
        )
    pd.DataFrame(S).sort_values("fix_switch_km2", ascending=False).to_csv(
        OUT / f"nld_systems_{key}.csv", index=False, float_format="%.3f"
    )
    log(f"{key}: {len(S)} systems done ({time.time() - t0:.0f}s)")
