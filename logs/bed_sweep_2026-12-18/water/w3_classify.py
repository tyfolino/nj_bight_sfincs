"""W3: evidence for every water-side candidate (plateau spills from w1, S5 ridges), both beds. Read-only.

Candidates
  P  (w1 plateaus) spill on mapped water (water mask / NHD / OSM waterway within 12.5 m) and
     A_rank >= 0.005 km2 (deep normally-dry ground below the Sandy peak), or A_tidal >= 0.02 km2 with a crest
     >= 0.10 m above the downstream level.
  R  (s5 ridges) on an A12 channel: pond >= 0.30 m, ridge <= 60 m wide, >= 0.30 m above the downstream thalweg.
Evidence per candidate (none of it reads the bed being judged, except the GEOMETRY family):
  GEOMETRY  crest level, ridge width along the mapped line, side levels, flatness at the crest (range <= 0.05 m
            within 6 m = a water surface), read on the 3.125 m bed through its affine.
  OSM       (Geofabrik 2026-12-18 NJ / DE / PA lines + the 11-04 bridge set, which also covers NY) within 20 m:
            bridge, road / rail (no bridge), waterway culvert, dam / weir / dyke / wall.
  NBI       FHWA NBI 2025 record within 40 m: water under (42B 5-9), culvert (43B = 19), max span (item 48).
  REGISTRY  the 2.1.0 run's weir set (sfincs.weir) and drainage structures (sfincs.drn) within 30 m.
  LAKE      a lake pool (normal_surface lake_pool_v4) within 60 m: the crest is a lake outlet (C2).
  OPEN      an independent elevation source sees >= 0.50 m below the crest within 6 m, and within 0.5 m of the
            downstream level or lower: the other bed (2012 <-> 2026), CUDEM 1/9" (2012-era), the NJ 10 ft DEM
            (2014-19), the 2015-24 lidar mosaic (modern_land_2026), eHydro latest, BlueTopo.
  DECIDED   a site of an earlier pass within 50 m (decks 11-04 / modern decks + user 11-05 / underpass 11-05).
  ASSET     power site (plant / substation polygon) or scored HWM / gauge within 500 m of the spill.
Output: out/candidates_evidence.parquet
"""

from __future__ import annotations

import re
import time
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import pyogrio
import rasterio
import shapely
from pyproj import Transformer
from rasterio.windows import Window
from shapely import STRtree

import nj_sfincs  # noqa: F401

REPO = Path("/cache/home/tpj8/nj_bight_sfincs")
W = REPO / "logs/bed_sweep_2026-12-18/water"
OUT = W / "out"
BEDS = {
    "2012": REPO
    / "experiments/nj2w_bed2012_final/_subgrid_nj2_2012_final3/subgrid/dep_subgrid_merged.tif",
    "2026": REPO
    / "experiments/nj2w_bed2026_final/_subgrid_nj2_2026_final2/subgrid/dep_subgrid_merged.tif",
}
RUN = REPO / (
    "experiments/nj2w_bed2012_final/"
    "p4-nowaves+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright"
)
D = REPO / "data"
IND = {  # independent elevation sources (name -> path)
    "cudem_nj": D / "elevation_v3/cudem_nj_v3.vrt",
    "cudem_de": D / "elevation_v4/cudem_delaware_v4.vrt",
    "nj10ft": D / "elevation_v4/nj_10ft_dem_v4.tif",
    "lidar1524": D / "elevation_modern_2026/modern_land_2026.tif",
    "ehydro_latest": D / "elevation_modern_2026/ehydro_latest_2026.tif",
    "bluetopo": D / "elevation_modern_2026/nj2/bluetopo_newer/bluetopo_newer_2026.vrt",
}
SAME_ERA = {
    "2012": {"cudem_nj", "cudem_de"},
    "2026": {"lidar1524", "ehydro_latest", "bluetopo"},
}
TO_LL = Transformer.from_crs(32618, 4326, always_xy=True).transform
TO_UTM = Transformer.from_crs(4326, 32618, always_xy=True).transform


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


