#!/usr/bin/env python
"""Gauge-path profiles (plan S4): walk each river inflow gauge's NHDPlus HR main path DOWNSTREAM
to tidal water, profile a bed raster along it, and list SILLS and NID dams on the way. Read-only.

    export PATH=${NJ_TOOLCHAIN:-$HOME/nj_sandy_sfincs}/micromamba/envs/sfincs/bin:$PATH PYTHONPATH=$PWD
    srun --jobid=<hold> --overlap -n 1 -c 4 python scripts/check_gauge_paths.py \
        --bed /scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj3r/base/base25_min.tif

Path (rivers_rule.py's A12 walk, logs/grid_rules_2026-12-19/step1d/rivers/): from the gauge's
flowline (`nhdplusid` in the inflow table), cut at the gauge, downstream through NHDPlusFlow; at
a divergence the main path (drop VAA Divergence == 2; then the larger TotDASqKm); VAA DnHydroSeq
is a cross-check, counted. The walk stops at the first 12.5 m sample on TIDAL water
(`tidal_nj3r.tif` == 1), or where it leaves that raster's frame, or at the network end.

Profile: every 12.5 m, z = min bed over {-1, -1/2, 0, +1/2, +1} cell across the path (a thalweg
proxy; one bed cell, through the raster's own affine — rotated rasters are fine). Bed NaN is
filled by linear interpolation along the path (fraction reported).

SILL (`find_sills`, s5_channels.py's G(s)/RIDGE test): G(s) = max(z[s:]) is the lowest water level
that connects station s to the path's tidal end along the path. Where G > z the bed is ponded
behind a crest downstream; a sill = one crest with its pool, height = crest z - lowest z of its
pool. Sills higher than --sill (0.3 m) are counted. NID dams: every dam within --dam-buffer
(100 m) of the walked path.

Outputs in --out (default logs/bed_rules_2026-12-20/gauge_paths/): gauge_paths.csv (one row per
gauge), gauge_path_sills.csv (every sill over the threshold), gauge_path_samples.parquet.
"""

from __future__ import annotations

import argparse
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

import nj_sfincs  # noqa: F401  (pyproj before hydromt; PROJ_DATA)

ROOT = Path(__file__).resolve().parents[1]
BR = Path("/scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj3r")
NHD_ZIPS = {
    h: ROOT / f"data/grid_rules_nj3/nhdplus_hr/NHDPLUS_H_{h}_HU4_GDB.zip"
    for h in ("0203", "0204")
}
R5 = BR / "r5"
RIVERS_WORK = Path("/scratch/tpj8/grid_rules_2026-12-19/rivers_work")
CRS = 32618
STEP = 12.5
TO_LL = Transformer.from_crs(CRS, 4326, always_xy=True).transform


# ── the pure part ────────────────────────────────────────────────────────────────────────
def fill_nan(z):
    """Linear fill of NaN along the profile (nearest at the ends); all-NaN stays NaN."""
    z = np.asarray(z, float).copy()
    ok = np.isfinite(z)
    if ok.any() and not ok.all():
        i = np.arange(len(z))
        z[~ok] = np.interp(i[~ok], i[ok], z[ok])
    return z


def find_sills(z, thresh=0.3, eps=0.01):
    """Sills on a profile ordered UPSTREAM -> DOWNSTREAM (index 0 = gauge, -1 = tidal end).

    G[s] = max(z[s:]) = the spill level from s to the end. A pool = a run of stations with
    G - z > eps; its crest = the first station at or below the pool where z reaches G (the one
    that sets the level). Pools sharing a crest are one sill. Returns (G, sills), sills = list
    of dicts (crest, crest_z, pool_start, pool_end, pool_min_i, pool_min_z, height), height =
    crest_z - pool_min_z, kept when height > thresh, in downstream order.
    """
    z = np.asarray(z, float)
    n = len(z)
    if n == 0:
        return z.copy(), []
    G = np.maximum.accumulate(z[::-1])[::-1]
    pond = (G - z) > eps
    m = np.r_[False, pond, False].astype(np.int8)
    d = np.diff(m)
    by_crest: dict[int, tuple[int, int]] = {}
    for a, b in zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0]):
        # G is constant from a to the crest; z[b:] contains the max (b < n since G[-1] == z[-1])
        crest = int(b + np.argmax(z[b:] >= G[a]))
        lo, hi = by_crest.get(crest, (a, b))
        by_crest[crest] = (min(lo, a), max(hi, b))
    sills = []
    for crest, (a, b) in sorted(by_crest.items()):
        k = int(a + np.argmin(z[a:b]))
        h = float(z[crest] - z[k])
        if h > thresh:
            sills.append(
                dict(crest=crest, crest_z=float(z[crest]), pool_start=int(a),
                     pool_end=int(b), pool_min_i=k, pool_min_z=float(z[k]), height=h)
            )  # fmt: skip
    return G, sills


