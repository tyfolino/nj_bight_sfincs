"""The rule-built Model 3.0 beds: ONE ordered recipe, the bed date D its only parameter.

Step 2 of goal 1 (user 2026-12-19; plan ``logs/bed_rules_2026-12-20/README.md``). The nine bed rules
R1–R9 of ``logs/grid_rules_2026-12-19/bed/REPORT.md`` §3 replace the hand-built 49 / 55-entry stacks.

How the bed is held
-------------------
There is no domain-wide merged DEM (a 1 m one would be ~25 G pixels). Each rule writes a PRODUCT
raster (native resolution, its own CRS, NaN where the rule says nothing), and ONE composer paints them
in rule order onto whatever lattice is asked for:

* R1 base tiers go through hydromt's own ``merge_multi_dataarrays`` (CUDEM → 3DEP → GMRT, hydromt's
  resampling, exactly as every earlier bed);
* every later rule is an OVERLAY entry, painted with NEAREST through the target's affine (the
  subgrid lattices are rotated: never ``x0 + col * res``, never a boundless read — CLAUDE.md §5),
  one of three modes:

  ``paint``  value replaces the block where the product is valid;
  ``min``    lower-only: value replaces the block only where lower (or the block has no value);
  ``add``    the product is a height added to the block (R8 buildings +10 m on the composed ground).

* each entry carries a SOURCE id; the composer returns the winning id per pixel beside z. R9's
  roughness (n 0.02 where a sounding / R4 / R5 / R6 wins) reads it, and the vintage table counts it.

hydromt's elevation-list parser keeps only ``zmin / zmax / reproj_method / merge_method / offset`` of
each entry, so an overlay's mode and source id travel in ``merge_method`` as ``"rule:<mode>:<id>"``.

The same composer serves (a) 25 m min-pooled tiles for the mesh fill and gates (S2) and (b) the
subgrid blocks of ``nj_sfincs.subgrid_parallel`` (S3), installed by :func:`install_rule_merge`.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

import numpy as np

# --------------------------------------------------------------------------------------------------
# source ids
# --------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Source:
    id: int
    name: str
    rule: str
    water_bed: bool  # R9: n 0.02 where this source wins


#: Fixed ids (uint8 in every src raster; 0 = no data). Changing an id changes every src raster:
#: add new ones, never renumber.
SOURCES = (
    Source(1, "r1_base", "R1", False),
    Source(20, "r2_lidar", "R2", False),
    Source(21, "r2_ncmp2010_shoreface", "R2", False),
    Source(30, "r3_ehydro", "R3", True),
    Source(31, "r3_bluetopo", "R3", True),
    Source(32, "r3_enc", "R3", True),
    Source(33, "r3_dem_lower", "R3", True),
    Source(40, "r4_continuity", "R4", True),
    Source(50, "r5_assumed_section", "R5", True),
    Source(60, "r6_lake_pool", "R6", True),
    Source(70, "r7_crossing", "R7", False),
    Source(80, "r8_building", "R8", False),
)
BY_ID = {s.id: s for s in SOURCES}
BY_NAME = {s.name: s for s in SOURCES}
WATER_IDS = np.array(sorted(s.id for s in SOURCES if s.water_bed), dtype=np.uint8)
BASE_ID = BY_NAME["r1_base"].id

MODES = ("paint", "min", "max", "add")

BED_DATES = {"2012": dt.date(2012, 10, 29), "2026": dt.date(2026, 12, 31)}


def rule_method(mode: str, source: str) -> str:
    """The ``merge_method`` string of an overlay entry: ``rule:<mode>:<id>``."""
    if mode not in MODES:
        raise ValueError(f"unknown mode {mode!r} (valid: {MODES})")
    return f"rule:{mode}:{BY_NAME[source].id}"


def parse_rule_method(method: str | None) -> tuple[str, int] | None:
    """``"rule:min:33"`` → ``("min", 33)``; anything else (a base tier) → None."""
    if not method or not str(method).startswith("rule:"):
        return None
    _, mode, sid = str(method).split(":")
    if mode not in MODES or int(sid) not in BY_ID:
        raise ValueError(f"bad rule merge_method {method!r}")
    return mode, int(sid)


# --------------------------------------------------------------------------------------------------
# the paint step (pure numpy: unit-tested)
# --------------------------------------------------------------------------------------------------


def paint(
    z: np.ndarray, src: np.ndarray, ov: np.ndarray, mode: str, sid: int
) -> tuple[np.ndarray, np.ndarray]:
    """Paint one overlay ``ov`` (NaN = says nothing) onto ``z`` / ``src``; returns new arrays.

    paint: z = ov where ov valid.   min: z = ov where ov valid and (z is NaN or ov < z).
    max:   z = ov where ov valid and (z is NaN or ov > z)  (R6: a lake pool fills pits, never digs).
    add:   z = z + ov where ov valid and z valid (a height on the composed ground).
    The src of a changed pixel becomes ``sid``; ``add`` marks only pixels it raised (ov > 0).
    """
    z = np.array(z, dtype=np.float64, copy=True)
    src = np.array(src, dtype=np.uint8, copy=True)
    valid = np.isfinite(ov)
    if mode == "paint":
        hit = valid
        z[hit] = ov[hit]
    elif mode == "min":
        with np.errstate(invalid="ignore"):
            hit = valid & (~np.isfinite(z) | (ov < z))
        z[hit] = ov[hit]
    elif mode == "max":
        with np.errstate(invalid="ignore"):
            hit = valid & (~np.isfinite(z) | (ov > z))
        z[hit] = ov[hit]
    elif mode == "add":
        hit = valid & np.isfinite(z)
        z[hit] = z[hit] + ov[hit]
        hit &= ov > 0
    else:
        raise ValueError(f"unknown mode {mode!r}")
    src[hit] = sid
    return z, src


def manning_from_src(man: np.ndarray, src: np.ndarray, n_water: float = 0.02) -> np.ndarray:
    """R9: n 0.02 wherever the winning source is a water bed (sounding, R4, R5, R6)."""
    out = np.array(man, dtype=np.float64, copy=True)
    out[np.isin(src, WATER_IDS)] = n_water
    return out


# --------------------------------------------------------------------------------------------------
# the ONE paint order (both routes: north-up tiles and the subgrid blocks)
# --------------------------------------------------------------------------------------------------

#: (product, mode, source name, condition), painted in this order onto the R1 base.
#: condition ``water``: only inside mapped water (NHD water polygons; R3 "in mapped water");
#: ``water_unsurveyed``: mapped water where no EARLIER sounding tier has a value (R3's priority
#: eHydro > BlueTopo > ENC; BlueTopo and ENC are lower-only: charts are shoal-biased even through their
#: soundings (:func:`chart_depth`), and BlueTopo is "lower-only in mapped water", REPORT row 116).
#: r3_dem_lower is already restricted to stream / canal polygons by its product (over-digging guard).
PAINT_ORDER = (
    ("r2_lidar", "paint", "r2_lidar", None),
    ("r3_ehydro", "paint", "r3_ehydro", "water"),
    ("r3_bluetopo", "min", "r3_bluetopo", "water_unsurveyed"),
    ("r3_enc", "min", "r3_enc", "water_unsurveyed"),
    ("r3_dem_lower", "min", "r3_dem_lower", None),
    ("r6_lakes", "max", "r6_lake_pool", None),
    ("r4_continuity", "min", "r4_continuity", None),
    ("r5_sections", "min", "r5_assumed_section", None),
    ("r7_crossings", "min", "r7_crossing", None),
    ("r8_buildings", "add", "r8_building", None),
)
PRODUCTS = tuple(p for p, *_ in PAINT_ORDER)
SOUNDING_TIERS = ("r3_ehydro", "r3_bluetopo", "r3_enc")
#: R2 vs R3 on the shoreface (user 2026-12-21, rule "C-T"; logs/shark_rule_review_2026-12-21/REPORT.md): where R2
#: painted topobathymetric lidar, a USACE eHydro survey still wins if it lies MORE than this below the lidar — such a
#: gap marks a lidar return from the WATER SURFACE (green lidar's failure in deep / turbid water), not a bed. BlueTopo
#: and ENC stay blocked there (audit F2). Shark River Inlet's 2012 throat: NCMP 2010 flat at 0.0 to +0.25 m over the
#: 2015 survey's -6 to -10.8 m (1.6 -> ~369 m2 below 0 m); the beach-fill survey's own gaps (p10 -0.9 m) stay lidar.
LIDAR_SURFACE_GAP_M = 2.0
#: R3 charts (12-21, logs/chart_rule_2026-12-21/README.md): neighbours of the inverse-distance mean; how far a
#: sounding speaks (held out, a sounding beats the midpoint to ~1 km; without a limit a coarse chart's 0-18 m area
#: carried 14 m bay soundings up the Mullica); and the furthest below a depth area's shallow limit that the midpoint
#: of its range may lie.
CHART_K = 6
CHART_SOUNDING_MAX_M = 1000.0
CHART_MID_CAP_M = 2.0
#: a DEM within this of the shallow limit does not contradict the chart (as TIDAL_TOL). Without it a DEM 0.1 m above the
#: limit of a 0-1.8 m area dropped a whole metre: 0.2 m too deep against pre-2004 NOS soundings, about 0 with it
#: (12-21, logs/bed_leftovers_2026-12-21/README.md).
CHART_TOL_M = 0.25
#: the charted areas' shallow limits (m NAVD88), read beside ``r3_enc`` (:func:`chart_acts`); not a paint tier. The gate
#: is tested on the composed pixels: on the product's own 10 m pixels it left a 0 m ridge along a DEM seam at sea (12-21).
CHART_LIMIT = "r3_enc_limit"
#: pass 1 = everything R4 / R5 / R7 are computed ON (they need the composed bed)
PASS1 = PRODUCTS[: PRODUCTS.index("r4_continuity")]
PRODUCT_OF_ID = {BY_NAME[sname].id: prod for prod, _m, sname, _c in PAINT_ORDER}
WATER_MASK_METHOD = "rule:mask:water"


def chart_depth(area, x, y, d1, d2, dredged, snd_area, snd_x, snd_y, snd_d):
    """Charted depth (m below MLLW, positive down) at points ``x, y``, each in chart depth area ``area`` (row of
    ``d1`` / ``d2`` / ``dredged``; -1 = no chart -> NaN).

    A depth area only states a RANGE (DRVAL1 shallow .. DRVAL2 deep): its shallow limit alone reads 1.3 m too shallow
    against surveys (Hackensack, run 2). So: the inverse-distance-squared mean of the (up to) CHART_K nearest
    soundings of the SAME area within CHART_SOUNDING_MAX_M, never shallower than its DRVAL1. Contours are left out on purpose: in a narrow channel the two
    banks' contours flatten the bed between soundings to the bank value. No such sounding: the middle of the area's
    range, at most CHART_MID_CAP_M below DRVAL1; a dredged area then keeps its DRVAL1."""
    from scipy.spatial import cKDTree

    area, x, y = np.asarray(area), np.asarray(x, float), np.asarray(y, float)
    d1, d2 = np.asarray(d1, float), np.asarray(d2, float)
    snd_area, snd_d = np.asarray(snd_area), np.asarray(snd_d, float)
    snd_xy = np.c_[np.asarray(snd_x, float), np.asarray(snd_y, float)]
    out = np.full(area.shape, np.nan)
    order = np.argsort(area, kind="stable")
    ids, first = np.unique(area[order], return_index=True)
    for a, ix in zip(ids, np.split(order, first[1:])):
        if a < 0:
            continue
        half = (d2[a] - d1[a]) / 2 if d2[a] > d1[a] and not dredged[a] else 0.0
        out[ix] = d1[a] + min(half, CHART_MID_CAP_M)
        s = np.flatnonzero((snd_area == a) & np.isfinite(snd_d))
        if len(s):
            n = min(CHART_K, len(s))
            dist, nb = cKDTree(snd_xy[s]).query(np.c_[x[ix], y[ix]], k=n)
            dist, nb = dist.reshape(len(ix), n), nb.reshape(len(ix), n)
            near = dist <= CHART_SOUNDING_MAX_M
            w = np.where(near, 1.0 / np.maximum(dist, 1.0) ** 2, 0.0)
            ok = near.any(axis=1)
            v = (w * snd_d[s][nb]).sum(axis=1)[ok] / w.sum(axis=1)[ok]
            out[ix[ok]] = np.maximum(v, d1[a])
    return out


def chart_range_only(area, x, y, dredged, snd_area, snd_x, snd_y, snd_d) -> np.ndarray:
    """Points where :func:`chart_depth` had only the depth area's RANGE to go on: not dredged, and no sounding of the same
    area within CHART_SOUNDING_MAX_M. A chart value, but not a measured depth."""
    from scipy.spatial import cKDTree

    area, x, y = np.asarray(area), np.asarray(x, float), np.asarray(y, float)
    snd_area, ok = np.asarray(snd_area), np.isfinite(np.asarray(snd_d, float))
    snd_xy = np.c_[np.asarray(snd_x, float), np.asarray(snd_y, float)]
    out = (area >= 0) & ~np.asarray(dredged, bool)[np.maximum(area, 0)]
    for a in np.unique(area[out]):
        s = np.flatnonzero((snd_area == a) & ok)
        if len(s):
            i = np.flatnonzero(area == a)
            out[i] = ~np.isfinite(cKDTree(snd_xy[s]).query(np.c_[x[i], y[i]], distance_upper_bound=CHART_SOUNDING_MAX_M)[0])
    return out


def chart_acts(dem, limit):
    """Where a chart may set the bed: the DEM stands more than CHART_TOL_M ABOVE the shallow limit (NAVD88) of the
    charted depth area, so it contradicts the chart. A DEM inside the charted range stays: against withheld surveys it is as good as the
    soundings or better (rivers RMSE 0.71 vs 0.81 m), and "the deeper of the two" would bias the bays deep."""
    limit = np.asarray(limit)
    with np.errstate(invalid="ignore"):
        return np.isfinite(limit) & ~(np.asarray(dem) <= limit + CHART_TOL_M)  # a void in the DEM contradicts nothing: the chart acts


def compose_products(z, src, read, water=None, products=PRODUCTS):
    """Paint the rule products onto the base ``z`` / ``src`` (R1 already in them) in PAINT_ORDER.

    ``read(product)`` returns that product on the target lattice (NaN = says nothing) or None;
    ``water`` is the mapped-water mask on the same lattice (needed by the R3 sounding tiers).
    Only products in ``products`` are painted (e.g. :data:`PASS1`). Returns (z, src)."""
    z = np.array(z, dtype=np.float64, copy=True)
    src = np.array(src, dtype=np.uint8, copy=True)
    surveyed = np.zeros(z.shape, bool)
    # pixels R2 painted: R3 acts "elsewhere" (audit F2, 12-20), except an eHydro survey more than
    # LIDAR_SURFACE_GAP_M below the lidar (the lidar saw the water surface; rule C-T, 12-21)
    lidar = np.zeros(z.shape, bool)
    for prod, mode, sname, cond in PAINT_ORDER:
        if prod not in products:
            continue
        ov = read(prod)
        if ov is None:
            continue
        ov = np.array(ov, dtype=np.float64, copy=True)
        if prod == "r2_lidar":
            lidar = np.isfinite(ov)
        if cond is not None:
            if water is None:
                raise ValueError(f"{prod} needs the mapped-water mask")
            blocked = lidar
            if prod == "r3_ehydro":
                with np.errstate(invalid="ignore"):
                    blocked = lidar & ~(ov < z - LIDAR_SURFACE_GAP_M)
            ov[~water | blocked] = np.nan
            if cond == "water_unsurveyed":
                ov[surveyed] = np.nan
            if prod == "r3_enc":
                lim = read(CHART_LIMIT)  # None: products from before 12-21 (value = the limit itself)
                if lim is not None:
                    ov[~chart_acts(z, lim)] = np.nan
        if prod in SOUNDING_TIERS:
            surveyed |= np.isfinite(ov)
        z, src = paint(z, src, ov, mode, BY_NAME[sname].id)
    return z, src


# --------------------------------------------------------------------------------------------------
# the composer: hydromt's merge for R1, then the rule overlays
# --------------------------------------------------------------------------------------------------

#: The last block's source ids, per kind ("dep" / "man"), for the caller that asks right after
#: the merge (the subgrid worker writes it beside the dep tif). One worker = one process.
LAST: dict[str, np.ndarray] = {}


def compose_block(orig_merge, da_list, gdf_list=None, da_like=None, kind="dep", **kw):
    """R1 through hydromt (``orig_merge`` on the non-rule entries), then the rule products in
    PAINT_ORDER (:func:`compose_products`), each resampled NEAREST onto ``da_like``'s lattice.
    A ``rule:mask:water`` entry is the mapped-water mask. Returns the merged DataArray; the source
    ids are left in ``LAST[kind]``."""
    base, prods, water_da = [], {}, None
    for d in da_list:
        m = d.get("merge_method")
        if m == WATER_MASK_METHOD:
            water_da = d["da"]
            continue
        r = parse_rule_method(m)
        if r is None:
            base.append(d)
        else:
            prods[PRODUCT_OF_ID[r[1]]] = d["da"]
    if "r3_enc" in prods:
        raise ValueError("the chart tier needs its limit raster: compose with nj_sfincs/subgrid_compose.py")
    out = orig_merge(da_list=base, gdf_list=gdf_list or [], da_like=da_like, **kw)
    nodata = out.raster.nodata
    z = out.values.astype(np.float64)
    if nodata is not None and np.isfinite(nodata):
        z[z == nodata] = np.nan
    src = np.where(np.isfinite(z), BASE_ID, 0).astype(np.uint8)
    water = None
    if water_da is not None:
        w = _nearest_on(water_da, out)
        water = np.zeros(z.shape, bool) if w is None else (np.nan_to_num(w) > 0)
    z, src = compose_products(z, src, lambda p: _nearest_on(prods[p], out) if p in prods else None, water)
    out = out.copy(data=z.astype(out.dtype, copy=False))
    out.raster.set_nodata(nodata)
    LAST[kind] = src
    return out


def _nearest_on(da, like) -> np.ndarray | None:
    """``da`` clipped to ``like``'s footprint and resampled NEAREST onto it (NaN outside)."""
    bb = like.raster.transform_bounds(da.raster.crs)
    try:
        clip = da.raster.clip_bbox(bb, buffer=2)
    except (ValueError, IndexError):
        return None
    if np.any(np.array(clip.shape) <= 2):
        return None
    ov = clip.load().raster.reproject_like(like, method="nearest").raster.mask_nodata()
    v = ov.values.astype(np.float64)
    return v if np.isfinite(v).any() else None


