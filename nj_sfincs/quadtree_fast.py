"""A faster, bit-identical hydromt_sfincs quadtree REFINEMENT (2026-12-20, logs/mesh_speed_2026-12-20/).

Stock ``QuadtreeGrid.refine_mesh`` walks the refinement polygons one by one, level by level, in file
order. That order is KEPT here: with zmin / zmax gates the stock mesh depends on it (a cell's corners can
pass a gate its parent's corners fail, so whether a polygon reaches the cell depends on whether something
else refined the parent first; tests/test_quadtree_fast.py builds such a case). Only the cost of each
step changes:

1. Cells live in ONE sorted int64 array of packed keys ``level << 52 | m << 26 | n`` while refining.
   Stock keeps three arrays (n, m, level) and on EVERY refine step appends the children, deletes the
   parents, ``lexsort``s all N cells, re-allocates 15 neighbour arrays and recomputes every cell centre.
   Here a step is one ``delete`` + one ``insert`` on the key array (cells are unique, so key order IS
   stock's ``lexsort((n, m, level))`` order, and every global index means the same cell as in stock).
   n, m, level, the neighbour arrays and the centres are pure functions of the final cell set and are
   produced once at the end.
2. Finding the cells of a polygon: stock builds one shapely Polygon per cell of the polygon's whole
   bounding box at the current level (``grid_in_polygon``, a Python loop) and then keeps the cells that
   EXIST at that level. Here only the existing cells of that level inside the same box are tested, with
   shapely's vectorised ``polygons`` + prepared ``intersects`` (the same GEOS predicate on the same
   corner coordinates, computed with the same expression).
3. The zmin / zmax gate is stock ``get_bathymetry_min_max`` itself, called on the SAME cells (same m, n,
   so the same corner lattice and reprojection). The 2:1 balancing is stock
   ``find_lower_level_neighbors``' rule on keys.
4. ``get_uv_points``: the stock per-cell Python loop, vectorised in the same uv order.

Stock quirks kept on purpose so the mesh stays identical: a level is skipped when the only cell to refine
has local index 0 (``if not np.any(ind_ref)``), the same test on the balancing neighbours, and the
``IndexError`` stock raises when a polygon of level >= 2 is the first to refine anything and its level-0
step finds nothing (a gated first polygon).

Used by ``model.create_quadtree_frame(fast=True)``; by hand: ``with patched(): sf.quadtree_grid.create(...)``.
"""

from __future__ import annotations

import contextlib
import time
import types

import numpy as np
import shapely
from hydromt_sfincs.components.quadtree import quadtree_builder as qb

_NB = 26  # bits for n and for m in a key; level above
_MASK = (1 << _NB) - 1


def _pack(level, m, n):
    return (
        (np.asarray(level, dtype=np.int64) << (2 * _NB))
        | (np.asarray(m, dtype=np.int64) << _NB)
        | n
    )


def _unpack(key):
    return key >> (2 * _NB), (key >> _NB) & _MASK, key & _MASK


def _first_last(self):
    """Stock ``find_first_cells_in_level`` on the key array."""
    key = self._key
    nr = int(self.nr_refinement_levels)
    self.ifirst = np.zeros(nr, dtype=int)
    self.ilast = np.zeros(nr, dtype=int)
    for ilev in range(nr):
        i = int(np.searchsorted(key, _pack(ilev, 0, 0), side="left"))
        nxt = int(np.searchsorted(key, _pack(ilev + 1, 0, 0), side="left"))
        self.ifirst[ilev] = i if nxt > i else -1
        if ilev < nr - 1:
            if nxt >= key.size:  # stock: np.where(level > ilev)[0][0] raises here
                raise IndexError("index 0 is out of bounds for axis 0 with size 0")
            self.ilast[ilev] = nxt - 1
        else:
            self.ilast[ilev] = key.size - 1


def _cells_in_polygon(self, geom, ilev, n0, n1, m0, m1):
    """Global indices (ascending) of the EXISTING level-``ilev`` cells with n0<=n<=n1, m0<=m<=m1 whose
    cell polygon intersects ``geom``: the cells stock ``grid_in_polygon`` + ``binary_search`` select."""
    key = self._key
    a = int(np.searchsorted(key, _pack(ilev, m0, n0), side="left"))
    b = int(np.searchsorted(key, _pack(ilev, m1, n1), side="right"))
    if b <= a:
        return np.empty(0, dtype=int)
    _, mm, nn = _unpack(key[a:b])
    sel = (nn >= n0) & (nn <= n1)
    idx = np.flatnonzero(sel) + a
    if idx.size == 0:
        return idx
    mm, nn = mm[sel], nn[sel]
    dx = self.dx / 2**ilev
    dy = self.dy / 2**ilev
    # corners exactly as grid_in_polygon orders them: (m, n), (m, n+1), (m+1, n+1), (m+1, n); coordinates
    # with refine_in_polygon's expression  x0 + cosrot*mm*dx - sinrot*nn*dy ;  y0 + sinrot*mm*dx + cosrot*nn*dy
    cm = np.stack([mm, mm, mm + 1, mm + 1], axis=1)
    cn = np.stack([nn, nn + 1, nn + 1, nn], axis=1)
    xx = self.x0 + self.cosrot * cm * dx - self.sinrot * cn * dy
    yy = self.y0 + self.sinrot * cm * dx + self.cosrot * cn * dy
    cells = shapely.polygons(np.stack([xx, yy], axis=-1))
    shapely.prepare(geom)
    return idx[shapely.intersects(geom, cells)]