class RotBed:
    def __init__(self, p):
        self.s = rasterio.open(p)
        self.inv = ~self.s.transform

    def window(self, x, y, r):
        """Clipped window around (x, y), radius r m -> (array, col0, row0)."""
        c, rr = self.inv * (x, y)
        n = int(r / 3.125) + 3
        c0, r0 = max(int(c) - n, 0), max(int(rr) - n, 0)
        c1, r1 = min(int(c) + n + 1, self.s.width), min(int(rr) + n + 1, self.s.height)
        return self.s.read(1, window=Window(c0, r0, c1 - c0, r1 - r0)), c0, r0

    def sample_in(self, win, X, Y):
        a, c0, r0 = win
        c, r = self.inv * (X, Y)
        c, r = np.floor(c).astype(int) - c0, np.floor(r).astype(int) - r0
        ok = (c >= 0) & (r >= 0) & (c < a.shape[1]) & (r < a.shape[0])
        v = np.full(np.shape(X), np.nan, np.float32)
        v[ok] = a[r[ok], c[ok]]
        return v


class Src:
    def __init__(self, p):
        self.s = rasterio.open(p)
        e = self.s.crs.to_epsg() if self.s.crs else 4326
        e = 4269 if e in (5498, None) else e
        self.tr = Transformer.from_crs(32618, e, always_xy=True).transform
        self.nd = self.s.nodata
        b = self.s.bounds
        self.b = b

    def min_near(self, x, y, r=6.0, step=1.5):
        o = np.arange(-r, r + 1e-6, step)
        X, Y = np.meshgrid(x + o, y + o)
        m = np.hypot(X - x, Y - y) <= r
        Xs, Ys = self.tr(X[m], Y[m])
        b = self.b
        if not (
            (b.left <= np.mean(Xs) <= b.right) and (b.bottom <= np.mean(Ys) <= b.top)
        ):
            return np.nan
        v = np.array(
            [s[0] for s in self.s.sample(zip(Xs, Ys), masked=False)], np.float64
        )
        if self.nd is not None:
            v[v == self.nd] = np.nan
        v[(v < -500) | (v > 500)] = np.nan
        return float(np.nanmin(v)) if np.isfinite(v).any() else np.nan


def _min_near_many(self, x, y, r=6.0, step=1.5):
    o = np.arange(-r, r + 1e-6, step)
    dx, dy = np.meshgrid(o, o)
    m = np.hypot(dx, dy) <= r
    dx, dy = dx[m], dy[m]
    order = np.lexsort((np.round(y, -3), np.round(x, -3)))
    out = np.full(len(x), np.nan)
    b = self.b
    for i in order:
        Xs, Ys = self.tr(x[i] + dx, y[i] + dy)
        if not ((b.left <= Xs.mean() <= b.right) and (b.bottom <= Ys.mean() <= b.top)):
            continue
        v = np.array(
            [q[0] for q in self.s.sample(zip(Xs, Ys), masked=False)], np.float64
        )
        if self.nd is not None:
            v[v == self.nd] = np.nan
        v[(v < -500) | (v > 500)] = np.nan
        if np.isfinite(v).any():
            out[i] = np.nanmin(v)
    return out


Src.min_near_many = _min_near_many


def read_weirs(p):
    lines, name = [], None
    with open(p) as f:
        rows = f.read().splitlines()
    i = 0
    while i < len(rows):
        name = rows[i].strip()
        n = int(rows[i + 1].split()[0])
        xy = np.array(
            [[float(v) for v in rows[i + 2 + k].split()[:2]] for k in range(n)]
        )
        if n >= 2:
            lines.append((name, shapely.LineString(xy)))
        i += 2 + n
    return gpd.GeoDataFrame(
        dict(name=[a for a, _ in lines]), geometry=[b for _, b in lines], crs=32618
    )


def tag(ot, k):
    if not isinstance(ot, str):
        return None
    m = re.search(r'"%s"=>"([^"]*)"' % re.escape(k), ot)
    return m.group(1) if m else None