def install_rule_merge() -> None:
    """Replace the quadtree builder's ``merge_multi_dataarrays`` with :func:`compose_block`.

    Base tiers are merged by the ORIGINAL function, untouched; ``rule:`` entries are painted after.
    The subgrid worker sets ``subgrid_parallel._CUR[0]`` to "dep" / "man" before each call; the
    source ids are kept per kind."""
    from hydromt_sfincs.components.quadtree import (  # noqa: PLC0415
        subgrid_quadtree_builder as bld,
    )

    from nj_sfincs import subgrid_parallel as sp  # noqa: PLC0415

    orig = bld.merge_multi_dataarrays

    def merge(da_list, gdf_list=[], da_like=None, **kw):  # noqa: B006
        return compose_block(orig, da_list, gdf_list, da_like, kind=sp._CUR[0] or "dep", **kw)

    bld.merge_multi_dataarrays = merge
    print("    rule merge installed (hydromt R1, then nearest rule overlays + source ids)")


# --------------------------------------------------------------------------------------------------
# R2: land lidar, the last flown before D
# --------------------------------------------------------------------------------------------------

DATA_ROOT = "/scratch/tpj8/nj_bight_sfincs_data"
FT = 1200.0 / 3937.0  # US survey foot -> m
R2_TRIM_PX = 2  # product pixels trimmed at each source's NoData edge (3 m product: 6 m)
R2_RES = 3.0  # m, the R2 product lattice (as the 2026 bed's modern land, build_modern_land.py)


