"""Build the quadtree SFINCS model, in pure functions.

* ``build_static``  — grid, elevation, mask, boundary, obs points, roughness, subgrid,
  written once into a template dir.
* ``add_forcing``   — window + physics flags and every compound forcing (no waves).
* ``add_waves``     — the SnapWave block.
* ``finalize``      — release handles, write, patch sfincs.inp, write the ASCII forcing.

Everything geographic comes from the DOMAIN REGISTRY (``domain.py``). Nothing in this
module is a coordinate literal; what is left here is domain-INDEPENDENT and stays right
wherever the domain moves.
"""

from __future__ import annotations

import gc
import os
import shutil
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely
import xarray as xr
from hydromt import log
from shapely.geometry import Point

from hydromt_sfincs import SfincsModel

from . import domain as _domain
from . import meteo_grid, sea_level, snapwave_domain
from .config import ROOT, BaseConfig, WaveConfig

# HDF5/netCDF file locking off before any netCDF-backed write on /cache (a failed lock
# surfaces as a misleading "NetCDF: Permission denied").
os.environ.setdefault("HDF5_USE_FILE_LOCKING", "FALSE")

# Thickness of the seaward ring promoted to SnapWave boundary when the wave domain is
# decoupled: cells within this many metres of the deep cut become msk==2. Wide enough to
# give a contiguous ring on a 200 m quadtree edge.
SNAPWAVE_BND_RING = 5.0

# A free-outflow (Neumann) BC on water deeper than this is a DRAIN, not a boundary.
OUTFLOW_MAX_DEPTH = -1.0

# ⭐ THE TOP OF THE OUTFLOW GATE. Every DRY edge cell becomes a free-outflow boundary,
# however high it sits.
#
# This used to be +2 m, and that left the domain edge DISJOINTED: measured along the
# 21.5 km Staten Island shore, only 42% of the edge cells fell in the -1..+2 m window,
# so 209 of 411 stayed mask==1 and the boundary came out as a dashed line through ground
# that had been drawn as one clean shoreline. The bed there runs to +26 m; the inland
# limits run to +80 m.
#
# `zmin` is still OUTFLOW_MAX_DEPTH, and 5c re-seals any outflow cell that lands on
# water, so the Navesink failure (an outflow face ON water) cannot return. 🔴 But a DRY
# outflow edge is not inert: once the surge tops it, it drains. v3's Staten Island /
# Raritan-cut edge on +2.4..+2.9 m ground carried ~40,000 m³/s out of the bay at the
# peak, and walling it raised the Arthur Kill mouth +0.22..+0.25 m (FINDINGS §50). An
# edge the surge can reach must be walled (`Domain.mask_overrides`,
# `wall_outflow_near_sources_m`, `wall_outflow_near_forced_m`) or moved to ground the
# water never reaches; the frozen v1.5 mesh carries the drain unmeasured.
OUTFLOW_MAX_BED = 1.0e4
# A cell the model calls (near-)land while a real survey says there is water this deep
# beneath it has been PAVED OVER by a failed lidar return.
PAVED_BED_LAND = -0.5
PAVED_SURVEY_WATER = -2.0

# Latitude band width for the water-level boundary profile. 0.05 deg (~5.6 km) is short
# enough to read at a glance and fine enough that a 2–3 km intrusion lands in its own band
# instead of being averaged into 40 km of open coast.
BC_REPORT_BAND_DEG = 0.05


def _grid_attrs(sf: SfincsModel) -> dict:
    """``x0 y0 dx dy rotation`` of the quadtree — from memory if hydromt kept them, else
    from the model's own ``sfincs.nc`` (the frozen mesh writes them as global attrs)."""
    keys = ("x0", "y0", "dx", "dy", "rotation")
    attrs = dict(getattr(sf.quadtree_grid.data, "attrs", {}) or {})
    if all(k in attrs for k in keys):
        return {k: attrs[k] for k in keys}
    with xr.open_dataset(_model_dir(sf) / "sfincs.nc") as ds:
        return {k: ds.attrs[k] for k in keys}


def _open_coast_max_y(wcfg=None) -> float:
    """Northing above which the coast is no longer open Atlantic.

    ``wcfg.open_coast_max_y`` (a ``WaveConfig`` field) overrides the domain's for one arm.

    Incident SnapWave energy must only enter along the open-ocean edge. North of a spit
    tip the "boundary" wraps into an enclosed harbour corner, and leaving boundary cells
    there lets waves run away into it — the ~1e13 blow-up. Support points are likewise
    taken only from below this line.

    ``inf`` means the whole seaward edge is open coast.
    """
    if wcfg is not None and getattr(wcfg, "open_coast_max_y", None) is not None:
        return float(wcfg.open_coast_max_y)
    y = _domain.active().open_coast_max_y
    return float("inf") if y is None else y


def _wave_arm_cells(wcfg, sf) -> np.ndarray | None:
    """Faces inside the arms named by ``wcfg.wave_boundary_arms`` (``None`` = no filter).

    Refuses a name the active domain does not declare, so a typo cannot silently demote
    the whole wave boundary.
    """
    names = getattr(wcfg, "wave_boundary_arms", None)
    if names is None:
        return None
    arms = {a.name: a for a in _domain.active().boundary_arms}
    unknown = sorted(set(names) - set(arms))
    if unknown:
        raise KeyError(
            f"wave_boundary_arms {unknown} not declared on domain "
            f"{_domain.active().name} (arms: {sorted(arms)})"
        )
    fx, fy = _face_xy(sf)
    keep = np.zeros(fx.shape, bool)
    for n in names:
        keep |= np.asarray(arms[n].contains(fx, fy), bool)
    return keep


def _face_xy(sf):
    return sf.quadtree_grid.data.grid.face_coordinates.T


def create_quadtree_frame(
    sf,
    region: dict,
    res: float,
    rotated: bool,
    crs,
    refinement_polygons,
    elevation_list,
    pad_cells: int = 0,
    fast: bool = True,
) -> None:
    """The quadtree grid on hydromt's frame for ``region``, optionally padded on its FAR
    side by ``pad_cells`` level-0 cells (``Domain.frame_pad_cells``).

    ``fast`` (2026-12-20) runs hydromt's refinement through ``nj_sfincs.quadtree_fast``:
    the same polygon order and per-step decisions, the same mesh bit for bit
    (``tests/test_quadtree_fast.py``; logs/mesh_speed_2026-12-20/): nj3r's frame in
    ~8 min instead of ~142. ``fast=False`` is stock hydromt_sfincs.

    ``pad_cells == 0`` is hydromt's ``create_from_region`` call verbatim (every domain
    before 3.0 builds bit-identically). Otherwise the frame is derived exactly as that
    method derives it (``create_grid_from_region`` with its defaults), then ``mmax`` and
    ``nmax`` grow by ``pad_cells``: the origin and rotation do not move, so every face of
    the unpadded grid keeps its coordinates and the padded grid only ADDS cells beyond
    the old last row / column (tests/test_frame_pad.py).
    """
    if pad_cells < 0:
        raise ValueError(f"pad_cells must be >= 0, got {pad_cells}")
    from contextlib import nullcontext

    from . import quadtree_fast

    with quadtree_fast.patched() if fast else nullcontext():
        _create_quadtree_frame(
            sf,
            region,
            res,
            rotated,
            crs,
            refinement_polygons,
            elevation_list,
            pad_cells,
        )


def _create_quadtree_frame(
    sf, region, res, rotated, crs, refinement_polygons, elevation_list, pad_cells
) -> None:
    if pad_cells == 0:
        sf.quadtree_grid.create_from_region(
            region=region,
            res=res,
            rotated=rotated,
            crs=crs,
            refinement_polygons=refinement_polygons,
            elevation_list=elevation_list,
        )
        return
    from hydromt.model.processes.grid import create_grid_from_region

    ds = create_grid_from_region(
        region=region,
        data_catalog=sf.data_catalog,
        res=res,
        crs=crs,
        region_crs=4326,
        rotated=rotated,
        hydrography_path=None,
        basin_index_path=None,
        add_mask=False,
        align=True,
        dec_origin=0,
        dec_rotation=3,
    )
    if ds.raster.res[1] < 0:  # as hydromt's create_from_region
        ds = ds.raster.flipud()
    nmax, mmax = ds.raster.shape
    dx, dy = ds.raster.res
    x0, y0 = ds.raster.origin
    sf.quadtree_grid.create(
        x0=x0,
        y0=y0,
        nmax=nmax + pad_cells,
        mmax=mmax + pad_cells,
        dx=dx,
        dy=dy,
        rotation=ds.raster.rotation,
        epsg=ds.raster.crs.to_epsg(),
        refinement_polygons=refinement_polygons,
        elevation_list=elevation_list,
    )


def frame_region_file(region, extra, out_dir) -> Path:
    """The polygon the quadtree FRAME is fitted to: ``region`` itself when ``extra``
    (``Domain.frame_regions``) is empty, else ``region`` ∪ ``extra`` written as one
    EPSG:4326 polygon to ``out_dir/frame_region.geojson``. The active mask is clipped to
    ``region`` alone either way (``_outside_region``)."""
    if not extra:
        return Path(region)
    import geopandas as gpd
    import pandas as pd

    parts = [gpd.read_file(f).to_crs(4326) for f in (region, *extra)]
    geom = pd.concat(parts).union_all()
    out = Path(out_dir) / "frame_region.geojson"
    out.parent.mkdir(parents=True, exist_ok=True)
    gpd.GeoDataFrame(geometry=[geom], crs=4326).to_file(out, driver="GeoJSON")
    return out


def _model_dir(sf) -> Path:
    """The model directory. hydromt's ``sf.root`` is a ``ModelRoot``, not a path."""
    root = sf.root
    return Path(getattr(root, "path", root))


def _subgrid_floor(sf, zb: "np.ndarray") -> "np.ndarray":
    """Per-face bed floor: ``min(cell-mean z, subgrid z_zmin)`` when the model dir holds a
    subgrid table on this mesh, else the cell mean. A fresh build has no table yet."""
    path = _model_dir(sf) / "sfincs_subgrid.nc"
    if not path.exists():
        return zb
    with xr.open_dataset(path) as ds:
        if "z_zmin" not in ds or ds["z_zmin"].shape != zb.shape:
            print(
                f"[mask] {path.name} carries no z_zmin on this mesh — wet-outflow seal "
                "uses the cell mean only"
            )
            return zb
        zmin = ds["z_zmin"].values.astype(float)
    return np.where(np.isfinite(zmin), np.minimum(zb, zmin), zb)


def inactive_polygon_faces(dom, crs, fx, fy) -> dict[str, "np.ndarray"]:
    """``{name: face-centre-inside mask}`` for each of ``dom.inactive_polygons_ll``, and
    the sea seaward of a drawn ``waterlevel_line``."""
    import geopandas as gpd
    import shapely

    out = {}
    for name, verts, _why in _domain.inactive_polygons(dom):
        poly = gpd.GeoSeries([shapely.Polygon(verts)], crs=4326).to_crs(crs).iloc[0]
        out[name] = shapely.contains_xy(poly, fx, fy)
    return out


def _outside_region(sf, region=None) -> "np.ndarray":
    """Boolean over faces: True where the face centre is OUTSIDE the domain's region.

    The single definition of "not in the model". `apply_mask_and_boundary` clips the mask
    with it twice — once after `create_active` and once again after `_fill_inactive_holes`,
    which cannot tell the clipped notch from a genuine interior hole — and
    `_check_domain_invariants` uses it so that the interior-hole invariant does not fire on
    the same ground the clip just removed.
    """
    import geopandas as gpd
    import shapely

    region = region if region is not None else _domain.active().region
    geom = gpd.read_file(region).to_crs(sf.crs).geometry.iloc[0]
    fx, fy = _face_xy(sf)
    return ~shapely.contains_xy(geom, fx, fy)


def check_dry_land_boxes(boxes, crs, fx, fy, zb) -> list[str]:
    """Invariant 8: ground declared dry must actually BE dry in the merged bed.

    🔴 THE ONLY POSITIVE CHECK IN THE INVARIANT SET, and the only one that can catch a bed
    that is present and WRONG. Invariant 6 asks whether data exists; a coarse fallback
    tier always has data, so a headland omitted by one product and backfilled as bay water
    by the next passes it in silence — and did, through every build until 2026-08-14, when
    `cudem_nj` was found to truncate Ward Point at lat 40.49982 and Conference House Park
    was reading -0.06 m off 50 m GMRT.

    Split out of ``_check_domain_invariants`` so it can be tested on its own. An assert
    that has never been seen to fail is a decoration; see
    ``tests/test_domain_and_staging.py``.

    Returns a list of failure strings (empty when the domain is clean).
    """
    if not boxes:
        return []
    from pyproj import Transformer

    to_grid = Transformer.from_crs(4326, crs, always_xy=True)
    fail: list[str] = []
    for name, (lon0, lat0, lon1, lat1), min_z, why in boxes:
        bx, by = to_grid.transform([lon0, lon1, lon0, lon1], [lat0, lat0, lat1, lat1])
        sel = (fx > min(bx)) & (fx < max(bx)) & (fy > min(by)) & (fy < max(by))
        n = int(sel.sum())
        if n == 0:
            # A box containing no faces asserts NOTHING and would pass forever. That is
            # the characteristic failure of a positive check, so make it loud.
            fail.append(
                f"dry-land box '{name}' contains NO grid faces, so it asserts nothing. "
                f"Widen it or fix its coordinates. {why}"
            )
            continue
        bad = sel & ~(zb >= min_z)  # NaN-safe: NoData is not >= min_z, so it fails
        if bad.any():
            zbad = zb[bad]
            fail.append(
                f"{int(bad.sum())} of {n} faces in dry-land box '{name}' have a bed below "
                f"the declared {min_z:+.2f} m (min {np.nanmin(zbad):+.2f} m, "
                f"{int(np.isnan(zbad).sum())} NoData). The merged bed says WATER on ground "
                f"declared to be LAND — an elevation tier is missing, mis-ordered or "
                f"mis-clipped. {why}"
            )
    return fail


def _inactive_components(sf, mask, region=None):
    """Split the inactive cells into (exterior, interior holes).

    EXTERIOR = the LARGEST connected component of ``mask == 0`` plus EVERY component that
    holds a face outside the region (`_outside_region`). A hole is an inactive component
    lying wholly inside the ring and not the largest — an island inside the model.

    🔴 Until 2026-11-14 the exterior was the largest component ALONE, on the belief that
    the shelf and the dry land outside the ring "wrap round each other" into one blob.
    They do only while the ring stays clear of the grid rectangle's edge. The grid is the
    ring's minimum rotated rectangle, so the ring's extreme points sit ON that edge; on
    v4 the top was one vertex (New Milford, one face in the top row) and the outside
    stayed one blob by a single face. nj2's ring (A+ head-of-tide cuts) tops out on the
    5.2 km flat Hackensack New Milford cut: 217 top-row faces inside the ring split the
    outside into a west (PA / NJ land) and an east (NY + the sea) component, the west was
    larger, and the fill RE-ACTIVATED the whole declared sea (408,637 cells; J1 probe
    63918506). A component that reaches outside the region is never interior. This
    only ever fills LESS than the old rule (a subset of the non-largest components).

    Returns ``(ocean, hole)`` boolean arrays over faces.
    """
    from scipy.sparse.csgraph import connected_components

    inactive = mask == 0
    if not inactive.any():
        z = np.zeros(len(mask), dtype=bool)
        return z, z
    adj = sf.quadtree_grid.data.grid.face_face_connectivity
    idx = np.flatnonzero(inactive)
    _, lab = connected_components(adj[inactive][:, inactive], directed=False)
    labels, counts = np.unique(lab, return_counts=True)
    exterior = {labels[np.argmax(counts)]}
    exterior |= set(np.unique(lab[_outside_region(sf, region)[idx]]).tolist())
    is_ext = np.isin(lab, list(exterior))
    ocean = np.zeros(len(mask), dtype=bool)
    hole = np.zeros(len(mask), dtype=bool)
    ocean[idx[is_ext]] = True
    hole[idx[~is_ext]] = True
    return ocean, hole


def _fill_inactive_holes(sf, mask, zb, region=None) -> np.ndarray:
    """Activate any inactive island that is not connected to the ocean/land mass.

    A depth threshold is a statement about ELEVATION, but the mask it produces is a
    statement about TOPOLOGY, and the two disagree wherever the isobath reaches inside the
    model. Measured once at ``mask_zmin = -10``: 153 such cells, 145 of them in an inlet
    throat scoured to −14.78 m. They do two things, both bad. As islands they block
    conveyance through the one cross-section that matters. As mask edges they make
    ``create_boundary`` impose the open-ocean water level AROUND them, kilometres inside
    an inlet.

    So: fill them. This is deliberately topological rather than geometric — it needs no
    hand-drawn box, and it therefore keeps working when the domain moves, when a carve
    deepens a channel, or when ``mask_zmin`` changes. It cannot on its own fix an
    intrusion that stays CONNECTED to the sea (a scoured inlet gorge is the case in
    point); that is what ``always_active_boxes_ll`` is for, and the two are used together.

    Runs BEFORE ``create_boundary`` — filling afterwards would leave the boundary cells
    the holes had already spawned.
    """
    _, hole = _inactive_components(sf, mask, region)
    n = int(hole.sum())
    if not n:
        print("[mask] no interior inactive holes")
        return mask
    fx, fy = _face_xy(sf)
    mask = mask.copy()
    mask[hole] = 1
    print(
        f"[mask] filled {n} interior inactive cells (deepest {zb[hole].min():+.2f} m; "
        f"x {fx[hole].min():.0f}-{fx[hole].max():.0f}, "
        f"y {fy[hole].min():.0f}-{fy[hole].max():.0f}) — an inactive island inside "
        f"the model blocks conveyance AND spawns a water-level BC around itself"
    )
    return mask


def _drop_detached_active_islands(sf, mask, zb) -> np.ndarray:
    """Deactivate ACTIVE patches not connected to the main domain.

    ── THE MIRROR OF ``_fill_inactive_holes`` ────────────────────────────────────
    That function fixes an INACTIVE island inside active water. This fixes an ACTIVE
    island inside inactive water — an offshore shoal that rises above ``mask_zmin``
    while everything around it is deeper, so ``create_active`` leaves a detached
    patch floating in the sea.

    ``create_boundary`` then rings each one with ``mask==2``, and the result is a
    closed loop of imposed ocean water level with **no hydraulic connection to the
    model at all**. It cannot influence the solution, it inflates the boundary-cell
    count, and — the real cost — it makes the boundary set look wrong in exactly the
    way a genuine intrusion looks wrong, so the one alarm that matters gets ignored.

    Found on v1.5 as two floating rings, off Long Branch and off Sandy Hook. They
    passed every existing invariant: each cell was wet, and each sat inside a declared
    arm box, because an arm box is a rectangle and a shoal 3 km offshore is still
    inside it. **Geometry could not catch this; topology can.**

    ⚠️ Keeps the LARGEST active component only. That is right for a single-basin
    coastal domain and would be wrong for one that legitimately contains two
    disconnected water bodies — if such a domain is ever added, this needs a declared
    component count rather than an argmax.
    """
    active = mask > 0
    if not active.any():
        return mask
    from scipy.sparse.csgraph import connected_components

    adj = sf.quadtree_grid.data.grid.face_face_connectivity
    idx = np.flatnonzero(active)
    _, lab = connected_components(adj[active][:, active], directed=False)
    labels, counts = np.unique(lab, return_counts=True)
    if len(labels) == 1:
        print("[mask] active domain is a single connected component")
        return mask
    main = labels[np.argmax(counts)]
    detached = np.zeros(len(mask), dtype=bool)
    detached[idx[lab != main]] = True
    fx, fy = _face_xy(sf)
    # build_static calls this BEFORE create_boundary, when the mask holds no 2s yet; the
    # BC count is only meaningful (and only printed) when it does (FINDINGS §58h).
    bc = (
        f" — {int((mask[detached] == 2).sum())} of them water-level BC cells"
        if (mask == 2).any()
        else ""
    )
    print(
        f"[mask] DROPPED {int(detached.sum())} active cells in "
        f"{len(labels) - 1} detached island(s){bc}, with no connection to the domain. "
        f"Largest kept component: {counts.max():,} cells."
    )
    for lb, ct in zip(labels, counts):
        if lb == main:
            continue
        sel = np.zeros(len(mask), dtype=bool)
        sel[idx[lab == lb]] = True
        print(
            f"       island {ct:>5} cells at x {fx[sel].mean():.0f} "
            f"y {fy[sel].mean():.0f}, bed {zb[sel].min():+.2f}..{zb[sel].max():+.2f} m"
        )
    mask = mask.copy()
    mask[detached] = 0
    return mask