def load_osm():
    g = pyogrio.read_dataframe(
        W / "cache/osm_lines.gpkg",
        columns=[
            "osm_id",
            "name",
            "highway",
            "waterway",
            "railway",
            "barrier",
            "man_made",
            "other_tags",
        ],
    )
    g = g.to_crs(32618)
    ot = g.other_tags
    br = ot.str.contains('"bridge"=>', na=False) & ~ot.str.contains(
        '"bridge"=>"no"', na=False
    )
    tun = ot.str.contains('"tunnel"=>', na=False) & ~ot.str.contains(
        '"tunnel"=>"no"', na=False
    )
    road = (
        g.highway.notna()
        & ~g.highway.isin(["proposed", "construction", "platform", "elevator"])
    ) | (
        g.railway.notna()
        & ~g.railway.isin(["proposed", "construction", "platform", "razed"])
    )
    culv = g.waterway.notna() & (
        tun | ot.str.contains('"culvert"=>"yes"', na=False) | g.waterway.eq("culvert")
    )
    dam = (
        g.waterway.isin(["dam", "weir", "lock_gate", "sluice_gate"])
        | g.man_made.isin(["dyke", "embankment", "breakwater", "groyne"])
        | g.barrier.isin(
            ["wall", "retaining_wall", "flood_wall", "levee", "dike", "seawall"]
        )
    )
    cls = np.where(
        road & br,
        "bridge",
        np.where(
            road & ~tun,
            "road",
            np.where(culv, "culvert", np.where(dam, "dam", "other")),
        ),
    )
    g["cls"] = cls
    g["bridge_tag"] = [tag(o, "bridge") for o in ot]
    g["layer"] = [tag(o, "layer") for o in ot]
    g["embankment"] = [tag(o, "embankment") for o in ot]
    g = g[g.cls != "other"].reset_index(drop=True)
    # NY: the 11-04 bridge set covers NY too (Geofabrik NY was not pulled)
    b = gpd.read_file(
        "/scratch/tpj8/nj_bight_sfincs_data/decks_2026-11-04/bridges.gpkg"
    ).to_crs(32618)
    b = b[b.src.astype(str).str.contains("new-york", na=False)].copy()
    b["cls"], b["bridge_tag"] = "bridge", b.bridge
    b["waterway"] = None
    g = pd.concat(
        [
            g,
            b[
                [
                    "osm_id",
                    "name",
                    "highway",
                    "railway",
                    "waterway",
                    "cls",
                    "bridge_tag",
                    "layer",
                    "embankment",
                    "geometry",
                ]
            ],
        ],
        ignore_index=True,
    )
    return gpd.GeoDataFrame(g, geometry="geometry", crs=32618)


def decided_sites():
    L = REPO / "logs"
    rows = []
    s = pd.read_csv(L / "decks_2026-11-04/out/sites.csv")
    rows += [
        ("decks1104:" + str(r.site), r.lon, r.lat, str(r.decision))
        for r in s.itertuples()
    ]
    m = pd.read_csv(L / "modern_decks_2026-11-04/out/modern/candidates.csv")
    rows += [
        ("modern1104:" + str(r.id), r.lon, r.lat, str(r.final)) for r in m.itertuples()
    ]
    u = pd.read_csv(L / "modern_decks_2026-11-04/user_decisions_2026-11-05.csv")
    e = pd.read_csv(L / "modern_decks_2026-11-04/out/modern/embankments.csv")
    e = e.merge(u, on="id", how="left")
    rows += [
        ("embank1105:" + str(r.id), r.lon, r.lat, f"user:{r.final}")
        for r in e.itertuples()
    ]
    uc = pd.read_csv(L / "underpass_sweep_2026-11-05/candidates.csv")
    ud = pd.read_csv(L / "underpass_sweep_2026-11-05/user_decisions_2026-11-05.csv")
    ud["site"] = ud.id.str[1:].astype(int)
    uc = uc.merge(ud[["site", "decision"]], on="site", how="left")
    rows += [
        ("underpass1105:" + str(r.site), r.lon, r.lat, str(r.decision))
        for r in uc.itertuples()
    ]
    d = pd.DataFrame(rows, columns=["key", "lon", "lat", "decision"])
    x, y = TO_UTM(d.lon.values, d.lat.values)
    return gpd.GeoDataFrame(d, geometry=gpd.points_from_xy(x, y), crs=32618)