@dataclass(frozen=True)
class LidarSource:
    """One lidar DEM project. ``files`` = glob patterns (GDAL paths); ``geoid`` = the geoid its
    heights were processed with ("GEOID12B" = no shift); ``topobathy`` = may hold the shoreface."""

    name: str
    year: int
    files: tuple
    factor: float = 1.0
    topobathy: bool = False
    geoid: str = "GEOID12B"


def _usgs1m(project: str) -> tuple:
    return (
        f"{DATA_ROOT}/modern_2026/raw/usgs_3dep_1m/USGS_*_{project}.tif",
        f"{DATA_ROOT}/bed_rules_nj3r/raw/lidar1m/USGS_*_{project}.tif",
    )


#: 2015+ projects of the 2026 bed's modern land (build_modern_land.SOURCES, user 10-28/30) plus the 1 m
#: projects pulled for nj3r's inland catchments (12-20). Newest first is NOT assumed: sorted by year.
LIDAR_MODERN = (
    LidarSource("usgs_nj_ne6county", 2024, _usgs1m("NJ_NE6County_B23")),
    LidarSource("pa_17county", 2024, (f"{DATA_ROOT}/modern_2026/raw/pa_17county_2024_5/*.tif",)),
    LidarSource("usgs_de_statewide", 2023, _usgs1m("DE_Statewide_B23")),
    LidarSource("philadelphia", 2022, (f"{DATA_ROOT}/modern_2026/raw/philadelphia_2022/*.tif",), FT),
    LidarSource("usace_ncmp_2022", 2022, (f"{DATA_ROOT}/modern_2026/raw/usace_ncmp_2022/*.tif",), 1.0, True),
    LidarSource("usgs_ny_se4county", 2022, _usgs1m("NY_SouthEast4County_A22")),
    LidarSource("usgs_md_va_kgeorge", 2020, _usgs1m("MD_VA_NorthChesapeakeBay_KGeorge_2020_D20")),
    LidarSource("usace_capemay_ac_2020", 2020, (f"{DATA_ROOT}/modern_2026/raw/usace_capemay_ac_2020/*.tif",), 1.0, True),
    LidarSource("usace_nan_2020", 2020, (f"{DATA_ROOT}/modern_2026/raw/usace_nan_2020/*.tif",), 1.0, True),
    LidarSource("usgs_south_nj_fema", 2019, _usgs1m("NJ_South_Jersey_Lidar_2018_B18_FEMA")),
    LidarSource("usgs_south_nj", 2018, _usgs1m("NJ_South_Jersey_Lidar_2018_B18")),
    LidarSource("usace_ncmp_2017", 2017, (f"{DATA_ROOT}/modern_2026/raw/usace_ncmp_2017/*.tif",), 1.0, True),
    LidarSource("nyc_2017", 2017, (f"{DATA_ROOT}/modern_2026/raw/nyc_topobathy_2017/*.tif",), FT, True),
    LidarSource("usgs_nw_nj", 2017, _usgs1m("NJ_NW_New_Jersey_6_County_Lidar_2017_B17")),
    LidarSource("usgs_dvrpc_2015", 2015, _usgs1m("DE_DelawareValley_HD_2015")
                + _usgs1m("DE_DelawareValleyHD_5A_2015") + (
        f"{DATA_ROOT}/modern_2026/raw/usgs_3dep_1m/USGS_*_DE_Delaware*.tif",)),
    LidarSource("usgs_nj_sdl5_2014", 2014, _usgs1m("NJ_SdL5_2014")),
    LidarSource("usgs_md_pa_sandysupp_2014", 2014, _usgs1m("MD_PA_SandySupp_2014")),
    LidarSource("usgs_de_snds_2013", 2013, _usgs1m("DE_Snds_2013")),
    LidarSource("usgs_ny_cmpg_2013", 2013, _usgs1m("NY_CMPG_2013")),
)