def _assert_boundary_is_continuous(sf, mask, dom) -> None:
    """A water-level boundary should be a few continuous runs, not confetti.

    ⚠️ MEASURED BY PROXIMITY, NOT BY EDGE-ADJACENCY. The first version of this used
    ``connected_components`` on ``face_face_connectivity`` and reported **887**
    components over a boundary that is visibly a handful of runs. The reason is
    geometric, not physical: the ocean arm follows a rugged isobath diagonally across
    a quadtree, so it climbs as a STAIRCASE, and staircase cells touch at CORNERS.
    Corner contact is not edge adjacency, so every diagonal step severed the run.

    Clustering on distance instead is immune to that: two boundary cells belong to the
    same run if they are within a few cell widths of each other, however they touch.
    """
    import numpy as np
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    from scipy.spatial import cKDTree

    bc = mask == 2
    if not bc.any():
        return
    fx, fy = _face_xy(sf)
    pts = np.c_[fx[bc], fy[bc]]

    # Link radius from the ACTUAL local spacing, so this works at any refinement:
    # the median nearest-neighbour distance among boundary cells, x2.5 for the
    # diagonal-plus-one-level-change case. Not a knife edge -- anything from ~1.6x
    # to ~4x gives the same component count here.
    tree = cKDTree(pts)
    d1, _ = tree.query(pts, k=min(2, len(pts)))
    step = float(np.median(d1[:, -1])) if pts.shape[0] > 1 else 1.0
    radius = 2.5 * step

    pairs = (
        np.array(list(tree.query_pairs(radius)))
        if len(pts) > 1
        else np.empty((0, 2), int)
    )
    if len(pairs):
        g = coo_matrix(
            (np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])),
            shape=(len(pts), len(pts)),
        )
        n_comp, lab = connected_components(g, directed=False)
    else:
        n_comp, lab = len(pts), np.arange(len(pts))
    counts = np.bincount(lab)
    n_arms = max(1, len([a for a in dom.boundary_arms if a.btype == "waterlevel"]))
    ceiling = 4 * n_arms
    biggest = ", ".join(f"{c:,}" for c in sorted(counts)[::-1][:6])
    print(
        f"[bc] continuity: {n_comp} run(s) over {n_arms} declared arm(s) "
        f"(link radius {radius:.0f} m); largest: {biggest}"
    )
    if n_comp > ceiling:
        raise AssertionError(
            f"water-level boundary fragmented into {n_comp} runs over {n_arms} "
            f"declared arm(s) (ceiling {ceiling}). A boundary that is not a few "
            f"continuous runs is tracing something -- a shoal rim, a dredged channel, "
            f"or a bay mouth it should have cut straight across. Plot it with "
            f"scripts/plot_waterlevel_boundary.py before changing this number."
        )


def _report_waterlevel_boundary(sf, mask, zb) -> None:
    """Print the ENTIRE water-level boundary, as latitude bands, on every build.

    ── WHY THIS IS A REPORT AND NOT AN ASSERT ───────────────────────────────
    Three times the water-level BC landed somewhere it had no business being: a Navesink
    cut face, a Manahawkin bay cross-section, and 2.6 km inside the Barnegat Inlet throat.
    Each was found months later by chasing a bad number downstream. The obvious response
    is a predicate that catches the CLASS. Every candidate was tried and none works —
    recorded here so they are not re-attempted:

      predicate                       why it fails
      -----------------------------   -----------------------------------------
      y < open_coast_max_y            a LATITUDE cut. Catches a northern corner only;
                                      an inlet gorge far to the south passes clean.
      seaward of the barrier axis     an inlet IS the gap in the barrier, so the gorge
                                      cells straddle the axis by definition. Ambiguous
                                      exactly where it must discriminate.
      near the region edge            no — the legitimate BC line is the mask_zmin
                                      isobath, which lies well INSIDE the region.
      detached connected component    no — a scoured gorge intrusion stays CONNECTED
                                      to the sea (see _fill_inactive_holes).
      cell count vs a baseline        detects CHANGE, not WRONGNESS. The gorge was
                                      present in every run for a month and the mesh
                                      fingerprint was stable throughout.
                                      Stable-and-wrong is invisible to a baseline.

    "Inside an inlet" is precisely where geometry stops discriminating. What all three
    defects DID share is that nobody ever looked at the BC set as a whole. So: display it,
    every build, and let a person read it. Visibility, not validation.

    ⚠️ A DOMAIN THAT DECLARES ``boundary_arms`` GETS BOTH. The whitelist is the assert
    this function could never be; this stays because a cell can be inside its arm box and
    still be in the wrong place within it.

    ── HOW TO READ THE OUTPUT ───────────────────────────────────────────────
    One row per band of latitude, north to south. **The W-edge column is the whole point.**
    The legitimate boundary is an isobath running alongshore, so on the open coast the
    west edge barely moves from band to band. An intrusion — an inlet throat, a dredged
    channel, a bay deeper than ``mask_zmin`` — shows up as a band whose west edge jumps
    INLAND of its neighbours. Read the jump, not the cell count: 193 cells is small beside
    a 2,000-cell arc and still invalidated a whole campaign.

    ⚠️ dW is a FIRST DIFFERENCE against the band to the north, so an intruded band
    distorts its neighbour's number too. Treat a jump as "look here", not as a
    measurement, and expect one intrusion to perturb two rows.

    ⚠️ Do not "improve" this by grouping cells with ``connected_components`` on the mesh
    ``face_face_connectivity`` — tried, and it fragments the boundary into hundreds of
    single-cell groups. The BC line is one cell wide and ragged, so consecutive cells
    frequently touch only at a CORNER and are not edge-adjacent.
    """
    import pyproj

    bc = mask == 2
    n = int(bc.sum())
    if not n:
        print("[bc] no water-level boundary cells")
        return

    fx, fy = _face_xy(sf)
    tf = pyproj.Transformer.from_crs(sf.crs, 4326, always_xy=True)
    lon, lat = tf.transform(fx[bc], fy[bc])
    z = zb[bc]

    band = np.floor(lat / BC_REPORT_BAND_DEG).astype(int)
    print(
        f"[bc] {n} water-level boundary cells, alongshore profile "
        f"({BC_REPORT_BAND_DEG:g} deg bands, north to south). READ THE W-EDGE COLUMN: "
        f"a band whose west edge jumps inland of its neighbours is an intrusion "
        f"(see _report_waterlevel_boundary)."
    )
    print(
        f"     {'lat band':<14} {'cells':>6}  {'W edge':>9} {'E edge':>9}  "
        f"{'dW km':>7}  {'z range':>15}"
    )
    prev_w = None
    for b in sorted(set(band.tolist()), reverse=True):
        s = band == b
        w, e = float(lon[s].min()), float(lon[s].max())
        dw = (
            ""
            if prev_w is None
            else f"{(w - prev_w) * 111_320 * np.cos(np.radians(lat[s].mean())) / 1e3:+7.2f}"
        )
        prev_w = w
        print(
            f"     {b * BC_REPORT_BAND_DEG:6.2f}-{(b + 1) * BC_REPORT_BAND_DEG:6.2f} "
            f"{int(s.sum()):6d}  {w:9.4f} {e:9.4f}  {dw:>7}  "
            f"{z[s].min():+7.2f}..{z[s].max():+6.2f}"
        )


def _report_boundary_arms(sf, mask, zb) -> None:
    """Per-arm boundary-condition census. Prints even when the whitelist passes.

    Aggregate coverage hides "0 cells on Arthur Kill" — the failure mode that matters most
    on a domain whose entire claim is that two short cross-sections carry the exchange.
    """
    arms = _domain.active().boundary_arms
    if not arms:
        return
    fx, fy = _face_xy(sf)
    print(f"[bc] {len(arms)} declared boundary arm(s):")
    for arm in arms:
        code = 2 if arm.btype == "waterlevel" else 3
        sel = (mask == code) & arm.contains(fx, fy)
        n = int(sel.sum())
        zr = f"{zb[sel].min():+.2f}..{zb[sel].max():+.2f}" if n else "—"
        print(
            f"     {arm.name:<16} {arm.btype:<10} {n:6d} cells "
            f"[{arm.min_cells}..{arm.max_cells}]   z {zr}"
        )


def _check_domain_invariants(
    sf, mask, zb, *, allow_waterlevel_zones: "frozenset[str]" = frozenset()
) -> None:
    """Refuse to ship a domain carrying any of the defects below.

    All of these were INFRASTRUCTURE, not physics — a region polygon, an elevation tier, a
    depth threshold — which is exactly why an exhaustive elimination of every *physical*
    lever (wind, friction, mesh resolution, wave convergence, channel dredging) came back
    null for weeks. Nobody suspects a boundary condition. So we assert them instead.

    1. NO FREE-OUTFLOW BC ON OPEN WATER. A region polygon chopped the Navesink in half
       mid-channel and hydromt put a free-outflow BC on the 5 m-deep cut face. The model
       drained 92.5% of the estuary's entire inflow out of that hole, one-way, in 100% of
       timesteps, from the first hour. THIS ONE CHECK WOULD HAVE CAUGHT IT ON DAY ONE.

    2. NO PAVED-OVER CHANNELS. Green lidar returns the WATER SURFACE in turbid water,
       which looks like land; ranked above the real bed it sealed Shark River Inlet, and
       the whole estuary behind it sat at exactly +0.00 m through Hurricane Sandy while
       the ocean 1.8 km away reached +2.9 m. Checked against the eHydro survey wherever
       that survey has data.

    3. NO INTERIOR INACTIVE ISLANDS. The post-condition on ``_fill_inactive_holes``.
       Cheap, and it fails loudly if the fill is ever removed or outrun.

    4. NO IMPOSED OCEAN LEVEL WHERE THE DOMAIN DECLARES THERE MUST NOT BE ONE. See
       ``domain.NoWaterLevelBox``.

    5. THE BOUNDARY-ARM WHITELIST. Every ``mask==2`` cell inside exactly one declared arm;
       every one of them WET; per-arm counts inside their declared bracket. This is the
       one invariant that catches the class rather than the instance — see
       ``domain.BoundaryArm``.

    6. NO NODATA UNDER AN ACTIVE CELL. A merged bed with a hole in it is not a shallow
       cell, it is an undefined one, and the elevation stack has NJ-only tiers that any
       domain reaching across a state line falls straight through.

    7. NO ACTIVE CELL IN A DECLARED LAND BOX.

    8. DECLARED DRY LAND IS ACTUALLY DRY. The only POSITIVE check here, and the only one
       that can catch a bed that is present and WRONG. Invariant 6 asks whether data
       exists; a coarse fallback tier always has data, so a missing headland backfilled
       as bay water passes it silently. See ``domain.dry_land_boxes_ll``.
    """
    import rasterio

    from .config import DATA

    dom = _domain.active()
    fx, fy = _face_xy(sf)
    fail = []

    n_wet_out = int(((mask == 3) & (zb < OUTFLOW_MAX_DEPTH)).sum())
    if n_wet_out:
        fail.append(
            f"{n_wet_out} free-outflow cells (mask=3) sit on water below "
            f"{OUTFLOW_MAX_DEPTH} m. That is a DRAIN, not a boundary — it is the bug "
            f"that emptied the Navesink."
        )

    # 🔴 "INSIDE the model" means inside the REGION, and saying so is load-bearing.
    # `_inactive_components` calls anything that is not the largest `mask == 0` component a
    # hole, and after the region clip the dry inland notch outside the ring is exactly
    # that — its own component, not the shelf. So this invariant shares the precise
    # blindness `_fill_inactive_holes` has (see 4c in `apply_mask_and_boundary`), and
    # re-clipping after the fill made it fire on 14,431 cells of ground that is not in the
    # domain at all. Ground outside the region has no conveyance to block and no boundary
    # to spawn; only holes inside it are defects.
    _, hole = _inactive_components(sf, mask)
    hole &= ~_outside_region(sf)
    if hole.any():
        fail.append(
            f"{int(hole.sum())} inactive cells form islands INSIDE the model "
            f"(deepest {zb[hole].min():+.2f} m, around x {fx[hole].mean():.0f} "
            f"y {fy[hole].mean():.0f}). They block conveyance and make "
            f"create_boundary impose an open-ocean level around them."
        )

    # --- 6. NoData under an active cell --------------------------------------
    active_cells = mask > 0
    nodata = active_cells & ~np.isfinite(zb)
    if nodata.any():
        fail.append(
            f"{int(nodata.sum())} ACTIVE cells have no bed elevation at all (NoData in "
            f"the merged DEM), around x {fx[nodata].mean():.0f} y {fy[nodata].mean():.0f}. "
            f"The elevation stack has NJ-only tiers (`nj_10ft_dem`); a domain reaching "
            f"across the state line falls through them to CUDEM/3DEP, and where that has "
            f"no coverage either the cell is undefined rather than shallow."
        )

    # --- 7. land boxes -------------------------------------------------------
    for name, (xmin, ymin, xmax, ymax), why in dom.land_boxes:
        sel = active_cells & (fx > xmin) & (fx < xmax) & (fy > ymin) & (fy < ymax)
        if sel.any():
            fail.append(
                f"{int(sel.sum())} cells are ACTIVE inside the declared land box "
                f"'{name}'. {why}"
            )

    for name, inside in inactive_polygon_faces(dom, sf.crs, fx, fy).items():
        sel = inside & active_cells
        if sel.any():
            fail.append(
                f"{int(sel.sum())} cells are ACTIVE inside the declared inactive "
                f"polygon '{name}'."
            )

    # --- 8. dry-land boxes: a POSITIVE check on the bed -----------------------
    fail.extend(check_dry_land_boxes(dom.dry_land_boxes_ll, sf.crs, fx, fy, zb))

    # --- 4. no-waterlevel zones ----------------------------------------------
    for zone in dom.no_waterlevel_boxes:
        xmin, ymin, xmax, ymax = zone.box
        sel = (mask == 2) & (fx > xmin) & (fx < xmax) & (fy > ymin) & (fy < ymax)
        if zone.name in allow_waterlevel_zones:
            # A WAIVED INVARIANT MUST SHOUT. Silence here would recreate exactly the
            # condition this alarm exists to catch, with no trace in the build log.
            print("=" * 78)
            print(f"!! INVARIANT WAIVED: no-waterlevel zone '{zone.name}'")
            print(
                f"!! {int(sel.sum())} water-level BC cells are being ALLOWED inside it."
            )
            print(f"!! {zone.why}")
            print("!! This is only legitimate for a DELIBERATE bracketing experiment.")
            print("!! The result is an INADMISSIBLE boundary condition and must never")
            print("!! be reported as a candidate configuration.")
            print("=" * 78)
            continue
        if sel.any():
            fail.append(
                f"{int(sel.sum())} water-level BC cells (mask=2) fall inside the "
                f"no-waterlevel zone '{zone.name}' (deepest {zb[sel].min():+.2f} m). "
                f"{zone.why}"
            )

    # --- 5. the boundary-arm whitelist ---------------------------------------
    if dom.boundary_arms:
        claimed = np.zeros(len(mask), dtype=int)
        for arm in dom.boundary_arms:
            code = 2 if arm.btype == "waterlevel" else 3
            sel = (mask == code) & arm.contains(fx, fy)
            claimed += sel.astype(int)
            n = int(sel.sum())
            if not (arm.min_cells <= n <= arm.max_cells):
                fail.append(
                    f"boundary arm '{arm.name}' has {n} {arm.btype} cells, outside its "
                    f"declared [{arm.min_cells}, {arm.max_cells}]. A count that moves is "
                    f"a different boundary wearing the same arm's name. {arm.why}"
                )
            wet_fail = sel & ~(zb <= arm.max_bed_m)
            if wet_fail.any():
                fail.append(
                    f"boundary arm '{arm.name}': {int(wet_fail.sum())} BC cells sit on "
                    f"bed above {arm.max_bed_m} m (highest {zb[wet_fail].max():+.2f} m). "
                    f"A boundary condition on dry ground is a source term, not a boundary."
                )
        orphan = (mask == 2) & (claimed == 0)
        if orphan.any():
            fail.append(
                f"{int(orphan.sum())} water-level BC cells (mask=2) fall OUTSIDE every "
                f"declared boundary arm, around x {fx[orphan].mean():.0f} "
                f"y {fy[orphan].mean():.0f} (deepest {zb[orphan].min():+.2f} m). The "
                f"boundary must be DECLARED before it can exist — see domain.BoundaryArm."
            )
        overlap = claimed > 1
        if overlap.any():
            fail.append(
                f"{int(overlap.sum())} BC cells fall inside MORE THAN ONE boundary arm "
                f"box. Arms must be disjoint or a per-arm count means nothing."
            )

    # --- 2. paved-over surveyed channels -------------------------------------
    # Every CARVING tier in the active domain's elevation list (2026-08-24: it used to
    # be the archive's Shark River survey alone, which on v3 checked nothing south of
    # Belmar). A survey is any tier whose key starts with "ehydro" or "shrewsbury".
    from nj_sfincs.config import DEFAULT_ELEVATION_LIST

    dom = _domain.active()
    act = mask > 0
    for entry in dom.elevation_list or DEFAULT_ELEVATION_LIST:
        key = entry["elevation"]
        if not key.startswith(("ehydro", "shrewsbury")):
            continue
        try:
            tif = Path(sf.data_catalog.get_source(key).full_uri)
        except Exception:  # noqa: BLE001 — a missing catalog key is reported below
            tif = DATA / "missing" / key
        if not tif.exists():
            fail.append(
                f"carving tier {key!r} has no raster at {tif} — cannot check it"
            )
            continue
        with rasterio.open(tif) as d:
            v = np.array(
                [r[0] for r in d.sample(zip(fx[act].tolist(), fy[act].tolist()))],
                dtype="float64",
            )
            if d.nodata is not None:
                v[v == d.nodata] = np.nan
        v[v < -1e5] = np.nan
        paved = (zb[act] >= PAVED_BED_LAND) & (v < PAVED_SURVEY_WATER)
        if paved.any():
            fail.append(
                f"{int(paved.sum())} active cells are (near-)land in the model "
                f"(bed >= {PAVED_BED_LAND} m) where {key} sounded water below "
                f"{PAVED_SURVEY_WATER} m. A channel is still paved over."
            )

    if fail:
        raise RuntimeError(
            "[build_static] DOMAIN INVARIANTS FAILED:\n  - " + "\n  - ".join(fail)
        )
    # Do NOT claim the zone invariant held when it was waived — a build log that says "OK"
    # over a deliberately inadmissible domain is how a bracket gets mistaken for a
    # candidate six weeks later.
    zone_claim = (
        "no imposed ocean level in a declared no-waterlevel zone"
        if not allow_waterlevel_zones
        else f"⚠️ ZONE INVARIANT WAIVED for {sorted(allow_waterlevel_zones)} — "
        "THIS DOMAIN IS INADMISSIBLE BY CONSTRUCTION"
    )
    arm_claim = (
        f"every mask==2 cell inside exactly one of {len(dom.boundary_arms)} declared "
        "arms, all wet, counts in range"
        if dom.boundary_arms
        else "no boundary arms declared (whitelist not enforced on this domain)"
    )
    # Report the count, not just "OK": a positive check that silently asserts nothing is
    # the failure mode of positive checks, and a reader should see how many it made.
    dry_claim = (
        f"{len(dom.dry_land_boxes_ll)} dry-land box(es) verified dry"
        if dom.dry_land_boxes_ll
        else "no dry-land boxes declared (bed correctness NOT positively checked)"
    )
    print(
        "[build_static] domain invariants OK (no outflow BC on water; no paved-over "
        "surveyed channel; no interior inactive islands; no NoData under an active cell; "
        f"no active cell in a land box; {dry_claim}; {arm_claim}; {zone_claim})"
    )