def candidates():
    C = []
    for bed in BEDS:
        T = pd.read_parquet(OUT / f"plateaus_{bed}.parquet")
        onw = (T.water_at_spill > 0) | (T.line_at_spill > 0) | (T.culvert_at_spill > 0)
        A_rank = T.km2_dry_deep_belowH
        tidal = (T.km2_wet_deep >= 0.02) & (T.level - T.f_down >= 0.10)
        k = T[onw & ((A_rank >= 0.005) | tidal)].copy()
        k["check"] = "P"
        k["A_conn"] = k.km2_dry_deep
        k["A_rank"] = k.km2_dry_deep_belowH
        k["A_tidal"] = k.km2_wet_deep
        k["A_m06"] = k.km2_dry_deep_below_mhhw06
        C.append(k)
    e = pd.read_csv(OUT / "s5_events.csv")
    r = e[
        (e.kind == "RIDGE")
        & (e.ridge_width_m <= 60)
        & (e.ridge_above_dn_m >= 0.30)
        & (e.pond_max_m >= 0.30)
    ]
    r = r.copy()
    r["bed"] = r.bed.astype(str)
    r["check"] = "R"
    C.append(r.rename(columns={"channel": "a12_name"}))
    C = pd.concat(C, ignore_index=True)
    C["bed"] = C.bed.astype(str)
    return C