#: The 2012 bed's open-coast topobathy (USACE NCMP 2010): below MHHW only on the shoreface (R2).
LIDAR_NCMP2010 = LidarSource(
    "usace_ncmp_2010", 2010, ("/cache/home/tpj8/nj_bight_sfincs/data/elevation_v3/usace_nj_2010_topobathy_v3.tif",),
    1.0, True,
)

#: NYC's 1 ft bare-earth DEM from the spring-2010 citywide lidar (NYC Open Data dpc8-z3jc; user 2026-12-20), warped to a
#: 1 m UTM 18N GeoTIFF by logs/bed_rules_2026-12-20/nyc2010_dl.slurm. Values US ft NAVD88; geoid not stated in the
#: metadata, GEOID09 assumed (the 2010 standard). The only pre-Sandy lidar over Staten Island.
LIDAR_NYC2010 = LidarSource(
    "nyc_2010", 2010, (f"{DATA_ROOT}/bed_rules_nj3r/raw/nyc2010/out/nyc_dem_2010_1m_ft.tif",), FT, False, "GEOID09",
)


def ned_geoid(year: int) -> str:
    """The geoid a pre-Sandy NED 1/9" project was processed with, by flight year (stated default;
    GEOID09 was released in 2009, GEOID12A in 2012)."""
    return "GEOID03" if year <= 2008 else ("GEOID09" if year <= 2011 else "GEOID12B")