def wall_outflow_near_points(
    mask: np.ndarray,
    fx: np.ndarray,
    fy: np.ndarray,
    px: np.ndarray,
    py: np.ndarray,
    radius_m: float,
) -> tuple[np.ndarray, np.ndarray]:
    """Free-outflow faces (mask 3) within ``radius_m`` of any point → active (1).

    Returns ``(new_mask, n_walled_per_point)``; a face near two points counts for both.
    Pure numpy so it is testable without a mesh; ``Domain.wall_outflow_near_sources_m``
    says why it exists.
    """
    from scipy.spatial import cKDTree

    out = mask.copy()
    n = np.zeros(len(px), dtype=int)
    edge = np.flatnonzero(mask == 3)
    if len(edge) == 0 or len(px) == 0:
        return out, n
    hits = cKDTree(np.c_[fx[edge], fy[edge]]).query_ball_point(
        np.c_[px, py], r=radius_m
    )
    for k, h in enumerate(hits):
        n[k] = len(h)
        out[edge[h]] = 1
    return out, n


def wall_outflow_near_forced(mask, fx, fy, radius_m: float) -> np.ndarray:
    """Free-outflow faces within ``radius_m`` of any ``mask==2`` face → active (1)."""
    f2 = np.flatnonzero(mask == 2)
    new, _ = wall_outflow_near_points(mask, fx, fy, fx[f2], fy[f2], radius_m)
    print(
        f"[mask] forced-line end walls ({radius_m:.0f} m): {int((new != mask).sum())} "
        "free-outflow faces → active"
    )
    return new


def close_edges_below_level(mask, zb, level) -> tuple[np.ndarray, int]:
    """THE EDGE RULE (``Domain.edge_closed_below_tif``): every free-outflow face (mask 3)
    whose bed ``zb`` lies below ``level`` (the flood-fill level at that face) becomes
    active interior (1), i.e. a closed edge; higher outflow faces keep draining. A face
    with no level (NaN: off the raster) is left as it is. Returns (mask, n closed)."""
    mask = np.asarray(mask).copy()
    level = np.asarray(level, float)
    sel = (mask == 3) & np.isfinite(level) & (np.asarray(zb, float) < level)
    mask[sel] = 1
    return mask, int(sel.sum())


def sample_raster_at(tif, crs, fx, fy) -> np.ndarray:
    """Value of a single-band raster at each point (``fx, fy`` in ``crs``), nearest pixel
    through the affine; NaN off the raster or on nodata."""
    import pyproj
    import rasterio

    with rasterio.open(tif) as src:
        x, y = np.asarray(fx, float), np.asarray(fy, float)
        if not pyproj.CRS(crs).equals(pyproj.CRS(src.crs)):
            tf = pyproj.Transformer.from_crs(crs, src.crs, always_xy=True)
            x, y = tf.transform(x, y)
        col, row = ~src.transform * (x, y)
        r, c = np.floor(row).astype(np.int64), np.floor(col).astype(np.int64)
        ok = (r >= 0) & (r < src.height) & (c >= 0) & (c < src.width)
        out = np.full(x.shape, np.nan)
        a = src.read(1).astype(float)
        if src.nodata is not None:
            a[a == src.nodata] = np.nan
        out[ok] = a[r[ok], c[ok]]
    return out


def wall_sources_key(dom, base) -> str:
    """The catalog key the inflow walls are built from (``Domain.wall_sources_geodataset``,
    else the inflow points). Walls shape the mask; the inflow points do not."""
    return dom.wall_sources_geodataset or base.discharge_geodataset


def _wall_outflow_near_sources(sf, mask, fx, fy, key: str, radius_m: float):
    """Read the domain's discharge points and wall the outflow edge around each one."""
    gdf = sf.data_catalog.get_geodataset(key).vector.to_gdf().to_crs(sf.crs)
    px, py = gdf.geometry.x.values, gdf.geometry.y.values
    new, n = wall_outflow_near_points(mask, fx, fy, px, py, radius_m)
    print(
        f"[mask] inflow walls ({radius_m:.0f} m): {int((new != mask).sum())} free-outflow "
        f"faces → active around {int((n > 0).sum())} of {len(n)} discharge sources"
    )
    for k in np.flatnonzero(n):
        print(f"      source {gdf.index[k]}: {n[k]} faces walled")
    return new


def apply_mask_and_boundary(
    base: BaseConfig,
    sf: SfincsModel,
    *,
    skip_overrides: "frozenset[str]" = frozenset(),
    allow_waterlevel_zones: "frozenset[str]" = frozenset(),
) -> None:
    """Build the active mask + water-level/outflow boundaries and enforce the invariants.

    ONE source of truth: ``build_static`` calls it on a freshly-built grid, and
    ``scripts/setup_boundary_depth.py`` calls it on a COPY of the frozen mesh to re-derive
    the mask at a different ``mask_zmin`` — a pure mask/boundary change that reuses the
    frozen subgrid tables (every face already has them), so no rebuild.

    THE ORDER BELOW IS THE DESIGN, not an implementation detail:

        create_active  →  region clip  →  land_boxes / inactive polygons → 0  →  fill holes
        →  create_boundary  →  demote every mask==2 outside an arm  →  mask_overrides
        →  wall the outflow edge around each inflow (v4 on)  →  close outflow edges
        below the flood-fill level (nj3r on)  →  seal wet outflow

    ``land_boxes`` come before the hole fill because they CREATE inactive ground, and the
    fill must see it. The arm demotion comes after ``create_boundary`` because that is
    what produces the cells being filtered. The wet-outflow seal comes last so it also
    catches anything the demotion turned into an edge.

    ``skip_overrides`` / ``allow_waterlevel_zones`` — BRACKETING ONLY. Both default to
    empty. They exist to build a deliberately-inadmissible bound. Skipping an override
    without also waiving the matching zone will simply fail the invariant, which is
    correct: the two must be waived together and on purpose.
    """
    dom = _domain.active()

    # 4. Active mask ----------------------------------------------------------
    # With a drawn water-level line the whole RING is the include polygon — active at any
    # depth, `zmin` overruled — and the sea seaward of the line goes inactive in 4a
    # (`Domain.waterlevel_line`). Without one, `zmin` cuts and the boxes re-admit.
    _incl = [shapely.box(*b) for b in dom.always_active_boxes_ll]
    if dom.waterlevel_line is not None:
        _incl.append(gpd.read_file(base.region).to_crs(4326).union_all())
    bay_include = gpd.GeoDataFrame(geometry=_incl, crs=4326) if _incl else None
    sf.quadtree_mask.create_active(zmin=base.mask_zmin, include_polygon=bay_include)

    # Clip the active mask to the region polygon (the rotated grid fills the L's bounding
    # box; drop the dry inland cells in the concave notch). Mask-only.
    # ONE definition of "not in the model", shared with the invariant check — they must
    # agree, or the clip removes ground the invariant then complains is missing.
    _outside = _outside_region(sf, base.region)
    fx, fy = _face_xy(sf)
    mask = sf.quadtree_grid.data["mask"].values.copy()
    mask[_outside] = 0

    # 4a. Declared land -------------------------------------------------------
    # A hard bank the DEM does not reproduce. Declared, not depth-derived: a threshold is
    # a statement about elevation and the mask it produces is a statement about topology.
    for name, (xmin, ymin, xmax, ymax), why in dom.land_boxes:
        sel = (mask > 0) & (fx > xmin) & (fx < xmax) & (fy > ymin) & (fy < ymax)
        n = int(sel.sum())
        if n:
            print(f"[mask] land box {name}: {n} cells -> inactive  ({why})")
        mask[sel] = 0
    for name, sel in inactive_polygon_faces(dom, sf.crs, fx, fy).items():
        n = int((sel & (mask > 0)).sum())
        if n:
            print(f"[mask] inactive polygon {name}: {n} cells -> inactive")
        mask[sel] = 0

    # 4b. Fill inactive islands ----------------------------------------------
    # MUST come after the region clip and the land boxes (both create their own inactive
    # ground) and BEFORE create_boundary, which is what turns an island into a ring of
    # imposed open-ocean level.
    mask = _fill_inactive_holes(
        sf, mask, sf.quadtree_grid.data["z"].values, base.region
    )

    # 4c. RE-APPLY THE REGION CLIP -------------------------------------------
    # 🔴 The fill CANNOT be trusted to respect the region, and this is not a bug in it.
    # "Interior hole" is defined as any `mask == 0` component that is not the LARGEST one,
    # and after the clip the dry inland notch outside the region is exactly that: its own
    # component, not the shelf. So the fill hands it straight back.
    #
    # Measured on v1_5_raritan (2026-08-14): with the fill disabled the build reported it
    # would have activated 14,435 cells, against 14,141 sitting outside the region — i.e.
    # all but ~294 of its work was undoing the clip. Those ~294 are the real inlet-throat
    # holes the fill exists for, which is why the answer is to re-clip rather than to drop
    # the fill: with the fill off, `_check_domain_invariants` correctly refuses to build.
    #
    # Before the fix the symptom was silent — ~3% extra active cells and a boundary drawn
    # down the grid rectangle's edge instead of the drawn ring. No `mask == 2` cell was ever
    # misplaced, so no invariant fired.
    _readmitted = int((_outside & (mask > 0)).sum())
    if _readmitted:
        print(
            f"[mask] region re-clip after hole-fill: {_readmitted} cells outside the "
            f"region were re-activated by the fill -> inactive again"
        )
    mask[_outside] = 0

    # Mirror image, same place in the order: an ACTIVE island detached from the
    # domain must go before create_boundary, or it gets ringed with mask==2.
    # ⚠️ AFTER the re-clip, so it judges connectivity on the mask that will actually be
    # built — re-clipping can be what detaches a patch.
    mask = _drop_detached_active_islands(sf, mask, sf.quadtree_grid.data["z"].values)
    sf.quadtree_grid.data["mask"] = sf.quadtree_grid.data["mask"].copy(data=mask)

    # 5. Boundary cells -------------------------------------------------------
    sf.quadtree_mask.create_boundary(btype="waterlevel", zmax=-1, reset_bounds=True)
    sf.quadtree_mask.create_boundary(
        btype="outflow",
        zmin=OUTFLOW_MAX_DEPTH,
        zmax=OUTFLOW_MAX_BED,
        reset_bounds=False,
    )

    mask = sf.quadtree_grid.data["mask"].values.copy()
    fx, fy = _face_xy(sf)

    # 5a. THE ARM WHITELIST ---------------------------------------------------
    # Everything create_boundary produced that is not inside a declared arm goes back to
    # ordinary active interior. This REPLACES the half-plane MaskOverride patches: those
    # were a blacklist, so they could only remove wrongness someone had already noticed.
    if dom.boundary_arms:
        keep = np.zeros(len(mask), dtype=bool)
        for arm in dom.boundary_arms:
            if arm.btype != "waterlevel":
                continue
            keep |= arm.contains(fx, fy)
        demote = (mask == 2) & ~keep
        n = int(demote.sum())
        if n:
            print(
                f"[mask] arm whitelist: {n} water-level BC cells outside every declared "
                f"arm demoted 2 -> 1 (interior). The invariants below then assert that "
                f"NONE remain."
            )
        mask[demote] = 1

    # 5b. Region-specific mask corrections, from the DOMAIN REGISTRY ----------
    # Every box is fully bounded — the type has no `None` side. Two of the three overrides
    # in the previous repo had unbounded sides, which made them silently domain-dependent.
    for ov in dom.mask_overrides:
        if ov.name in skip_overrides:
            print(f"!! mask override '{ov.name}' SKIPPED (bracketing experiment)")
            continue
        xmin, ymin, xmax, ymax = ov.box
        sel = (mask == ov.frm) & (fx > xmin) & (fx < xmax) & (fy > ymin) & (fy < ymax)
        n = int(sel.sum())
        if n:
            print(
                f"[mask] override {ov.name}: {n} cells {ov.frm} → {ov.to}  ({ov.why})"
            )
        mask[sel] = ov.to

    # 5b'. WALL THE EDGE AROUND EVERY RIVER INFLOW ------------------------------
    # A source placed next to a free-outflow edge feeds a drain, not the model — see
    # `Domain.wall_outflow_near_sources_m`. Off (0) on every domain before v4.
    if dom.wall_outflow_near_sources_m > 0:
        mask = _wall_outflow_near_sources(
            sf,
            mask,
            fx,
            fy,
            wall_sources_key(dom, base),
            dom.wall_outflow_near_sources_m,
        )
    # …and at the ends of every forced line (`Domain.wall_outflow_near_forced_m`).
    if dom.wall_outflow_near_forced_m > 0:
        mask = wall_outflow_near_forced(mask, fx, fy, dom.wall_outflow_near_forced_m)

    # 5b''. THE EDGE RULE (nj3r on): close every outflow edge below the flood-fill level --
    # replaces the hand leak walls; higher edges drain rain freely (Domain.edge_closed_below_tif).
    if dom.edge_closed_below_tif is not None:
        _lev = sample_raster_at(dom.edge_closed_below_tif, sf.crs, fx, fy)
        _zb = sf.quadtree_grid.data["z"].values
        _off = int(((mask == 3) & ~np.isfinite(_lev)).sum())
        mask, _n = close_edges_below_level(mask, _zb, _lev)
        print(
            f"[mask] edge rule: {_n} free-outflow faces below the fill level -> closed; "
            f"{int((mask == 3).sum())} stay open (above it)"
            + (
                f"; {_off} outflow faces off the level raster, left open"
                if _off
                else ""
            )
        )

    # 5c. SEAL ANY FREE-OUTFLOW BC THAT LANDS ON OPEN WATER -------------------
    # A free-outflow (Neumann) boundary is the condition you use where water may leave and
    # never return. On a DEEP CROSS-SECTION OF A TIDAL RIVER it is not a boundary, it is a
    # DRAIN — and that is precisely the bug that cost two months. hydromt put mask=3 on a
    # 5 m-deep cut face across the Navesink; the model ran that face at -0.82 m/s OUT of
    # the domain in 100% of timesteps, never once reversing, and 92.5% of everything
    # entering the estuary vanished. The estuary was a pipe, not a bathtub, and every
    # "null result" in that campaign was a bucket with a hole in it.
    #
    # A wet outflow cell becomes an ordinary active cell (mask=1); the inactive ground
    # beyond it is then SFINCS's default closed wall. Dry outflow cells are left alone:
    # they legitimately let overland flood water leave instead of ponding against the edge.
    zb = sf.quadtree_grid.data["z"].values
    wet_outflow = (mask == 3) & (zb < OUTFLOW_MAX_DEPTH)
    if wet_outflow.any():
        print(
            f"[mask] sealing {int(wet_outflow.sum())} free-outflow cells that sit on "
            f"water (deepest {zb[wet_outflow].min():+.2f} m) — an outflow BC on open "
            f"water is a drain, not a boundary"
        )
        mask[wet_outflow] = 1

    # ⚠️ WARN, DON'T SEAL, on the SUB-CELL FLOOR (2026-09-22). The cell mean is what a
    # 200 m face averages over; a face whose mean is +0.7 m can hold a channel at −2 m,
    # and SFINCS runs the subgrid, not the mean. Two such faces (z_zmin −2.35 / −1.43)
    # 25 m from the v3 Arthur Kill arm drained the forced 4 m straight out of the model
    # (STATUS 09-21) — they are walled by a declared `MaskOverride`, not by this rule,
    # because measured on v3 the floor rule's ONLY other catches were the Raritan River
    # cut (2 faces) and the Delaware Bay shore leg (1), both left open on purpose. So
    # the census is printed for the next domain to read, and the decision stays declared.
    # On a fresh build the subgrid is computed after this step and the census is empty.
    z_floor = _subgrid_floor(sf, zb)
    floor_wet = (mask == 3) & (z_floor < OUTFLOW_MAX_DEPTH)
    if floor_wet.any():
        fx_, fy_ = _face_xy(sf)
        print(
            f"⚠️  [mask] {int(floor_wet.sum())} free-outflow cells are DRY by cell mean "
            f"but WET by subgrid floor (< {OUTFLOW_MAX_DEPTH:+.0f} m) — NOT sealed; each "
            "is a drain the moment water reaches it. Wall it with a MaskOverride if it "
            "is not a declared river head:"
        )
        for i in np.where(floor_wet)[0]:
            print(
                f"      face {i:8d}  x {fx_[i]:.0f} y {fy_[i]:.0f}  z_mean {zb[i]:+.2f}  "
                f"z_floor {z_floor[i]:+.2f}"
            )
    sf.quadtree_grid.data["mask"] = sf.quadtree_grid.data["mask"].copy(data=mask)

    # Display the whole BC set BEFORE the invariants run, so it is on the log even when
    # the build then fails — the intrusion is usually what caused the failure.
    _report_waterlevel_boundary(sf, mask, zb)
    _assert_boundary_is_continuous(sf, mask, dom)
    _report_boundary_arms(sf, mask, zb)
    _check_domain_invariants(
        sf, mask, zb, allow_waterlevel_zones=allow_waterlevel_zones
    )