# ── rasters through their own affine ─────────────────────────────────────────────────────
class Sampler:
    """Nearest-pixel values at EPSG:32618 points, through ~transform (rotation-safe), reading
    clipped non-boundless windows tile by tile. Off-raster and nodata -> NaN."""

    def __init__(self, path, tile=1024, nodata_is_nan=True):
        self.path = str(path)
        self.s = rasterio.open(self.path)
        self.inv = ~self.s.transform
        self.nodata_is_nan = nodata_is_nan
        self._cache: dict[tuple[int, int], np.ndarray] = {}
        self.tile = tile
        epsg = self.s.crs.to_epsg() if self.s.crs else None
        self.tf = (
            None
            if epsg == CRS
            else Transformer.from_crs(CRS, self.s.crs, always_xy=True)
        )
        x0, y0 = (
            (self.s.bounds.left + self.s.bounds.right) / 2,
            (self.s.bounds.bottom + self.s.bounds.top) / 2,
        )
        a, b, _, d, e, _ = tuple(self.s.transform)[:6]
        if self.s.crs and self.s.crs.is_geographic:  # cell size in metres at the centre
            t = Transformer.from_crs(self.s.crs, CRS, always_xy=True).transform
            p0, p1, p2 = t(x0, y0), t(x0 + a, y0 + d), t(x0 + b, y0 + e)
            self.cell_m = float(
                min(np.hypot(*np.subtract(p1, p0)), np.hypot(*np.subtract(p2, p0)))
            )
        else:
            self.cell_m = float(min(np.hypot(a, d), np.hypot(b, e)))

    def _tile(self, r0, c0, keep=256):
        """one aligned tile (clipped, not boundless), as float with nodata -> NaN; FIFO cache"""
        k = (r0, c0)
        if k not in self._cache:
            h = min(self.tile, self.s.height - r0)
            w = min(self.tile, self.s.width - c0)
            a = self.s.read(1, window=Window(c0, r0, w, h)).astype(float)
            nod = self.s.nodata if self.nodata_is_nan else None
            if nod is not None and np.isfinite(nod):
                a[a == nod] = np.nan
            if len(self._cache) >= keep:
                self._cache.pop(next(iter(self._cache)))
            self._cache[k] = a
        return self._cache[k]

    def __call__(self, X, Y):
        X, Y = np.asarray(X, float).ravel(), np.asarray(Y, float).ravel()
        if self.tf is not None:
            X, Y = self.tf.transform(X, Y)
        c, r = self.inv * (X, Y)
        c = np.floor(c).astype(np.int64)
        r = np.floor(r).astype(np.int64)
        out = np.full(len(X), np.nan)
        ok = (c >= 0) & (r >= 0) & (c < self.s.width) & (r < self.s.height)
        idx = np.nonzero(ok)[0]
        if not len(idx):
            return out
        tr, tc = r[idx] // self.tile, c[idx] // self.tile
        key = tr * (self.s.width // self.tile + 1) + tc
        for kk in np.unique(key):
            m = key == kk
            j = idx[m]
            r0, c0 = int(tr[m][0]) * self.tile, int(tc[m][0]) * self.tile
            out[j] = self._tile(r0, c0)[r[j] - r0, c[j] - c0]
        return out


# ── NHDPlus HR ───────────────────────────────────────────────────────────────────────────
def _gdb(h):
    return f"/vsizip/{NHD_ZIPS[h]}/NHDPLUS_H_{h}_HU4_GDB.gdb"


def load_nhd(cache: Path, bbox_ll):
    """flowlines (NHDPlusID, FType, GNIS_Name, geometry @32618), VAA, Flow. The first complete
    parquet cache of: r5 (bed rules), this script's own --cache, the 12-19 rivers_rule work dir;
    else the GDB zips (slow: > 20 min through /vsizip), written to --cache."""
    cache.mkdir(parents=True, exist_ok=True)
    f_fl, f_vaa, f_flow = (cache / f"{k}.parquet" for k in ("fl", "vaa", "flow"))
    need_v = {"NHDPlusID", "TotDASqKm", "Divergence", "HydroSeq", "DnHydroSeq"}
    fl = vaa = flow = None
    cands = [
        (R5 / "nhd_flowlines.parquet", R5 / "nhd_vaa.parquet", R5 / "nhd_flow.parquet"),
        (f_fl, f_vaa, f_flow),
        (
            RIVERS_WORK / "fl.parquet",
            RIVERS_WORK / "vaa.parquet",
            RIVERS_WORK / "flow.parquet",
        ),
    ]
    for cf, cv, cw in cands:
        if not (cf.exists() and cv.exists()):
            continue
        try:
            x, v = gpd.read_parquet(cf), pd.read_parquet(cv)
        except Exception as e:  # noqa: BLE001
            print(f"NHD cache {cf.parent} unreadable ({e})", flush=True)
            continue
        if {"NHDPlusID", "FType", "GNIS_Name"} <= set(x.columns) and need_v <= set(
            v.columns
        ):
            fl, vaa = x.to_crs(CRS), v
            if cw.exists():
                flow = pd.read_parquet(cw)
            print(f"NHD flowlines + VAA from {cf.parent}", flush=True)
            break
        print(f"NHD cache {cf.parent} lacks columns; skipped", flush=True)
    if fl is None:
        L, V = [], []
        for h in NHD_ZIPS:
            x = pyogrio.read_dataframe(_gdb(h), layer="NHDFlowline", bbox=tuple(bbox_ll),
                                       columns=["NHDPlusID", "GNIS_Name", "FType"])  # fmt: skip
            x["geometry"] = shapely.force_2d(x.geometry.values)
            L.append(x.to_crs(CRS))
            V.append(pyogrio.read_dataframe(_gdb(h), layer="NHDPlusFlowlineVAA",
                                            read_geometry=False, columns=sorted(need_v)))  # fmt: skip
        fl = gpd.GeoDataFrame(pd.concat(L, ignore_index=True), crs=CRS)
        vaa = pd.concat(V, ignore_index=True)
        tmp = f_fl.with_suffix(".tmp")
        fl.assign(NHDPlusID=fl.NHDPlusID.astype("int64")).drop_duplicates(
            "NHDPlusID"
        ).to_parquet(tmp)
        tmp.replace(f_fl)
        tmp = f_vaa.with_suffix(".tmp")
        vaa.assign(NHDPlusID=vaa.NHDPlusID.astype("int64")).drop_duplicates(
            "NHDPlusID"
        ).to_parquet(tmp)
        tmp.replace(f_vaa)
        fl, vaa = gpd.read_parquet(f_fl), pd.read_parquet(f_vaa)
    if flow is None and f_flow.exists():
        flow = pd.read_parquet(f_flow)
    if flow is None:
        F = [pyogrio.read_dataframe(_gdb(h), layer="NHDPlusFlow", read_geometry=False,
                                    columns=["FromNHDPID", "ToNHDPID"]) for h in NHD_ZIPS]  # fmt: skip
        flow = (
            pd.concat(F, ignore_index=True).fillna(0).astype("int64").drop_duplicates()
        )
        tmp = f_flow.with_suffix(".tmp")
        flow.to_parquet(tmp)
        tmp.replace(f_flow)
    fl["NHDPlusID"] = fl.NHDPlusID.astype("int64")
    vaa["NHDPlusID"] = vaa.NHDPlusID.astype("int64")
    return fl.drop_duplicates("NHDPlusID"), vaa.drop_duplicates("NHDPlusID"), flow


class Network:
    def __init__(self, fl, vaa, flow):
        self.geom = dict(zip(fl.NHDPlusID.values, fl.geometry.values))
        self.gnis = dict(zip(fl.NHDPlusID.values, fl.GNIS_Name.values))
        V = vaa.set_index("NHDPlusID")
        self.divg = V.Divergence.to_dict()
        self.tda = V.TotDASqKm.to_dict()
        self.hs2id = dict(zip(V.HydroSeq.values, V.index.values))
        self.dnhs = V.DnHydroSeq.to_dict()
        self.down: dict[int, list[int]] = {}
        for a, b in zip(flow.FromNHDPID.values, flow.ToNHDPID.values):
            if a and b:
                self.down.setdefault(int(a), []).append(int(b))

    def next_down(self, i):
        """rivers_rule.next_down: NHDPlusFlow minus minor divergences; VAA's DnHydroSeq alt."""
        cand = self.down.get(i, [])
        if not cand:
            return None, None
        main = [j for j in cand if self.divg.get(j, 0) != 2] or cand
        j = max(main, key=lambda k: self.tda.get(k, 0.0)) if len(main) > 1 else main[0]
        return j, self.hs2id.get(self.dnhs.get(i, 0))

    def walk(self, i, max_n=5000):
        seq, mism, seen = [], 0, set()
        while i and i not in seen and len(seq) < max_n:
            seq.append(i)
            seen.add(i)
            j, alt = self.next_down(i)
            mism += int(j is not None and alt is not None and alt != j)
            i = j
        return seq, mism


def _coords(g):
    g = shapely.line_merge(g) if g.geom_type == "MultiLineString" else g
    parts = [np.asarray(p.coords)[:, :2] for p in getattr(g, "geoms", [g])]
    out = parts[0]
    for c0 in parts[1:]:  # greedy end-to-end orientation
        c = (
            c0[::-1]
            if np.hypot(*(c0[-1] - out[-1])) < np.hypot(*(c0[0] - out[-1]))
            else c0
        )
        out = np.vstack([out, c])
    return out


def chain(net, seq):
    """One LineString through the flowlines in downstream order; per-vertex flowline id; the
    count of joins with a gap > 50 m."""
    xy, ids, gaps = [], [], 0
    lines = [(f, _coords(net.geom[f])) for f in seq if f in net.geom]
    for k, (f, c0) in enumerate(lines):
        c = c0
        if k == 0 and len(lines) > 1:
            nxt = lines[1][1]
            d_end = min(np.hypot(*(c[-1] - nxt[0])), np.hypot(*(c[-1] - nxt[-1])))
            d_beg = min(np.hypot(*(c[0] - nxt[0])), np.hypot(*(c[0] - nxt[-1])))
            if d_beg < d_end:
                c = c[::-1]
        elif k > 0:
            p = xy[-1][-1]
            if np.hypot(*(c[-1] - p)) < np.hypot(*(c[0] - p)):
                c = c[::-1]
            gaps += int(np.hypot(*(c[0] - p)) > 50.0)
        xy.append(c)
        ids.append(np.full(len(c), f))
    if not xy:
        return None, None, 0
    xy, ids = np.vstack(xy), np.concatenate(ids)
    keep = np.r_[True, np.hypot(*np.diff(xy, axis=0).T) > 1e-6]
    return shapely.LineString(xy[keep]), ids[keep], gaps


# ── one gauge ────────────────────────────────────────────────────────────────────────────
def profile_gauge(r, net, bed, tidal, mhhw, dams, dam_tree, args):
    seq, mism = net.walk(int(r.nhdplusid))
    row = dict(
        site=r.site,
        name=r["name"],
        n_flowlines=len(seq),
        dnhydroseq_disagree=mism,
    )
    line, vid, gaps = chain(net, seq)
    if line is None:
        return {**row, "reaches_tide": "no", "end": "no geometry"}, None, []
    gx, gy = Transformer.from_crs(4326, CRS, always_xy=True).transform(
        r.gauge_lon, r.gauge_lat
    )
    first = (
        shapely.LineString(np.asarray(line.coords)[vid == seq[0]])
        if (vid == seq[0]).sum() > 1
        else None
    )
    s0 = first.project(shapely.Point(gx, gy)) if first is not None else 0.0
    s = np.arange(s0, line.length, args.step)
    # cumulative vertex distance: interpolate points (numpy; shapely's is O(n x m)) + flowline id
    xy = np.asarray(line.coords)
    vd = np.r_[0, np.cumsum(np.hypot(*np.diff(xy, axis=0).T))]
    P = np.c_[np.interp(s, vd, xy[:, 0]), np.interp(s, vd, xy[:, 1])]
    fid = vid[np.clip(np.searchsorted(vd, s, side="right") - 1, 0, len(vid) - 1)]
    td = tidal(P[:, 0], P[:, 1])
    hit = np.nonzero((td == 1) | ~np.isfinite(td))[0]
    if len(hit):
        k = int(hit[0])
        end = "tidal" if td[k] == 1 else "frame"
        n = k + 1 if end == "tidal" else max(k, 1)
    else:
        end, n = "network end", len(s)
    s, P, fid = s[:n], P[:n], fid[:n]
    walked_ids = seq[: seq.index(int(fid[-1])) + 1] if int(fid[-1]) in seq else seq
    row["missing_geom"] = sum(
        f not in net.geom for f in walked_ids
    )  # on the walked part
    T = np.gradient(P, axis=0) if n > 1 else np.array([[1.0, 0.0]])
    T /= np.maximum(np.hypot(T[:, 0], T[:, 1]), 1e-9)[:, None]
    N = np.c_[-T[:, 1], T[:, 0]]
    off = bed.cell_m * np.array([-1.0, -0.5, 0.0, 0.5, 1.0])
    Z = bed(
        P[:, 0, None] + N[:, 0, None] * off, P[:, 1, None] + N[:, 1, None] * off
    ).reshape(n, -1)
    with np.errstate(all="ignore"):
        zt = np.nanmin(Z, axis=1)
    nan_frac = float(np.mean(~np.isfinite(zt)))
    z = fill_nan(zt)
    G, sills = (
        find_sills(z, args.sill) if np.isfinite(z).all() else (np.full(n, np.nan), [])
    )
    lon, lat = TO_LL(P[:, 0], P[:, 1])
    walked = (
        shapely.LineString(P) if n > 1 else shapely.Point(P[0]).buffer(0.01).exterior
    )
    di = dam_tree.query(walked, predicate="dwithin", distance=args.dam_buffer)
    dd = dams.iloc[di].assign(
        along_km=[walked.project(g) / 1e3 for g in dams.geometry.values[di]]
    )
    dd = dd.sort_values("along_km")
    # sills near a dam
    srows = []
    for k, sl in enumerate(sills):
        c = sl["crest"]
        cp = shapely.Point(P[c])
        dj = dam_tree.query(cp, predicate="dwithin", distance=args.dam_buffer)
        srows.append(dict(
            site=r.site, name=r["name"], sill=k, height_m=round(sl["height"], 3),
            crest_z=round(sl["crest_z"], 3), pool_min_z=round(sl["pool_min_z"], 3),
            crest_km=round((s[c] - s0) / 1e3, 3), pool_len_m=(sl["pool_end"] - sl["pool_start"]) * args.step,
            lon=round(lon[c], 6), lat=round(lat[c], 6), gnis=net.gnis.get(fid[c]),
            nid_within=";".join(dams.NIDID.values[dj]) if len(dj) else "",
        ))  # fmt: skip
    worst = max(srows, key=lambda d: d["height_m"]) if srows else None
    mh_end = float(mhhw(P[-1:, 0], P[-1:, 1])[0]) if mhhw is not None else np.nan
    row.update(
        path_km=round((s[-1] - s0) / 1e3, 3) if n else 0.0,
        reaches_tide="yes" if end == "tidal" else "no", end=end,
        n_sills=len(srows),
        worst_sill_m=worst["height_m"] if worst else 0.0,
        worst_lon=worst["lon"] if worst else np.nan, worst_lat=worst["lat"] if worst else np.nan,
        worst_crest_z=worst["crest_z"] if worst else np.nan,
        worst_at_nid=worst["nid_within"] if worst else "",
        n_sills_at_nid=sum(bool(d["nid_within"]) for d in srows),
        n_nid_dams=len(dd),
        nid_dams="; ".join(f"{a}:{b}@{c:.2f}km" for a, b, c in zip(dd.NIDID, dd.NAME.fillna("?"), dd.along_km)),
        bed_at_gauge=round(z[0], 3), bed_at_end=round(z[-1], 3), mhhw_at_end=round(mh_end, 3),
        bed_nan_frac=round(nan_frac, 4), chain_gaps_50m=gaps,
    )  # fmt: skip
    smp = pd.DataFrame(dict(
        site=r.site, i=np.arange(n), s_m=s - s0, x=P[:, 0], y=P[:, 1], lon=lon, lat=lat,
        nhdplusid=fid, z_thalweg=zt.astype("float32"), z=z.astype("float32"),
        z_centre=Z[:, 2].astype("float32"), G=G.astype("float32"), pond=(G - z).astype("float32"),
        tidal=np.nan_to_num(td[:n], nan=255).astype("uint8"),
    ))  # fmt: skip
    smp["sill_crest"] = -1
    for k, sl in enumerate(sills):
        smp.loc[sl["crest"], "sill_crest"] = k
    return row, smp, srows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument(
        "--bed", required=True, help="bed raster to profile (any CRS; rotation OK)"
    )
    ap.add_argument(
        "--out", default=str(ROOT / "logs/bed_rules_2026-12-20/gauge_paths")
    )
    ap.add_argument(
        "--inflows", default=str(ROOT / "data/nj3r_design/inflows_nj3r.csv")
    )
    ap.add_argument("--tidal", default=str(BR / "datums/tidal_nj3r.tif"))
    ap.add_argument("--mhhw", default=str(BR / "datums/mhhw_navd88_nj3r.tif"))
    ap.add_argument("--nid", default=str(BR / "raw/nid/nid_dams_nj3r.geojson"))
    ap.add_argument(
        "--cache", default="/scratch/tpj8/nj_bight_sfincs_data/gauge_paths_cache"
    )
    ap.add_argument("--sill", type=float, default=0.3, help="sill height threshold, m")
    ap.add_argument(
        "--dam-buffer", type=float, default=100.0, help="NID search radius, m"
    )
    ap.add_argument("--step", type=float, default=STEP)
    ap.add_argument("--sites", nargs="*", help="only these USGS sites")
    args = ap.parse_args(argv)
    t0 = time.time()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    inf = pd.read_csv(args.inflows, dtype={"site": str})
    if args.sites:
        inf = inf[inf.site.isin(args.sites)]
    tidal = Sampler(args.tidal, nodata_is_nan=False)  # 0 = non-tidal, not missing
    bed = Sampler(args.bed)
    mhhw = Sampler(args.mhhw) if Path(args.mhhw).exists() else None
    bnd = tidal.s.bounds
    tl = Transformer.from_crs(tidal.s.crs, 4269, always_xy=True)
    lo, la = tl.transform(
        [bnd.left, bnd.right, bnd.left, bnd.right],
        [bnd.bottom, bnd.bottom, bnd.top, bnd.top],
    )
    bbox = (min(lo) - 0.1, min(la) - 0.1, max(lo) + 0.1, max(la) + 0.1)
    net = Network(*load_nhd(Path(args.cache), bbox))
    print(
        f"NHD loaded in {time.time() - t0:.0f} s; bed {args.bed} (cell {bed.cell_m:.2f} m)",
        flush=True,
    )
    dams = gpd.read_file(args.nid).to_crs(CRS).reset_index(drop=True)
    dam_tree = shapely.STRtree(dams.geometry.values)
    rows, smps, sills = [], [], []
    for _, r in inf.iterrows():
        row, smp, srows = profile_gauge(r, net, bed, tidal, mhhw, dams, dam_tree, args)
        rows.append(row)
        sills += srows
        if smp is not None:
            smps.append(smp)
    R = pd.DataFrame(rows)
    R.insert(2, "bed", Path(args.bed).name)
    for df, fn in (
        (R, "gauge_paths.csv"),
        (pd.DataFrame(sills), "gauge_path_sills.csv"),
    ):
        tmp = out / (fn + ".tmp")
        df.to_csv(tmp, index=False)
        tmp.replace(out / fn)
    tmp = out / "gauge_path_samples.parquet.tmp"
    pd.concat(smps, ignore_index=True).to_parquet(tmp)
    tmp.replace(out / "gauge_path_samples.parquet")
    show = R.sort_values("worst_sill_m", ascending=False)[
        ["site", "name", "path_km", "end", "n_sills", "worst_sill_m", "n_nid_dams"]
    ].assign(name=lambda d: d.name.str[:34])
    print(show.to_string(index=False))
    print(f"\n{len(R)} gauges: reach tide {(R.reaches_tide == 'yes').sum()}, "
          f"ends {R.end.value_counts().to_dict()}; sills > {args.sill} m on {(R.n_sills > 0).sum()} "
          f"({int(R.n_sills.sum())} sills, {int(R.n_sills_at_nid.sum())} within {args.dam_buffer:g} m of a NID "
          f"dam); NID dams on {(R.n_nid_dams > 0).sum()} paths ({int(R.n_nid_dams.sum())} dams); "
          f"{time.time() - t0:.0f} s -> {out}")  # fmt: skip


if __name__ == "__main__":
    main()