def ned_sources() -> tuple:
    """Every downloaded NED 1/9" project (zips ``ned19_<tile>_<project>_<year>.zip``), one source each."""
    import glob
    import re

    groups: dict[str, list] = {}
    for z in sorted(glob.glob(f"{DATA_ROOT}/bed_rules_nj3r/raw/ned19/ned19_*.zip")):
        m = re.match(r"ned19_n\d\dx\d\d_w\d\d\dx\d\d_(.+)_(\d{4})\.zip$", z.rsplit("/", 1)[-1])
        if m:
            groups.setdefault(f"{m.group(1)}_{m.group(2)}", []).append(z)
    out = []
    for proj, zips in groups.items():
        yr = int(proj.rsplit("_", 1)[1])
        out.append(LidarSource(f"ned19_{proj}", yr, tuple(f"/vsizip/{z}" for z in zips), 1.0, False, ned_geoid(yr)))
    return tuple(out)


def lidar_sources(date: str, after: bool = True) -> tuple:
    """R2's candidates for bed ``date`` in PRIORITY order (the first with a value at a pixel wins):
    every project flown no later than D's year, newest first; then, with ``after`` (user DECISION
    2026-12-20), every project flown after D, OLDEST first, so ground no lidar saw before D takes the
    earliest lidar after it. The same date rule as R3's eHydro pick: nearest before D, else nearest after.
    ``after=False`` is the strict "flown by D" list (R3's DEM-lower minimum: a min over post-D surfaces
    would let them dig everywhere, not only where nothing earlier exists)."""
    d = BED_DATES[date]
    # 2012: pre-Sandy NCMP 2010 + NYC 2010 + NED 1/9", then the modern projects as the after-D fallback.
    # 2026: the modern projects only (unchanged; nothing is flown after D).
    cands = (LIDAR_NCMP2010, LIDAR_NYC2010, *ned_sources(), *LIDAR_MODERN) if date == "2012" else LIDAR_MODERN
    before = sorted((s for s in cands if s.year <= d.year), key=lambda s: -s.year)
    later = sorted((s for s in cands if s.year > d.year), key=lambda s: s.year) if after else []
    return tuple(before + later)


