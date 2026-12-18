"""Shared helpers for the barrier sweep (2026-12-18). Read-only on the repo.

Graph = the nj2 face graph; link order = hydromt's uv order (mu1, mu2, nu1, nu2 per face), the order of
``uv_zmin`` in ``sfincs_subgrid.nc``. Weir snapping = the engine's float32 rule, copied from
``logs/walls_elizabeth_rahway_2026-11-05/engine_snap_f32.py`` (that file runs at import, so it is not imported).
"""

from __future__ import annotations

import os

os.environ.setdefault(
    "PROJ_DATA", "/home/tpj8/nj_sandy_sfincs/micromamba/envs/sfincs/share/proj"
)
from pathlib import Path

import netCDF4
import numpy as np
import pyproj  # noqa: F401  (before anything hydromt-ish)
from pyproj import Transformer

REPO = Path("/cache/home/tpj8/nj_bight_sfincs")
HERE = REPO / "logs/bed_sweep_2026-12-18/barriers"
OUT = HERE / "out"
E = REPO / "experiments"
BED = {
    "2012": E / "nj2w_bed2012_final/_subgrid_nj2_2012_final3",
    "2026": E / "nj2w_bed2026_final/_subgrid_nj2_2026_final2",
}
RASTER = {k: v / "subgrid/dep_subgrid_merged.tif" for k, v in BED.items()}
REG = REPO / "logs/structures_registry_2026-12-01"
WEIRSET = {
    "2012_storm": ("2012", REG / "composed/C1_2012-10-29_shut_era_bed2012.weir"),
    "2026_storm": ("2026", REG / "composed/C2_2026-12-31_shut_era_bed2026.weir"),
    "2026_inund": ("2026", REG / "composed/C3_2026-12-31_open_era_bed2026.weir"),
}
SANDY_RUN = E / (
    "nj2w_bed2012_final/p4-nowaves+river-iv+struct-cohansey-checkvalve+weir-dikes-levees"
    "+weir-seabright"
)
NLD = Path(
    "/scratch/tpj8/nj_bight_sfincs_data/modern_2026/downloads/structures/nld_2026-11-04"
)
USFT = 1200.0 / 3937.0
TO_UTM = Transformer.from_crs(4326, 32618, always_xy=True)
TO_LL = Transformer.from_crs(32618, 4326, always_xy=True)
f4 = np.float32


def log(*a):
    print(*a, flush=True)


def read_weir(path):
    """[(name, rows (n, >=3))] of a SFINCS weir / tek file."""
    lines = Path(path).read_text().splitlines()
    out, i = [], 0
    while i < len(lines):
        if not lines[i].strip():
            i += 1
            continue
        name = lines[i].strip()
        n = int(lines[i + 1].split()[0])
        rows = np.array(
            [[float(v) for v in x.split()] for x in lines[i + 2 : i + 2 + n]]
        )
        out.append((name, rows))
        i += 2 + n
    return out


