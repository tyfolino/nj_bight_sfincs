"""W1: pixel-level connection levels and plateaus for one bed (water side of the 12-18 bed sweep).

Read-only. Everything is held in memory; only small tables go to out/ and two 25 m preview rasters to cache/.

1. The merged 3.125 m bed (ROTATED frame, CLAUDE.md §5) is read in full-width strips (no boundless reads) and
   min-pooled 2 x 2 to 6.25 m, in the raster's own frame (A6 = A3 * scale(2)). A min keeps a channel >= 1 pixel
   wide open; a ridge >= 3 pixels (9.4 m) wide survives.
2. nj2's quadtree faces are painted onto that grid (the subgrid raster IS on the quadtree frame: the grid origin
   is 8 pixels / 25 m inside the raster, checked below). Active = mask 1..3; seeds = mask 2 (forced water level).
3. A 4-connected priority flood (Barnes 2014 with a pit stack) gives every cell F, the lowest level at which it
   joins the forced boundary, and a PLATEAU id: every cell the flood reaches at its parent's level (ground <= that
   level) joins the parent's plateau; each plateau has ONE spill cell (the crest it was entered from).
4. Per plateau: cells, cells deeper than 0.10 m (F - ground), split normally-dry / normally-wet
   (normal_surface v4: NHD water mask, lake pool, MHHW; no MHHW -> 0 m), mapped-water cells.
5. Selected plateaus (enough deep cells AND mapped water inside) get the spill geometry, the downstream level,
   the Sandy peak H on the downstream side (2.1.0 waves-off run, 2012 bed), A_rank (deep dry cells below H) etc.

Usage (compute node): python w1_flood.py --bed 2012|2026 [--threads 16]
"""

from __future__ import annotations

import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import geopandas as gpd
import numba as nb
import numpy as np
import pandas as pd
import rasterio
import shapely
import xarray as xr
from affine import Affine
from pyproj import Transformer
from rasterio import features
from rasterio.warp import Resampling, reproject
from rasterio.windows import Window

import nj_sfincs  # noqa: F401  (pyproj before anything hydromt)

REPO = Path("/cache/home/tpj8/nj_bight_sfincs")
W = REPO / "logs/bed_sweep_2026-12-18/water"
OUT, CACHE = W / "out", W / "cache"
BEDS = {
    "2012": REPO
    / "experiments/nj2w_bed2012_final/_subgrid_nj2_2012_final3/subgrid/dep_subgrid_merged.tif",
    "2026": REPO
    / "experiments/nj2w_bed2026_final/_subgrid_nj2_2026_final2/subgrid/dep_subgrid_merged.tif",
}
QT = REPO / "experiments/nj2w_bed2012_final/_template_sealed/sfincs.nc"
RUN = REPO / (
    "experiments/nj2w_bed2012_final/"
    "p4-nowaves+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright"
)
NS = REPO / "data/normal_surface_v4"
NHD_FL = REPO / "data/nhdplus_hr/work/flowlines_nj2.parquet"
OSM_WW = Path("/scratch/tpj8/nj_bight_sfincs_data/decks_2026-11-04/waterways.gpkg")
A12 = REPO / "logs/refine_rivers_2026-12-01/refine_rivers_A12.geojson"
TO_LL = Transformer.from_crs(32618, 4326, always_xy=True).transform
DEEP = 0.10  # m: "connection level moves by more than 0.10 m"
SEL_DRY = 64  # cells (0.0025 km2) of deep normally-dry ground -> keep the plateau
SEL_WET = 512  # cells (0.02 km2) of deep normally-wet ground -> keep (tidal loss)
CELL_KM2 = 6.25 * 6.25 / 1e6


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