def r2_accept(z, mhhw, water, shoreface, topobathy: bool):
    """Where may a lidar pixel be the ground? At or above MHHW and outside mapped water; a topobathy
    project also on the open-ocean shoreface. NaN MHHW (beyond VDatum + 2 km) counts as land."""
    with np.errstate(invalid="ignore"):
        land = (np.isnan(mhhw) | (z >= mhhw)) & ~water
    ok = np.isfinite(z) & land
    if topobathy:
        ok |= np.isfinite(z) & shoreface
    return ok


def r2_take(
    ok: np.ndarray, trimmed: np.ndarray, seen: np.ndarray, water: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """R2's priority, one source at a time (call in :func:`lidar_sources` order): the FIRST source with
    a trimmed, finite value at a pixel decides it. It is taken where R2 accepts it (``ok``); where that
    source refuses a pixel OUTSIDE mapped water (below MHHW on land), no later source may take it and
    the pixel stays with R1 / R3 (audit F3, 12-20: an older lidar used to put eroded shore back). A
    refusal IN mapped water does not close the pixel: a land-only lidar has a finite sea surface there
    and no say, so the older topobathy lidar behind it keeps the shoreface (re-check N1, 12-20).
    Returns (take, seen_after)."""
    take = ok & trimmed & ~seen
    return take, seen | (trimmed & (ok | ~water))


def r5_tidal(tidal: np.ndarray, z: np.ndarray, mhhw: np.ndarray, tol: float) -> np.ndarray:
    """R5's tidal test, per pixel: in the tidal raster AND the pixel's own bed at or below MHHW + ``tol``
    (the datum carry's own test, applied at the pixel instead of the 25 m minimum). Table QA 12-20: a
    single low pixel in a 25 m cell (a DEM's fake ~0 m water surface) marked whole reaches of the
    Christina, the Delaware at Trenton and the Raritan above New Brunswick tidal, and R5 dug their 10 m
    banks to MLLW - 1.2 m. A pixel that fails the test takes the non-tidal section instead."""
    with np.errstate(invalid="ignore"):
        return tidal & np.isfinite(mhhw) & (z <= mhhw + tol)


#: R4: two surveyed / charted anchors bound a sill only if they are at most this far apart along the
#: level path (user 2026-12-20, audit F4: unbounded gaps let a flowline that leaves the dredged
#: channel trench whatever lies along it).
def r6_holds_pool(pool, tidal_frac, mhhw, tol: float, frac_max: float = 0.5) -> np.ndarray:
    """R6: does a mapped lake stand at its lidar pool? Yes unless it is TIDAL: more than ``frac_max`` of it in the tidal
    raster AND its own pool at or below MHHW + ``tol``. The second clause is from 12-22 (user): the tidal raster follows
    the DEM, which holds many dammed lakes as a flat ~0 m surface (Union Lake: pool +8.1 m, bed -0.2 m). A lake with no
    known MHHW is judged on the raster alone."""
    pool, mhhw = np.asarray(pool, float), np.asarray(mhhw, float)
    frac = np.nan_to_num(np.asarray(tidal_frac, float), nan=1.0)
    with np.errstate(invalid="ignore"):
        above = np.isfinite(mhhw) & (pool > mhhw + tol)
    return np.isfinite(pool) & ((frac <= frac_max) | above)


# --- R5, the sloping river (user 2026-12-22; 2.x's hierarchy as a rule, logs/creek_sills_2026-12-22/README.md) ---
#: "flat": 1.2 m below MLLW from bank to bank (the 12-19 rule); "slope": the sloping river, one floor; "slope_width": the same,
#: floor by channel width.
R5_MODES = ("flat", "slope", "slope_width")
R5_SHAPE_EXP = 1.5  # section d = axis * (1 - (1 - xi)^1.5), xi = 0 at the bank, 1 mid-channel (2.x's section)
R5_MEAN_TO_AXIS = (R5_SHAPE_EXP + 1) / R5_SHAPE_EXP  # that section's mid-channel depth over its mean depth, 1.67
R5_FLOOR_MEAN_M = 1.2  # section-mean depth below MLLW at the head of tide
#: (up to this width [m], section-mean floor [m]): surveyed undredged channels, creek_sills_2026-12-22/section_depth.py
R5_FLOOR_BY_WIDTH = ((100.0, 1.2), (200.0, 1.5), (400.0, 1.7), (np.inf, 2.6))
R5_REAL_BED_M = 0.5  # an unsurveyed DEM bed is a real bed only this far below MLLW (2.x's fill test)
R5_SMOOTH_M = 1000.0  # a measured mid-channel depth is the median over this length of river


def r5_floor_axis(width, mode: str) -> np.ndarray:
    """Mid-channel depth [m below MLLW] of the shallowest assumed section, for channel widths [m]."""
    width = np.asarray(width, float)
    if mode == "slope":
        return np.full(width.shape, R5_FLOOR_MEAN_M * R5_MEAN_TO_AXIS)
    if mode != "slope_width":
        raise ValueError(mode)
    lim = np.array([w for w, _ in R5_FLOOR_BY_WIDTH[:-1]])
    return np.array([d for _, d in R5_FLOOR_BY_WIDTH])[np.searchsorted(lim, width, side="right")] * R5_MEAN_TO_AXIS


def r5_shape(xi) -> np.ndarray:
    """Depth over mid-channel depth at relative distance ``xi`` from the bank."""
    return 1.0 - (1.0 - np.clip(xi, 0.0, 1.0)) ** R5_SHAPE_EXP


def r5_measured(depth, n_sounding, n_dem, n, min_share: float) -> np.ndarray:
    """What each section's mid-channel ``depth`` rests on: 1 soundings, 2 a DEM bed, 0 nothing. A DEM bed counts only where it is deeper
    than the assumed channel: DEMs hold the water surface, often 0.5 m below MLLW (Cohansey km 4-7: DEM 0.51 m, soundings 5-9 m)."""
    depth, ns, nd = np.asarray(depth, float), np.asarray(n_sounding), np.asarray(n_dem)
    n = np.asarray(n)
    with np.errstate(invalid="ignore"):
        ok = (ns + nd >= min_share * n) & (n >= 5) & np.isfinite(depth)
        snd = ok & (ns >= nd)
        dem = ok & ~snd & (depth > R5_FLOOR_MEAN_M * R5_MEAN_TO_AXIS)
    return np.where(snd, 1, np.where(dem, 2, 0))


def r5_profile(s, measured, tidal, floor) -> np.ndarray:
    """Assumed mid-channel depth [m below MLLW] along ONE level path.

    ``s`` distance from the path's mouth [m], increasing; ``measured`` mid-channel depth where a survey, sounding or real
    DEM bed exists, else NaN; ``tidal`` bool; ``floor`` the head-of-tide depth. Between measured points: linear. Above the
    last one: linear down to the floor at the last tidal sample, never shallower than the floor. Below the first one: its depth, or
    the floor if deeper. Nothing measured: the floor."""
    s, floor = np.asarray(s, float), np.asarray(floor, float)
    measured, tidal = np.asarray(measured, float), np.asarray(tidal, bool)
    a = np.flatnonzero(np.isfinite(measured))
    if not len(a):
        return floor.copy()
    m = np.array([np.median(measured[a][np.abs(s[a] - s[i]) <= R5_SMOOTH_M / 2]) for i in a])
    out = np.interp(s, s[a], m)
    down, up = np.arange(len(s)) < a[0], np.arange(len(s)) > a[-1]
    out[down] = np.maximum(m[0], floor[down])
    if up.any():
        t = np.flatnonzero(tidal)
        head = max(s[t[-1]] if len(t) else s[a[-1]], s[a[-1]] + 1.0)
        f = np.clip((s[up] - s[a[-1]]) / (head - s[a[-1]]), 0.0, 1.0)
        out[up] = np.maximum(m[-1] + f * (floor[up] - m[-1]), floor[up])
    return out


R4_MAX_GAP_M = 2000.0


def r4_sills(t: np.ndarray, anchor: np.ndarray, x: np.ndarray, y: np.ndarray, tol: float,
             max_gap: float = R4_MAX_GAP_M) -> tuple[np.ndarray, np.ndarray]:
    """R4 along ONE ordered level path: between consecutive anchors at most ``max_gap`` m apart
    (along the path), every sample standing more than ``tol`` above the SHALLOWER anchor is a sill,
    target = that anchor's bed. Returns (sample indices, targets)."""
    a = np.flatnonzero(anchor)
    if len(a) < 2:
        return np.zeros(0, int), np.zeros(0)
    d = np.r_[0.0, np.cumsum(np.hypot(np.diff(x), np.diff(y)))]
    idx, tgt = [], []
    for i0, i1 in zip(a[:-1], a[1:]):
        if i1 - i0 < 2 or d[i1] - d[i0] > max_gap:
            continue
        tv = max(t[i0], t[i1])
        mid = np.arange(i0 + 1, i1)
        sel = mid[t[mid] > tv + tol]
        idx.append(sel)
        tgt.append(np.full(len(sel), tv))
    if not idx:
        return np.zeros(0, int), np.zeros(0)
    return np.concatenate(idx), np.concatenate(tgt)


def trim_edges(valid: np.ndarray, px: int = R2_TRIM_PX) -> np.ndarray:
    """Drop ``px`` pixels at each NoData edge of one source (a lidar DEM dives or rings there)."""
    from scipy import ndimage

    if px <= 0:
        return valid
    return ndimage.binary_erosion(valid, structure=np.ones((3, 3)), iterations=px, border_value=1)