class Mesh:
    """The nj2 mesh + the engine geometry for one bed's table."""

    def __init__(self, bed: str):
        d = BED[bed]
        nc = netCDF4.Dataset(d / "sfincs.nc")
        g = {
            k: np.asarray(nc[k][:])
            for k in [
                "n",
                "m",
                "level",
                "mask",
                "mu",
                "mu1",
                "mu2",
                "nu",
                "nu1",
                "nu2",
                "mesh2d_face_x",
                "mesh2d_face_y",
            ]
        }
        A = {
            k: nc.getncattr(k)
            for k in ["x0", "y0", "dx", "dy", "rotation", "nmax", "mmax", "nr_levels"]
        }
        nc.close()
        self.g, self.A = g, A
        n = g["mu"].size
        mu, nu = g["mu"], g["nu"]
        mu1, mu2, nu1, nu2 = g["mu1"] - 1, g["mu2"] - 1, g["nu1"] - 1, g["nu2"] - 1
        slots = np.stack(
            [mu1, np.where(mu > 0, mu2, -1), nu1, np.where(nu > 0, nu2, -1)], 1
        )
        ok = slots >= 0
        self.nm = np.repeat(np.arange(n), ok.sum(1))
        self.nmu = slots[ok]
        self.dirs = np.broadcast_to(np.array([0, 0, 1, 1]), slots.shape)[ok]
        slot = -np.ones((n, 4), np.int64)
        fi, si = np.nonzero(ok)
        slot[fi, si] = np.arange(fi.size)
        self.slot = slot
        self.mask = g["mask"].astype(np.int64)
        self.active = self.mask > 0
        self.fx, self.fy = (
            g["mesh2d_face_x"].astype("f8"),
            g["mesh2d_face_y"].astype("f8"),
        )
        self.lev = g["level"].astype(np.int64)
        self.size = float(A["dx"]) / 2.0 ** (self.lev - 1)
        self.area = self.size**2
        s = netCDF4.Dataset(d / "sfincs_subgrid.nc")
        s.set_auto_mask(False)
        self.uvz_raw = np.asarray(s["uv_zmin"][:], dtype=f4)
        self.z_zmin = np.asarray(s["z_zmin"][:], dtype=f4)
        zmax = np.asarray(s["z_zmax"][:], dtype="f8")
        vol = np.asarray(s["z_volmax"][:], dtype="f8")
        s.close()
        assert self.uvz_raw.size == self.nm.size
        self.mean_ground = zmax - vol / self.area
        self.uvz = np.maximum(
            self.uvz_raw, np.maximum(self.z_zmin[self.nm], self.z_zmin[self.nmu])
        )
        self.act_uv = self.active[self.nm] & self.active[self.nmu]
        # engine float32 geometry
        x0, y0, dx, dy = f4(A["x0"]), f4(A["y0"]), f4(A["dx"]), f4(A["dy"])
        self._x0, self._y0 = x0, y0
        pi = f4(np.pi)
        self.rot = f4(f4(A["rotation"]) * pi / f4(180))
        self.cosr, self.sinr = f4(np.cos(self.rot)), f4(np.sin(self.rot))
        self.nref = int(A["nr_levels"])
        self.dxr = np.array([dx / f4(2**i) for i in range(self.nref)], f4)
        self.dyr = np.array([dy / f4(2**i) for i in range(self.nref)], f4)
        n_, m_ = g["n"].astype(np.int64), g["m"].astype(np.int64)
        mm, nn = (m_ - 0.5).astype(f4), (n_ - 0.5).astype(f4)
        self.xz = (
            x0 + self.cosr * mm * self.dxr[self.lev - 1]
        ) - self.sinr * nn * self.dyr[self.lev - 1]
        self.yz = (
            y0 + self.sinr * mm * self.dxr[self.lev - 1]
        ) + self.cosr * nn * self.dyr[self.lev - 1]
        key = self.lev * 10**12 + m_ * 10**6 + n_
        self._order = np.argsort(key)
        self._skey = key[self._order]

    # ---------------------------------------------------------------- engine snap
    def _lookup(self, iref, ns, ms):
        k = iref * 10**12 + ms * 10**6 + ns
        j = np.clip(np.searchsorted(self._skey, k), 0, self._skey.size - 1)
        return self._order[j[self._skey[j] == k]]

    @staticmethod
    def _direction(ax, ay, bx, by, cx, cy):
        val = (by - ay) * (cx - bx) - (bx - ax) * (cy - by)
        return np.where(val < f4(-1e-6), -1, np.where(val > f4(1e-6), 1, 0))

    def find_uv(self, xp, yp):
        """{uv: segment index} for every active uv link the polyline crosses (engine rule)."""
        xp, yp = np.asarray(xp, f4), np.asarray(yp, f4)
        ind = {}
        D = self._direction
        for ip in range(len(xp) - 1):
            xa, ya, xb, yb = xp[ip], yp[ip], xp[ip + 1], yp[ip + 1]
            xta = self.cosr * (xa - self._x0) + self.sinr * (ya - self._y0)
            yta = -self.sinr * (xa - self._x0) + self.cosr * (ya - self._y0)
            xtb = self.cosr * (xb - self._x0) + self.sinr * (yb - self._y0)
            ytb = -self.sinr * (xb - self._x0) + self.cosr * (yb - self._y0)
            for iref in range(self.nref, 0, -1):
                na, ma = (
                    int(yta / self.dyr[iref - 1]) + 1,
                    int(xta / self.dxr[iref - 1]) + 1,
                )
                nb, mb = (
                    int(ytb / self.dyr[iref - 1]) + 1,
                    int(xtb / self.dxr[iref - 1]) + 1,
                )
                NN, MM = np.meshgrid(
                    np.arange(min(na, nb) - 1, max(na, nb) + 2),
                    np.arange(min(ma, mb) - 1, max(ma, mb) + 2),
                )
                faces = self._lookup(iref, NN.ravel(), MM.ravel())
                faces = faces[self.active[faces]]
                uvs = self.slot[faces].ravel()
                uvs = uvs[uvs >= 0]
                uvs = uvs[self.act_uv[uvs]]
                if uvs.size == 0:
                    continue
                cx, cy = self.xz[self.nm[uvs]], self.yz[self.nm[uvs]]
                dx_, dy_ = self.xz[self.nmu[uvs]], self.yz[self.nmu[uvs]]
                d1, d2 = D(xa, ya, xb, yb, cx, cy), D(xa, ya, xb, yb, dx_, dy_)
                d3, d4 = D(cx, cy, dx_, dy_, xa, ya), D(cx, cy, dx_, dy_, xb, yb)
                ok = (d1 != d2) & (d3 != d4)
                for u in uvs[ok]:
                    ind[int(u)] = ip
        return ind

    def crest_at(self, u, xp, yp, zp, irow):
        """Engine interpolation of the crest at uv u from segment irow."""
        a, b = self.nm[u], self.nmu[u]
        idir = self.dirs[u]
        iref = max(self.lev[a], self.lev[b])
        dxs = self.dyr[iref - 1] if idir == 0 else self.dxr[iref - 1]
        half = f4(0.5) * dxs
        pi = f4(np.pi)
        if self.lev[a] >= self.lev[b]:
            ang = self.rot if idir == 0 else f4(self.rot + f4(0.5) * pi)
            base = a
        else:
            ang = f4(self.rot - pi) if idir == 0 else f4(self.rot - f4(0.5) * pi)
            base = b
        xuv = self.xz[base] + half * f4(np.cos(ang))
        yuv = self.yz[base] + half * f4(np.sin(ang))
        d1 = f4(np.sqrt((xuv - xp[irow]) ** 2 + (yuv - yp[irow]) ** 2))
        d2 = f4(np.sqrt((xuv - xp[irow + 1]) ** 2 + (yuv - yp[irow + 1]) ** 2))
        w = d1 / (d1 + d2)
        return float(zp[irow] * (f4(1) - w) + zp[irow + 1] * w), float(xuv), float(yuv)

    def engine_weirs(self, weirfile):
        """{uv: crest} kept by the engine (crest > uv_zmin), {uv: line name}."""
        height, name_of = {}, {}
        for name, rows in read_weir(weirfile):
            xp, yp, zp = (
                rows[:, 0].astype(f4),
                rows[:, 1].astype(f4),
                rows[:, 2].astype(f4),
            )
            for u, irow in self.find_uv(xp, yp).items():
                h, _, _ = self.crest_at(u, xp, yp, zp, irow)
                if h > height.get(u, -9999.0):
                    height[u] = h
                    name_of[u] = name
        kept = {u: h for u, h in height.items() if h > self.uvz[u]}
        return kept, {u: name_of[u] for u in kept}

    def sill(self, weirs: dict | None = None):
        w = self.uvz.astype("f8").copy()
        if weirs:
            u = np.fromiter(weirs.keys(), np.int64)
            h = np.fromiter(weirs.values(), "f8")
            w[u] = np.maximum(w[u], h)
        return w


