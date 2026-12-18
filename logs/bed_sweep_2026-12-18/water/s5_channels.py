"""S5: thalweg + flatness profiles of the 57 nj3 A12 channels on both beds (read-only).

Path: each A12 channel's source(s) -> open water, from `data/nhdplus_hr/work/inflow_paths.parquet` (NHD flowlines in
downstream order, order 0 at the source), resampled every 3.125 m and kept inside that channel's A12 polygon.

At each station, a cross-section perpendicular to the path, every 1.5625 m (each bed pixel hit at least once):
  thalweg t   = min bed within |o| <= max(w/2, 6.25) + 12.5 m   (w = NHD width of the nearest 12.5 m sample;
                the +12.5 m absorbs NHD line offset, like A12's 25 m buffer)
  flat        = the bed within |o - o*| <= max(w/2, 4.7) m of the thalweg offset o* has range <= 0.05 m
                (a hydro-flattened lidar water surface; a real bed varies across 3+ pixels)
Along the path (downstream):
  G(s) = max(t[s:])            1-D connection level to the channel's downstream end along the channel
  pond P = G - t               an ADVERSE ridge holds water upstream of it
  RIDGE event: a pond segment (P > 0.05) whose max depth >= 0.30 m; its crest = the station that sets G
  FLAT event : >= 50 m of consecutive flat stations with level within 0.05 m of the run start
Beds read through their own (rotated) affine on clipped, non-boundless windows (CLAUDE.md §5).

Outputs: out/s5_stations.parquet, out/s5_events.csv, out/s5_channels.csv
"""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
import shapely
from pyproj import Transformer
from rasterio.windows import Window
from scipy.spatial import cKDTree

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
MHHW = REPO / "data/normal_surface_v4/mhhw_navd88_v4.tif"
TO_LL = Transformer.from_crs(32618, 4326, always_xy=True).transform
STEP = 3.125


class Win:
    """One clipped window of a rotated raster covering a point set; nearest-pixel lookup through ~affine."""

    def __init__(self, path, X, Y, pad=4):
        self.s = rasterio.open(path)
        inv = ~self.s.transform
        c, r = inv * (X, Y)
        c0 = max(int(np.floor(np.nanmin(c))) - pad, 0)
        r0 = max(int(np.floor(np.nanmin(r))) - pad, 0)
        c1 = min(int(np.ceil(np.nanmax(c))) + pad, self.s.width)
        r1 = min(int(np.ceil(np.nanmax(r))) + pad, self.s.height)
        self.a = self.s.read(1, window=Window(c0, r0, c1 - c0, r1 - r0))
        self.c0, self.r0, self.inv = c0, r0, inv

    def __call__(self, X, Y):
        c, r = self.inv * (X, Y)
        c = np.floor(c).astype(np.int64) - self.c0
        r = np.floor(r).astype(np.int64) - self.r0
        ok = (c >= 0) & (r >= 0) & (c < self.a.shape[1]) & (r < self.a.shape[0])
        v = np.full(np.shape(X), np.nan, np.float32)
        v[ok] = self.a[r[ok], c[ok]]
        return v


def path_line(paths, site):
    p = paths[paths.site == site].sort_values("order")
    xy = []
    for g in p.geometry:
        for part in g.geoms if g.geom_type == "MultiLineString" else [g]:
            c = np.asarray(part.coords)[:, :2]
            if xy and np.hypot(*(c[0] - xy[-1][-1])) > np.hypot(*(c[-1] - xy[-1][-1])):
                c = c[::-1]
            xy.append(c)
    return shapely.LineString(np.vstack(xy))


def runs(mask):
    """(start, stop) of True runs."""
    m = np.r_[False, mask, False].astype(np.int8)
    d = np.diff(m)
    return list(zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0]))


def main():
    OUT.mkdir(exist_ok=True)
    paths = gpd.read_parquet(REPO / "data/nhdplus_hr/work/inflow_paths.parquet").to_crs(
        32618
    )
    a12 = gpd.read_file(
        REPO / "logs/refine_rivers_2026-12-01/refine_rivers_A12.geojson"
    ).to_crs(32618)
    smp = pd.read_parquet(
        REPO / "data/nhdplus_hr/work/samples.parquet",
        columns=["x", "y", "width", "d_bf", "totdasqkm"],
    )
    tree = cKDTree(np.c_[smp.x.values, smp.y.values])
    ST, EV, CH = [], [], []
    for _, ch in a12.iterrows():
        poly = ch.geometry
        seen = None
        for site in str(ch.sources).replace(";", " ").replace(",", " ").split():
            if site not in set(paths.site):
                print("no path for", site, flush=True)
                continue
            line = path_line(paths, site)
            s = np.arange(0, line.length, STEP)
            P = shapely.get_coordinates(shapely.line_interpolate_point(line, s))
            inside = shapely.contains_xy(poly, P[:, 0], P[:, 1])
            if inside.sum() < 10:
                continue
            s, P = s[inside], P[inside]
            # a second source of the same channel: drop the stations the first one already covered
            if seen is not None:
                d, _ = cKDTree(seen).query(P)
                keep = d > 6.0
                s, P = s[keep], P[keep]
            seen = P if seen is None else np.vstack([seen, P])
            # break the path where it leaves and re-enters the polygon; each piece >= 10 stations is a sub-reach
            brk = np.nonzero(np.diff(s) > 1.5 * STEP)[0]
            for k in np.split(np.arange(len(s)), brk + 1):
                if len(k) >= 10:
                    one_reach(ch, site, s[k], P[k], smp, tree, ST, EV, CH)

    pd.concat(ST).to_parquet(OUT / "s5_stations.parquet")
    pd.DataFrame(EV).to_csv(OUT / "s5_events.csv", index=False, float_format="%.3f")
    pd.DataFrame(CH).to_csv(OUT / "s5_channels.csv", index=False, float_format="%.3f")