def build_static(
    base: BaseConfig,
    template_dir: Path,
    skip_subgrid: bool = False,
    mesh_only: bool = False,
) -> None:
    """Build grid/elevation/mask/subgrid and write to ``template_dir``.

    Forcing-independent, so it runs once; ``add_forcing`` reopens from disk.
    """
    template_dir = Path(template_dir)
    dom = _domain.active()

    if dom.frozen:
        raise RuntimeError(
            f"domain '{dom.name}' is FROZEN and cannot be built. It is registered so "
            "archived runs can be staged and scored, not so they can be reproduced — its "
            "build-time geography is deliberately not carried in the registry (see "
            "domain.py and ARCHIVE.md)."
        )
    # Acquisition-only rectangle / a region GeoJSON stale against its vertex CSV.
    # (Its docstring always said build_static calls it; until 2026-09-27 nothing did.)
    _domain.assert_buildable(dom)

    template_dir.mkdir(parents=True, exist_ok=True)

    # Reproducibility short-circuit: the quadtree grid+subgrid build is
    # environment-sensitive — two builds of identical code/config can differ by ~18 cells,
    # which shifts CSI ~0.04. If a frozen static mesh is provided, copy it verbatim so
    # every run shares ONE identical grid. Freeze once with scripts/freeze_mesh.py.
    #
    # ⚠️ THIS RETURNS EARLY. A roughness or elevation change therefore produces a silent
    # NO-OP template — the copy has the old subgrid. Any bed or roughness edit needs a
    # SUBGRID REBUILD on the frozen mesh (scripts/rebuild_subgrid.py), not a run through
    # here. A MASK change is the opposite: no subgrid rebuild, but the fingerprint moves.
    if base.frozen_mesh is not None:
        frozen = Path(base.frozen_mesh)
        if not (frozen / "sfincs.inp").exists():
            raise FileNotFoundError(
                f"BaseConfig.frozen_mesh={frozen} has no sfincs.inp — "
                f"build it first with scripts/freeze_mesh.py"
            )
        print(f"[build_static] reusing frozen mesh from {frozen} (no rebuild)")
        shutil.copytree(frozen, template_dir, dirs_exist_ok=True)
        return

    if base.refinement is None:
        raise ValueError(
            f"domain '{dom.name}' declares no refinement polygons and no frozen mesh. A "
            "refinement recipe is not portable between domains — a level gate written for "
            "one basin will refine another basin's open water to its finest level. Write "
            "one for this domain and size it with scripts/probe_mesh_size.py FIRST."
        )
    if dom.building and dom.elevation_list is None:
        # `None` falls back to config.DEFAULT_ELEVATION_LIST — the ARCHIVED v1 NJ stack,
        # which serves a new domain NoData or the wrong tiers. v3 declared its own
        # before it built; so must every new domain.
        raise ValueError(
            f"domain '{dom.name}' is building but declares no `elevation_list`; the "
            "fallback is the archived v1 stack. Declare the domain's own bed tiers."
        )

    log.initialize_logging()
    log.set_log_level(log_level=30)  # warnings + errors only (quiet build)
    log.to_file(template_dir / "hydromt_sfincs.log", append=False)

    sf = SfincsModel(
        data_libs=base.data_libs, root=str(template_dir), mode="w+", write_gis=True
    )

    # 2. Quadtree grid --------------------------------------------------------
    refinement_gdf = gpd.read_file(base.refinement)
    # The FRAME may cover more than the active region (Domain.frame_regions: nj3r's
    # offshore wave band); the mask below is clipped to base.region alone.
    frame_region = frame_region_file(base.region, dom.frame_regions, template_dir)
    create_quadtree_frame(
        sf,
        region={"geom": str(frame_region)},
        res=base.base_res,
        rotated=base.rotated,
        crs=base.crs,
        refinement_polygons=refinement_gdf,
        # ⚠️ Refinement GATING only (zmin/zmax per polygon) — see
        # Domain.gate_elevation_list. The bed itself is `base.elevation()` below.
        elevation_list=base.gate_elevation(),
        pad_cells=dom.frame_pad_cells,
    )

    # 3. Elevation ------------------------------------------------------------
    # Face z from the coarse list where the domain declares one (v3) — see
    # Domain.coarse_elevation_list. The subgrid below always uses the native tiers.
    sf.quadtree_elevation.create(
        elevation_list=base.coarse_elevation(), buffer_cells=0, nrmax=2000
    )

    # 4-5. Active mask + boundary cells --------------------------------------
    apply_mask_and_boundary(base, sf)

    # 6. Observation points (validation gauges only) --------------------------
    # From the domain registry. Names must stay stable: every his-based metric matches its
    # station by substring on this name, and premier.obs_points_ok asserts the coordinates
    # against this same registry.
    gauges = dom.obs_gauges
    val_gauges = gpd.GeoDataFrame(
        {"name": [g.name for g in gauges]},
        geometry=[Point(g.lon, g.lat) for g in gauges],
        crs="EPSG:4326",
    )
    print(
        f"[obs] {len(gauges)} observation points: {', '.join(g.name for g in gauges)}"
    )
    n_crest = sum(g.survives_crest for g in gauges)
    print(f"[obs] {n_crest} of them survive the storm crest")
    if gauges:
        sf.observation_points.create(locations=val_gauges, merge=False)
    else:
        # A `building` domain may not have its gauges declared yet (v3 on 2026-08-24:
        # the probe needs the mesh first). hydromt raises NoDataException on an empty
        # set, which read as a build failure. Warn, never gate — but a SEALED domain
        # with no gauges has nothing to score, and that is what the freeze asserts.
        print(
            "[obs] ⚠️ no obs_gauges declared on this domain — no his output points. "
            "Declare them before freezing."
        )

    # 7. Roughness + subgrid (memory/CPU peak) --------------------------------
    if skip_subgrid:
        # Domain-geometry dry run: everything the invariants need (grid, elevation, mask,
        # boundaries) is already built, and the subgrid is by far the most expensive step.
        # Use it to PROVE a region/elevation change is right BEFORE paying for a full
        # rebuild (scripts/validate_domain.py did this for v1; retired 2026-10-15, in git history).
        print(
            "[build_static] skip_subgrid=True — stopping after mask/boundary (no subgrid)"
        )
        fx, fy = _face_xy(sf)
        np.savez(
            template_dir / "domain_dryrun.npz",
            x=fx,
            y=fy,
            z=sf.quadtree_grid.data["z"].values,
            mask=sf.quadtree_grid.data["mask"].values,
            level=sf.quadtree_grid.data["level"].values,
        )
        del sf
        gc.collect()
        return

    if mesh_only:
        # The MESH freeze of a domain whose subgrid tables come from elsewhere (nj3r,
        # 2026-12-20: one table set per bed date from nj_sfincs/subgrid_compose.py):
        # grid + face z + mask + obs + sfincs.inp, no roughness, no subgrid.
        print("[build_static] mesh_only=True — writing grid/mask/obs, no subgrid")
        sf.write()
        del sf
        gc.collect()
        return

    for src in list(sf.data_catalog.sources):
        s = sf.data_catalog.get_source(src)
        if hasattr(s, "_data"):
            s._data = None
    gc.collect()

    roughness_list = [
        {"lulc": base.roughness_lulc, "reclass_table": str(base.reclass_table)}
    ]
    sf.quadtree_roughness.create(roughness_list=roughness_list, nrmax=200)
    sf.quadtree_subgrid.create(
        elevation_list=base.elevation(),
        roughness_list=roughness_list,
        nr_subgrid_pixels=base.nr_subgrid_pixels,
        nrmax=2000,  # DO NOT lower — smaller explodes the block loop
        write_dep_tif=True,  # per-level subgrid DEMs (flood-map downscale)
        write_man_tif=True,
    )

    # 8. Write ----------------------------------------------------------------
    sf.write()
    del sf
    gc.collect()


def check_waterlevel_support(sf: SfincsModel, expect: int | None = None) -> int:
    """Assert hydromt selected the number of water-level support points we expect.

    Which gauges force the open boundary is decided by BUFFERING the region, so it is a
    property of the DOMAIN, not of the forcing file. `noaa_sandy_nj.nc` holds three
    gauges; pushing a domain 0.45 deg south dropped one of them from 150.7 km to 99.1 km
    — inside a 100 km buffer by 0.9 km. Nothing downstream notices: the run completes, the
    boundary is smooth, and the arm is simply no longer the 2-node construction everything
    was measured against.

    Inserting a support point is not a cosmetic change. It cost one retired arm +0.18 m of
    HWM bias, and the failure mode is silent by nature, so this is checked rather than
    remembered. Returns the count.

    ``expect`` overrides the domain's count FOR ONE ARM ONLY
    (``Experiment.n_waterlevel_support``). ⚠️ It exists so such an arm must DECLARE its
    count where a reader sees it next to the description. Do NOT instead relax
    ``Domain.n_waterlevel_support``: that is the invariant protecting every other arm on
    the domain, and loosening it would let an unintended node slip into all of them.
    """
    want = expect if expect is not None else _domain.active().n_waterlevel_support
    data = getattr(sf.water_level, "data", None)
    if data is None or "bzs" not in data:
        raise RuntimeError(
            "water_level.create wrote no 'bzs' forcing "
            f"(water_level.data = {data!r}). Refusing to continue: the support-point "
            "count is exactly the thing that must not change silently between domains."
        )
    da = data["bzs"]
    dims = [d for d in da.dims if d != "time"]
    got = int(np.prod([da.sizes[d] for d in dims])) if dims else 1
    where = ""
    for cx, cy in (("x", "y"), ("lon", "lat")):
        if cx in data.coords and cy in data.coords:
            xs = np.atleast_1d(data[cx].values)
            ys = np.atleast_1d(data[cy].values)
            # A 112- or 400-point NACCS boundary would print a screenful; the count and
            # the extremes are what a build log needs.
            if xs.size <= 8:
                where = "  " + ", ".join(f"({a:.1f},{b:.1f})" for a, b in zip(xs, ys))
            else:
                where = f"  x {xs.min():.0f}..{xs.max():.0f}  y {ys.min():.0f}..{ys.max():.0f}"
            break
    print(f"[bnd] {got} water-level support point(s){where}")
    if want is not None and got != want:
        raise RuntimeError(
            f"water-level boundary has {got} support points, expected {want} for "
            f"domain '{_domain.active().name}'.{where}\n"
            "  hydromt selects gauges by buffering the region, so extending the "
            "domain can pull an extra gauge in (or drop one) with no other symptom.\n"
            "  If this is INTENDED, change Domain.waterlevel_buffer and "
            "Domain.n_waterlevel_support together in nj_sfincs/domain.py and "
            "re-baseline — an inserted node is a forcing change, not a free one.\n"
            "  If instead ONE ARM deliberately forces from a different number of "
            "nodes, set Experiment.n_waterlevel_support on that arm — do NOT relax "
            "the domain value, which guards every other arm."
        )
    return got


def boundary_arm_support_points(cell_x, cell_y, cell_arm, pt_x, pt_y, arm: str):
    """Support points that force the ``mask==2`` cells of ONE boundary arm, by the ENGINE's rule.

    SFINCS forces each water-level boundary cell from its TWO nearest support points
    (``sfincs_boundaries.f90``: ``ind1/ind2_bnd_gbp``, plain Euclidean distance in the
    model CRS), so "the arm's points" = every point that is first or second nearest to a
    cell of that arm. Refuses (``SystemExit``) when the arm has no cells, or when one of
    those points also forces a cell of another arm: an offset on it would leak into that
    arm, and the experiment would no longer be the one its name says.

    ``cell_arm`` holds each cell's arm name (``""`` for none). Returns sorted indices.
    """
    cell_x, cell_y = np.asarray(cell_x, float), np.asarray(cell_y, float)
    cell_arm = np.asarray(cell_arm, object)
    pt_x, pt_y = np.asarray(pt_x, float), np.asarray(pt_y, float)
    if pt_x.size < 2:
        raise SystemExit("boundary arm offset: needs >= 2 support points")
    d = np.hypot(cell_x[:, None] - pt_x[None, :], cell_y[:, None] - pt_y[None, :])
    two = np.argsort(d, axis=1, kind="stable")[:, :2]
    on = cell_arm == arm
    if not on.any():
        raise SystemExit(f"boundary arm offset: arm '{arm}' has no water-level cells")
    mine = np.unique(two[on])
    others = np.unique(two[~on])
    shared = np.intersect1d(mine, others)
    if shared.size:
        users = sorted(
            {str(a) for a in cell_arm[~on][np.isin(two[~on], shared).any(1)]}
        )
        raise SystemExit(
            f"boundary arm offset: support point(s) {shared.tolist()} force '{arm}' AND "
            f"{users}: an offset would leak across arms"
        )
    return mine


def apply_boundary_arm_offsets(sf: SfincsModel, offsets) -> list[dict]:
    """``Experiment.boundary_arm_offsets``: add a constant (m, whole series) to the support
    points that force each named arm, IN MEMORY on the staged copy (written by
    ``finalize``'s ``sf.write()``). Points are chosen by the engine's two-nearest rule on
    the arm's own ``mask==2`` cells (:func:`boundary_arm_support_points`). Returns one
    record per arm for :func:`record_boundary_arm_offsets`."""
    if not offsets:
        return []
    wl = sf.water_level.data
    if wl is None or "bzs" not in wl:
        raise SystemExit(
            "boundary_arm_offsets set but the staged model carries no water level"
        )
    wl.load()
    da = wl["bzs"]
    pdim = [d for d in da.dims if d != "time"]
    if len(pdim) != 1:
        raise SystemExit(f"boundary_arm_offsets: unexpected bzs dims {da.dims}")
    pdim = pdim[0]
    if "geometry" in wl.coords:  # hydromt GeoDataset (the staged in-memory form)
        crs = getattr(getattr(wl, "vector", None), "crs", None)
        mcrs = getattr(sf, "crs", None)
        if crs is not None and mcrs is not None and not crs.equals(mcrs):
            raise SystemExit(
                f"boundary_arm_offsets: support points in {crs}, model in {mcrs}"
            )
        geom = np.atleast_1d(wl["geometry"].values)
        px, py = shapely.get_x(geom), shapely.get_y(geom)
    elif "x" in wl.coords and "y" in wl.coords:
        px, py = np.atleast_1d(wl["x"].values), np.atleast_1d(wl["y"].values)
    else:
        raise SystemExit(
            f"boundary_arm_offsets: support points carry no geometry / x / y ({list(wl.coords)})"
        )
    arms = {
        a.name: a for a in _domain.active().boundary_arms if a.btype == "waterlevel"
    }
    mask = np.asarray(sf.quadtree_grid.data["mask"].values)
    fx, fy = _face_xy(sf)
    b = np.flatnonzero(mask == 2)
    cx, cy = fx[b], fy[b]
    cell_arm = np.full(b.size, "", object)
    for a in arms.values():
        cell_arm[a.contains(cx, cy)] = a.name
    names = [n for n, _ in offsets]
    if len(set(names)) != len(names):
        raise SystemExit(f"boundary_arm_offsets: an arm is named twice ({names})")
    records = []
    add = np.zeros(px.size)
    for name, off in offsets:
        if name not in arms:
            raise SystemExit(
                f"boundary_arm_offsets: '{name}' is not a water-level arm of domain "
                f"'{_domain.active().name}' ({sorted(arms)})"
            )
        pts = boundary_arm_support_points(cx, cy, cell_arm, px, py, name)
        add[pts] += float(off)
        before = float(da.isel({pdim: pts}).mean())
        records.append(
            {
                "arm": name,
                "offset_m": float(off),
                "cells": int((cell_arm == name).sum()),
                "points": [int(p) for p in pts],
                "points_xy": [
                    [round(float(px[p]), 1), round(float(py[p]), 1)] for p in pts
                ],
                "mean_before_m": round(before, 4),
            }
        )
    wl["bzs"] = da + xr.DataArray(add, dims=(pdim,), coords={pdim: da[pdim]})
    for r in records:
        r["mean_after_m"] = round(float(wl["bzs"].isel({pdim: r["points"]}).mean()), 4)
        print(
            f"[bnd] arm '{r['arm']}' {r['offset_m']:+.3f} m on support point(s) {r['points']} "
            f"({r['cells']} cells; mean {r['mean_before_m']:+.3f} -> {r['mean_after_m']:+.3f})",
            flush=True,
        )
    return records


def record_boundary_arm_offsets(model_dir: Path, records: list[dict]) -> None:
    """Sidecar ``boundary_arm_offsets.json`` + one ``provenance.txt`` line (after finalize)."""
    if not records:
        return
    import json

    model_dir = Path(model_dir)
    (model_dir / "boundary_arm_offsets.json").write_text(
        json.dumps(records, indent=1) + "\n"
    )
    line = "boundary_arm_offsets = " + "; ".join(
        f"{r['arm']} {r['offset_m']:+.3f} m on pts {r['points']}" for r in records
    )
    prov = model_dir / "provenance.txt"
    text = prov.read_text() if prov.exists() else ""
    prov.unlink(missing_ok=True)
    prov.write_text(
        text + ("" if text.endswith("\n") or not text else "\n") + line + "\n"
    )


#: Sidecar ``apply_cold_start`` writes into the staged dir.
COLD_START_META = "cold_start.json"


def apply_cold_start(model_dir: Path, cs) -> dict:
    """``Experiment.cold_start`` (``spin-*`` arms, 2026-11-23): start the staged run cold at ``cs.tstart``.

    Rewrites ``tstart`` and ``dtmaxout`` in the WRITTEN ``sfincs.inp`` and nothing else: ``tref`` / ``tstop`` and every
    forcing file stay, so the engine reads the same series from a later instant (as a restart resume does); the start
    stays the template's (``zsini`` / ``inifile``; ``tspinup`` ramps the boundary from ``zsini`` after the NEW
    ``tstart``). Refuses a ``tstart`` outside ``[tref, tstop)``, a ``dtmaxout`` that does not divide the restart
    cadence (the stitch keeps whole zsmax blocks), an inp that resumes from a restart file, and an inp without
    ``tspinup``. Writes ``cold_start.json`` + one ``provenance.txt`` line. Call after every other writer.
    """
    import json
    from datetime import datetime

    model_dir = Path(model_dir)
    inp = model_dir / "sfincs.inp"
    keys = _inp_keys(inp)
    fmt = "%Y%m%d %H%M%S"

    def _t(s: str) -> datetime:
        return datetime.strptime(" ".join(s.split()), fmt)

    for k in ("tref", "tstart", "tstop", "tspinup"):
        if k not in keys:
            raise SystemExit(f"cold_start: {inp} has no {k}")
    if "rstfile" in keys:
        raise SystemExit(
            f"cold_start: {inp} resumes from {keys['rstfile']} — not a cold start"
        )
    tref, t0_old, tstop, t0 = (
        _t(keys["tref"]),
        _t(keys["tstart"]),
        _t(keys["tstop"]),
        _t(cs.tstart),
    )
    if not (tref <= t0 < tstop):
        raise SystemExit(
            f"cold_start: tstart {t0} outside [tref {tref}, tstop {tstop})"
        )
    if cs.dtmaxout <= 0 or RESTART_DT_S % cs.dtmaxout:
        raise SystemExit(
            f"cold_start: dtmaxout {cs.dtmaxout} must divide the restart cadence {RESTART_DT_S}"
        )
    set_inp_keys(
        inp, {"tstart": t0.strftime(fmt), "dtmaxout": f"{float(cs.dtmaxout):.1f}"}
    )
    rec = {
        "tref": tref.strftime(fmt),
        "tstart_template": t0_old.strftime(fmt),
        "tstart": t0.strftime(fmt),
        "tstop": tstop.strftime(fmt),
        "hours_after_tref": (t0 - tref).total_seconds() / 3600.0,
        "run_hours": (tstop - t0).total_seconds() / 3600.0,
        "dtmaxout": float(cs.dtmaxout),
        "tspinup": keys["tspinup"],
        "zsini": keys.get("zsini"),
        "inifile": keys.get("inifile"),
    }
    (model_dir / COLD_START_META).write_text(json.dumps(rec, indent=1) + "\n")
    line = (
        f"cold_start = tstart {rec['tstart']} (template {rec['tstart_template']}; tref {rec['tref']}, "
        f"tstop {rec['tstop']}), dtmaxout {rec['dtmaxout']:.0f} s, tspinup {rec['tspinup']}, "
        f"inifile {rec['inifile']}, zsini {rec['zsini']}"
    )
    prov = model_dir / "provenance.txt"
    text = prov.read_text() if prov.exists() else ""
    prov.unlink(missing_ok=True)
    prov.write_text(
        text + ("" if text.endswith("\n") or not text else "\n") + line + "\n"
    )
    print(f"[cold_start] {line}", flush=True)
    return rec