def _z_minmax(self, gidx, ilev):
    """Stock ``get_bathymetry_min_max`` on the cells ``gidx`` (it reads only m, n of ind_ref and the frame)."""
    _, m, n = _unpack(self._key[gidx])
    proxy = types.SimpleNamespace(
        m=m,
        n=n,
        dx=self.dx,
        dy=self.dy,
        x0=self.x0,
        y0=self.y0,
        cosrot=self.cosrot,
        sinrot=self.sinrot,
        crs=self.crs,
    )
    ind = np.arange(gidx.size)
    if self.bathymetry_database is not None:
        return qb.QuadtreeGrid.get_bathymetry_min_max(
            proxy,
            ind_ref=ind,
            ilev=ilev,
            elevation_list=self.elevation_list,
            bathymetry_database=self.bathymetry_database,
        )
    return qb.QuadtreeGrid.get_bathymetry_min_max(
        proxy, ind_ref=ind, ilev=ilev, elevation_list=self.elevation_list[ilev]
    )


def _lower_level_neighbors(self, gidx, ilev):
    """Stock ``find_lower_level_neighbors``: LOCAL indices (into level ilev-1) of the coarser cells
    edge-adjacent to the refined cells' outer sides."""
    _, m, n = _unpack(self._key[gidx])
    n_odd, m_odd = (n % 2) == 1, (m % 2) == 1
    n0 = np.where(n_odd, (n - 1) // 2, n // 2)
    m0 = np.where(m_odd, (m - 1) // 2, m // 2)
    # first neighbour: n0 -/+ 1 (below for even n, above for odd n), same m0
    # second neighbour: m0 -/+ 1 (left for even m, right for odd m), same n0
    n_nbr = np.concatenate([np.where(n_odd, n0 + 1, n0 - 1), n0])
    m_nbr = np.concatenate([m0, np.where(m_odd, m0 + 1, m0 - 1)])
    ok = (n_nbr >= 0) & (m_nbr >= 0)  # a negative index matches no cell in stock either
    cand = np.unique(_pack(ilev - 1, m_nbr[ok], n_nbr[ok]))
    pos = np.searchsorted(self._key, cand)
    inside = pos < self._key.size
    found = np.zeros(cand.size, dtype=bool)
    found[inside] = self._key[pos[inside]] == cand[inside]
    return pos[found] - self.ifirst[ilev - 1]


def _refine_cells(self, gidx, ilev):
    if ilev > 0:
        nbr_local = _lower_level_neighbors(self, gidx, ilev)
    else:
        nbr_local = np.empty(0, dtype=int)
    _, m, n = _unpack(self._key[gidx])
    k = gidx.size
    nnew = np.empty(4 * k, dtype=np.int64)
    mnew = np.empty(4 * k, dtype=np.int64)
    nnew[0::4], mnew[0::4] = n * 2, m * 2
    nnew[1::4], mnew[1::4] = n * 2 + 1, m * 2
    nnew[2::4], mnew[2::4] = n * 2, m * 2 + 1
    nnew[3::4], mnew[3::4] = n * 2 + 1, m * 2 + 1
    knew = np.sort(_pack(ilev + 1, mnew, nnew))
    key = np.delete(self._key, gidx)
    self._key = np.insert(key, np.searchsorted(key, knew), knew)
    self.nr_cells = self._key.size
    self.nr_refinement_levels = np.maximum(self.nr_refinement_levels, ilev + 2)
    ifirst_coarse = self.ifirst[ilev - 1] if ilev > 0 else 0
    _first_last(self)
    # stock: find_lower_level_neighbors returns local indices untouched when np.any(local) is False, and
    # refine_cells then skips; otherwise global = local + ifirst (coarser block positions do not move)
    if np.any(nbr_local):
        _refine_cells(self, nbr_local + ifirst_coarse, ilev - 1)


def _refine_in_polygon(self, polygon):
    geom = polygon["geometry"]
    ext = np.asarray(geom.exterior.coords)
    px, py = ext[:, 0], ext[:, 1]
    polx = self.cosrot * (px - self.x0) + self.sinrot * (py - self.y0)
    poly = -self.sinrot * (px - self.x0) + self.cosrot * (py - self.y0)
    for ilev in range(polygon["refinement_level"]):
        dx = self.dx / 2**ilev
        dy = self.dy / 2**ilev
        nmax = self.nmax * 2**ilev
        mmax = self.mmax * 2**ilev
        n0 = int(np.floor(np.min(poly) / dy)) - 1
        n1 = int(np.ceil(np.max(poly) / dy)) + 1
        m0 = int(np.floor(np.min(polx) / dx)) - 1
        m1 = int(np.ceil(np.max(polx) / dx)) + 1
        n0 = min(max(n0, 0), nmax - 1)
        n1 = min(max(n1, 0), nmax - 1)
        m0 = min(max(m0, 0), mmax - 1)
        m1 = min(max(m1, 0), mmax - 1)
        ifirst = self.ifirst[
            ilev
        ]  # stock raises IndexError here too when level ilev does not exist yet

        gidx = _cells_in_polygon(self, geom, ilev, n0, n1, m0, m1)
        if not np.any(
            gidx - ifirst
        ):  # stock tests the LOCAL indices: [0] alone is skipped too
            continue

        if len(self.elevation_list) > 0 and (
            polygon["zmin"] > -20000.0 or polygon["zmax"] < 20000.0
        ):
            zmin, zmax = _z_minmax(self, gidx, ilev)
            gidx = gidx[np.logical_and(zmax > polygon["zmin"], zmin < polygon["zmax"])]

        if not np.any(gidx):  # stock tests the GLOBAL indices here
            continue

        _refine_cells(self, gidx, ilev)


def refine_mesh(self):
    """Stock ``refine_mesh`` (same polygon dicts, same order) on the key array."""
    ref_pols = []
    for _, row in self.refinement_polygons.iterrows():
        polygon = {
            "geometry": row["geometry"],
            "refinement_level": row["refinement_level"],
        }
        polygon["zmin"] = row["zmin"] if "zmin" in row else -np.inf
        polygon["zmax"] = row["zmax"] if "zmax" in row else np.inf
        ref_pols.append(polygon)
    self.ref_pols = ref_pols

    lim = 1 << _NB
    deepest = max([int(p["refinement_level"]) for p in ref_pols], default=0)
    if self.nmax * 2**deepest >= lim or self.mmax * 2**deepest >= lim:
        raise ValueError(
            "grid too large for quadtree_fast's packed keys; use fast=False"
        )
    self._key = _pack(self.level, self.m, self.n)
    if self._key.size > 1 and not np.all(np.diff(self._key) > 0):
        raise RuntimeError(
            "quadtree_fast: the initial grid is not in (level, m, n) order"
        )
    _first_last(self)

    start = time.time()
    print("Refining (quadtree_fast) ...")
    for polygon in ref_pols:
        _refine_in_polygon(self, polygon)
    print("Time elapsed : " + str(time.time() - start) + " s")

    level, m, n = _unpack(self._key)
    self.level = level.astype(int)
    self.m = m.astype(int)
    self.n = n.astype(int)
    self.nr_cells = len(self.n)
    del self._key
    # what stock leaves behind after its last refine_cells (pure functions of n, m, level)
    self.find_first_cells_in_level()
    self.initialize_data_arrays()
    self.compute_cell_center_coordinates()


def get_uv_points(self):
    """Vectorised stock loop: for each cell in order, mu1, mu2, nu1, nu2 when >= 0."""
    nbr = np.stack(
        [self.mu1, self.mu2, self.nu1, self.nu2], axis=1
    )  # (N, 4) in the stock order
    ok = nbr >= 0
    ip = np.broadcast_to(np.arange(self.nr_cells)[:, None], nbr.shape)
    d = np.broadcast_to(np.array([0, 0, 1, 1]), nbr.shape)
    self.uv_index_z_nm = ip[ok].astype(int)
    self.uv_index_z_nmu = nbr[ok].astype(int)
    self.uv_dir = d[ok].astype(int)
    self.nr_uv_points = int(ok.sum())


PATCHES = {"refine_mesh": refine_mesh, "get_uv_points": get_uv_points}


@contextlib.contextmanager
def patched(names=None):
    """Swap the fast methods into hydromt_sfincs' QuadtreeGrid for the duration of the block."""
    cls = qb.QuadtreeGrid
    names = list(PATCHES) if names is None else list(names)
    saved = {k: cls.__dict__[k] for k in names}
    try:
        for k in names:
            setattr(cls, k, PATCHES[k])
        yield
    finally:
        for k, v in saved.items():
            setattr(cls, k, v)