def one_reach(ch, site, s, P, smp, tree, ST, EV, CH):
    if True:
        if True:
            n = len(s)
            T = np.gradient(P, axis=0)
            T /= np.maximum(np.hypot(T[:, 0], T[:, 1]), 1e-9)[:, None]
            N = np.c_[-T[:, 1], T[:, 0]]
            _, j = tree.query(P)
            w = np.clip(np.nan_to_num(smp.width.values[j], nan=8.0), 3.0, 60.0)
            dbf = smp.d_bf.values[j]
            hw_t = np.maximum(w / 2, 6.25) + 12.5
            o = np.arange(-hw_t.max(), hw_t.max() + 1e-6, 1.5625)
            X = P[:, 0, None] + N[:, 0, None] * o
            Y = P[:, 1, None] + N[:, 1, None] * o
            mh = Win(MHHW, P[:, 0], P[:, 1])(P[:, 0], P[:, 1])
            rec = dict(
                channel=ch.channel,
                site=site,
                s=s,
                x=P[:, 0],
                y=P[:, 1],
                width=w,
                d_bf=dbf,
                mhhw=mh,
            )
            for bed, path in BEDS.items():
                Z = Win(path, X, Y)(X, Y)
                Z[np.abs(o)[None, :] > hw_t[:, None]] = np.nan
                with np.errstate(all="ignore"):
                    t = np.nanmin(Z, 1)
                    ia = np.nanargmin(np.where(np.isfinite(Z), Z, np.inf), 1)
                band = (
                    np.abs(o[None, :] - o[ia][:, None])
                    <= np.maximum(w / 2, 4.7)[:, None]
                )
                Zb = np.where(band, Z, np.nan)
                with np.errstate(all="ignore"):
                    rng = np.nanmax(Zb, 1) - np.nanmin(Zb, 1)
                flat = rng <= 0.05
                G = np.maximum.accumulate(np.nan_to_num(t, nan=-99)[::-1])[::-1]
                Pd = G - t
                (
                    rec[f"t{bed}"],
                    rec[f"flat{bed}"],
                    rec[f"G{bed}"],
                    rec[f"xrange{bed}"],
                ) = t, flat, G, rng
                # ridge events
                for a, b in runs(Pd > 0.05):
                    dmax = float(np.nanmax(Pd[a:b]))
                    if dmax < 0.30 or b >= n:
                        continue
                    crest = int(b + np.argmax(t[b : min(b + 200, n)] >= G[b] - 1e-4))
                    ct = float(t[crest])
                    dn = t[crest : min(crest + 20, n)]
                    lo = crest
                    while lo > 0 and t[lo - 1] > ct - 0.3:
                        lo -= 1
                    hi = crest
                    while hi < n - 1 and t[hi + 1] > ct - 0.3:
                        hi += 1
                    lon, lat = TO_LL(P[crest, 0], P[crest, 1])
                    EV.append(
                        dict(
                            kind="RIDGE",
                            bed=bed,
                            channel=ch.channel,
                            site=site,
                            s_m=float(s[crest]),
                            x=P[crest, 0],
                            y=P[crest, 1],
                            lon=lon,
                            lat=lat,
                            level=ct,
                            pond_max_m=dmax,
                            pond_len_m=float((b - a) * STEP),
                            ridge_above_dn_m=float(ct - np.nanmin(dn)),
                            ridge_width_m=float((hi - lo + 1) * STEP),
                            width=float(w[crest]),
                            d_bf=float(dbf[crest]),
                            mhhw=float(mh[crest]),
                            flat_at_crest=bool(flat[crest]),
                        )
                    )
                # flat runs: consecutive across-channel-flat sections (a hydro-flattened surface may slope downstream)
                for a, b in runs(flat):
                    L = (b - a) * STEP
                    if L < 50:
                        continue
                    mid = (a + b - 1) // 2
                    lon, lat = TO_LL(P[mid, 0], P[mid, 1])
                    EV.append(
                        dict(
                            kind="FLAT",
                            bed=bed,
                            channel=ch.channel,
                            site=site,
                            s_m=float(s[a]),
                            s_end_m=float(s[b - 1]),
                            x=P[mid, 0],
                            y=P[mid, 1],
                            lon=lon,
                            lat=lat,
                            level=float(np.nanmedian(t[a:b])),
                            drop_m=float(t[a] - t[b - 1]),
                            length_m=L,
                            width=float(np.median(w[a:b])),
                            d_bf=float(np.nanmedian(dbf[a:b])),
                            mhhw=float(np.nanmedian(mh[a:b])),
                        )
                    )
            df = pd.DataFrame(rec)
            ST.append(df)
            CH.append(
                dict(
                    channel=ch.channel,
                    site=site,
                    km=round(n * STEP / 1000, 2),
                    **{f"flat_frac_{b}": float(df[f"flat{b}"].mean()) for b in BEDS},
                    **{
                        f"pond03_km_{b}": float(
                            ((df[f"G{b}"] - df[f"t{b}"]) > 0.3).sum() * STEP / 1000
                        )
                        for b in BEDS
                    },
                    tidal_frac=float((df.t2012 < df.mhhw).mean()),
                )
            )
            print(ch.channel, site, n, CH[-1], flush=True)


if __name__ == "__main__":
    main()