#: Restart-file cadence AND zsmax block length (s). One lattice: the stitch keeps whole
#: zsmax blocks only, so ``dtmaxout`` must divide ``dtrstout`` (nj_sfincs/restart.py).
#: 🔴 Set on EVERY staged arm by :func:`restore_diagnostics`, not only at template
#: build: a sealed template built before 2026-09-10 has neither key, and staging copies
#: its sfincs.inp — the F.4 arm went out unprotected on 2026-09-12 for exactly that reason.
RESTART_DT_S = 21600.0


def add_forcing(base: BaseConfig, sf: SfincsModel) -> None:
    """Window + physics flags and every compound forcing (no waves)."""
    sf.config.update(
        {
            "tref": base.tref,
            "tstart": base.tstart,
            "tstop": base.tstop,
            "tspinup": 3600.0,
            "coriolis": 1,
            "latitude": base.latitude,
            "advection": 1,
            "dtmapout": 3600.0,  # map output every hour
            # zsmax blocks and restart files on ONE 6 h lattice: a preempted solve resumes
            # from its newest restart file (nj_sfincs/restart.py, 2026-09-10) and the
            # stitch keeps whole zsmax blocks only — dtmaxout must divide dtrstout.
            # validate takes max over `timemax`, so 12 blocks score like the old 3.
            "dtmaxout": RESTART_DT_S,
            "dtrstout": RESTART_DT_S,
            "dthisout": 600.0,  # his output every 10 min
        }
    )

    sf.water_level.create(
        geodataset=base.waterlevel_geodataset,
        buffer=base.waterlevel_buffer,
        merge=False,
    )
    check_waterlevel_support(sf)
    sf.wind.create(wind="era5_nj")
    sf.pressure.create(press="era5_nj")
    _dom = _domain.active()
    sf.precipitation.create(
        precip=_dom.precip_dataset, cumulative_input=True, aggregate=False
    )
    sf.discharge_points.create(geodataset=base.discharge_geodataset, merge=False)
    _snap_sources_to_active_faces(sf)
    sf.quadtree_infiltration.create_cn(
        cn=_dom.cn_dataset, antecedent_moisture=None, nrmax=2000
    )


def _snap_sources_to_active_faces(sf: SfincsModel, max_move_m: float = 300.0) -> None:
    """Move every discharge source that hydromt put on an INACTIVE face to the nearest
    active one.

    🔴 hydromt snaps a source to the nearest face by distance alone. A source on a
    mask==0 face is not a warning in SFINCS — it is a SIGSEGV on the first time step
    (2026-08-26: all three v3 arms; the Raritan source, 24 m from the cut, landed on an
    inactive face that on v1.5's slightly different mesh had been active; the initial
    map was written and the solver died with an empty log). Every source is checked
    and a move is printed with its distance; a move over ``max_move_m`` raises, because
    a source that far from open water is a domain question, not a snap.
    """
    from scipy.spatial import cKDTree

    dp = sf.discharge_points
    if dp.nr_points == 0:
        print("[src] no discharge sources")
        return
    ds = dp.data
    gdf = ds.vector.to_gdf()
    fc = sf.quadtree_grid.data.grid.face_coordinates
    mask = sf.quadtree_grid.data["mask"].values
    active = mask > 0
    t_all = cKDTree(fc)
    t_act = cKDTree(fc[active])
    xy = np.c_[gdf.geometry.x.values, gdf.geometry.y.values]
    d0, i0 = t_all.query(xy)
    moved = []
    for k, on in enumerate(i0):
        if active[on]:
            continue
        d1, j = t_act.query(xy[k])
        nx, ny = fc[active][j]
        moved.append(k)
        print(
            f"[src] ⚠️ source {k} ({gdf.index[k]}) sits on an INACTIVE face "
            f"(mask {mask[on]}, {d0[k]:.0f} m away) — moved {d1:.0f} m to the nearest "
            f"active face ({nx:.0f}, {ny:.0f})"
        )
        if d1 > max_move_m:
            raise RuntimeError(
                f"discharge source {k} is {d1:.0f} m from the nearest ACTIVE face "
                f"(limit {max_move_m:.0f}). That is not a snap — the source is outside "
                "the wet domain; fix the domain or the source coordinate."
            )
        gdf.loc[gdf.index[k], "geometry"] = Point(nx, ny)
    if not moved:
        print(f"[src] {len(gdf)} discharge sources, all on active faces")
        return
    # hydromt names the variable `dis` (the catalog's `discharge` is renamed on read)
    var = [v for v in ds.data_vars if "time" in ds[v].dims][0]
    df = ds[var].to_pandas()
    if df.shape[1] != len(gdf):
        df = df.T
    dp.set(df=df, gdf=gdf, merge=False)
    # re-check what hydromt actually holds now
    g2 = dp.data.vector.to_gdf()
    _, i2 = t_all.query(np.c_[g2.geometry.x.values, g2.geometry.y.values])
    if not active[i2].all():
        raise RuntimeError(
            "a discharge source is STILL on an inactive face after snapping"
        )
    print(
        f"[src] {len(moved)} of {len(gdf)} sources moved; all {len(g2)} now on active faces"
    )


def _point_wave_bnd(wcfg: WaveConfig, base: BaseConfig, sf: SfincsModel, pts):
    """Per-support-point wave forcing from an unstructured (time, node) point file.

    Returns ``(t, hs, tp, wd, ds)`` where every array except ``t`` is shaped
    ``(ntime, npoints)`` — one column per SnapWave support point, taken from that point's
    NEAREST source node.

    Two things here are load-bearing and neither is obvious:

    **The clock is referenced to ``base.tref``, not to the file's first timestamp.** The
    ERA5 path computes ``t - t[0]`` and gets away with it only because its file happens to
    start exactly at tref. A source padded earlier — CORA is built with a day of lead-in so
    interpolation never extrapolates at an endpoint — would silently shift the entire wave
    forcing by that pad. A 24 h offset on a storm whose peak is the whole point would not
    announce itself; it would just score badly.

    **Nearest-node lookup is checked, not trusted.** The distance to each chosen node and
    its source depth are printed and asserted, because a lookup that quietly lands on an
    estuarine or dry node produces a plausible-looking boundary file.
    """
    import pyproj

    path = Path(wcfg.wave_point_dataset)
    if not path.is_absolute():
        path = ROOT / path
    if not path.exists():
        raise FileNotFoundError(
            f"wave_point_dataset {path} not found — build it with "
            "scripts/build_cora_waves.py"
        )
    ds = xr.open_dataset(path)

    # Source nodes are lon/lat; support points are in the model's projected CRS.
    epsg = _domain.active().epsg
    tf = pyproj.Transformer.from_crs(epsg, 4326, always_xy=True)
    plon, plat = tf.transform(pts[:, 0], pts[:, 1])

    slon = np.asarray(ds["lon"].values, float)
    slat = np.asarray(ds["lat"].values, float)
    sdep = np.asarray(ds["depth"].values, float) if "depth" in ds else None

    idx, dist = [], []
    for lo, la in zip(plon, plat):
        # Local-scale planar distance is plenty at <1 km and avoids a geodesic call per
        # node; cos(lat) keeps the longitude degree honest.
        d = np.hypot((slon - lo) * np.cos(np.deg2rad(la)), slat - la) * 111_000.0
        j = int(np.argmin(d))
        idx.append(j)
        dist.append(d[j])
    idx = np.asarray(idx)
    dist = np.asarray(dist)

    print(
        f"[waves] point forcing from {path.name}: {ds.sizes['node']} source nodes, "
        f"{len(idx)} support points"
    )
    for k, (lo, la, j, dk) in enumerate(zip(plon, plat, idx, dist)):
        dep = f"{sdep[j]:6.1f} m" if sdep is not None else "   n/a"
        print(
            f"[waves]   pt {k}: lon {lo:8.4f} lat {la:7.4f} -> node {j:6d} "
            f"({dk / 1000:5.2f} km, source depth {dep})"
        )
    if dist.max() > 5_000.0:
        raise RuntimeError(
            f"nearest source node is {dist.max() / 1000:.1f} km from a support point "
            "(limit 5 km). The wave file does not cover this boundary; extend the "
            "search box in scripts/build_cora_waves.py rather than accepting it."
        )

    # Clip to the run window. Starting at tref keeps every emitted time >= 0, and the pad
    # before tref exists only so the source brackets the window.
    times = pd.to_datetime(ds["time"].values)
    keep = times >= pd.Timestamp(base.tref)
    if not keep.any():
        raise RuntimeError(f"{path.name} has no samples at/after tref {base.tref}")
    times = times[keep]
    t = (times - pd.Timestamp(base.tref)).total_seconds().to_numpy(float)

    out = []
    for var in ("hs", "tp", "wd"):
        a = np.asarray(ds[var].values, float)[np.asarray(keep)][:, idx]
        if not np.isfinite(a).all():
            raise RuntimeError(
                f"non-finite {var} in the selected {path.name} nodes — the builder is "
                "supposed to drop those; do not write NaN into a SnapWave boundary."
            )
        out.append(a)
    hs, tp, wd = out
    dspread = np.full_like(hs, 30.0)

    print(
        f"[waves] window {times[0]} .. {times[-1]}  (t = {t[0]:.0f} .. {t[-1]:.0f} s "
        f"from tref {base.tref})"
    )
    print(
        "[waves] peak Hs per point: "
        + ", ".join(f"{v:.2f}" for v in hs.max(axis=0))
        + f"   alongshore spread {np.ptp(hs.max(axis=0)):.2f} m"
    )
    return t, hs, tp, wd, dspread


def _grid_wave_bnd(wcfg: WaveConfig, base: BaseConfig, pts, *, ds=None):
    """``_point_wave_bnd``'s twin for a REGULAR lon/lat grid (``wave_grid_dataset``).

    Same return ``(t, hs, tp, wd, ds)``, same clock (seconds from ``base.tref``, samples
    before tref dropped), same 30° spreading; the per-point values come from
    ``wave_grid.interp_points`` (bilinear over wet corners, IDW fallback, raise past
    30 km). ``ds`` lets a caller pass the canonical dataset instead of a path.
    """
    import pyproj

    from . import wave_grid

    if ds is None:
        path = Path(wcfg.wave_grid_dataset)
        if not path.is_absolute():
            path = ROOT / path
        if not path.exists():
            raise FileNotFoundError(
                f"wave_grid_dataset {path} not found — build it with "
                "`python -m nj_sfincs.wave_grid`"
            )
        ds = xr.open_dataset(path)
        name = path.name
    else:
        name = "<dataset>"
    ds = wave_grid.canonical(ds)

    tf = pyproj.Transformer.from_crs(_domain.active().epsg, 4326, always_xy=True)
    plon, plat = tf.transform(pts[:, 0], pts[:, 1])

    times = pd.to_datetime(ds["time"].values)
    keep = np.asarray(times >= pd.Timestamp(base.tref))
    if not keep.any():
        raise RuntimeError(f"{name} has no samples at/after tref {base.tref}")
    ds = ds.isel(time=np.flatnonzero(keep))
    times = times[keep]
    t = (times - pd.Timestamp(base.tref)).total_seconds().to_numpy(float)
    # COVERAGE (audit 11-23): SFINCS only warns past the ends of a wave series and holds
    # the first / last record, so a short forecast set or a missing forecast-hour file
    # would run with frozen or bridged waves. Refuse instead.
    if times[0] > pd.Timestamp(base.tref) or times[-1] < pd.Timestamp(base.tstop):
        raise RuntimeError(
            f"{name} covers {times[0]} .. {times[-1]}, not the run window "
            f"{base.tref} .. {base.tstop}"
        )
    if len(t) > 2:
        dt = np.diff(t)
        if dt.max() > 1.5 * np.median(dt):
            k = int(np.argmax(dt))
            raise RuntimeError(
                f"{name} has a {dt[k] / 3600:.1f} h gap after {times[k]} (median step "
                f"{np.median(dt) / 3600:.1f} h): a forecast hour is missing"
            )

    out, wts = wave_grid.interp_points(ds, plon, plat)
    counts = pd.Series([w.method for w in wts]).value_counts().to_dict()
    print(
        f"[waves] grid forcing from {name}: {ds.sizes['lat']} x {ds.sizes['lon']} "
        f"cells, {len(wts)} support points {counts}; farthest cell used "
        f"{max(w.dist_m for w in wts) / 1000:.1f} km"
    )
    for k, (lo, la, w) in enumerate(zip(plon, plat, wts)):
        print(
            f"[waves]   pt {k}: lon {lo:8.4f} lat {la:7.4f} -> {w.method:8s} "
            f"{len(w.w)} cells, farthest {w.dist_m / 1000:5.2f} km"
        )
    for v in wave_grid.VARS:
        if not np.isfinite(out[v]).all():
            raise RuntimeError(f"non-finite {v} interpolated from {name}")
    hs, tp, wd = out["hs"], out["tp"], out["wd"]
    print(
        f"[waves] window {times[0]} .. {times[-1]}  (t = {t[0]:.0f} .. {t[-1]:.0f} s "
        f"from tref {base.tref})"
    )
    print(
        "[waves] peak Hs per point: "
        + ", ".join(f"{v:.2f}" for v in hs.max(axis=0))
        + f"   alongshore spread {np.ptp(hs.max(axis=0)):.2f} m"
    )
    return t, hs, tp, wd, np.full_like(hs, 30.0)