# --------------------------------------------------------------------------------------------- reading
def read_bed6(path, threads):
    src = rasterio.open(path)
    H6, W6 = src.height // 2, src.width // 2
    out = np.empty((H6, W6), np.float32)
    step = 2048
    starts = list(range(0, 2 * H6, step))

    def one(r0):
        with rasterio.open(path) as s:
            n = min(step, 2 * H6 - r0)
            a = s.read(1, window=Window(0, r0, 2 * W6, n)).reshape(n // 2, 2, W6, 2)
            with np.errstate(invalid="ignore"):
                out[r0 // 2 : (r0 + n) // 2] = np.fmin(
                    np.fmin(a[:, 0, :, 0], a[:, 0, :, 1]),
                    np.fmin(a[:, 1, :, 0], a[:, 1, :, 1]),
                )
        return r0

    with ThreadPoolExecutor(threads) as ex:
        list(ex.map(one, starts))
    return out, src.transform, src.transform * Affine.scale(2)


@nb.njit(cache=True)
def paint_faces(c0, r0, s6, msk, H6, W6, mask6, fid6):
    for f in range(len(c0)):
        if msk[f] == 0:
            continue
        for r in range(max(r0[f], 0), min(r0[f] + s6[f], H6)):
            for c in range(max(c0[f], 0), min(c0[f] + s6[f], W6)):
                mask6[r, c] = msk[f]
                fid6[r, c] = f


def to_grid(path, A6, shape, dtype, resampling=Resampling.nearest, fill=np.nan):
    dst = np.full(shape, fill, dtype)
    with rasterio.open(path) as s:
        reproject(
            rasterio.band(s, 1),
            dst,
            dst_transform=A6,
            dst_crs="EPSG:32618",
            dst_nodata=fill,
            resampling=resampling,
            num_threads=8,
            warp_mem_limit=4096,
        )
    return dst


def rasterize_lines(gdf, A6, shape, value=1):
    inv = ~A6

    def tr(xy):
        c, r = inv * (xy[:, 0], xy[:, 1])
        return np.c_[c, r]

    geoms = [shapely.transform(g, tr) for g in gdf.geometry.values if g is not None]
    return features.rasterize(
        ((g, value) for g in geoms),
        out_shape=shape,
        transform=Affine.identity(),
        all_touched=True,
        dtype="uint8",
    )


# --------------------------------------------------------------------------------------------- flood
@nb.njit(cache=True)
def _push(hv, hi, n, v, i):
    if n == len(hv):
        hv2 = np.empty(2 * n, np.float32)
        hi2 = np.empty(2 * n, np.int64)
        hv2[:n] = hv
        hi2[:n] = hi
        hv, hi = hv2, hi2
    k = n
    hv[k] = v
    hi[k] = i
    while k > 0:
        p = (k - 1) >> 1
        if hv[p] <= hv[k]:
            break
        hv[p], hv[k] = hv[k], hv[p]
        hi[p], hi[k] = hi[k], hi[p]
        k = p
    return hv, hi, n + 1


@nb.njit(cache=True)
def _pop(hv, hi, n):
    i = hi[0]
    n -= 1
    hv[0] = hv[n]
    hi[0] = hi[n]
    k = 0
    while True:
        a = 2 * k + 1
        if a >= n:
            break
        b = a + 1
        m = a if (b >= n or hv[a] <= hv[b]) else b
        if hv[k] <= hv[m]:
            break
        hv[m], hv[k] = hv[k], hv[m]
        hi[m], hi[k] = hi[k], hi[m]
        k = m
    return i, n


@nb.njit(cache=True)
def flood(z, act, ncol, F, pid):
    """z, act (uint8 mask 0..3), F (NaN-initialised), pid (-1) are flat views. Returns plateau spill / level."""
    N = z.size
    hv = np.empty(1 << 22, np.float32)
    hi = np.empty(1 << 22, np.int64)
    nh = 0
    pit = np.empty(1 << 22, np.int64)
    npit = 0
    spill = np.empty(1 << 22, np.int64)
    plev = np.empty(1 << 22, np.float32)
    npl = 0
    for i in range(N):
        if act[i] == 2 and not np.isnan(z[i]):
            F[i] = z[i]
            hv, hi, nh = _push(hv, hi, nh, z[i], i)
    nb_ = np.empty(4, np.int64)
    while nh > 0 or npit > 0:
        if npit > 0:
            npit -= 1
            c = pit[npit]
        else:
            c, nh = _pop(hv, hi, nh)
        fc = F[c]
        col = c % ncol
        k = 0
        if col > 0:
            nb_[k] = c - 1
            k += 1
        if col < ncol - 1:
            nb_[k] = c + 1
            k += 1
        if c >= ncol:
            nb_[k] = c - ncol
            k += 1
        if c + ncol < N:
            nb_[k] = c + ncol
            k += 1
        for j in range(k):
            n = nb_[j]
            if act[n] == 0 or not np.isnan(F[n]) or np.isnan(z[n]):
                continue
            if z[n] <= fc:
                F[n] = fc
                p = pid[c]
                if p < 0:
                    if npl == len(spill):
                        s2 = np.empty(2 * npl, np.int64)
                        l2 = np.empty(2 * npl, np.float32)
                        s2[:npl] = spill
                        l2[:npl] = plev
                        spill, plev = s2, l2
                    p = npl
                    spill[p] = c
                    plev[p] = fc
                    npl += 1
                    pid[c] = p
                pid[n] = p
                if npit == len(pit):
                    p2 = np.empty(2 * npit, np.int64)
                    p2[:npit] = pit
                    pit = p2
                pit[npit] = n
                npit += 1
            else:
                F[n] = z[n]
                hv, hi, nh = _push(hv, hi, nh, z[n], n)
    return spill[:npl], plev[:npl]


@nb.njit(cache=True)
def plateau_stats(z, F, pid, water, mh, line, npl):
    ncell = np.zeros(npl, np.int64)
    ndry = np.zeros(npl, np.int64)
    nwet = np.zeros(npl, np.int64)
    nwat = np.zeros(npl, np.int64)
    dmax = np.zeros(npl, np.float32)
    for i in range(z.size):
        p = pid[i]
        if p < 0:
            continue
        ncell[p] += 1
        if water[i] > 0 or line[i] > 0:
            nwat[p] += 1
        d = F[i] - z[i]
        if d > dmax[p]:
            dmax[p] = d
        if d > 0.10:
            m = mh[i]
            if water[i] == 0 and (
                (not np.isnan(m) and z[i] >= m) or (np.isnan(m) and z[i] >= 0.0)
            ):
                ndry[p] += 1
            else:
                nwet[p] += 1
    return ncell, ndry, nwet, nwat, dmax


@nb.njit(cache=True)
def selected_stats(z, F, pid, water, mh, sel_idx, Hp, ncol):
    """For selected plateaus (sel_idx[p] = k >= 0): deep dry cells below H, below MHHW+0.6 (local), bbox,
    centroid of the deep dry cells."""
    K = Hp.size
    nbelowH = np.zeros(K, np.int64)
    nbelow06 = np.zeros(K, np.int64)
    r0 = np.full(K, 1 << 30, np.int64)
    r1 = np.full(K, -1, np.int64)
    c0 = np.full(K, 1 << 30, np.int64)
    c1 = np.full(K, -1, np.int64)
    sr = np.zeros(K, np.float64)
    sc = np.zeros(K, np.float64)
    for i in range(z.size):
        p = pid[i]
        if p < 0:
            continue
        k = sel_idx[p]
        if k < 0:
            continue
        d = F[i] - z[i]
        if d <= 0.10:
            continue
        m = mh[i]
        dry = water[i] == 0 and (
            (not np.isnan(m) and z[i] >= m) or (np.isnan(m) and z[i] >= 0.0)
        )
        r, c = i // ncol, i % ncol
        r0[k] = min(r0[k], r)
        r1[k] = max(r1[k], r)
        c0[k] = min(c0[k], c)
        c1[k] = max(c1[k], c)
        if dry:
            sr[k] += r
            sc[k] += c
            if z[i] < Hp[k]:
                nbelowH[k] += 1
            mm = 0.0 if np.isnan(m) else m
            if z[i] < mm + 0.6:
                nbelow06[k] += 1
    return nbelowH, nbelow06, r0, r1, c0, c1, sr, sc


# --------------------------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bed", required=True, choices=list(BEDS))
    ap.add_argument("--threads", type=int, default=16)
    a = ap.parse_args()
    nb.set_num_threads(a.threads)
    OUT.mkdir(exist_ok=True)
    CACHE.mkdir(exist_ok=True)
    t0 = time.time()

    z, A3, A6 = read_bed6(BEDS[a.bed], a.threads)
    H6, W6 = z.shape
    log("bed6", z.shape, "nan", int(np.isnan(z).sum()), f"{time.time() - t0:.0f}s")

    q = xr.open_dataset(QT)
    fx, fy = q.mesh2d_face_x.values, q.mesh2d_face_y.values
    lev, msk = q.level.values.astype(np.int64), q.mask.values.astype(np.uint8)
    c, r = (~A3) * (fx, fy)
    s3 = 64 >> (lev - 1)
    cf, rf = (c - s3 / 2) / 2, (r - s3 / 2) / 2
    c0, r0 = np.rint(cf).astype(np.int64), np.rint(rf).astype(np.int64)
    err = max(np.abs(cf - c0).max(), np.abs(rf - r0).max())
    log("face->grid alignment error (cells)", round(float(err), 4))
    assert err < 0.05, "quadtree is not on the raster frame"
    mask6 = np.zeros((H6, W6), np.uint8)
    fid6 = np.full((H6, W6), -1, np.int32)
    paint_faces(c0, r0, (s3 // 2).astype(np.int64), msk, H6, W6, mask6, fid6)
    log("active cells", int((mask6 > 0).sum()), "seed cells", int((mask6 == 2).sum()))

    m = xr.open_dataset(RUN / "sfincs_map.nc")
    zsmax = m.zsmax.max("timemax").values.astype(np.float32)
    zb = m.zb.values if "zb" in m else None
    hmax = zsmax - zb if zb is not None else None
    if hmax is not None:
        zsmax = np.where(hmax > 0.05, zsmax, np.nan).astype(
            np.float32
        )  # wet faces only

    mh6 = to_grid(NS / "mhhw_navd88_v4.tif", A6, (H6, W6), np.float32)
    water6 = to_grid(NS / "water_mask_v4.tif", A6, (H6, W6), np.uint8, fill=255)
    water6[water6 == 255] = 0
    pool = to_grid(NS / "lake_pool_v4.tif", A6, (H6, W6), np.float32)
    water6[np.isfinite(pool)] = 2
    del pool
    log("normal surface on grid", f"{time.time() - t0:.0f}s")

    fl = gpd.read_parquet(NHD_FL)
    ww = gpd.read_file(OSM_WW).to_crs(32618)
    ww_open = ww[
        ww.waterway.isin(
            ["river", "stream", "canal", "drain", "ditch", "tidal_channel", "brook"]
        )
    ]
    culv = ww_open.culvert.fillna("").ne("") | ww_open.tunnel.fillna("").isin(
        ["culvert", "yes"]
    )
    line6 = rasterize_lines(fl, A6, (H6, W6), 1)
    line6 = np.maximum(line6, rasterize_lines(ww_open[~culv], A6, (H6, W6), 1))
    culv6 = rasterize_lines(ww_open[culv], A6, (H6, W6), 1)
    a12 = gpd.read_file(A12).to_crs(32618)
    a12_6 = np.zeros((H6, W6), np.uint8)
    inv6 = ~A6
    tr = lambda xy: np.c_[
        (inv6 * (xy[:, 0], xy[:, 1]))[0], (inv6 * (xy[:, 0], xy[:, 1]))[1]
    ]  # noqa: E731
    a12_6 = features.rasterize(
        ((shapely.transform(g, tr), k + 1) for k, g in enumerate(a12.geometry)),
        out_shape=(H6, W6),
        transform=Affine.identity(),
        dtype="uint8",
    )
    log(
        "lines on grid",
        int(line6.sum()),
        "culverts",
        int(culv6.sum()),
        f"{time.time() - t0:.0f}s",
    )

    # self-check of the warp onto the rotated grid: 2000 random active cells vs direct sampling
    rng = np.random.default_rng(1)
    rr, cc = np.nonzero(mask6[::97, ::89])
    k = rng.choice(len(rr), 2000, replace=False)
    rr, cc = rr[k] * 97, cc[k] * 89
    X, Y = A6 * (cc + 0.5, rr + 0.5)
    with rasterio.open(NS / "mhhw_navd88_v4.tif") as s:
        direct = np.array([v[0] for v in s.sample(zip(X, Y))], np.float32)
    ok = np.isfinite(direct) & np.isfinite(mh6[rr, cc])
    log(
        "warp self-check: MHHW |diff| max",
        float(np.abs(direct[ok] - mh6[rr, cc][ok]).max()) if ok.any() else None,
        "n",
        int(ok.sum()),
    )

    F = np.full((H6, W6), np.nan, np.float32)
    pid = np.full((H6, W6), -1, np.int32)
    spill, plev = flood(z.ravel(), mask6.ravel(), W6, F.ravel(), pid.ravel())
    log(
        "flood done: plateaus",
        len(spill),
        "reached",
        int(np.isfinite(F).sum()),
        f"{time.time() - t0:.0f}s",
    )

    zr, Fr, pr = z.ravel(), F.ravel(), pid.ravel()
    ncell, ndry, nwet, nwat, dmax = plateau_stats(
        zr,
        Fr,
        pr,
        water6.ravel(),
        mh6.ravel(),
        np.maximum(line6, culv6).ravel(),
        len(spill),
    )
    sel = np.nonzero(((ndry >= SEL_DRY) | (nwet >= SEL_WET)) & (nwat > 0))[0]
    log("selected plateaus", len(sel))

    # spill geometry, downstream level, mapped water at the spill, Sandy peak downstream
    rows = []
    Hp = np.full(len(sel), np.nan, np.float32)
    for k, p in enumerate(sel):
        s = int(spill[p])
        sr_, sc_ = divmod(s, W6)
        L = float(plev[p])
        win = (slice(max(sr_ - 8, 0), sr_ + 9), slice(max(sc_ - 8, 0), sc_ + 9))
        Fw, Pw, Mw = F[win], pid[win], fid6[win]
        down = np.isfinite(Fw) & (Pw != p) & (Fw < L - 1e-4)
        fdown = float(np.nanmin(np.where(down, Fw, np.nan))) if down.any() else np.nan
        fz = Mw[down & (Mw >= 0)]
        hz = zsmax[fz] if fz.size else np.array([])
        H = float(np.nanmax(hz)) if np.isfinite(hz).any() else np.nan
        if not np.isfinite(H):  # fallback: any wet face within 200 m
            w2 = (slice(max(sr_ - 32, 0), sr_ + 33), slice(max(sc_ - 32, 0), sc_ + 33))
            f2 = fid6[w2][fid6[w2] >= 0]
            h2 = zsmax[f2] if f2.size else np.array([])
            H = float(np.nanmax(h2)) if np.isfinite(h2).any() else np.nan
        Hp[k] = H
        w1 = (slice(max(sr_ - 2, 0), sr_ + 3), slice(max(sc_ - 2, 0), sc_ + 3))
        X, Y = A6 * (sc_ + 0.5, sr_ + 0.5)
        lon, lat = TO_LL(X, Y)
        rows.append(
            dict(
                pid=int(p),
                spill_row=sr_,
                spill_col=sc_,
                x=X,
                y=Y,
                lon=lon,
                lat=lat,
                level=L,
                z_spill=float(z[sr_, sc_]),
                f_down=fdown,
                H_sandy=H,
                mhhw_spill=float(mh6[sr_, sc_]),
                water_at_spill=int(water6[w1].max()),
                line_at_spill=int(line6[w1].max()),
                culvert_at_spill=int(culv6[w1].max()),
                a12_at_spill=int(a12_6[w1].max()),
                a12_in_plateau=0,
                n_cells=int(ncell[p]),
                n_dry_deep=int(ndry[p]),
                n_wet_deep=int(nwet[p]),
                n_water=int(nwat[p]),
                dmax=float(dmax[p]),
            )
        )
    T = pd.DataFrame(rows)
    sel_idx = np.full(len(spill), -1, np.int64)
    sel_idx[sel] = np.arange(len(sel))
    nbH, nb06, br0, br1, bc0, bc1, sr, sc = selected_stats(
        zr,
        Fr,
        pr,
        water6.ravel(),
        mh6.ravel(),
        sel_idx,
        np.nan_to_num(Hp, nan=-99).astype(np.float32),
        W6,
    )
    T["n_dry_deep_belowH"] = nbH
    T["n_dry_deep_below_mhhw06"] = nb06
    T["bbox_r0"], T["bbox_r1"], T["bbox_c0"], T["bbox_c1"] = br0, br1, bc0, bc1
    with np.errstate(invalid="ignore"):
        cr, ccen = (
            sr / np.maximum(T.n_dry_deep.values, 1),
            sc / np.maximum(T.n_dry_deep.values, 1),
        )
    cx, cy = A6 * (ccen + 0.5, cr + 0.5)
    T["dry_cx_lon"], T["dry_cy_lat"] = TO_LL(cx, cy)
    # A12 channel cells inside each selected plateau (S5 association)
    a12r = a12_6.ravel()
    inpl = pr >= 0
    idx = np.nonzero(inpl & (a12r > 0))[0]
    kk = sel_idx[pr[idx]]
    ok = kk >= 0
    if ok.any():
        best = (
            pd.DataFrame(dict(k=kk[ok], ch=a12r[idx][ok]))
            .groupby("k")
            .ch.agg(lambda s: s.mode().iloc[0])
        )
        T.loc[best.index, "a12_in_plateau"] = best.values
    for col in [
        "n_dry_deep",
        "n_wet_deep",
        "n_dry_deep_belowH",
        "n_dry_deep_below_mhhw06",
        "n_cells",
    ]:
        T[col.replace("n_", "km2_")] = T[col] * CELL_KM2
    T["bed"] = a.bed
    T["a12_name"] = [
        a12.channel.iloc[v - 1] if v > 0 else ""
        for v in np.maximum(T.a12_at_spill, T.a12_in_plateau)
    ]
    T.to_parquet(OUT / f"plateaus_{a.bed}.parquet")
    log("wrote", OUT / f"plateaus_{a.bed}.parquet", len(T))

    # 25 m previews: filled depth (max) and connection level (max) per 4 x 4 block
    d = F - z
    Hc, Wc = H6 // 4, W6 // 4
    d4 = np.nanmax(d[: Hc * 4, : Wc * 4].reshape(Hc, 4, Wc, 4), axis=(1, 3))
    prof = dict(
        driver="GTiff",
        height=Hc,
        width=Wc,
        count=1,
        dtype="float32",
        crs="EPSG:32618",
        transform=A6 * Affine.scale(4),
        compress="deflate",
        tiled=True,
        nodata=np.nan,
        predictor=3,
    )
    with rasterio.open(CACHE / f"filldepth25_{a.bed}.tif", "w", **prof) as o:
        o.write(d4.astype(np.float32), 1)
    del d, d4
    json.dump(
        dict(
            bed=a.bed,
            H6=H6,
            W6=W6,
            A6=list(A6)[:6],
            plateaus=len(spill),
            selected=len(sel),
            seconds=round(time.time() - t0),
        ),
        open(OUT / f"w1_{a.bed}.json", "w"),
        indent=1,
    )
    log("done", f"{time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