def main():
    t0 = time.time()
    C = candidates()
    log("candidates", C.groupby(["check", "bed"]).size().to_dict())
    pts = gpd.GeoSeries(gpd.points_from_xy(C.x, C.y), crs=32618)
    osm = load_osm()
    log("osm", osm.cls.value_counts().to_dict(), f"{time.time() - t0:.0f}s")
    tree = STRtree(osm.geometry.values)
    near = {k: [""] * len(C) for k in ["bridge", "road", "culvert", "dam"]}
    nd = {k: np.full(len(C), np.nan) for k in near}
    pi, oi = tree.query(pts.values, predicate="dwithin", distance=20.0)
    dist = shapely.distance(pts.values[pi], osm.geometry.values[oi])
    for p, o, dd in sorted(zip(pi, oi, dist), key=lambda t: t[2]):
        k = osm.cls.iat[o]
        if near[k][p] == "":
            nm = osm.name.iat[o] if isinstance(osm.name.iat[o], str) else ""
            kind = (
                osm.highway.iat[o]
                if isinstance(osm.highway.iat[o], str)
                else (
                    osm.railway.iat[o]
                    if isinstance(osm.railway.iat[o], str)
                    else str(osm.waterway.iat[o])
                )
            )
            near[k][p] = f"{kind}:{nm}:{osm.osm_id.iat[o]}"
            nd[k][p] = dd
    for k in near:
        C[f"osm_{k}"] = near[k]
        C[f"osm_{k}_m"] = nd[k]
    # NBI
    nbi = pd.read_csv(
        REPO / "logs/nbi_crossings_2026-11-05/out/nbi_domain.csv",
        dtype={"und": str, "type43": str},
    )
    nb = gpd.GeoDataFrame(nbi, geometry=gpd.points_from_xy(nbi.x, nbi.y), crs=32618)
    j = gpd.sjoin_nearest(
        gpd.GeoDataFrame(geometry=pts),
        nb[
            [
                "struct",
                "und",
                "type43",
                "maxspan48",
                "len49",
                "carried",
                "feat",
                "state",
                "geometry",
            ]
        ],
        how="left",
        max_distance=40.0,
        distance_col="nbi_m",
    )
    j = j[~j.index.duplicated()]
    for c in [
        "struct",
        "und",
        "type43",
        "maxspan48",
        "len49",
        "carried",
        "feat",
        "nbi_m",
    ]:
        C[f"nbi_{c}" if not c.startswith("nbi") else c] = j[c].values
    st = gpd.sjoin_nearest(
        gpd.GeoDataFrame(geometry=pts), nb[["state", "geometry"]], how="left"
    )
    C["state"] = st[~st.index.duplicated()].state.values
    # registry structures
    wr = read_weirs(RUN / "sfincs.weir")
    jw = gpd.sjoin_nearest(
        gpd.GeoDataFrame(geometry=pts),
        wr,
        how="left",
        max_distance=30.0,
        distance_col="weir_m",
    )
    jw = jw[~jw.index.duplicated()]
    C["registry_weir"], C["registry_weir_m"] = jw.name.values, jw.weir_m.values
    drn = np.loadtxt(RUN / "sfincs.drn", ndmin=2)
    dp = shapely.points(np.r_[drn[:, :2], drn[:, 2:4]])
    C["registry_drn_m"] = [float(shapely.distance(p, dp).min()) for p in pts.values]
    # decided
    dec = decided_sites()
    jd = gpd.sjoin_nearest(
        gpd.GeoDataFrame(geometry=pts),
        dec,
        how="left",
        max_distance=50.0,
        distance_col="dec_m",
    )
    jd = jd[~jd.index.duplicated()]
    C["decided_key"], C["decided"], C["decided_m"] = (
        jd.key.values,
        jd.decision.values,
        jd.dec_m.values,
    )
    # assets / HWM / gauges within 500 m
    pw = pd.concat(
        [
            gpd.read_file(D / "power_infra/plant_polygons.geojson")
            .to_crs(32618)
            .assign(kind="plant"),
            gpd.read_file(D / "power_infra/substation_polygons.geojson")
            .to_crs(32618)
            .assign(kind="sub"),
        ]
    )
    pw_name = pw["name"] if "name" in pw else pw.index.astype(str)
    pt = STRtree(pw.geometry.values)
    a_i, a_o = pt.query(pts.values, predicate="dwithin", distance=500.0)
    asset = [""] * len(C)
    for p, o in zip(a_i, a_o):
        if asset[p] == "":
            asset[p] = f"{pw.kind.iat[o]}:{pw_name.iat[o]}"
    C["near_asset"] = asset
    hw = pd.read_csv(D / "validation_nj2/protocol_2026-11-30/hwm_marks.csv")
    ga = pd.read_csv(D / "validation_nj2/protocol_2026-11-30/gauges.csv")
    obs = pd.concat(
        [
            hw.assign(k="hwm:" + hw.hwm_id.astype(str))[["k", "lon", "lat"]],
            ga.assign(k="gauge:" + ga.name)[["k", "lon", "lat"]],
        ]
    )
    ox, oy = TO_UTM(obs.lon.values, obs.lat.values)
    ot_ = STRtree(shapely.points(ox, oy))
    o_i, o_o = ot_.query(pts.values, predicate="dwithin", distance=500.0)
    nobs = [""] * len(C)
    for p, o in zip(o_i, o_o):
        nobs[p] = (nobs[p] + "," if nobs[p] else "") + obs.k.iat[o]
    C["near_obs"] = nobs
    log("vector evidence done", f"{time.time() - t0:.0f}s")

    # lake pool within 60 m
    lp = rasterio.open(D / "normal_surface_v4/lake_pool_v4.tif")
    lpa = lp.read(1)
    inv = ~lp.transform
    lake = np.zeros(len(C), bool)
    for i, (x, y) in enumerate(zip(C.x, C.y)):
        c, r = inv * (x, y)
        c, r = int(c), int(r)
        w = lpa[max(r - 2, 0) : r + 3, max(c - 2, 0) : c + 3]
        lake[i] = np.isfinite(w).any()
    C["lake_60m"] = lake

    # geometry on the bed + independent sources
    beds = {b: RotBed(p) for b, p in BEDS.items()}
    srcs = {k: Src(p) for k, p in IND.items() if Path(p).exists()}
    fl = gpd.read_parquet(D / "nhdplus_hr/work/flowlines_nj2.parquet")
    ww = osm[osm.waterway.notna()]
    lines = np.r_[fl.geometry.values, ww.geometry.values]
    ltree = STRtree(lines)
    G = []
    for i, r in enumerate(C.itertuples()):
        bed = r.bed
        x, y = r.x, r.y
        Bw = beds[bed].window(x, y, 120.0)
        Ow = beds["2026" if bed == "2012" else "2012"].window(x, y, 12.0)
        oo = np.arange(-6, 6.01, 1.5)
        X0, Y0 = np.meshgrid(x + oo, y + oo)
        crest_local = beds[bed].sample_in(Bw, X0, Y0)
        flat = (
            float(np.nanmax(crest_local) - np.nanmin(crest_local))
            if np.isfinite(crest_local).any()
            else np.nan
        )
        # along-line profile through the nearest mapped line
        k = ltree.query_nearest(shapely.Point(x, y), max_distance=30.0)
        width = up = dn = np.nan
        if len(k):
            ln = lines[k[0]]
            s0 = ln.project(shapely.Point(x, y))
            sa = np.arange(-90, 90.01, 1.5625)
            ss = np.clip(s0 + sa, 0, ln.length)
            P = shapely.get_coordinates(shapely.line_interpolate_point(ln, ss))
            T = np.gradient(P, axis=0)
            T /= np.maximum(np.hypot(T[:, 0], T[:, 1]), 1e-9)[:, None]
            N = np.c_[-T[:, 1], T[:, 0]]
            ox_ = np.arange(-10, 10.01, 1.5625)
            Z = beds[bed].sample_in(
                Bw,
                P[:, 0, None] + N[:, 0, None] * ox_,
                P[:, 1, None] + N[:, 1, None] * ox_,
            )
            with np.errstate(all="ignore"):
                prof = np.nanmin(Z, 1)
            mid = len(sa) // 2
            seg = prof[mid - 13 : mid + 14]
            if np.isfinite(seg).any():
                ic = mid - 13 + int(np.nanargmax(seg))
                zc = prof[ic]
                lo = ic
                while lo > 0 and prof[lo - 1] > zc - 0.3:
                    lo -= 1
                hi = ic
                while hi < len(prof) - 1 and prof[hi + 1] > zc - 0.3:
                    hi += 1
                width = (hi - lo + 1) * 1.5625
                a_ = prof[max(ic - 58, 0) : max(ic - 13, 0)]
                b_ = prof[ic + 13 : ic + 58]
                up = float(np.nanmin(a_)) if np.isfinite(a_).any() else np.nan
                dn = float(np.nanmin(b_)) if np.isfinite(b_).any() else np.nan
        other = beds["2026" if bed == "2012" else "2012"].sample_in(Ow, X0, Y0)
        rec = dict(
            crest_flat_range=flat,
            crest_width_m=width,
            side_a=up,
            side_b=dn,
            other_bed_min=float(np.nanmin(other))
            if np.isfinite(other).any()
            else np.nan,
        )
        G.append(rec)
        if i % 200 == 0:
            log(i, "/", len(C), f"{time.time() - t0:.0f}s")
    G = pd.DataFrame(G)
    for kname, s in srcs.items():
        G[f"ind_{kname}"] = s.min_near_many(C.x.values, C.y.values)
        log(
            "source",
            kname,
            int(np.isfinite(G[f"ind_{kname}"]).sum()),
            f"{time.time() - t0:.0f}s",
        )
    C = pd.concat([C.reset_index(drop=True), G], axis=1)
    C.to_parquet(OUT / "candidates_evidence.parquet")
    log("wrote", len(C), f"{time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