def add_waves(wcfg: WaveConfig, base: BaseConfig, sf: SfincsModel) -> dict:
    """The SnapWave block. Returns the ASCII boundary arrays.

    Adds the tuned physics params when ``wcfg.tune_physics`` and the ocean-side wavemaker
    when ``wcfg.wavemaker`` (both no-ops otherwise).
    """
    if wcfg.snapwave_domain is not None:
        # GRID-ALIGNED STEPPED BOUNDARY (STATUS 2026-09-08). SnapWave zeroes every cell
        # that touches >= 2 wave-boundary cells, and an isobath boundary on an
        # axis-aligned quadtree is a staircase of exactly those inner corners (43 % of
        # the ring on v3's south coast; shelf hm0 inside 15-60 % of imposed). So the
        # SnapWave domain is the SFINCS domain PLUS the submerged band out to a boundary
        # drawn along quadtree rows/columns — see nj_sfincs/snapwave_domain.py. The
        # SFINCS mask is untouched; only snapwave_mask (outside the fingerprint) moves.
        # Instantiate the variable the way the coupled path does, then overwrite it.
        sf.quadtree_snapwave_mask.create_active(
            zmin=base.mask_zmin, copy_sfincsmask=False
        )
        _g = sf.quadtree_grid.data
        # v4: the band starts at the DRAWN line (not only below mask_zmin) and waves run
        # on a declared footprint of the SFINCS domain; both None on v1–v3.
        _fx, _fy = _face_xy(sf)
        _sea, _footprint = snapwave_domain.domain_cell_sets(
            _domain.active(), sf.crs, _fx, _fy, _g["z"].values
        )
        _band_zmin = base.mask_zmin
        if wcfg.snapwave_domain == snapwave_domain.RULE:
            # nj3r on: the band is Domain.snapwave_band (the sea side of the line, bed no
            # deeper than ~35 m) and nothing else; its stepped edge is computed here.
            _dom = _domain.active()
            _sea = snapwave_domain.band_faces(
                _dom, sf.crs, _fx, _fy, _g["z"].values
            ) & (_g["mask"].values == 0)
            _band_zmin = -np.inf
            steps = snapwave_domain.steps_from_band(
                _g["n"].values,
                _g["m"].values,
                _g["level"].values,
                _sea,
                strip_rows=max(1, round(_dom.snapwave_strip_m / base.base_res)),
            )
            # The band places the edge; waves run on all the open sea inside it.
            _sea = snapwave_domain.sea_inside_staircase(
                _g["n"].values,
                _g["m"].values,
                _g["level"].values,
                _g["z"].values,
                _g["mask"].values,
                steps,
                _sea,
                _g.grid.face_face_connectivity,
            )
            print(f"[waves] rule staircase: {steps.steps} m_west {steps.m_west}")
        else:
            steps = _domain.SNAPWAVE_STEPS[wcfg.snapwave_domain]
        _swm_new, _info = snapwave_domain.build_snapwave_mask(
            _g["n"].values,
            _g["m"].values,
            _g["level"].values,
            _g["z"].values,
            _g["mask"].values,
            steps,
            _band_zmin,
            sea=_sea,
            footprint=_footprint,
        )
        if _info["n_sfincs_outside_band"]:
            raise RuntimeError(
                f"snapwave_domain {steps.name}: {_info['n_sfincs_outside_band']} "
                "SFINCS-active cells lie seaward of the band limit — the water-level and "
                "wave boundaries would not be decoupled. Move that step's column east."
            )
        sf.quadtree_grid.data["snapwave_mask"] = _g["snapwave_mask"].copy(
            data=_swm_new.astype(_g["mask"].values.dtype)
        )
        print(
            f"[waves] snapwave_domain {steps.name}: band {_info['n_band']:,} cells, "
            f"active {_info['n_active']:,} ({_info['n_sfincs_without_waves']:,} SFINCS "
            f"faces outside the wave footprint), boundary {_info['n_boundary']:,} at "
            f"{_info['boundary_z_max']:.1f}..{_info['boundary_z_min']:.1f} m; "
            f"{_info['n_edge_too_shallow']} edge cells left unforced (shallower than "
            f"{snapwave_domain.BND_ZMAX} m)"
        )
    elif wcfg.decouple_snapwave:
        # DECOUPLED: the wave solver gets its own, DEEPER domain. The SFINCS mask (and
        # with it the water-level boundary) is left untouched, so tide/surge forcing stays
        # at the coast while waves are imposed out on the shelf.
        sf.quadtree_snapwave_mask.create_active(
            zmin=wcfg.snapwave_mask_zmin, copy_sfincsmask=False
        )
        # ...but `zmin` alone is NOT the seaward extension we want. create_active rebuilds
        # from scratch and admits EVERY cell above the threshold inside the region, so
        # -30 m also sweeps in inland HIGH GROUND (measured once: 10,431 cells up to
        # +106 m) that the SFINCS mask excludes by its own criteria. Those are
        # SnapWave-active but SFINCS-INACTIVE and dry — precisely the runaway geometry (a
        # wave cell where SFINCS computes no zs). So take the union actually meant:
        # everything the coupled config had, PLUS only the genuinely submerged band down
        # to snapwave_mask_zmin.
        _sm = sf.quadtree_grid.data["mask"].values
        _zz = sf.quadtree_grid.data["z"].values
        _sea = _zz <= base.mask_zmin
        _dom = _domain.active()
        if _dom.waterlevel_line is not None:
            # SFINCS stops at the drawn line, not the isobath, so the band starts there
            # too — else a strip seaward of the line and shallower than mask_zmin is in
            # neither solver.
            _fx, _fy = _face_xy(sf)
            _sea |= inactive_polygon_faces(_dom, sf.crs, _fx, _fy)[
                "sea_of_waterlevel_line"
            ] & (_zz < 0)
        _band = (
            (sf.quadtree_grid.data["snapwave_mask"].values > 0)
            & (_sm == 0)
            & np.isfinite(_zz)
            & _sea
        )
        # Interior is uniformly active (1); create_boundary below promotes the seaward rim
        # to 2. Copying the SFINCS codes verbatim would import mask==2/3 (the
        # water-level/outflow boundary at the COAST) as wave-boundary cells, which is the
        # coupling this arm exists to remove.
        sf.quadtree_grid.data["snapwave_mask"] = sf.quadtree_grid.data[
            "snapwave_mask"
        ].copy(data=np.where((_sm > 0) | _band, 1, 0).astype(_sm.dtype))
        # Wave boundary = the new SEAWARD edge, not the inherited SFINCS mask==2.
        # btype="waves" is snapwave's own vocabulary ("waterlevel" is SFINCS-only and
        # raises here). create_boundary picks cells on the ACTIVE-DOMAIN EDGE that also
        # satisfy zmax, so this ring is the seaward rim only.
        sf.quadtree_snapwave_mask.create_boundary(
            btype="waves", zmax=wcfg.snapwave_mask_zmin + SNAPWAVE_BND_RING
        )
    else:
        # COUPLED: the wave solver shares the SFINCS mesh. Overwrite the fresh
        # snapwave_mask with the SFINCS mask so waves + hydrodynamics use one mesh.
        sf.quadtree_snapwave_mask.create_active(zmin=base.mask_zmin)
        sf.quadtree_grid.data["snapwave_mask"] = sf.quadtree_grid.data[
            "snapwave_mask"
        ].copy(data=sf.quadtree_grid.data["mask"].values.copy())

    # Incident-wave boundary = the OPEN-ATLANTIC edge only. Demote every snapwave boundary
    # cell north of the open-coast limit back to active interior, so incident waves don't
    # run away into an enclosed corner (the ~1e13 blow-up).
    _swm = sf.quadtree_grid.data["snapwave_mask"].values.copy()
    _swfy = sf.quadtree_grid.data.grid.face_coordinates[:, 1]
    _demote = (_swm == 2) & (_swfy >= _open_coast_max_y(wcfg))
    _swm[_demote] = 1
    # …and, when the arm names them, every boundary cell outside the named FORCED arms
    # (WaveConfig.wave_boundary_arms): a coupled mask copies mask==2 onto the harbour
    # cross-sections too, and those must not receive Atlantic swell.
    _in_wave_arms = _wave_arm_cells(wcfg, sf)
    if _in_wave_arms is not None:
        _off = (_swm == 2) & ~_in_wave_arms
        _swm[_off] = 1
        print(
            f"[waves] wave_boundary_arms {list(wcfg.wave_boundary_arms)}: "
            f"{int((_swm == 2).sum()):,} wave-boundary cells kept, "
            f"{int(_off.sum()):,} demoted outside them"
        )
    sf.quadtree_grid.data["snapwave_mask"] = sf.quadtree_grid.data[
        "snapwave_mask"
    ].copy(data=_swm)

    # Support points = the DEEP (z<-5), open-Atlantic (y<limit) stretch of the boundary,
    # binned by northing, easternmost (seaward) cell per bin. Decoupled: read the SNAPWAVE
    # boundary (out on the shelf). Coupled: the SFINCS mask==2 boundary.
    N = wcfg.wave_n_support
    _fc = sf.quadtree_grid.data.grid.face_coordinates
    _z = sf.quadtree_grid.data["z"].values
    _bnd_src = (
        "snapwave_mask" if (wcfg.decouple_snapwave or wcfg.snapwave_domain) else "mask"
    )
    _atl = (
        (sf.quadtree_grid.data[_bnd_src].values == 2)
        & np.isfinite(_z)
        & (_z < -5.0)
        & (_fc[:, 1] < _open_coast_max_y(wcfg))
    )
    if _in_wave_arms is not None:
        _atl &= _in_wave_arms
    _bxy = _fc[_atl]
    if not len(_bxy):
        raise RuntimeError(
            "no open-coast wave-boundary cells found (deep, below open_coast_max_y). "
            "Check Domain.open_coast_max_y against this domain's geometry — on a domain "
            "whose ocean arm wraps around a spit it is what separates the open Atlantic "
            "edge from the enclosed corner."
        )
    if wcfg.snapwave_domain is not None:
        # Sample ALONG the stepped line, not by northing bins: a northing bin sees an
        # E-W step (and the whole bottom edge) as one point at its east end, and SFINCS
        # distance-weights support points onto boundary cells, so a 46 km bottom edge
        # would be forced from one corner.
        _poly = snapwave_domain.boundary_polyline(steps, _grid_attrs(sf))
        snapwave_pts = snapwave_domain.support_points(_poly, _bxy, N)
    else:
        _ybins = np.linspace(_bxy[:, 1].min(), _bxy[:, 1].max(), N + 1)
        snapwave_pts = np.array(
            [
                grp[np.argmax(grp[:, 0])]
                for k in range(N)
                for grp in [
                    _bxy[(_bxy[:, 1] >= _ybins[k]) & (_bxy[:, 1] <= _ybins[k + 1])]
                ]
                if len(grp)
            ]
        )
    print(f"[waves] {len(snapwave_pts)} wave support points on the {_bnd_src} boundary")

    if wcfg.wave_point_dataset is not None and wcfg.wave_grid_dataset is not None:
        raise ValueError("set wave_point_dataset OR wave_grid_dataset, not both")
    if wcfg.wave_point_dataset is not None:
        snapwave_t, snapwave_hs, snapwave_tp, snapwave_wd, snapwave_ds = (
            _point_wave_bnd(wcfg, base, sf, snapwave_pts)
        )
    elif wcfg.wave_grid_dataset is not None:
        snapwave_t, snapwave_hs, snapwave_tp, snapwave_wd, snapwave_ds = _grid_wave_bnd(
            wcfg, base, snapwave_pts
        )
    else:
        # Uniform alongshore forcing from the nearest valid ERA5 wave node.
        # ⚠️ This path CANNOT express alongshore structure and is inadmissible at the
        # boundary depth — see WaveConfig.wave_point_dataset. Kept for reproducing an
        # ERA5 diagnostic, not for a candidate arm.
        _ew = sf.data_catalog.get_rasterdataset(wcfg.wave_geodataset)
        _node = _ew.sel(
            x=wcfg.wave_era5_node[0], y=wcfg.wave_era5_node[1], method="nearest"
        )
        snapwave_t = (_node["time"].values - _node["time"].values[0]) / np.timedelta64(
            1, "s"
        )
        snapwave_hs = _node["hs"].values
        snapwave_tp = _node["tp"].values
        snapwave_wd = _node["wd"].values
        snapwave_ds = np.full_like(snapwave_hs, 30.0)  # ERA5 has no spreading; 30 deg

    # Optional ocean-side wavemaker (native hydromt call; writes sfincs.wvm).
    if wcfg.wavemaker:
        sf.wave_makers.create(str(wcfg.wavemaker_line), merge=False)

    cfg = {
        "snapwave": 1,
        "snapwave_igwaves": int(wcfg.wave_igwaves),
        "snapwave_wind": int(wcfg.wave_wind),
        "snapwave_sector": wcfg.sector(),
        "dtwave": wcfg.dtwave,
        "storewavdir": 1,
    }
    if wcfg.tune_physics:
        cfg.update(
            {
                "snapwave_alpha": wcfg.snapwave_alpha,
                "snapwave_gamma": wcfg.snapwave_gamma,
                "snapwave_hmin": wcfg.snapwave_hmin,
                "snapwave_dtheta": wcfg.snapwave_dtheta,
                "snapwave_fw": wcfg.snapwave_fw,
                "snapwave_niter": wcfg.snapwave_niter,
                "storefw": wcfg.storefw,
            }
        )
    cfg.update(engine_wave_keys(wcfg))
    sf.config.update(cfg)

    return {
        "pts": snapwave_pts,
        "t": snapwave_t,
        "hs": snapwave_hs,
        "tp": snapwave_tp,
        "wd": snapwave_wd,
        "ds": snapwave_ds,
    }


def engine_wave_keys(wcfg: WaveConfig) -> dict:
    """Our patched engine's SnapWave keys (the ``…-miche-2`` build), only those an arm SETS.

    Empty for every arm that sets neither, so their staged inps are unchanged (2026-12-21).
    """
    out = {}
    if wcfg.snapwave_nj_fluxform:
        out["snapwave_nj_fluxform"] = int(wcfg.snapwave_nj_fluxform)
    if wcfg.snapwave_gammax is not None:
        out["snapwave_gammax"] = float(wcfg.snapwave_gammax)
    return out


def set_inp_keys(inp: Path, kv: dict) -> None:
    """Set/overwrite ``key = value`` lines in a sfincs.inp, appending any that are absent."""
    lines = Path(inp).read_text().splitlines()
    have = {ln.split("=")[0].strip() for ln in lines if "=" in ln}
    out = [
        f"{ln.split('=')[0].strip():<20} = {kv[ln.split('=')[0].strip()]}"
        if "=" in ln and ln.split("=")[0].strip() in kv
        else ln
        for ln in lines
    ]
    out += [f"{k:<20} = {v}" for k, v in kv.items() if k not in have]
    Path(inp).write_text("\n".join(out) + "\n")


def flux_crosssections_file() -> Path:
    """The cross-section file staging copies to ``sfincs.crs``: the active domain's
    ``flux_crosssections``, or the shared ``data/flux_crosssections.crs`` when no domain is
    set (the default every domain but nj2 carries)."""
    if os.environ.get("NJ_DOMAIN"):
        return Path(_domain.active().flux_crosssections)
    return ROOT / "data" / "flux_crosssections.crs"


def restore_diagnostics(model_dir: Path) -> None:
    """Re-enable the flux/mass-budget diagnostics that ``sf.write()`` drops.

    hydromt's writer knows nothing about ``crsfile`` (cross-sections) or ``storevel``, so a
    freshly staged experiment silently comes back with no cross-sections and
    ``storevel = 0`` — i.e. no mass budget, and an inp that differs from the reference's
    for reasons that have nothing to do with the experiment.

    ⭐ ON THIS DOMAIN THE CROSS-SECTIONS ARE NOT A DIAGNOSTIC, THEY ARE THE RESULT. SFINCS
    writes ``crosssection_discharge`` every 10 min, so observation lines just inside the
    Narrows and Arthur Kill arms give Q(t) through each cut — and the Narrows carries the
    Upper Bay + Hudson tidal prism, which is comparable against published values. That is
    what makes the relocated boundary auditable rather than merely asserted. Losing
    ``crsfile`` here loses the headline measurement.

    Call this after :func:`finalize` on every staging path.

    The file is the active domain's ``Domain.flux_crosssections`` (2026-11-14: nj2 adds its
    cut / Narrows / KvK sections); every other domain's is the shared
    ``data/flux_crosssections.crs``, as before. With no ``NJ_DOMAIN`` (unit tests) the
    shared file.
    """
    model_dir = Path(model_dir)
    crs_src = flux_crosssections_file()
    kv = {
        "storevel": "1",
        # Preemption survival on every arm, whatever the template's vintage (see
        # RESTART_DT_S). An Experiment cannot opt out: a 40 h solve on `main` without a
        # restart file is the 2026-09-10 failure shape.
        "dtmaxout": f"{RESTART_DT_S:.1f}",
        "dtrstout": f"{RESTART_DT_S:.1f}",
    }
    if crs_src.exists():
        shutil.copy2(crs_src, model_dir / "sfincs.crs")
        kv["crsfile"] = "sfincs.crs"
    else:  # never point crsfile at a file the solver cannot open
        print(f"[warn] {crs_src} missing — staging without cross-sections")
    set_inp_keys(model_dir / "sfincs.inp", kv)


def _read_weir(model_dir: Path) -> bytes | None:
    f = Path(model_dir) / "sfincs.weir"
    return f.read_bytes() if f.is_file() else None


def read_weir_from(src: Path | str) -> bytes:
    """The bytes of an arm's weir file (``Experiment.weir_from``), checked for SFINCS's
    polyline layout: a name line, then ``<n> 4``, then n rows of x y crest Cd. Refuses
    anything else, so a wrong path cannot stage an empty or malformed structure set."""
    src = Path(src)
    if not src.is_file():
        raise SystemExit(f"weir_from {src}: no such file")
    lines = [ln.split() for ln in src.read_text().splitlines() if ln.strip()]
    i = 0
    while i < len(lines):
        try:
            n, ncol = int(lines[i + 1][0]), int(lines[i + 1][1])
            rows = lines[i + 2 : i + 2 + n]
            [float(v) for r in rows for v in r]
        except (IndexError, ValueError):
            raise SystemExit(
                f"weir_from {src}: not a SFINCS weir file near line {i + 1}"
            )
        if ncol != 4 or len(rows) != n or any(len(r) != 4 for r in rows):
            raise SystemExit(
                f"weir_from {src}: polyline {lines[i][0]} is not n rows of 4"
            )
        i += 2 + n
    if i == 0:
        raise SystemExit(f"weir_from {src}: empty")
    return src.read_bytes()


def restore_weir(model_dir: Path, data: bytes | None) -> bool:
    """Put back the ``sfincs.weir`` bytes read before ``sf.write()``.

    🔴 (2026-10-07) hydromt re-emits the weir file through float32 at one decimal: crests
    move by up to 5 cm (the Overpeck dam 1.74 → 1.70 m on every point) and northings by up
    to 0.5 m. Every staged arm since v3 carried the rounded file; v4_refreeze's staged check
    (`cmp` against `data/structures_v4/sfincs.weir`) caught it. Written as a NEW inode
    (temp + ``os.replace``) so a dedupe-shared file is never written through. Returns
    True when the file was rewritten.
    """
    if data is None:
        return False
    f = Path(model_dir) / "sfincs.weir"
    if f.is_file() and f.read_bytes() == data:
        return False
    tmp = f.with_name(".sfincs.weir.restore")
    tmp.write_bytes(data)
    os.replace(tmp, f)
    return True


def _ensure_weirfile_key(text: str, model_dir: Path) -> str:
    """Re-add ``weirfile = sfincs.weir`` when the staged file exists but the key dropped.

    hydromt's writer only emits keys it models, so the structure line staged in the
    template (FINDINGS §38) silently disappears from ``sfincs.inp`` on every re-write —
    the latitude failure shape. A dir with no ``sfincs.weir`` is left untouched, so
    domains without structures never gain a dangling key.
    """
    if not (Path(model_dir) / "sfincs.weir").is_file() or "\nweirfile" in text:
        return text
    anchor = "obsfile              = sfincs.obs"
    line = "weirfile             = sfincs.weir"
    if anchor in text:
        return text.replace(anchor, f"{anchor}\n{line}")
    return text.rstrip("\n") + f"\n{line}\n"  # anchor gone — append, never no-op


#: The drnfile structure types an arm may stage: 1 pump, 2 culvert, 3 check valve (one parameter each,
#: sfincs_discharges.f90 read_discharges). 4 / 5 (controlled gates) are refused, see ``Experiment.drn_from``.
DRN_TYPES = {1: "pump", 2: "culvert", 3: "check_valve"}
DRN_FILE = "sfincs.drn"


def read_drn_from(
    src: Path | str,
) -> list[tuple[float, float, float, float, int, float]]:
    """Parse and check an arm's drainage-structure file (``Experiment.drn_from``).

    Every line must be ``x_in y_in x_out y_out type par1`` with type in ``DRN_TYPES`` and par1 > 0 (the
    engine counts EVERY line as a structure, so a comment or blank line is a read error there: refused here).
    The intake (first pair) and outfall must differ. Refuses anything else, so a wrong path cannot stage an
    empty or malformed structure set.
    """
    src = Path(src)
    if not src.is_absolute():
        src = ROOT / src
    if not src.is_file():
        raise SystemExit(f"drn_from {src}: no such file")
    lines = src.read_text().split("\n")
    if lines and lines[-1] == "":
        lines = lines[:-1]  # the final newline
    rows = []
    for i, ln in enumerate(lines):
        f = ln.split()
        try:
            xi, yi, xo, yo = (float(v) for v in f[:4])
            typ, par = int(f[4]), float(f[5])
        except (IndexError, ValueError):
            raise SystemExit(
                f"drn_from {src}: line {i + 1} is not 'x_in y_in x_out y_out type par1': {ln!r}"
            )
        if typ not in DRN_TYPES:
            raise SystemExit(
                f"drn_from {src}: line {i + 1} type {typ} not in {sorted(DRN_TYPES)} (types 4 / 5 refused)"
            )
        if len(f) != 6 or not par > 0 or (xi, yi) == (xo, yo):
            raise SystemExit(
                f"drn_from {src}: line {i + 1}: need exactly 6 fields, par1 > 0, intake != outfall"
            )
        rows.append((xi, yi, xo, yo, typ, par))
    if not rows:
        raise SystemExit(f"drn_from {src}: empty")
    return rows


def apply_drainage(model_dir: Path, src: Path | str) -> dict:
    """``Experiment.drn_from``: put an arm's drainage structures into a staged dir.

    The file lands as ``sfincs.drn``, a NEW inode (temp + ``os.replace``, never written through a hard link,
    CLAUDE.md §5), byte for byte; ``drnfile`` (and ``storeqdrain = 1``, the engine default, so the his file
    carries ``drainage_discharge``) go on the WRITTEN inp, so call it after ``finalize`` / ``restore_diagnostics``;
    one line with the md5, count and types is appended to ``provenance.txt``. Refuses a dir that already carries a
    ``drnfile`` key or an ``sfincs.drn`` (the template has none; a second set would silently replace it).

    ⚠️ The engine snaps each point to the quadtree cell that CONTAINS it (float32) and only warns ("no matching
    active grid cell") when one lands outside the active mesh — the structure is then skipped. After staging,
    the run's ``sfincs.log`` must say "(<n> drainage points found)" and must NOT carry that warning
    (``provenance.drainage_label`` reads both).
    """
    import hashlib

    model_dir = Path(model_dir)
    src = Path(src)
    if not src.is_absolute():
        src = ROOT / src
    rows = read_drn_from(src)
    inp = model_dir / "sfincs.inp"
    have = _inp_keys(inp)
    if have.get("drnfile", "").strip() or (model_dir / DRN_FILE).exists():
        raise SystemExit(
            f"{model_dir.name} already has a drainage file; refusing to add a second set"
        )
    data = src.read_bytes()
    tmp = model_dir / f".{DRN_FILE}.tmp"
    tmp.write_bytes(data)
    os.replace(tmp, model_dir / DRN_FILE)
    set_inp_keys(inp, {"drnfile": DRN_FILE, "storeqdrain": "1"})
    md5 = hashlib.md5(data).hexdigest()
    types = sorted({DRN_TYPES[r[4]] for r in rows})
    line = f"drn_from = {src} :: {DRN_FILE} md5 {md5} :: {len(rows)} structures ({', '.join(types)})"
    prov = model_dir / "provenance.txt"
    text = prov.read_text() if prov.exists() else ""
    prov.unlink(missing_ok=True)
    prov.write_text(
        text + ("" if text.endswith("\n") or not text else "\n") + line + "\n"
    )
    print(f"[drainage] {line}", flush=True)
    return {"md5": md5, "n": len(rows), "types": types}