# -------------------------------------------------------------------- minimax with bottleneck
_RUN = None


def _compile():
    import heapq

    import numba

    @numba.njit(cache=False)
    def run(n, ptr, to, eid, w, seeds):
        C = np.full(n, np.inf)
        bott = np.full(n, -1, np.int64)
        h = [(0.0, np.int64(0))]
        h.pop()
        for i in range(len(seeds)):
            s = seeds[i]
            C[s] = -99.0
            h.append((-99.0, np.int64(s)))
        heapq.heapify(h)
        done = np.zeros(n, np.bool_)
        while len(h) > 0:
            c, u = heapq.heappop(h)
            if done[u]:
                continue
            done[u] = True
            for k in range(ptr[u], ptr[u + 1]):
                v = to[k]
                if done[v]:
                    continue
                e = eid[k]
                lvl = c if c > w[e] else w[e]
                if lvl < C[v]:
                    C[v] = lvl
                    bott[v] = e if w[e] >= c else bott[u]
                    heapq.heappush(h, (lvl, v))
        return C, bott

    return run


class Graph:
    """CSR over ACTIVE links; minimax from the forced boundary."""

    def __init__(self, mesh: Mesh):
        self.mesh = mesh
        ok = mesh.act_uv
        self.eidx = np.flatnonzero(ok)
        a, b = mesh.nm[ok], mesh.nmu[ok]
        n = mesh.mask.size
        both = np.r_[a, b]
        other = np.r_[b, a]
        eid = np.r_[self.eidx, self.eidx]
        order = np.argsort(both, kind="stable")
        ptr = np.zeros(n + 1, np.int64)
        np.add.at(ptr, both + 1, 1)
        self.ptr = np.cumsum(ptr)
        self.to = other[order].astype(np.int64)
        self.eid = eid[order].astype(np.int64)
        self.seeds = np.flatnonzero(mesh.mask == 2).astype(np.int64)
        self.n = n

    def connect(self, w):
        global _RUN
        if _RUN is None:
            _RUN = _compile()
        w = np.where(np.isfinite(w), w, 1e9).astype("f8")
        C, bott = _RUN(self.n, self.ptr, self.to, self.eid, w, self.seeds)
        C[~self.mesh.active] = np.nan
        return C, bott