#: S [inch] at or above this is CN <= ~1: hydromt's clip of the shipped table's water CN 0.
_SCS_WATER_TRAP_IN = 900.0


def _infiltration_keys(
    text: str, model_dir: Path, on: bool, cnb_effective: float | None = None
) -> str:
    """Patch the infiltration keys of a written ``sfincs.inp`` (``finalize`` step b).

    Always strips hydromt's keys: its quadtree ``create_cn`` sets
    ``infiltration_file = infiltration.nc`` but writes ``scs`` into the qtrfile, so the
    key names a file that never exists. With ``on`` it then points SFINCS at the qtrfile
    (``cna`` reads ``scs`` in inches and converts), and forces ``storecumprcp = 1``.

    🔴 Two silent traps this closes (SFINCS v2.3.3 source, 2026-09-28):
    (1) ``cna`` accumulates ``cumprcp`` / ``cuminf`` ONLY when ``storecumprcp = 1``;
    with 0, cumulative rain stays 0, never exceeds Ia, and EVERY drop infiltrates — a
    rain-OFF model that runs clean. (2) A CN raster with water CN 0 gives S = 990 in, so
    rain on the bays / rivers vanishes: refused here if any ACTIVE face carries it.
    """
    drop = (
        "infiltration_file",
        "infiltration_type",
        "scsfile",
        "smaxfile",
        "sefffile",
        "ksfile",
    )
    if on:
        drop += ("storecumprcp",)
    lines = [ln for ln in text.splitlines() if not ln.strip().startswith(drop)]
    if not on:
        return "\n".join(lines) + "\n"

    qtr = next(
        (
            ln.split("=", 1)[1].strip()
            for ln in lines
            if ln.strip().startswith("qtrfile")
        ),
        None,
    )
    if qtr is None:
        raise SystemExit(
            "infiltration ON but sfincs.inp has no qtrfile (not quadtree?)"
        )
    with xr.open_dataset(Path(model_dir) / qtr) as ds:
        if "scs" not in ds:
            raise SystemExit(f"infiltration ON but {qtr} carries no 'scs' (create_cn?)")
        scs = ds["scs"].values
        msk = ds["mask"].values if "mask" in ds else None
    active = (msk > 0) if msk is not None else np.ones(scs.shape, bool)
    n_trap = int((active & (scs >= _SCS_WATER_TRAP_IN)).sum())
    if n_trap:
        raise SystemExit(
            f"infiltration ON but {n_trap:,} active faces have S >= "
            f"{_SCS_WATER_TRAP_IN:.0f} in (CN ~1): rain there would vanish. Rebuild the CN "
            "raster with water = CN 100 (scripts/build_cn_nj.py)."
        )
    if cnb_effective is not None:
        return _cnb_keys(lines, model_dir, qtr, float(cnb_effective))
    s_act = scs[active]
    print(
        f"[infiltration] cna ON from {qtr}:scs, storecumprcp = 1; active S [in] "
        f"p10/50/90 {np.percentile(s_act, [10, 50, 90]).round(2).tolist()}, "
        f"S = 0 (CN 100) on {np.mean(s_act == 0):.0%}",
        flush=True,
    )
    lines += [
        f"{'infiltration_file':<21}= {qtr}",
        f"{'infiltration_type':<21}= cna",
        f"{'storecumprcp':<21}= 1",
    ]
    return "\n".join(lines) + "\n"


def _cnb_keys(lines: list[str], model_dir: Path, qtr: str, effective: float) -> str:
    """``cnb`` from its own small netCDF (``nj_sfincs.infiltration.CNB_NC``); the qtrfile
    keeps ``scs`` but no key points at it. ``storecumprcp = 1`` keeps the cumulative maps
    the scorer reads."""
    from nj_sfincs import infiltration as _inf
    from nj_sfincs.provenance import catalog_uri

    from .config import DATA

    dom = _domain.active()
    if not dom.ksat_dataset:
        raise SystemExit(f"cnb arm on {dom.name}: Domain.ksat_dataset is not set")
    uri = catalog_uri(dom.ksat_dataset)
    if not uri:
        raise SystemExit(f"cnb: catalog has no {dom.ksat_dataset!r}")
    meta = _inf.write_cnb_inputs(model_dir, effective, DATA / uri, dom.epsg, qtr)
    print(
        f"[infiltration] cnb ON, effective {effective:g} (smax x "
        f"{meta['smax_factor']:g}); seff [m] p10/50/90 {meta['seff_m_p10_50_90']}, "
        f"ks [mm/h] {meta['ks_mm_h_p10_50_90']}, ks missing on "
        f"{meta['ks_missing_on_land']:.0%} of infiltrating points",
        flush=True,
    )
    lines = lines + _inf.cnb_keys() + [f"{'storecumprcp':<21}= 1"]
    return "\n".join(lines) + "\n"


def break_hardlinks(model_dir: Path, names=None) -> list[str]:
    """Give every hard-linked file at the top of ``model_dir`` its own inode.

    ``sf.write()`` rewrites ``sfincs_subgrid.nc`` (and the rest) IN PLACE, so a file
    ``swap_subgrid`` or a dedupe hard-linked is written THROUGH to every other run that
    shares it — on 2026-09-30 one staging rewrote the premier's subgrid table and 15 other
    links (same bytes that time, only the netCDF version stamp moved; STATUS 10-01).
    A copy, not an unlink: files the writer does not re-emit must survive.
    ``dedupe_experiment_inputs`` re-links identical bytes afterwards.

    ``names``: only these file names (a writer that touches a few small files need not
    copy the GB-sized tables).
    """
    broken = []
    keep = None if names is None else set(names)
    for f in sorted(Path(model_dir).iterdir()):
        if keep is not None and f.name not in keep:
            continue
        if f.is_symlink() or not f.is_file() or f.stat().st_nlink < 2:
            continue
        tmp = f.with_name(f".{f.name}.private")
        shutil.copy2(f, tmp)
        os.replace(tmp, f)
        broken.append(f.name)
    return broken


#: Sidecar ``append_extra_discharge`` writes beside the staged discharge file.
EXTRA_DISCHARGE_META = "extra_discharge.json"


def _inp_keys(inp: Path) -> dict:
    out = {}
    for ln in Path(inp).read_text().splitlines():
        if "=" in ln:
            k, v = ln.split("=", 1)
            out[k.strip()] = v.strip()
    return out


#: The five file keys of the engine's wavemaker TIME-SERIES mode (sfincs_input.f90 / sfincs_wavemaker.f90).
WAVEMAKER_SETUP_FILE_KEYS = ("wvmfile", "wfpfile", "whifile", "wtifile", "wstfile")


def apply_wavemaker_setup(model_dir: Path, src: Path | str) -> dict:
    """``Experiment.wavemaker_setup_from``: copy a wavemaker time-series set into a staged WAVES-OFF dir.

    ``src/keys.json`` maps ``sfincs.inp`` keys to values; the five ``WAVEMAKER_SETUP_FILE_KEYS`` must be there and
    name files in ``src``; any other key (``wmfred``, ``wmtfilter``) is written as given. The files land as NEW
    inodes (never written through a hard link, CLAUDE.md §5), the keys go on the written inp (so call it after
    ``finalize``), and one line with the md5 of every file is appended to ``provenance.txt``.

    Refuses: a waves-ON dir (with a ``wfpfile`` the engine drives EVERY wavemaker line from the files, so the
    SnapWave-fed coastal wavemaker would be taken over too); a dir that already carries a ``wvmfile``; a set with a
    file missing. ⚠️ The engine's default ``wmfred`` 0.99 makes a line across a tidal inlet a CHOKE (toy
    2026-11-09: range 0.82, +40 min); ``wmfred`` 1.0 passes the tide (0.985-0.998, +5-10 min) —
    logs/capemay_tests_2026-11-09/toy/.
    """
    import hashlib
    import json

    model_dir, src = Path(model_dir), Path(src)
    if not src.is_absolute():
        src = ROOT / src
    inp = model_dir / "sfincs.inp"
    have = _inp_keys(inp)
    if have.get("snapwave", "0").strip() not in ("0", ""):
        raise SystemExit(
            f"wavemaker_setup_from on a waves-ON dir ({model_dir.name}: snapwave = {have['snapwave']}): the "
            "time-series wavemaker would also take over the SnapWave-fed coastal wavemaker; waves-off arms only"
        )
    if have.get("wvmfile", "").strip():
        raise SystemExit(
            f"{model_dir.name} already has wvmfile = {have['wvmfile']}; refusing to add a second set"
        )
    kv = json.loads((src / "keys.json").read_text())
    missing = [k for k in WAVEMAKER_SETUP_FILE_KEYS if k not in kv]
    if missing:
        raise SystemExit(f"{src}/keys.json lacks {missing}")
    md5 = {}
    for k in WAVEMAKER_SETUP_FILE_KEYS:
        f = src / str(kv[k])
        if not f.is_file():
            raise SystemExit(f"wavemaker_setup_from: {f} (for {k}) not found")
        dst = model_dir / f.name
        dst.unlink(missing_ok=True)
        shutil.copyfile(f, dst)
        md5[f.name] = hashlib.md5(dst.read_bytes()).hexdigest()
    set_inp_keys(inp, {k: str(v) for k, v in kv.items()})
    line = (
        f"wavemaker_setup_from = {src} :: "
        + ", ".join(f"{n} md5 {m}" for n, m in md5.items())
        + " :: keys "
        + ", ".join(f"{k}={v}" for k, v in kv.items())
    )
    prov = model_dir / "provenance.txt"
    text = prov.read_text() if prov.exists() else ""
    prov.unlink(missing_ok=True)
    prov.write_text(
        text + ("" if text.endswith("\n") or not text else "\n") + line + "\n"
    )
    print(f"[wavemaker-setup] {line}", flush=True)
    return {"files": md5, "keys": kv}


def append_extra_discharge(model_dir: Path, src: Path | str) -> dict:
    """APPEND point sources to the staged ``netsrcdisfile`` (``Experiment.extra_discharge``).

    Why not the catalog: ``discharge_geodataset`` is a DOMAIN field and reaches a run only
    through the template (staging copies it, CLAUDE.md §5) — and on a domain without
    ``wall_sources_geodataset`` its points also build the inflow walls, i.e. the MASK and the
    fingerprint. An arm-level source therefore goes in AFTER ``sf.write()``, on the staged
    file only: the mesh, mask, subgrid and template are untouched, so ``assert_sealed_domain``
    still passes and the arm differs from its twin by these sources alone.

    ``src``: a GeoDataset NetCDF in the catalog's discharge format — ``discharge(time,
    index)`` in m3/s with ``lon`` / ``lat`` (EPSG:4326) or ``x`` / ``y`` (model CRS) on
    ``index``, optional ``name``. Refused when a point's nearest face is INACTIVE (a source
    on a mask==0 face is a SIGSEGV, not a warning — ``_snap_sources_to_active_faces``) or
    the series does not cover ``tstart``..``tstop``. Both sets are put on the UNION of the
    two time axes by linear interpolation, which is exactly what SFINCS does between file
    times, so the template's own sources see no change. Written to a temp file and renamed
    (a fresh inode: a hard-linked staged file is never written through). Returns the
    record also written to ``extra_discharge.json``.
    """
    import hashlib
    import json

    import pyproj
    from scipy.spatial import cKDTree

    model_dir, src = Path(model_dir), Path(src)
    kv = _inp_keys(model_dir / "sfincs.inp")
    if "netsrcdisfile" not in kv:
        raise SystemExit(
            "extra_discharge: the staged model has no netsrcdisfile (ASCII src/dis or no "
            "sources) — not supported; add the key to the template first"
        )
    target = model_dir / kv["netsrcdisfile"]
    tref, t0, t1 = (
        pd.to_datetime(kv[k], format="%Y%m%d %H%M%S")
        for k in ("tref", "tstart", "tstop")
    )
    epsg = int(kv.get("epsg", 32618))

    with xr.open_dataset(target) as d0:
        base = d0.load()
    with xr.open_dataset(src) as e0:
        ext = e0.load()
    idim = "index" if "index" in ext.dims else ext["discharge"].dims[-1]
    ext = ext.transpose("time", idim)
    if {"x", "y"} <= set(ext.coords) | set(ext.data_vars):
        ex, ey = ext["x"].values.astype(float), ext["y"].values.astype(float)
    else:
        tr = pyproj.Transformer.from_crs(4326, epsg, always_xy=True)
        ex, ey = tr.transform(
            ext["lon"].values.astype(float), ext["lat"].values.astype(float)
        )
        ex, ey = np.asarray(ex, float), np.asarray(ey, float)
    names = (
        [str(n) for n in ext["name"].values]
        if "name" in ext.coords or "name" in ext
        else [f"extra_{k}" for k in range(ext.sizes[idim])]
    )
    et = pd.DatetimeIndex(ext["time"].values)
    if et.min() > t0 or et.max() < t1:
        raise SystemExit(
            f"extra_discharge {src.name}: series {et.min()}..{et.max()} does not cover the "
            f"run window {t0}..{t1}"
        )

    with xr.open_dataset(model_dir / "sfincs.nc") as g:
        fx, fy = g["mesh2d_face_x"].values, g["mesh2d_face_y"].values
        mask = g["mask"].values
    dist, face = cKDTree(np.c_[fx, fy]).query(np.c_[ex, ey])
    bad = [n for n, f in zip(names, face) if mask[f] <= 0]
    if bad:
        raise SystemExit(
            f"extra_discharge {src.name}: {bad} sit on an INACTIVE face (SIGSEGV on the "
            "first step) — move the point onto an active wet face"
        )

    bt = pd.DatetimeIndex(base["time"].values)
    allt = bt.union(et)
    bsec = (bt - tref).total_seconds().to_numpy()
    esec = (et - tref).total_seconds().to_numpy()
    asec = (allt - tref).total_seconds().to_numpy()
    bq = base["discharge"].transpose("time", "stations").values
    eq = ext["discharge"].values.astype(float)
    qb = np.stack([np.interp(asec, bsec, bq[:, k]) for k in range(bq.shape[1])], axis=1)
    qe = np.stack([np.interp(asec, esec, eq[:, k]) for k in range(eq.shape[1])], axis=1)
    nb, ne = qb.shape[1], qe.shape[1]

    def _coord(name, extra):
        v = base[name].values if name in base.coords or name in base else np.ones(nb)
        return ("stations", np.r_[v, extra])

    out = xr.Dataset(
        {"discharge": (("time", "stations"), np.c_[qb, qe])},
        coords={
            "time": allt.values,
            "stations": np.arange(nb + ne),
            "x": _coord("x", ex),
            "y": _coord("y", ey),
            "area_scale": _coord("area_scale", np.ones(ne)),
        },
        attrs=dict(base.attrs),
    )
    for v in ("x", "y", "area_scale", "discharge"):
        if v in base.variables:
            out[v].attrs = dict(base[v].attrs)
    if "spatial_ref" in base.variables:
        out["spatial_ref"] = base["spatial_ref"]
    out.attrs["extra_discharge"] = f"{src} -> stations {nb}..{nb + ne - 1}"
    tmp = target.with_name(f".{target.name}.extra")
    out.to_netcdf(
        tmp,
        encoding={
            "time": {
                "units": f"minutes since {tref:%Y-%m-%d %H:%M:%S}",
                "dtype": "float64",
            }
        },
    )
    os.replace(tmp, target)

    dsec = np.diff(esec)
    rec = {
        "source": str(src),
        "sha256": hashlib.sha256(src.read_bytes()).hexdigest(),
        "stations": list(range(nb, nb + ne)),
        "names": names,
        "x": [round(float(v), 1) for v in ex],
        "y": [round(float(v), 1) for v in ey],
        "face": [int(f) for f in face],
        "dist_to_face_centre_m": [round(float(v), 1) for v in dist],
        "peak_m3s": [round(float(eq[:, k].max()), 4) for k in range(ne)],
        "volume_m3": [
            round(float(np.sum(0.5 * (eq[1:, k] + eq[:-1, k]) * dsec)))
            for k in range(ne)
        ],
        "template_sources": nb,
    }
    (model_dir / EXTRA_DISCHARGE_META).write_text(json.dumps(rec, indent=1) + "\n")
    print(
        f"[src] + {ne} extra source(s) from {src.name} as stations {nb}..{nb + ne - 1}: "
        + ", ".join(
            f"{n} peak {p:.2f} m3/s, {v:,.0f} m3"
            for n, p, v in zip(names, rec["peak_m3s"], rec["volume_m3"])
        ),
        flush=True,
    )
    return rec


#: Sidecar ``replace_discharge_from`` writes into the staged dir.
DISCHARGE_FROM_META = "discharge_from.json"


def replace_discharge_from(model_dir: Path, src: Path | str) -> dict:
    """``Experiment.discharge_from``: copy an engine-format discharge file over the staged ``netsrcdisfile``.

    REFUSES (``SystemExit``, before anything is copied) unless the source carries the staged file's sources
    exactly (``stations``, ``x``, ``y`` array-equal: the inflow points, and so the inflow walls of the mask, cannot
    move), finite non-negative flows, and a time axis covering ``tstart`` .. ``tstop``. Copied to a temp name and
    ``os.replace``d: a fresh inode, never a write through a hard link (CLAUDE.md §5). Records md5, step, window,
    total-inflow peak and volume in ``discharge_from.json``.
    """
    import hashlib
    import json

    model_dir, src = Path(model_dir), Path(src)
    kv = _inp_keys(model_dir / "sfincs.inp")
    if "netsrcdisfile" not in kv:
        raise SystemExit("discharge_from: the staged model has no netsrcdisfile")
    t0, t1 = (
        pd.to_datetime(kv[k], format="%Y%m%d %H%M%S") for k in ("tstart", "tstop")
    )
    target = model_dir / kv["netsrcdisfile"]
    with xr.open_dataset(target) as a, xr.open_dataset(src) as b:
        for k in ("stations", "x", "y"):
            if k not in b or not np.array_equal(a[k].values, b[k].values):
                raise SystemExit(
                    f"discharge_from {src}: '{k}' differs from the staged {target.name}"
                )
        q = b["discharge"].values
        t = pd.DatetimeIndex(b["time"].values)
        if not (np.isfinite(q).all() and (q >= 0).all()):
            raise SystemExit(f"discharge_from {src}: non-finite or negative flow")
        if t[0] > t0 or t[-1] < t1:
            raise SystemExit(
                f"discharge_from {src}: series {t[0]}..{t[-1]} does not cover {t0}..{t1}"
            )
        tot = q.sum(axis=1)
        sec = (t - t[0]).total_seconds().values
        rec = {
            "source": str(src),
            "md5": hashlib.md5(src.read_bytes()).hexdigest(),
            "n_sources": int(q.shape[1]),
            "n_steps": int(q.shape[0]),
            "step_s": float(np.median(np.diff(sec))) if len(sec) > 1 else None,
            "window": [str(t[0]), str(t[-1])],
            "total_peak_m3s": float(tot.max()),
            "total_peak_time": str(t[int(tot.argmax())]),
            "total_volume_m3": float(np.trapezoid(tot, sec)),
            "replaced_md5": hashlib.md5(target.read_bytes()).hexdigest(),
        }
    tmp = model_dir / f".{target.name}.discharge_from"
    shutil.copyfile(src, tmp)
    os.replace(tmp, target)
    (model_dir / DISCHARGE_FROM_META).write_text(json.dumps(rec, indent=1) + "\n")
    print(
        f"[discharge] {target.name} replaced from {src.name}: {rec['n_steps']} steps x "
        f"{rec['n_sources']} sources, total peak {rec['total_peak_m3s']:.0f} m3/s at "
        f"{rec['total_peak_time']}",
        flush=True,
    )
    return rec


#: The pair ``Experiment.meteo_from`` replaces (rain stays the template's).
METEO_FROM_FILES = ("sfincs_netamuv.nc", "sfincs_netamp.nc")


def replace_meteo_from(model_dir: Path, src: Path | str) -> None:
    """Copy ``METEO_FROM_FILES`` from ``src`` over the staged dir's, then verify them.

    Checks the SOURCE's presence and corner marker first, so those refusals leave the
    staged files alone; the coverage check on this dir's active faces runs AFTER the copy
    (a refusal there still stops staging). Copies to a temp name and ``os.replace``s, so
    the target gets a fresh inode whatever was linked there before.
    """
    model_dir, src = Path(model_dir), Path(src)
    missing = [f for f in METEO_FROM_FILES if not (src / f).is_file()]
    if missing:
        raise SystemExit(f"meteo_from {src}: missing {missing}")
    for f in METEO_FROM_FILES:
        if not meteo_grid.file_state(src / f)["fixed"]:
            raise SystemExit(
                f"meteo_from {src / f}: no engine corner-convention marker "
                f"({meteo_grid.ORIGIN_ATTR}) — its coordinates would be read half a cell off"
            )
    for f in METEO_FROM_FILES:
        tmp = model_dir / f".{f}.meteo_from"
        shutil.copyfile(src / f, tmp)
        os.replace(tmp, model_dir / f)
    st = meteo_grid.fix_meteo_grid_origin(model_dir, check=True, files=METEO_FROM_FILES)
    if len(st) != len(METEO_FROM_FILES) or any(s["action"] != "already" for s in st):
        raise SystemExit(f"meteo_from {src}: staged copies lost the marker: {st}")
    out = meteo_grid.active_faces_outside_band(model_dir, METEO_FROM_FILES)
    bad = {f: n for f, (n, _) in out.items() if n}
    if bad:
        raise SystemExit(
            f"meteo_from {src}: active faces outside the meteo grid (engine zeroes them): "
            f"{bad}"
        )
    print(f"[meteo] wind + pressure replaced from {src}", flush=True)


def finalize(
    wcfg: WaveConfig,
    base: BaseConfig,
    sf: SfincsModel,
    model_dir: Path,
    sw: dict | None,
    rain: bool = True,
    wind_scale: float = 1.0,
    sea_level_offset_m: float | None = None,
    meteo_from: Path | str | None = None,
    infiltration: bool = True,
    cnb_effective: float | None = None,
    extra_discharge: Path | str | None = None,
    weir_from: Path | str | None = None,
    discharge_from: Path | str | None = None,
) -> None:
    """Release handles, write, patch sfincs.inp, write the SnapWave ASCII forcing.

    Called for EVERY experiment (waves or not). When ``wcfg.wavemaker`` the ``wvmfile``
    key + ``sfincs.wvm`` are preserved — do NOT strip them.

    ``rain=False`` (``Experiment.rain``) removes the precipitation forcing AFTER
    ``sf.write()``: the ``netamprfile`` key goes from ``sfincs.inp`` and the copied
    ``sfincs_netampr.nc`` is unlinked. Done on the written text, like the waves-off
    branch below, because the template every arm is copied from has rain ON — "not
    adding" rain would silently inherit it, exactly the shape of the snapwave bug.

    ``infiltration=False`` (``Experiment.infiltration``) keeps the rain but writes no
    infiltration keys, on a domain that otherwise has them (step b).

    ``extra_discharge`` (``Experiment.extra_discharge``) APPENDS point sources to the
    written ``netsrcdisfile`` (``append_extra_discharge``) — the template's sources and the
    mask stay as they are.
    """
    model_dir = Path(model_dir)
    if meteo_from is not None and wind_scale != 1.0:
        raise SystemExit(
            "meteo_from and wind_scale are exclusive: a scale applies to the template's "
            "ERA5 in memory, meteo_from replaces the files after the write"
        )

    # Materialize forcing in memory, drop xarray's open-file cache, so every handle closes
    # before write (avoids Errno 13 on /cache when re-writing a file this kernel still
    # holds open).
    for _c in (
        sf.water_level,
        sf.discharge_points,
        sf.wind,
        sf.pressure,
        sf.precipitation,
    ):
        try:
            if _c.data is not None:
                _c.data.load()
        except Exception:  # noqa: BLE001 — a component with no data is not an error here
            pass
    xr.backends.file_manager.FILE_CACHE.clear()
    gc.collect()

    # ``Experiment.wind_scale``: scale the 10 m wind IN MEMORY so the write below emits
    # the scaled ``sfincs_netamuv.nc`` (SnapWave's wind growth reads the same file).
    # Done here, on the staged copy, for the same reason rain-off is: the template every
    # arm copies carries ERA5 at 1.0, and "not scaling" would silently inherit it.
    if wind_scale != 1.0:
        wds = sf.wind.data
        if wds is None:
            raise SystemExit(
                "wind_scale set but the staged model carries no wind field"
            )
        for v in ("wind10_u", "wind10_v"):
            if v not in wds:
                raise SystemExit(
                    f"wind_scale: no '{v}' in the wind component ({list(wds)})"
                )
            wds[v] = wds[v] * float(wind_scale)
        print(
            f"[wind] scaled wind10_u/v by {wind_scale:.3f} on the staged copy",
            flush=True,
        )

    # ``Experiment.sea_level_offset_m``: add a constant to the boundary water level IN
    # MEMORY, on the staged copy, like wind_scale above. The matching start (a connected
    # bathtub at the offset, not zsini everywhere) is written after sf.write() below —
    # see nj_sfincs/sea_level.py for why.
    if sea_level_offset_m is not None:
        wl = sf.water_level.data
        if wl is None or "bzs" not in wl:
            raise SystemExit(
                "sea_level_offset_m set but the staged model carries no water level"
            )
        _before = float(wl["bzs"].mean())
        wl["bzs"] = wl["bzs"] + float(sea_level_offset_m)
        _slr_measured = float(wl["bzs"].mean()) - _before
        print(
            f"[slr] boundary water level + {sea_level_offset_m:.3f} m on the staged copy",
            flush=True,
        )

    broken = break_hardlinks(model_dir)
    if broken:
        print(f"[write] private copies before write: {', '.join(broken)}", flush=True)
    _meteo_marked = meteo_grid.marked_in_memory(sf)
    _weir_bytes = _read_weir(model_dir)
    if (
        weir_from is not None
    ):  # ``Experiment.weir_from``: the arm's weirs replace the template's
        _weir_bytes = read_weir_from(weir_from)
    sf.write()
    if restore_weir(model_dir, _weir_bytes):
        print("[weir] sfincs.weir restored byte for byte after the write", flush=True)

    # 🔴 (2026-10-06) the engine of record reads the first x / y of every gridded meteo
    # file as a cell CORNER; hydromt just wrote CENTRES, so every point would sample
    # wind / pressure / rain half a cell W and N of itself (12.5 km + 12.5 km on ERA5).
    # Rewrite the coordinates to the engine's convention. Idempotent: a file read back
    # from an already-fixed template keeps its marker through hydromt's round trip.
    _meteo = meteo_grid.fix_meteo_grid_origin(model_dir, expect_fixed=_meteo_marked)
    if _meteo:
        print(
            "[meteo] grid origin (engine corner convention): "
            + ", ".join(f"{s['file']} {s['action']}" for s in _meteo),
            flush=True,
        )

    # ``Experiment.meteo_from`` (wind-* arms, 2026-10-06): REPLACE wind + pressure with a
    # pre-built engine-ready pair, byte for byte, as NEW inodes (a hard-linked target must
    # never be written through — CLAUDE.md §5). Refused unless both files carry the corner
    # marker and the engine would zero no active face. Rain (netampr) is untouched.
    if meteo_from is not None:
        replace_meteo_from(model_dir, meteo_from)

    # ``Experiment.extra_discharge`` (2026-10-17, the Deal Lake overtopping arm): extra point
    # sources appended to the WRITTEN discharge file, after sf.write() so hydromt never
    # re-snaps or drops them; the template's ``discharge_geodataset`` (a domain field, and
    # mask-defining where it builds the inflow walls) is untouched.
    # ``Experiment.discharge_from`` (river-* arms, 2026-11-30): the whole flow series
    # replaced (same sources), before anything else touches the discharge file.
    if discharge_from is not None:
        if extra_discharge is not None:
            raise SystemExit(
                "discharge_from and extra_discharge are exclusive "
                "(one would rewrite the other's file)"
            )
        replace_discharge_from(model_dir, discharge_from)
    if extra_discharge is not None:
        append_extra_discharge(model_dir, extra_discharge)

    inp = model_dir / "sfincs.inp"
    text = inp.read_text()

    # (a) latitude — dropped on write, so Coriolis silently disables without it.
    if "\nlatitude" not in text:
        text = text.replace(
            "coriolis             = 1",
            f"coriolis             = 1\nlatitude             = {base.latitude}",
        )

    # (a2) weirfile — hydromt's writer does not carry keys it does not model, so the
    # structure line staged in the template (Keansburg protection, FINDINGS §38) would
    # silently drop on re-write, exactly like latitude above. The file rides along via
    # copytree; only the key needs repair. ⚠️ SFINCS logs a line only for ACCEPTED
    # structures — after any re-staging, check the log for "structure u/v points found"
    # (the obs-point silent-drop scar, generalised).
    text = _ensure_weirfile_key(text, model_dir)

    # (b) infiltration: strip hydromt's orphan keys (it names ``infiltration.nc`` but
    # writes ``scs`` into the qtrfile), then re-add them correctly on a domain that has
    # it ON. Rain-off arms get none — SFINCS infiltration only acts on rainfall — and
    # neither do ``infiltration=False`` arms (rain on, every drop runs off; v3's setup).
    text = _infiltration_keys(
        text,
        model_dir,
        on=_domain.active().infiltration and rain and infiltration,
        cnb_effective=cnb_effective,
    )

    # (b2) sea-level offset: start at the offset where the sea connects, dry elsewhere.
    if sea_level_offset_m is not None:
        info = sea_level.write_connected_ini(
            model_dir, float(sea_level_offset_m), boundary_offset_m=_slr_measured
        )
        text = sea_level.ini_keys(text, float(sea_level_offset_m))
        print(
            f"[slr] {sea_level.INI_FILE}: {info['wet_cells']:,} cells start at "
            f"{info['level']:+.3f} m; {info['disconnected_dry_cells']:,} cells below "
            "it are NOT connected to the sea and start dry",
            flush=True,
        )
        if "weir_uv_points" in info:
            print(
                f"[slr] weirs: {info['weir_uv_points']:,} u/v (engine rule), "
                f"{info['weir_uv_at_or_above_level']:,} crests at / above the level; "
                f"{info['cells_kept_dry_by_weirs']:,} cells kept dry by them",
                flush=True,
            )

    # (c) waves: ensure SnapWave keys + write the ASCII boundary forcing.
    if wcfg.use_waves:
        if not wcfg.wavemaker:
            text = (
                "\n".join(
                    ln
                    for ln in text.splitlines()
                    if not ln.strip().startswith("wvmfile")
                )
                + "\n"
            )
        sw_keys = {
            "snapwave": "1",
            "snapwave_igwaves": str(int(wcfg.wave_igwaves)),
            "snapwave_wind": str(int(wcfg.wave_wind)),
            "snapwave_sector": str(wcfg.sector()),
            "dtwave": str(wcfg.dtwave),
            "storewavdir": "1",
            "snapwave_bndfile": "snapwave.bnd",
            "snapwave_bhsfile": "snapwave.bhs",
            "snapwave_btpfile": "snapwave.btp",
            "snapwave_bwdfile": "snapwave.bwd",
            "snapwave_bdsfile": "snapwave.bds",
        }
        if wcfg.tune_physics:
            sw_keys.update(
                {
                    "snapwave_alpha": str(wcfg.snapwave_alpha),
                    "snapwave_gamma": str(wcfg.snapwave_gamma),
                    "snapwave_hmin": str(wcfg.snapwave_hmin),
                    "snapwave_dtheta": str(wcfg.snapwave_dtheta),
                    "snapwave_fw": str(wcfg.snapwave_fw),
                    "snapwave_niter": str(wcfg.snapwave_niter),
                    "storefw": str(wcfg.storefw),
                }
            )
        present = {ln.split("=")[0].strip() for ln in text.splitlines() if "=" in ln}
        for k, v in sw_keys.items():
            if k not in present:
                text += f"{k:<20} = {v}\n"

        # Remove stale files keyed to an old config (would crash the solver).
        for stale in ("snapwave.upw", "snapwave.nc"):
            (model_dir / stale).unlink(missing_ok=True)
        if not wcfg.wavemaker:
            (model_dir / "sfincs.wvm").unlink(missing_ok=True)

        pts = sw["pts"]
        np.savetxt(model_dir / "snapwave.bnd", pts, fmt="%.3f")
        for fn, series in [
            ("snapwave.bhs", sw["hs"]),
            ("snapwave.btp", sw["tp"]),
            ("snapwave.bwd", sw["wd"]),
            ("snapwave.bds", sw["ds"]),
        ]:
            arr = np.asarray(series)
            # 1-D => one series broadcast to every support point (the ERA5 path, whose
            # 31 km cell cannot resolve the boundary anyway). 2-D => already one column
            # PER POINT, so it must NOT be tiled — tiling a 2-D array here would silently
            # emit a garbage-shaped boundary file.
            if arr.ndim == 1:
                block = np.tile(arr[:, None], (1, len(pts)))
            elif arr.shape == (len(sw["t"]), len(pts)):
                block = arr
            else:
                raise ValueError(
                    f"{fn}: wave series has shape {arr.shape}, expected "
                    f"({len(sw['t'])},) or ({len(sw['t'])}, {len(pts)})"
                )
            np.savetxt(
                model_dir / fn,
                np.column_stack([sw["t"], block]),
                fmt=["%11.1f"] + ["%11.3f"] * len(pts),
            )
    else:
        # 🔴 WAVES OFF MUST BE WRITTEN, NOT MERELY NOT-WRITTEN.
        # `prepare_experiment` copies a template that has waves ON. Before this branch
        # existed, `use_waves=False` only meant "skip add_waves" — so the copied
        # `snapwave = 1` and the five snapwave.* ASCII files survived untouched and the arm
        # ran WITH SnapWave anyway. It is silent: the run completes, the numbers are
        # plausible, and the only tell is ~10x runtime. It got as far as four submitted
        # SLURM jobs whose "nowaves" arm would have written a waves-ON row under a
        # waves-OFF name.
        text = (
            "\n".join(
                ln
                for ln in text.splitlines()
                if not ln.strip().startswith(
                    ("snapwave", "dtwave", "storewavdir", "wvmfile")
                )
            )
            + "\n"
        )
        text += f"{'snapwave':<20} = 0\n"  # explicit, so an inp-diff is honest
        for stale in (
            "snapwave.bnd",
            "snapwave.bhs",
            "snapwave.btp",
            "snapwave.bwd",
            "snapwave.bds",
            "snapwave.upw",
            "snapwave.nc",
            "sfincs.wvm",
        ):
            (model_dir / stale).unlink(missing_ok=True)

    # (d) rain OFF: strip every precipitation key and drop the copied field, so the
    # manifest below (read off disk) records the run the solver actually gets.
    if not rain:
        text = (
            "\n".join(
                ln
                for ln in text.splitlines()
                if not ln.strip().startswith(("netamprfile", "amprfile", "precipfile"))
            )
            + "\n"
        )
        (model_dir / "sfincs_netampr.nc").unlink(missing_ok=True)
        print(f"[rain] OFF — netamprfile + netampr.nc removed ({model_dir.name})")

    inp.write_text(text)

    # ── WRITE THE PROVENANCE MANIFEST ────────────────────────────────────────
    # Every staged run gets a plain-text record of what it was actually made of, read back
    # OFF DISK (see provenance.py: config says what the builder intended, sfincs.inp and
    # the files beside it say what the solver was handed, and those two have diverged
    # before). It costs milliseconds and it is the artefact that answers "which planet was
    # this measured on" without needing the person who ran it.
    #
    # ⚠️ WIRED IN DELIBERATELY. An uncalled provenance module reads like coverage and
    # provides none; if this call is ever removed, delete the module with it.
    try:
        from . import provenance

        (model_dir / "provenance.txt").write_text(provenance.summary(model_dir))
    except Exception as e:  # noqa: BLE001 — a manifest must never fail a build
        print(f"[warn] provenance manifest not written: {e}")


def restage_from_frozen_mesh(
    base: BaseConfig, wcfg: WaveConfig, dst: Path, frozen: Path | None = None
) -> tuple[int, int]:
    """Re-derive mask + boundaries + forcing on a COPY of the frozen mesh. No rebuild.

    The one path for every MASK-ONLY change to a frozen mesh — a different
    ``mask_zmin`` (``scripts/setup_boundary_depth.py``) or a changed
    ``Domain.mask_overrides`` (``scripts/restage_mask_repair.py``). The subgrid is
    computed per face from elevation + roughness and is INDEPENDENT of the mask, so every
    face already carries its table and the copy is enough. Runs THE SAME
    ``apply_mask_and_boundary`` the ordinary build uses; ``add_forcing`` and
    ``add_waves`` follow because the ``mask==2`` line they interpolate onto may have moved.

    ``dst`` must not exist — the caller decides what may be removed. Returns the active
    cell count before and after the re-derivation.
    """
    dst = Path(dst)
    frozen = Path(frozen) if frozen is not None else _domain.active().frozen_mesh_dir()
    if dst.exists():
        raise FileExistsError(f"{dst} exists — remove it deliberately first")
    if not (frozen / "sfincs_subgrid.nc").exists():
        raise FileNotFoundError(f"no subgrid in {frozen} — build the shared mesh first")
    print(f"[stage] copying {frozen} -> {dst}  (subgrid REUSED, not rebuilt)")
    shutil.copytree(frozen, dst)

    sf = SfincsModel(str(dst), data_libs=base.data_libs, mode="r+")
    n_before = int((sf.quadtree_grid.data["mask"].values > 0).sum())
    apply_mask_and_boundary(base, sf)
    n_after = int((sf.quadtree_grid.data["mask"].values > 0).sum())
    print(f"[stage] active cells {n_before:,} -> {n_after:,} ({n_after - n_before:+,})")

    print("[stage] forcing + waves")
    add_forcing(base, sf)
    sw = add_waves(wcfg, base, sf)
    finalize(wcfg, base, sf, dst, sw)
    restore_diagnostics(dst)
    del sf
    gc.collect()
    for stale in ("sfincs_his.nc", "sfincs_map.nc", "snapwave.upw", "sfincs.log"):
        (dst / stale).unlink(missing_ok=True)
    return n_before, n_after