# -------------------------------------------------------------------- pixel sampling (through the affine)
class Pixels:
    """Nearest-pixel sampler on a (rotated) GeoTIFF, by blocks; never a boundless read."""

    def __init__(self, path):
        import rasterio

        self.ds = rasterio.open(path)
        self.inv = ~self.ds.transform
        self.nodata = self.ds.nodata

    def sample(self, x, y):
        from rasterio.windows import Window

        x, y = np.asarray(x, "f8").ravel(), np.asarray(y, "f8").ravel()
        out = np.full(x.size, np.nan)
        col, row = self.inv * (x, y)
        col, row = np.floor(col).astype(np.int64), np.floor(row).astype(np.int64)
        ok = (col >= 0) & (row >= 0) & (col < self.ds.width) & (row < self.ds.height)
        if not ok.any():
            return out
        idx = np.flatnonzero(ok)
        # tile by 2048-px blocks so a long line never reads the whole raster
        bc, br = col[idx] // 2048, row[idx] // 2048
        key = bc * 100000 + br
        for k in np.unique(key):
            j = idx[key == k]
            c0, r0 = int(col[j].min()), int(row[j].min())
            win = Window(c0, r0, int(col[j].max()) - c0 + 1, int(row[j].max()) - r0 + 1)
            a = self.ds.read(1, window=win).astype("f8")
            if self.nodata is not None and np.isfinite(self.nodata):
                a[a == self.nodata] = np.nan
            out[j] = a[row[j] - r0, col[j] - c0]
        return out


def county_labels(lon, lat):
    """Census county label ('NJ:Cape May', 'PA:Bucks', ...) per point; nearest polygon outside all."""
    import geopandas as gpd
    from shapely import points

    cg = gpd.read_file(REPO / "logs/motf_classify_2026-11-07/out/counties.gpkg").to_crs(
        4326
    )
    p = gpd.GeoDataFrame(geometry=points(np.c_[lon, lat]), crs=4326)
    j = gpd.sjoin_nearest(p.to_crs(32618), cg.to_crs(32618), how="left")
    j = j[~j.index.duplicated()]
    return j["label"].to_numpy()


def s4_bank(label):
    """S4 class: DE / PA / Staten Island banks vs the rest."""
    if label is None or not isinstance(label, str):
        return "other"
    if label.startswith("DE:"):
        return "DE"
    if label.startswith("PA:"):
        return "PA"
    if label == "NY:Richmond":
        return "StatenIsland"
    return label.split(":")[0]
