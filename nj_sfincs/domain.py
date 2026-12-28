"""Domain registry — ALL geography, in one place, keyed by ``NJ_DOMAIN``.

The rule of thumb for what belongs here: if moving the domain would make a number
wrong, it is domain geography and belongs in ``Domain``. If it would stay right (a
physics constant, a solver tolerance, a datum offset), it does not.

This registry exists because the alternative was measured. In the first version of this
project every geographic fact was a literal somewhere — ``SANDY_HOOK_TIP_Y = 4_476_000``
in ``model.py``, a sloped-easting HWM classifier in ``validate.py``, a window in
``plots.py``, ``latitude = 40.32`` in ``config.py``, a hand-typed bbox in half the
download scripts. That is fine for exactly one domain and becomes a hunt through five
modules for every new one, with a silent stale value as the failure mode.

TWO INVARIANTS THIS FILE ENFORCES BY CONSTRUCTION
-------------------------------------------------
1. **Every box is fully bounded.** ``MaskOverride``, ``BoundaryArm``, ``NoWaterLevelBox``
   and ``land_boxes`` all require four finite bounds. The previous repo allowed ``None``
   for "unbounded on that side", and two of its three overrides used it — including
   ``arthur_kill_north``, which flipped ``3 -> 2`` for everything north of a latitude
   with THREE unbounded sides and put 70 water-level boundary cells on dry land. An
   unbounded box is silently correct on the domain it was written for and silently wrong
   on the next one. There is no type here that can express one.

2. **A frozen domain cannot be built.** ``frozen=True`` marks a domain that exists only
   so archived runs can be staged and scored. ``build_static`` refuses it.
"""

from __future__ import annotations

import os
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field, replace
from functools import lru_cache
from pathlib import Path

ROOT = Path(os.environ.get("NJ_ROOT", Path(__file__).resolve().parents[1]))
DATA = ROOT / "data"

Box = tuple[float, float, float, float]  # (xmin, ymin, xmax, ymax), ALL required


@dataclass(frozen=True)
class ObsGauge:
    """One SFINCS observation point + how to score it.

    ``name`` is what lands in ``sfincs.obs`` and therefore in ``sfincs_his.nc``;
    every his-based metric matches it by substring, so it must stay unique.
    ``obs_file`` / ``obs_var`` / ``obs_station`` say where the OBSERVED series
    lives (relative to ``data/``); ``None`` means model-only (no scoring).
    ``kind`` is ``surge`` (compare the peak) or ``tide`` (compare range/phase).
    """

    name: str
    lon: float
    lat: float
    kind: str = "surge"
    obs_file: str | None = None
    obs_var: str | None = None
    obs_station: str | int | None = None

    #: True if this gauge's record survives the storm crest. The whole claim of a domain
    #: that COMPUTES a basin instead of forcing it is untestable without at least two of
    #: these inside that basin — see the gate in docs/STATUS.md.
    survives_crest: bool = False

    #: Last good sample, ``YYYY-MM-DD HH:MM``, for a gauge that DIED mid-storm. When set,
    #: the peak comparison is made over ``[start, record_ends]`` on both sides. Comparing
    #: a full model peak against a truncated observed one understates the model by
    #: whatever the gauge missed, and reads as a model error.
    record_ends: str | None = None

    #: A documented correction ADDED to the observed series when it is read (m); the
    #: published file is never edited. Every scored row carries ``obs_offset_<name>_m``,
    #: so a row without it was scored raw (2026-10-23, ``_GAUGE_FACTS_2026_10_23``).
    obs_offset_m: float = 0.0

    #: The PUBLISHED crest ``(m NAVD88, "YYYY-MM-DD HH:MM" UTC, source)`` of a gauge whose
    #: served record misses it (the 2012-10-29 EDT hole, FINDINGS §60 (f)). Scored as
    #: ``peak_err_pub_*`` against the model's FULL-window peak — never against a truncated
    #: one — beside, not instead of, the ``record_ends`` pre-failure pair.
    published_peak: tuple[float, str, str] | None = None

    #: Where this gauge's MODELLED series comes from — and the two are not
    #: interchangeable:
    #:   ``"his"``  the SFINCS observation point, 10-min. Resolves the crest.
    #:   ``"map"``  the median over wet channel cells near the gauge, hourly.
    #: SFINCS snaps an obs point to whatever cell contains it, and several of these sit on
    #: DRY BANK cells (measured ``point_zb`` +0.99, +1.14, +1.79 m). That does not
    #: invalidate the PEAK — at the crest the water surface is locally continuous, so a
    #: bank cell and the channel beside it share the same ``zs`` — but it is fatal for the
    #: pre-storm TIDE, which is ~0.7 m about NAVD88 0 and never reaches such a cell at all.
    #: Its "tide" is then pure artifact. Set ``"map"`` for any gauge whose obs point lands
    #: dry; the cost is hourly resolution.
    series_source: str = "his"

    note: str = ""

    @property
    def is_stormtide_sensor(self) -> bool:
        """A USGS storm-tide (SSS) sensor: its observed series is ``stormtide_m``, a 30-minute
        centred mean of 30-s data (``scripts/download_sandy_storm_tide_sensors.py``). The
        MODEL series is given the same mean before it is compared (``validate.metrics``).
        NOAA CO-OPS 6-min and USGS tidal 6/15-min gauges are instantaneous samples: not
        averaged."""
        return self.obs_var == "stormtide_m"

    @property
    def creek_unresolved(self) -> bool:
        """Listed in ``CREEK_NOT_RESOLVED_GAUGES``: kept, plotted, labelled, but left out of
        the gauge summary statistics."""
        return self.name in CREEK_NOT_RESOLVED_GAUGES


#: Gauges whose creek channel is NOT in the bed, so the model cannot reproduce the record
#: (FINDINGS part 4 (g): range ratio 0.48 / 0.40, 12 h lag at Frederica). User 2026-11-24:
#: flag + keep listed and plotted, but EXCLUDE from the gauge summary statistics. An
#: explicit list on purpose, not an auto-rule; extend it by hand.
CREEK_NOT_RESOLVED_GAUGES: tuple[str, ...] = (
    "usgs_tidal_murderkill_frederica",  # 01484080 Murderkill River at Frederica DE
    "usgs_tidal_sluice_creek",  # 01411435 Sluice Creek at South Dennis NJ
)
CREEK_NOT_RESOLVED_LABEL = "creek channel not resolved"


@dataclass(frozen=True)
class MaskOverride:
    """One rectangular mask reclass, applied after hydromt sets the boundaries.

    ``frm``/``to`` are SFINCS mask codes (1 active, 2 waterlevel BC, 3 outflow).
    ``box`` is in the domain's projected CRS and **all four bounds are required** —
    see this module's docstring for the 70-cells-on-dry-land reason why.
    """

    name: str
    frm: int
    to: int
    box: Box
    why: str = ""


@dataclass(frozen=True)
class BoundaryArm:
    """A declared stretch of open boundary. A ``mask==2`` cell outside every arm is a BUG.

    THE INVERSION THIS REPRESENTS. Previously the water-level boundary was whatever
    ``create_boundary`` produced, patched afterwards by half-plane ``MaskOverride``\\ s.
    That is a blacklist: it can only remove the wrongness someone already noticed, and
    three separate times it did not (a free-outflow face across the Navesink, an ocean
    level across the Manahawkin bay cross-section, an ocean level 2.6 km inside Barnegat
    Inlet). Every one of them ran to completion and produced numbers nobody could tell
    were wrong.

    An arm whitelist inverts it. The boundary must be declared before it can exist, every
    ``mask==2`` cell must fall inside exactly one arm box, and every one of them must be
    genuinely wet (``zb <= max_bed_m``) or the build fails. The per-arm cell count is
    bracketed too, so an arm that silently gains or loses most of its cells — the way a
    mask change or a new ``mask_zmin`` would do it — is a build error rather than a
    different experiment wearing the same name.

    ``btype`` is SFINCS's own vocabulary: ``waterlevel`` (mask 2) or ``outflow`` (mask 3).

    An arm is a BOX, or a SECTION of a drawn forced line (``Domain.waterlevel_line``,
    built by ``waterlevel_line_arms``). A box round a diagonal line overlaps its
    neighbour's; a section claims a cell only when the cell lies within ``corridor_m`` of
    the WHOLE line and its nearest point on the line falls inside the section's span, so
    the sections of one line are disjoint by construction and the two ends are flat (a
    cell beyond the line's last vertex — along the wall it comes ashore on — is nobody's).
    Every consumer asks ``contains``; ``box`` is then only the section's envelope.
    """

    name: str
    box: Box
    btype: str = "waterlevel"
    min_cells: int = 1
    max_cells: int = 10_000
    #: A boundary-condition cell must be WET. A BC on dry ground is not a weak boundary,
    #: it is a source term with no physical meaning.
    max_bed_m: float = -0.5
    why: str = ""
    #: The WHOLE forced line (domain CRS vertices) and this section's [start, end) along
    #: it, in metres — empty for a box arm.
    line: tuple[tuple[float, float], ...] = ()
    span_m: tuple[float, float] = (0.0, 0.0)
    corridor_m: float = 0.0

    def contains(self, x, y):
        """Boolean over points (domain CRS): does this arm claim them?"""
        import numpy as np

        xmin, ymin, xmax, ymax = self.box
        x, y = np.asarray(x, float), np.asarray(y, float)
        inbox = (x > xmin) & (x < xmax) & (y > ymin) & (y < ymax)
        if not self.line:
            return inbox
        import shapely

        ln = shapely.LineString(self.line)
        idx = np.flatnonzero(inbox)
        pts = shapely.points(x[idx], y[idx])
        s = shapely.line_locate_point(ln, pts)
        s0, s1 = self.span_m
        # flat ends: a point whose nearest line point is a TERMINAL vertex is past the end
        on = (s >= s0) & (s < s1) & (s > 0) & (s < ln.length)
        on &= shapely.distance(ln, pts) <= self.corridor_m
        out = np.zeros(inbox.shape, bool)
        out[idx[on]] = True
        return out


@dataclass(frozen=True)
class NoWaterLevelBox:
    """A rectangle in which a water-level BC (``mask==2``) is a BUILD-TIME ERROR.

    ``MaskOverride`` repairs a bad boundary cell after the fact; this asserts one can
    never appear. Both are wanted: the override is the repair, this is the alarm that
    says the repair is still needed. A repair with no invariant behind it is the exact
    structural gap that produced the Barnegat Inlet clamp.

    Redundant with ``boundary_arms`` on a domain that declares them — deliberately.
    """

    name: str
    box: Box
    why: str = ""


@dataclass(frozen=True)
class BasinRule:
    """One HWM reporting basin, as coordinate thresholds in the domain CRS.

    Rules are evaluated IN ORDER and the FIRST match wins, so write them most-specific
    first. The last rule should be an unconstrained catch-all.

    ⚠️ ORDER IS LOAD-BEARING AND IS PART OF THE PUBLISHED NUMBERS. Every per-basin
    statistic depends on first-match-wins, so reordering rules silently re-partitions
    the marks.

    Thresholds rather than hand-drawn polygons is a deliberate choice: a box and a slope
    are auditable numbers that can be checked against a chart, whereas a digitised
    polygon is opaque once written. The one concession to geometry is ``slope``, because
    the NJ barrier coast runs NNE — so the ocean/estuary divide is a SLOPED easting,
    ``x = slope_x0 + slope * (y - slope_y0)``, and ``side`` selects east (+1) or
    west (-1) of it.
    """

    name: str
    xmin: float | None = None
    ymin: float | None = None
    xmax: float | None = None
    ymax: float | None = None
    slope_x0: float | None = None
    slope_y0: float | None = None
    slope: float = 0.0
    side: int = 1
    why: str = ""

    def matches(self, x, y):
        import numpy as np

        ok = np.ones(np.shape(x), dtype=bool)
        if self.xmin is not None:
            ok &= x >= self.xmin
        if self.xmax is not None:
            ok &= x < self.xmax
        if self.ymin is not None:
            ok &= y >= self.ymin
        if self.ymax is not None:
            ok &= y < self.ymax
        if self.slope_x0 is not None:
            div = self.slope_x0 + self.slope * (y - self.slope_y0)
            ok &= (x > div) if self.side > 0 else (x <= div)
        return ok


@dataclass(frozen=True)
class Domain:
    name: str
    region: Path
    epsg: int
    latitude: float  # Coriolis reference [deg N] — domain mean

    #: 🔴 THE DEPTH THE ACTIVE MASK IS CUT AT, and therefore where the water-level
    #: boundary lands. This lives on the DOMAIN, not on ``BaseConfig``, because it is
    #: half of ``sha(z, mask)`` — the domain fingerprint. An "arm" that changed it would
    #: fail ``assert_sealed_domain`` on its own staged copy, which is the guard working
    #: correctly and the arm being the wrong shape. A −10 m and a −15 m boundary are two
    #: DOMAINS, registered separately, sharing one ``mesh_key``.
    #:
    #: ``add_waves`` also reads this for the SnapWave seaward band, so it follows
    #: automatically — a boundary-depth domain does not need a second knob set.
    #:
    #: ⚠️ A domain with a ``waterlevel_line`` (v4 on) is NOT cut by depth: the whole ring
    #: is the ``create_active`` include polygon, which overrules ``zmin``. There this value
    #: reaches only the SnapWave paths above.
    mask_zmin: float = -10.0

    #: Subgrid pixels per cell EDGE, at every quadtree level: a 25 m face at 8 samples the
    #: bed at 3.1 m, a 50 m face at 6.25 m. 8 on v1–v3 (their sealed templates). v4 = 16
    #: (user, 2026-09-27): the best tiers are ~3 m lidar, so 16 buys nothing at 25 m but
    #: brings the 50 m faces — v3's second-largest class, ~650 k — to native resolution.
    #: Solver cost is unchanged (the tables are per face × ``nr_levels``, whatever the
    #: pixel count); the build's RAM and time and the ``subgrid/dep_subgrid_lev*.tif``
    #: downscale rasters grow ~4×. A domain property because it is part of what the
    #: template IS, and a rebuilt v3 must not silently change it.
    nr_subgrid_pixels: int = 8

    #: Which frozen mesh directory this domain is built from: ``data/frozen_mesh_<key>``.
    #: Defaults to the domain's own name. Two domains SHARE a key when they differ only
    #: in ``mask_zmin`` — same faces, same bed, re-derived mask, subgrid tables reused
    #: (every face already has them), so no rebuild and no re-tabulation.
    mesh_key: str | None = None

    #: A frozen domain is staged and scored, never built. Set on any domain kept purely
    #: so archived runs stay reproducible.
    frozen: bool = False

    #: 🔴 ACQUISITION-ONLY: registered so the DOWNLOADERS can resolve a bbox, and for
    #: nothing else. There is no polygon, no mesh and no fingerprint yet.
    #:
    #: Every acquisition script resolves its extent from ``active().region``'s bbox, so a
    #: domain has to exist before its data can be pulled — but the registry's guards
    #: rightly demand a fingerprint (needs a mesh) and real basin rules (needs a polygon),
    #: which is the polygon-first order. This flag is the DELIBERATE, NARROW exemption:
    #: those guards skip an acquisition-only domain, and ``_check_acquisition_only``
    #: replaces them with harder ones — no ``mesh_key``, no arms, no boundary arms, no
    #: HWM rules, no declared support count, and ``frozen`` off.
    #:
    #: ⚠️ It is NOT a placeholder fingerprint. Inventing one would make
    #: ``assert_sealed_domain`` pass on a domain that does not exist — the "success
    #: message over a no-op" this project keeps paying for. Anything that tries to BUILD,
    #: STAGE, PROBE or FREEZE an acquisition-only domain must refuse; ``build_static``
    #: does, and so does ``premier``.
    #:
    #: Clearing this flag is the moment the real polygon lands: swap ``region`` to the
    #: drawn file, drop the flag, and every skipped guard comes back on.
    acquisition_only: bool = False
    #: The polygon is DRAWN and gated but no mesh is frozen yet: the state between
    #: ``acquisition_only`` and sealed. Everything that needs a fingerprint, basin rules
    #: or a support count skips it — those are asserted on the real mesh at freeze —
    #: while ``assert_buildable`` lets it through, which is the point. Set 2026-08-24 on
    #: v3 the moment ``region_v3_EDITED_inland`` landed; cleared at freeze.
    building: bool = False

    #: The named-vertex CSV that ``region`` is DERIVED from (v4 on; ``None`` = the GeoJSON
    #: is itself the source, as on v1–v3). The CSV is what gets hand-edited; the GeoJSON is
    #: written by ``scripts/ring_to_geojson.py`` and records the CSV's sha256, and
    #: ``assert_buildable`` refuses a build when the two disagree — an edited ring whose
    #: GeoJSON was never regenerated would otherwise build the OLD ring, silently.
    region_source: Path | None = None

    #: Quadtree refinement polygons for THIS domain. A refinement recipe is not portable:
    #: a level gate written for one basin will happily refine a different basin's open
    #: water to its finest level, and a shelf polygon written for one coast lands in open
    #: ocean on another.
    refinement: Path | None = None

    obs_gauges: tuple[ObsGauge, ...] = ()
    mask_overrides: tuple[MaskOverride, ...] = ()

    #: 🔴 WALL THE EDGE AROUND EVERY RIVER INFLOW: free-outflow edge cells (mask 3) within
    #: this many metres of a discharge source become ordinary active (1), so the inactive
    #: ground beyond them is SFINCS's closed wall. ``0`` = off (v1–v3, whose sources sit at
    #: gauges well inside the ring; v3's nearest outflow cell to a source was above +7 m
    #: except the Tuckahoe, which got a land box). On v4 every inflow is placed 150 m inside
    #: the ring where its river crosses it — measured 51–248 m from the edge, median 157 —
    #: so the valley floor beside it is a free-outflow edge at 100–200 m cells, and the
    #: injected river would drain straight back out (the Tuckahoe / Navesink failure). One
    #: radius rule instead of ~47 hand boxes; applied after ``mask_overrides``, and every
    #: source's walled count is printed.
    wall_outflow_near_sources_m: float = 0.0
    #: Catalog key whose points the inflow WALLS are built from; ``None`` = the inflow
    #: points themselves (``discharge_geodataset``). The walls define the MASK, so moving an
    #: inflow in the registry would also move its walls — re-opening the old crossing and
    #: changing the fingerprint. v4_refreeze (2026-10-15) moves 12 coarse-face inflows down
    #: their creeks and keeps the walls on ``v4_hot_plus_walls``'s points.
    wall_sources_geodataset: str | None = None

    #: 🔴 WALL THE EDGE AT THE ENDS OF EVERY FORCED LINE: free-outflow cells (mask 3)
    #: within this many metres of a ``mask==2`` cell become ordinary active (1). Where a
    #: forced line comes ashore the edge beside it is outflow, often ON WATER (v4 gate,
    #: 2026-09-28: the Narrows flanks at −1.4..−2.8 m, the Rockaway corner, KvK east, the
    #: Henlopen end), so forced water drains straight out at every sea level — 42 wet at
    #: +0 — and at +3 m a cell beside the Narrows flank spiked to 45 m. ``0`` = off (v1–v3).
    #: Applied with the inflow walls, after ``mask_overrides``; mask 2 is never touched.
    wall_outflow_near_forced_m: float = 0.0

    #: THE WHITELIST. When non-empty, every ``mask==2`` cell must sit inside exactly one
    #: of these and satisfy its ``max_bed_m``; see ``BoundaryArm``.
    boundary_arms: tuple[BoundaryArm, ...] = ()

    #: Rectangles forced INACTIVE regardless of what the DEM says — a declared land
    #: boundary. Used where the model must stop at a real shoreline that no depth
    #: threshold reproduces (a bank opposite a forced cross-section, an excluded bay).
    #: Declared rather than DEM-dependent on purpose: a depth threshold is a statement
    #: about elevation, and the mask it produces is a statement about topology.
    land_boxes: tuple[tuple[str, Box, str], ...] = ()

    #: (name, ((lon, lat), ...), why) — POLYGONS forced inactive, for a cut a rectangle
    #: cannot follow (v4's Delaware mouth runs SW–NE for 19 km). Applied with
    #: ``land_boxes``, asserted by the same invariant. A readable vertex list, like a
    #: ring; the polygon closes itself.
    inactive_polygons_ll: tuple[
        tuple[str, tuple[tuple[float, float], ...], str], ...
    ] = ()

    #: Force these lon/lat boxes active at any depth, so dredged channels and scoured
    #: inlet gorges don't punch inactive holes through an interior.
    always_active_boxes_ll: tuple[tuple[float, float, float, float], ...] = ()

    #: 🔴 THE DRAWN WATER-LEVEL BOUNDARY — a named-vertex CSV (hand-edited, SOURCE OF
    #: TRUTH; ``scripts/audit_ocean_line_v4.py`` checks it). When set it REPLACES the
    #: isobath (user, 2026-09-27: "if it's on the west side of our water level boundary,
    #: it should be active — it's okay if it's deeper than 10 m"):
    #:
    #:   * every cell inside the ring is active at ANY depth — the ring itself is the
    #:     ``create_active`` include polygon, so ``mask_zmin`` and ``always_active_boxes_ll``
    #:     have nothing left to do on the SFINCS mask;
    #:   * the ring SEAWARD of the line is inactive — ``sea_polygon`` closes the line with
    #:     ``waterlevel_line_sea_closure_ll`` and joins ``inactive_polygons_ll``;
    #:
    #: so ``create_boundary`` forms the forced cells ON the line, and the arms are its
    #: sections (``waterlevel_line_arms``). Before this, the boundary was wherever the
    #: −10 m isobath fell, and every deep channel the model had to compute needed its own
    #: always-active box (v1.5's Ambrose finding; v4's Delaware ship channel to Bristol).
    waterlevel_line: Path | None = None

    #: (name, lon, lat) — the vertices that close the sea polygon from the line's LAST
    #: vertex round the seaward side back to its FIRST. Outside the ring, or on an edge the
    #: domain means to wall (v4: Cape Henlopen's Atlantic beach).
    waterlevel_line_sea_closure_ll: tuple[tuple[str, float, float], ...] = ()

    #: (name, (lon_min, lat_min, lon_max, lat_max), min_z, why) — ground the merged bed
    #: MUST report as dry land, at or above ``min_z`` metres NAVD88.
    #:
    #: 🔴 THIS IS A POSITIVE CHECK, AND THAT IS THE ENTIRE POINT. The existing bed
    #: invariant asks "is there data here" (invariant 6, NoData under an active cell) and
    #: is therefore STRUCTURALLY BLIND to the failure that actually happened: on
    #: 2026-08-14 `cudem_nj` was found to be missing the Ward Point headland, truncating
    #: New York State at lat 40.49982 and backfilling ~230 m of it as -3 to -5.5 m of bay,
    #: while Conference House Park — dry parkland — fell past every tier to 50 m GMRT and
    #: read -0.06 m. Nothing was NoData. Nothing fired. It was caught by eye, on a figure.
    #:
    #: A tier that is deleted, mis-ordered, mis-clipped, or that silently reverts to a
    #: coarse fallback will fail THIS check loudly, because it asserts what the ground IS
    #: rather than merely that something was returned for it.
    #:
    #: ⚠️ Draw each box TIGHT and on unambiguously dry ground — the check is "every face
    #: in the box", so a box that clips a shoreline will fail on real water.
    dry_land_boxes_ll: tuple[
        tuple[str, tuple[float, float, float, float], float, str], ...
    ] = ()

    #: Rectangles (projected CRS) in which a water-level BC is a build-time error.
    no_waterlevel_boxes: tuple[NoWaterLevelBox, ...] = ()

    #: Catalog key for the river-discharge GeoDataset. A DOMAIN fact, not a global one:
    #: which rivers enter is decided by where the boundary is drawn. v1_5_raritan adds
    #: the Raritan (110.4 m3/s peak, the largest inflow anywhere in either domain) and
    #: Lawrence Brook, which v1_monmouth's footprint does not contain.
    #: ⚠️ v1_monmouth must keep the 6-point archived file — the port fixture is pinned
    #: to it, and `data/discharge` is a read-only symlink into the frozen archive.
    discharge_geodataset: str = "usgs_sandy_discharge"
    #: Per-domain data keys (2026-08-24). Which catalog entries a build reads is a
    #: consequence of where the ring is, exactly like ``discharge_geodataset``: the
    #: archived ``*_nj`` products stop at v2's southern limit and a v3 build that
    #: silently used them would have NoData rain, CN and bed over the whole south.
    #: ``None`` for ``elevation_list`` means ``config.DEFAULT_ELEVATION_LIST``.
    elevation_list: tuple[dict, ...] | None = None
    #: What the QUADTREE REFINEMENT gates zmin/zmax against AND what the FACE elevation
    #: (``z``, the mask's input and half the fingerprint) is merged from. ``None`` = the
    #: elevation list itself (v1/v1.5/v2 behaviour). v3 sets a single pre-merged 25 m
    #: raster: hydromt's block loop (``compute_quadtree``, nrmax=2000 cells) makes ONE
    #: block of the whole 130 x 200 km bbox at level 0 and ``merge`` clip+LOADS every
    #: native tier for it — 164 GB on v3, twice, 2026-08-24. The finest face is 25 m, so
    #: a 25 m average bed is an honest face elevation. ⚠️ The SUBGRID must still sample
    #: the native tiers; its memory is handled separately (see STATUS).
    coarse_elevation_list: tuple[dict, ...] | None = None
    #: What the quadtree REFINEMENT alone gates zmin/zmax against, when it differs from
    #: the face-z list above (``None`` = ``coarse_elevation_list``, every domain before
    #: nj3r). nj3r (2026-12-20): the gate is the rule bed alone, face z is the rule bed
    #: then GMRT where it has no data — the recipe of the audited build 65620641.
    gate_elevation_list: tuple[dict, ...] | None = None
    precip_dataset: str = "aorc_sandy_nj"
    cn_dataset: str = "cn_nj"
    #: NLCD land-cover catalog key: the Manning reclass (``BaseConfig.roughness_lulc``) AND
    #: the CN build (``scripts/build_cn_nj.py``) read it. The archived ``nlcd_2012`` clip
    #: is NoData on ~530 km² of Delaware land inside v4 (2026-09-28), hence a per-domain key.
    landcover: str = "nlcd_2012"
    #: SCS curve-number infiltration (SFINCS ``cna``) from ``cn_dataset``. OFF on v1–v3
    #: (``model.finalize`` strips the keys — their sealed runs never had it). ON for v4
    #: (user, 2026-09-28: rain false alarms on Cape May, > 4" of Sandy rain). It only ever
    #: subtracts from RAIN, never surge or river water. See ``model._infiltration_keys``.
    infiltration: bool = False
    #: SSURGO surface ksat [µm/s] raster for ``cnb`` arms (``Experiment.cnb_effective``):
    #: the recovery rate between rain events. Built by ``build_cn_nj.py --ksat``.
    ksat_dataset: str | None = None
    cora_waves: Path = DATA / "waves" / "cora_waves_nj.nc"

    #: The high-water-mark set this domain is scored against. A DOMAIN fact for the same
    #: reason `discharge_geodataset` is: `download_sandy_hwms.py` selects marks by the
    #: ACTIVE region's bbox, so a bigger domain is entitled to more marks.
    #: 🔴 `v1_monmouth` must keep the archived file. `premier`'s port fixture pins
    #: `hwm_n_scored=38` and the per-basin split, and finding 6 says a changed scored-mark
    #: count invalidates the comparison outright. `data/validation` is a read-only symlink
    #: into the frozen archive, which enforces that on disk.
    hwm_geojson: Path = DATA / "validation" / "sandy_hwms.geojson"

    #: The FEMA MOTF extent raster this domain is scored against — a DOMAIN fact for
    #: the same reason ``hwm_geojson`` is: ``download_sandy_motf_extent.py`` renders the
    #: ACTIVE region's bbox, so a bigger domain needs its own, bigger sheet. Found the
    #: hard way (2026-08-20): the archived raster was rendered on the v1_monmouth bbox
    #: and stops at lat 40.5283, so v1.5's northern ~9 km — the Narrows, the upper
    #: Staten Island shore — was silently absent from every CSI.
    #: 🔴 ``v1_monmouth`` must keep the archived file — the port fixture pins
    #: ``motf_csi=0.637834`` pre-screen; ``data/validation`` is the read-only archive.
    motf_tif: Path = DATA / "validation" / "sandy_motf_extent.tif"

    #: (name, (lon_min, lat_min, lon_max, lat_max), why) — ground EXCLUDED from the MOTF
    #: comparison footprint because the MOTF sheet is known-invalid there, not because
    #: the model is. The sheet is an NJ-statewide render whose pixels are only {0, 1} —
    #: nodata never occurs — so New York land it does not cover reads as CONFIDENTLY DRY
    #: rather than as missing, and every model-wet pixel on Staten Island books a false
    #: alarm the sheet cannot adjudicate. Coordinate boxes by convention (CLAUDE.md §6).
    #: ``motf_km2_excluded_boxes`` reports what the screen removed — quote it beside CSI.
    motf_exclude_boxes_ll: tuple[
        tuple[str, tuple[float, float, float, float], str], ...
    ] = ()
    #: Where the MOTF sheet CAN adjudicate, as a raster ON the ``motf_tif`` grid (uint8,
    #: 1 = valid). Scored only where it is 1, on top of the boxes; a grid mismatch
    #: raises. v4 (2026-09-29, user: "score only NJ land"): NJ land = where the NJ-only
    #: 10 ft DEM has data, built by ``scripts/build_motf_valid_mask.py``. None = no screen.
    #: ``motf_km2_excluded_invalid`` reports what it removed.
    motf_valid_tif: Path | None = None
    #: (name, (xmin, ymin, xmax, ymax), why) in the MOTF render's CRS (``motf_tif``) — HOLES
    #: IN THE SHEET ITSELF, where it reads 0 over ground that flooded. The validity raster
    #: comes from a DEM's data extent and cannot see them, so ``build_motf_valid_mask.py``
    #: writes these boxes as 0 too (they reach the score only through that raster). Axis-
    #: aligned in the render CRS because the holes are: straight seams on the render grid.
    motf_gap_boxes_xy: tuple[
        tuple[str, tuple[float, float, float, float], str], ...
    ] = ()
    #: The subgrid level whose LATTICE ``subgrid/dep_subgrid_merged.tif`` (the scoring
    #: bed) is written on — ``scripts/build_merged_subgrid_dep.py --base-level``. 3 = the
    #: finest, as v1.5–v3 (3.125 m). v4 = 2 (2026-09-29): its 16 px lev3 is 1.56 m, a
    #: 77 GB float32 raster the scorer cannot hold (validate OOM at 400 G); lev2 is 3.125 m,
    #: v3's scoring pixel. Every builder of a merged raster reads this, so a v4 subgrid
    #: rebuild cannot silently write the 1.56 m one.
    merged_dep_base_level: int = 3
    #: Extra level-0 cells added to the quadtree FRAME on its far side (``mmax`` and
    #: ``nmax`` each + this; the origin, rotation and every existing face stay put, so the
    #: lattice is the unpadded one's). hydromt fits the frame as the smallest rotated
    #: rectangle around the region ring, so the ring touches the last row / column — and
    #: hydromt writes each per-level subgrid tif from its UV pass, dropping the outer half
    #: of the last column / row (tests/test_toy_five_levels.py canary). On nj2, 28 active
    #: faces at the n = nmax edge (northern Bergen, 40.948 N) have no merged bed on their
    #: outer 10-40 m (logs/level4_support_2026-12-14/PLAN.md, 12-17). 1 keeps every active
    #: face a full cell off that edge. 0 = hydromt's own frame (every domain before 3.0).
    frame_pad_cells: int = 0
    #: Extra polygons (GeoJSON) the quadtree FRAME must also cover; the frame is fitted to
    #: ``region`` ∪ these, the active mask to ``region`` alone. nj3r (2026-12-19): the
    #: offshore wave band, which SnapWave runs on seaward of the forced line. Empty = the
    #: frame is fitted to ``region`` (every domain before nj3r builds bit-identically).
    frame_regions: tuple[Path, ...] = ()
    #: THE EDGE RULE (nj3r, user 2026-12-19): a raster (m NAVD88) of the flood-fill level
    #: (NACCS Sandy peak at the nearest wet save point + 3 m). A free-outflow edge face whose
    #: bed lies below it is closed (mask 3 → 1); higher edge faces drain freely. Replaces
    #: the hand leak walls (``mask_overrides``). ``None`` = off (every domain before nj3r).
    edge_closed_below_tif: Path | None = None
    #: The wave band (GeoJSON): the sea side of the forced line where the bed is no deeper
    #: than ~35 m. With ``WaveConfig.snapwave_domain = "rule"`` the SnapWave band and its
    #: stepped seaward edge are built from it (``snapwave_domain.steps_from_band``), in
    #: strips of ``snapwave_strip_m`` along the grid rows, instead of a hand table.
    snapwave_band: Path | None = None
    snapwave_strip_m: float = 20_000.0

    #: Northing above which the coast is no longer open ocean (a spit tip, a harbour
    #: mouth). Incident wave energy and wave-boundary support points are taken only
    #: below it.
    open_coast_max_y: float | None = None

    #: (name, region GeoJSON | ((vertex, lon, lat), ...), why) — where SnapWave runs on the SFINCS
    #: domain, for a stepped ``WaveConfig.snapwave_domain`` (the band seaward of the
    #: line is added on top). Empty = every SFINCS-active cell, as on v1–v3. v4
    #: (2026-09-29, user: "also Delaware Bay itself"): v3's area + Delaware Bay below the
    #: Liston Point – Hope Creek line; the river, Newark Bay and the far-bank uplands get
    #: surge, wind, rain and rivers but no waves (SnapWave is 90–95 % of the wall clock).
    #: ``snapwave_domain.domain_cell_sets`` reads it.
    snapwave_footprint_ll: tuple[
        tuple[str, "Path | tuple[tuple[str, float, float], ...]", str], ...
    ] = ()

    #: Ordered HWM basin rules, first match wins. Splitting marks by hydraulic basin
    #: stops the pooled RMSE from blending ocean-front marks (surge delivered directly)
    #: with behind-barrier estuary marks (the conveyance test). Pooling them once hid a
    #: completely dammed inlet behind a near-perfect basin bias.
    hwm_rules: tuple[BasinRule, ...] = ()

    #: Default map window for the diagnostic panels (xmin, xmax, ymin, ymax).
    plot_window: tuple[float, float, float, float] | None = None

    #: Named map windows for plots/animations, ``label -> (x0, x1, y0, y1)`` in the
    #: domain CRS; ``None`` means the whole domain. These were a flat module-level dict
    #: in ``animate.py`` shared across domains — which worked only because the keys
    #: happened not to collide, which is luck, not design.
    map_windows: dict[str, tuple[float, float, float, float] | None] = field(
        default_factory=dict
    )

    #: The fixed zoom windows of the run gallery (``nj_sfincs/gallery.py``): names in
    #: ``map_windows``, in panel order, drawn for EVERY arm of the domain so the figures
    #: line up across arms. Empty = every non-None ``map_windows`` entry. Plot metadata
    #: only — no bearing on the mesh or the fingerprint.
    gallery_windows: tuple[str, ...] = ()

    #: Where the USUAL-SURFACE rasters live (``nj_sfincs/normal_surface.py``, 2026-10-19):
    #: ``mhhw_navd88_<tag>.tif`` + ``lake_pool_<tag>.tif``, ``<tag>`` = this dir's name
    #: after ``normal_surface_``. ``None`` = not built for this domain. Map metadata only
    #: — no bearing on the mesh or the fingerprint.
    normal_surface_dir: Path | None = None

    #: FACE-Z VARIANT (2026-10-28, FINDINGS §63): the ``subgrid_from`` dir (of the domain
    #: this one is a copy of) whose subgrid MEAN ground replaced the mesh's face ``z`` on
    #: active faces — ``scripts/setup_face_z.py``. SnapWave reads its whole bed from face
    #: ``z``; the flow never does. ``None`` = the frozen mesh's own ``z``. Half of the
    #: fingerprint, so a sibling that differs only here is still a different domain.
    face_z_from: str | None = None

    # ── Water-level boundary support points ──────────────────────────────────
    # hydromt selects the forcing gauges by BUFFERING the model region, so the number
    # of support points is a function of the DOMAIN, not of the forcing file. That makes
    # a single shared buffer silently domain-dependent, and it very nearly bit us:
    # `noaa_sandy_nj.nc` carries THREE gauges, and pushing the domain 0.45 deg south
    # dropped Cape May from 150.7 km to 99.1 km — INSIDE a 100 km buffer by 0.9 km,
    # silently converting a 2-node boundary into a 3-node one. Inserting a support point
    # is not cosmetic: it cost one retired arm +0.18 m of HWM bias.
    #
    # So the buffer is a per-domain fact chosen with MARGIN rather than tuned to a knife
    # edge, and `n_waterlevel_support` is asserted AFTER hydromt has actually selected.
    waterlevel_buffer: int = 100_000
    n_waterlevel_support: int | None = None

    # ── Flux cross-sections (2026-11-14) ─────────────────────────────────────
    #: The ``crsfile`` every staged arm gets as ``sfincs.crs`` (``model.restore_diagnostics``).
    #: The default is the one file every domain has always staged (``barrier`` / ``throat``),
    #: so no existing domain's runs change. nj2 adds sections just inside its two forced cuts and
    #: across the Narrows and the KvK (computed there). An output request, not geometry: outside
    #: the fingerprint.
    flux_crosssections: Path = DATA / "flux_crosssections.crs"

    def frozen_mesh_dir(self) -> Path:
        """``data/frozen_mesh_<mesh_key or name>``."""
        return DATA / f"frozen_mesh_{self.mesh_key or self.name}"

    def bbox_ll(self, buffer_deg: float = 0.0) -> tuple[float, float, float, float]:
        """Region bounding box in WGS-84 as ``(west, south, east, north)``.

        The single source of truth for every download/clip extent, so the acquisition
        scripts re-target a new domain for free. The old repo hand-typed a bbox into
        three separate download scripts, each with a comment reading "update this if
        region.geojson changes" — three separate chances to forget.
        """
        return _bbox_ll(self.region, buffer_deg)


@lru_cache(maxsize=8)
def _bbox_ll(region: Path, buffer_deg: float) -> tuple[float, float, float, float]:
    import geopandas as gpd

    w, s, e, n = gpd.read_file(region).to_crs(4326).total_bounds
    b = buffer_deg
    # Cast off numpy scalars: these values get formatted straight into gdal command
    # lines, and np.float64 reprs ("np.float64(-74.3)") poison them.
    return (
        round(float(w) - b, 6),
        round(float(s) - b, 6),
        round(float(e) + b, 6),
        round(float(n) + b, 6),
    )


# ═════════════════════════════════════════════════════════════════════════════
# v1_monmouth — FROZEN. Port-verification fixture only.
# ═════════════════════════════════════════════════════════════════════════════
# Sandy Hook -> Sea Girt, 547,408 faces. The whole 2026-07/08 campaign was measured on
# it. It is registered here for ONE job: scoring the archived
# `faber-waves-premier` run dir, bit for bit, so the validation port is proved against a
# known answer before any new-domain number is believed. See docs/STATUS.md.
#
# ⚠️ WHAT IS DELIBERATELY ABSENT. No `refinement`, no `mask_overrides`, no
# `always_active_boxes_ll`, no `mesh_key` for building. This domain is never rebuilt —
# `frozen=True` makes `build_static` refuse — so carrying its build-time geography would
# be recording, in live code, a recipe that can no longer be executed. Two of its three
# mask overrides were half-planes that the current `MaskOverride` type cannot even
# express. The recipe is in the archive; see ARCHIVE.md.
_SANDY_HOOK = ObsGauge(
    "sandy_hook",
    -74.0091,
    40.4669,
    "surge",
    "gtsm/noaa_sandy_validation.nc",
    "waterlevel",
    8531680,
    survives_crest=False,
    record_ends="2012-10-29 23:00",
    series_source="his",
    note="NOAA CO-OPS. Died on the RISING limb before Sandy's peak (last read ~2.81 m); "
    "48 of 96 hours are NaN, the whole back half 10-30T00:00..10-31T23:00. Score the "
    "PRE-FAILURE peak. ⚠️ You cannot calibrate a boundary against this gap, because the "
    "data you would validate the fill against IS the gap.",
)
_SSS_SEA_BRIGHT = ObsGauge(
    "usgs_stormtide_sea_bright",
    -73.97304,
    40.37222,
    "surge",
    "gtsm/sandy_storm_tide_nj.nc",
    "stormtide_m",
    2258,
    survives_crest=True,
    note="USGS SSS rapid-deployment wave sensor — the only open-coast record that "
    "survived the peak.",
)
_USGS_SEA_BRIGHT = ObsGauge(
    "usgs_tidal_sea_bright",
    -73.97494,
    40.36557,
    "tide",
    "gtsm/usgs_sandy_tidal_nj.nc",
    None,
    1407600,
    survives_crest=False,
    record_ends="2012-10-29 04:00",
    series_source="his",
    note="Shrewsbury R. ⚠️ NUDGED 21 m into the channel — the published coords snap to a "
    "dry bank. This coordinate is the nudged one, and premier.obs_points_ok asserts it. "
    "Record ends ~10-29 04:00, so tidal range/phase only, not the peak.",
)
_USGS_SHARK = ObsGauge(
    "usgs_tidal_shark_river",
    -74.0261,
    40.1856,
    "tide",
    "gtsm/usgs_sandy_tidal_nj.nc",
    None,
    1407770,
    survives_crest=False,
    record_ends="2012-10-29 04:00",
    # Its his obs point snapped to a +1.79 m DRY BANK, so the map at wet channel cells is
    # the only honest modelled series here. Cost: hourly, so coarser lag resolution.
    series_source="map",
    note="Shark R. Record ends ~10-29 04:00 — pre-storm tide only.",
)

# The NNE barrier axis: the ocean/estuary divide is a sloped easting, not a meridian.
_BARRIER = dict(slope_x0=586_000, slope_y0=4_456_000, slope=0.075)

#: ⚠️ CARRIED VERBATIM, ORDER INCLUDED. Every per-basin number in the archive depends on
#: first-match-wins over exactly this sequence. The port-verification gate compares
#: per-basin values, so a reorder here fails it — which is the point.
_V1_BASIN_RULES = (
    BasinRule(
        "shark_river",
        xmax=584_300,
        ymax=4_450_800,
        why="Fed through Shark River Inlet, so these are a CONVEYANCE test, not an "
        "open-coast one. Split out of south_coast after pooling hid the dammed inlet: "
        "the estuary marks were dry and silently dropped, so the basin reported a "
        "near-perfect -0.055 m bias while the river behind it never wetted at all.",
    ),
    BasinRule(
        "south_coast",
        ymax=4_458_000,
        why="Belmar/Avon ocean front — surge delivered directly. ⚠️ 4 of the 38 scored "
        "marks, and they move by 0.0005 m across FOUR different water-level boundaries "
        "including one that adds +0.115 m uniformly to every boundary cell. They are "
        "hydraulically DISCONNECTED from the boundary in the model, contribute a fixed "
        "-0.53 bias / 0.785 RMSE to every arm, and dilute any pooled score.",
    ),
    BasinRule("sandy_hook_bay", ymin=4_474_000, why="Open Sandy Hook / Raritan Bay."),
    BasinRule(
        "atlantic_oceanfront",
        ymin=4_458_000,
        ymax=4_474_000,
        side=+1,
        **_BARRIER,
        why="Seaward of the Sea Bright barrier axis.",
    ),
    BasinRule(
        "shrewsbury_navesink",
        why="Catch-all: the behind-barrier estuaries — the conveyance test.",
    ),
)

#: v1.5's basins. ⚠️ NOT a superset of `_V1_BASIN_RULES` and deliberately so.
#:
#: 🔴 v1's rule 3 is ``BasinRule("sandy_hook_bay", ymin=4_474_000)`` with NO western
#: bound, because on v1's footprint there was nothing west of Sandy Hook Bay to confuse
#: it with. On v1.5 that same rule swallows the ENTIRE Raritan Bay — the water this
#: domain exists to test — into a basin named after a different one. Carrying the v1
#: tuple over unchanged would have produced per-basin numbers that looked fine and
#: answered nothing. (Same failure mode as a refinement recipe: a gate written for one
#: basin, applied to another, silently does the wrong thing.)
#:
#: So `sandy_hook_bay` is bounded here, and the water it used to absorb becomes
#: `raritan_bay`. ⚠️ CONSEQUENCE: `sandy_hook_bay` does NOT mean the same thing on the
#: two domains, so its per-basin statistics are NOT comparable across them. Compare arms
#: within a domain; that is the only comparison this project makes anyway.
_V1_5_BASIN_RULES = (
    # ── carried VERBATIM from v1, order preserved ────────────────────────────
    BasinRule(
        "shark_river",
        xmax=584_300,
        ymax=4_450_800,
        why="As v1: fed through Shark River Inlet, so a CONVEYANCE test.",
    ),
    BasinRule("south_coast", ymax=4_458_000, why="As v1: Belmar/Avon ocean front."),
    # ── the northern split, NEW in v1.5 ──────────────────────────────────────
    BasinRule(
        "sandy_hook_bay",
        ymin=4_474_000,
        ymax=4_486_000,
        xmin=574_000,
        why="Sandy Hook Bay PROPER. Bounded west at easting 574,000 and north at "
        "4,486,000, unlike v1's unbounded version — see the note above this tuple.",
    ),
    BasinRule(
        "raritan_bay",
        ymin=4_474_000,
        ymax=4_486_000,
        xmax=574_000,
        why="⭐ THE TARGET. Raritan Bay and its NJ shore round to the Arthur Kill "
        "mouth — the water the boundary relocation exists to COMPUTE rather than "
        "force. On v1 these marks fell inside `sandy_hook_bay`.",
    ),
    BasinRule(
        "lower_bay_si_shore",
        ymin=4_486_000,
        why="The Staten Island frontage and the Narrows approach. Entirely NEW water: "
        "every mark here is outside the v1_monmouth footprint, so this basin exists "
        "only because the domain moved.",
    ),
    # ── back to v1's ordering for the southern estuaries ─────────────────────
    BasinRule(
        "atlantic_oceanfront",
        ymin=4_458_000,
        ymax=4_474_000,
        side=+1,
        **_BARRIER,
        why="As v1: seaward of the Sea Bright barrier axis.",
    ),
    BasinRule(
        "shrewsbury_navesink",
        ymin=4_458_000,
        ymax=4_474_000,
        why="As v1's catch-all, but BOUNDED: on v1 this was the unconstrained last "
        "rule, which on v1.5 would collect every northern mark the rules above miss.",
    ),
    BasinRule(
        "unclassified",
        why="🔴 Must stay EMPTY. The rules above are bounded, so this is the alarm for "
        "a mark that fell through every one of them — which means a threshold is wrong, "
        "not that a new basin was discovered.",
    ),
)


V1_MONMOUTH = Domain(
    name="v1_monmouth",
    region=DATA / "region_v1_monmouth.geojson",
    epsg=32618,
    latitude=40.32,
    mask_zmin=-10.0,
    frozen=True,
    obs_gauges=(_SANDY_HOOK, _SSS_SEA_BRIGHT, _USGS_SEA_BRIGHT, _USGS_SHARK),
    open_coast_max_y=4_476_000,
    hwm_rules=_V1_BASIN_RULES,
    plot_window=(578_500, 592_000, 4_462_000, 4_482_000),
    map_windows={
        "domain": None,
        "shrewsbury": (578_500, 592_000, 4_462_000, 4_482_000),
        "sandy_hook": (574_000, 592_000, 4_468_000, 4_486_000),
        "shark": (573_000, 588_000, 4_442_000, 4_456_000),
    },
    # Battery 20.0 km, Atlantic City 92.5 km, Cape May 150.7 km => 2 support points.
    # This reproduces the archived premier's boundary exactly.
    waterlevel_buffer=100_000,
    n_waterlevel_support=2,
)


# ═════════════════════════════════════════════════════════════════════════════
# v1_5_raritan — REGISTERED AND FROZEN (2026-08-14)
# ═════════════════════════════════════════════════════════════════════════════
# The domain this repo exists to build: the boundary relocated OUT of Raritan Bay, so
# Lower Bay / Raritan Bay / Sandy Hook Bay are COMPUTED rather than forced. One ocean
# boundary (the Atlantic contour wrapped around Sandy Hook, closing on Rockaway Point)
# plus two short forced cross-sections at Verrazzano Narrows and Arthur Kill. Staten
# Island south shore is a declared land boundary; Jamaica Bay is excluded.
#
# Frozen mesh: data/frozen_mesh_v1_5_raritan_z10 — fingerprint faces=696230
# boundary_edges=1652 sha(z,mask)=2a23667dd16e449c, pinned in premier.EXPECTED.
# Both pre-polygon gates (NACCS coverage at the cuts; interior gauges surviving the
# crest) passed 2026-08-13 — the record is in docs/STATUS.md.

# ── v1.5 interior gauges: the USGS storm-tide (SSS) water-level units ─────────────
# Gate 2. These are what make "Raritan Bay is COMPUTED, not forced" testable at all.
# Series live in data/gtsm/sandy_storm_tide_raritan.nc — a SEPARATE file from
# sandy_storm_tide_nj.nc, which feeds the frozen v1_monmouth port fixture.
#
# 🔴 EVERY ONE IS MOUNTED ABOVE NORMAL WATER and reads its own floor below that; the
# downloader masks those samples to NaN. `above_floor` records how much of each raw
# record survives, because a long record is NOT a usable record here.
#
# ⚠️ COORDINATES ARE NUDGED into water, like `usgs_tidal_sea_bright`. The published
# positions sit on bulkheads with a bed of +0.45..+1.26 m; each is moved 7-34 m to the
# nearest cell at <= -1.0 m. At 25-50 m cell size that is well under one cell, so the
# nudge is insurance, not a fix — if `point_zb` still comes back dry after the mesh is
# built, switch that gauge to `series_source="map"` (see `usgs_tidal_shark_river`).
_SSS_GREAT_KILLS = ObsGauge(
    "sss_great_kills",
    -74.127762,
    40.543441,
    "surge",
    "gtsm/sandy_storm_tide_raritan.nc",
    "stormtide_m",
    2295,
    survives_crest=True,
    series_source="his",
    note="SSS-NY-RIC-004WL. ⭐ THE interior holdout: 8.85 km from the nearest arm, so "
    "it scores water the model COMPUTES. Floor 1.97 m NAVD88, 13.7% of the raw record "
    "above it (n=112 six-min points) — peak-worthy, thin for tide. Observed peak "
    "3.99 m. ⚠️ NACCS itself runs 0.35-0.39 m low here; that is a source-product fact "
    "and does NOT enter this model, which computes this water. ⚠️ 2026-09-21: the 2012 "
    "record probably reads ~0.2 m HIGH (datum-like: +0.27 vs NOAA Sandy Hook at slack "
    "pre-storm high water on the upwind shore, +0.10 at the same site in 2016; no waves "
    "at the sensor). Cause unproven, series NOT altered — read a peak error here with "
    "that in mind. STATUS 09-21.",
)
_SSS_ARTHUR_KILL = ObsGauge(
    "sss_arthur_kill_mouth",
    -74.230355,
    40.501682,
    "surge",
    "gtsm/sandy_storm_tide_raritan.nc",
    "stormtide_m",
    2294,
    survives_crest=True,
    series_source="his",
    note="SSS-NY-RIC-003WL. Best-covered unit of the set — floor 0.54 m, 57.5% above "
    "(n=614), tidal peaks resolved. ⚠️ 1.67 km from the arthur_kill arm, so it is a "
    "FORCING-ADJACENT diagnostic, not an independent holdout. Observed peak 3.81 m.",
)
_SSS_NARROWS_SI = ObsGauge(
    "sss_narrows_si",
    -74.059676,
    40.593873,
    "surge",
    "gtsm/sandy_storm_tide_raritan.nc",
    "stormtide_m",
    2291,
    survives_crest=True,
    series_source="his",
    note="SSS-NY-RIC-001WL. ⚠️ 0.87 km from the narrows arm — a forcing-product "
    "diagnostic only, the same standing the Battery has. Floor 1.28 m, 19.8% above.",
)
_SSS_NARROWS_BKLN = ObsGauge(
    "sss_narrows_bkln",
    -74.011806,
    40.580262,
    "surge",
    "gtsm/sandy_storm_tide_raritan.nc",
    "stormtide_m",
    2270,
    survives_crest=True,
    series_source="his",
    note="SSS-NY-KIN-001WL. 3.46 km from the narrows arm — marginal. Floor 0.62 m, "
    "48.4% above (n=524), tidal peaks resolved.",
)
# ⚠️ DELIBERATELY ABSENT: SSS-NJ-MID-001WL (2255), S Raritan Bay. The bed under it is
# +1.45 m at the point and +1.78 m median within 150 m — it is sited on ground that is
# ABOVE ordinary water, so only 1.9% of its record clears its 1.75 m floor and its
# 30-min still-water mean averages across a partly-DRY window. It is an HWM with a
# clock, not a gauge. Score it as an HWM (peak >= 3.57 m); a declared-but-meaningless
# gauge looks like coverage.

# ── The v1 southern estuary gauges, RE-NUDGED for v1.5's mesh ────────────────────────
# 🔴 THE v1 COORDINATES DO NOT TRANSFER, AND THE FAILURE IS SILENT.
# v1.5 refines the quadtree differently in the southern estuaries, so all three of v1's
# points land on DRY BANKS here — measured on the sealed template, bed +3.48 / +4.42 /
# +3.57 m. That is precisely the scar `premier.obs_points_ok` was generalised for: a bank
# cell only wets during the storm, so every pre-storm tide and phase metric returns NaN
# without ever raising. `usgs_tidal_sea_bright` carries a 21 m nudge that was tuned on v1's
# faces and is worth nothing on these.
#
# So each gauge gets its OWN v1.5 entry, nudged to the nearest `mask==1` face with bed
# < −1.0 m. They cannot reuse the v1 constants: those coordinates are asserted against
# `v1_monmouth`'s own sfincs.obs by `obs_points_ok`, and the port fixture is pinned to them.
#
# | gauge | nudge | v1.5 bed | v1 bed |
# |---|---|---|---|
# | usgs_tidal_sea_bright | 24.8 m | −4.20 | −4.33 (21 m) |
# | usgs_tidal_shark_river | 35.0 m | −2.22 | map-sourced on v1 |
# | usgs_stormtide_sea_bright | 105.9 m | −1.19 | published coords |
#
# ⚠️ The open-coast SSS nudge is the big one — 105.9 m, because the nearest wet face is
# offshore of the beach it sits on. Its published cell is +3.48 m and would wet by only
# ~0.9 m at Sandy's observed 4.4 m peak there; a barely-wet cell is a bad place to read a
# modelled crest. 106 m of open coast is flat compared with that, but it IS a nudge across
# the surf zone and the comparison should be read as "the model's nearshore level", not
# "the model at the sensor".
_V15_SSS_SEA_BRIGHT = ObsGauge(
    "usgs_stormtide_sea_bright",
    -73.97200,
    40.37275,
    "surge",
    "gtsm/sandy_storm_tide_nj.nc",
    "stormtide_m",
    2258,
    survives_crest=True,
    series_source="his",
    note="USGS SSS rapid-deployment sensor, Sea Bright — the only open-coast record that "
    "survived the peak. ⚠️ NUDGED 105.9 m offshore onto a −1.19 m face; the published "
    "point is a +3.48 m bank on this mesh. Read as nearshore level, not at-sensor.",
)
_V15_USGS_SEA_BRIGHT = ObsGauge(
    "usgs_tidal_sea_bright",
    -73.97523,
    40.36554,
    "tide",
    "gtsm/usgs_sandy_tidal_nj.nc",
    None,
    1407600,
    survives_crest=False,
    record_ends="2012-10-29 04:00",
    series_source="his",
    note="Shrewsbury R. ⚠️ NUDGED 24.8 m into the channel (bed −4.20 m) — this is v1.5's "
    "OWN nudge, not v1's 21 m one, which lands on a +4.42 m bank here. Record ends "
    "~10-29 04:00, so tidal range/phase only, not the peak.",
)
_V15_USGS_SHARK = ObsGauge(
    "usgs_tidal_shark_river",
    -74.02597,
    40.18530,
    "tide",
    "gtsm/usgs_sandy_tidal_nj.nc",
    None,
    1407770,
    survives_crest=False,
    record_ends="2012-10-29 04:00",
    # v1 had to fall back to `series_source="map"` here because its obs point snapped to a
    # +1.79 m bank. v1.5 has a wet face 35 m away, so this one can be scored off `his` at
    # 10-min instead of hourly — strictly better resolution for tidal phase.
    series_source="his",
    note="Shark R. ⚠️ NUDGED 35.0 m onto a −2.22 m face. Record ends ~10-29 04:00 — "
    "pre-storm tide only.",
)

#: ⚠️ PROVISIONAL — registered 2026-08-13 so `scripts/probe_mesh_size.py` can measure the
#: mesh BEFORE the subgrid is paid for. It is deliberately INCOMPLETE: no `obs_gauges`,
#: no `hwm_rules`, no fingerprint in `premier.EXPECTED`. Those do not affect the face
#: count, and registering them half-done would be worse than leaving them absent —
#: a declared-but-unfed gauge looks like coverage.
#:
#: 🔴 DO NOT RUN AN EXPERIMENT ON THIS YET. `premier` has no fingerprint for it, so the
#: staging guard cannot tell a correct mesh from a drifted one, which is the exact
#: condition that once produced a full sweep of scientifically void results.
V1_5_RARITAN = Domain(
    name="v1_5_raritan",
    # 🔴 THE HAND-DRAWN ring, not a generated one. Drawn in QGIS over Esri imagery +
    # CUDEM, 2026-08-13; 40 vertices, 2,281 km². `scripts/validate_region_v1_5.py` (retired 2026-09-21, in git history;
    # the domain is frozen) was its gate and had NO write path — the generator that used to own this filename was
    # retired precisely because it would have overwritten the only copy of the geometry.
    region=DATA / "region_v1_5_raritan_edited.geojson",
    refinement=DATA / "quadtree" / "refinement_v1_5_raritan.geojson",
    epsg=32618,
    latitude=40.40,
    mask_zmin=-10.0,
    mesh_key="v1_5_raritan_z10",
    obs_gauges=(
        _SSS_GREAT_KILLS,
        _SSS_ARTHUR_KILL,
        _SSS_NARROWS_SI,
        _SSS_NARROWS_BKLN,
        _SANDY_HOOK,
        _V15_SSS_SEA_BRIGHT,
        _V15_USGS_SEA_BRIGHT,
        _V15_USGS_SHARK,
    ),
    # ── The arm whitelist. A mask==2 cell outside all three is a BUILD ERROR. ──
    # Boxes are padded around each cut so they contain every BC cell it produces, and
    # are DISJOINT — the ocean box stops at easting 593,125 / northing 4,490,496, well
    # south-east of both estuary cuts.
    boundary_arms=(
        BoundaryArm(
            "ocean",
            (580_926, 4_443_729, 593_125, 4_490_496),
            # AS BUILT 2026-08-14 on probe_mesh_v1_5_fix3: 1,187 cells, in 2 runs
            # (1,170 + 17) separated by the Breezy Point spit — see STATUS 3c/3d, that
            # split is real sand and is NOT a defect.
            min_cells=1_000,
            max_cells=1_400,
            why="The Atlantic side, inherited from v1 unchanged (same southern limit, "
            "lat 40.150) and continued ~3.3 km north to close on Rockaway Point. v1's "
            "own mask==2 already ran at lon -73.936..-73.947 up to its north edge at "
            "40.5202, so this is a CONTINUATION, not new geometry.",
        ),
        BoundaryArm(
            "narrows",
            (577_851, 4_493_651, 583_315, 4_497_041),
            min_cells=45,
            max_cells=85,  # as built 2026-08-14: 61 cells, 1 run
            why="Verrazzano Narrows, ~1.9 km. Carries the Upper Bay + Hudson tidal "
            "prism. ⚠️ Must stay a WATER-LEVEL boundary: a discharge BC over-determines "
            "a tidal strait (its flux is a RESPONSE to the level difference across it) "
            "and destroys the audit, since Q(t) here is the validation.",
        ),
        BoundaryArm(
            "arthur_kill",
            (561_016, 4_482_616, 564_384, 4_485_197),
            # 🔴 RE-BRACKETED 2026-08-14, and the old [15..300] is why this matters.
            # Until the CoNED tier landed this arm was 59 cells in TWO runs — 24 real
            # plus 35 spawned by cudem_nj's phantom water at Ward Point — and 59 sailed
            # through [15..300] without comment. A bracket wide enough to admit the
            # defect it exists to catch is not a bracket. As built: 24 cells, 1 run.
            min_cells=16,
            max_cells=40,
            why="The Arthur Kill MOUTH at Perth Amboy / Ward Point, ~1.46 km. Cut here "
            "rather than at the Kill Van Kull junction (2026-08-13): the north cut had "
            "NO NACCS support within 9.56 km, the mouth has a point at 0.21 km. ⚠️ This "
            "walls off the Raritan Bay <-> Newark Bay exchange and forces ~1 km of "
            "Raritan shoreline — a milder instance of the defect v1.5 fixes, so do not "
            "claim the interior is WHOLLY computed.",
        ),
    ),
    # 🔴 THE CLOSURE CORRIDOR. ONE box, ~1.8 km wide, along the whole 11.13 km cut
    # from the isobath's easternmost point to Rockaway Point.
    #
    # WHY A CORRIDOR AND NOT PER-CHANNEL PATCHES. Measured off CUDEM, **28% of the
    # closure is deeper than mask_zmin**, in FIVE separate runs (0.19-1.31 km; the
    # deepest reaches -27.2 m in the Ambrose Channel). `create_active` would deactivate
    # every one, so the closure would be a dashed line rather than a cut, with the gaps
    # sited exactly on the deepest, highest-conveyance ground. An earlier attempt boxed
    # the two biggest runs individually; that leaves three more gaps AND gives each box
    # its own active/inactive rim for `create_boundary` to trace. One continuous
    # corridor yields ONE continuous boundary.
    #
    # `_fill_inactive_holes` cannot do this job: it fills INTERIOR holes, and these sit
    # on the region edge (finding 9 — the topological fill and this box list are used
    # TOGETHER, never one alone).
    #
    # Not a knife edge: the corridor clears the cut by ~500 m on each side, and any
    # half-width from ~200 m to ~1 km closes the same five gaps.
    always_active_boxes_ll=(
        # ⭐ THE BAY. Raritan + Lower + Sandy Hook Bay, active at ANY depth.
        #
        # This is the fix for the tangle, and it is a STATEMENT rather than a patch:
        # "bay water is in the domain, however deep it is." Without it `mask_zmin`
        # deactivates the dredged channels (Ambrose to -27 m, Chapel Hill, Raritan
        # Reach), `_fill_inactive_holes` cannot reach them because they stay CONNECTED
        # to the sea through the bay mouth (finding 9, exactly), and `create_boundary`
        # then rings every channel with imposed ocean level inside the water this
        # domain exists to COMPUTE.
        #
        # ⚠️ Generous on purpose and safe to be so: `include_polygon` only ever ADDS
        # active cells, land above `mask_zmin` is active already, and the region clip
        # runs AFTER `create_active`, so anything outside the ring is removed anyway.
        # The only cells this changes are bay water deeper than -10 m.
        # 🔴 NORTH EDGE IS 40.6125, NOT 40.60, AND THAT NUMBER IS LOad-BEARING.
        # At 40.60 this box's own north edge cut straight across the Verrazzano Narrows
        # approach. The Narrows is ~30 m deep, so above the box `create_active(zmin=-10)`
        # deactivated the channel, and `create_boundary` traced the BOX EDGE instead of
        # the drawn cut: the narrows arm came out as an L — a 3 km limb sitting along
        # lat 40.6005 plus a stub of the real cut — 209 cells instead of a clean line,
        # ~670 m south of the Verrazzano Bridge the cut was drawn on.
        # The ring's northernmost vertex is lat 40.61090, so 40.6125 clears it; the
        # region clip runs AFTER create_active, so extending the box cannot pull in
        # anything outside the drawn ring.
        # West edge -74.32 rather than -74.30: PRECAUTIONARY SLACK, not a fix.
        # ⚠️ Measured 2026-08-14 — moving it changed the mask by exactly ZERO cells, and
        # the reasoning that motivated it was wrong. The old -74.30 edge sat 34 m east of
        # the ring's westernmost vertex (-74.30043), so it did clip a sliver of the
        # Raritan crossing, but the bed there is ~-2 m — above `mask_zmin` — so nothing
        # was being deactivated. A probe at -74.303 reading mask==0 was the REGION CLIP
        # (the ring ends at -74.3004), not this box.
        # Kept anyway because it is free and it is insurance: if a future carve deepened
        # that reach past -10 m, the -74.30 edge WOULD deactivate the channel a few tens
        # of metres from where the Raritan discharge is imposed. Safe for the same reason
        # the north edge is — include_polygon only ADDS active cells, and the region clip
        # runs afterwards, so nothing outside the drawn ring can survive it.
        (-74.32, 40.42, -73.93, 40.6125),
        # The closure corridor, ~1.8 km wide along the 11.13 km cut. Still needed:
        # 28% of the cut is deeper than mask_zmin and it runs east of the bay box.
        (-73.9522, 40.4450, -73.9304, 40.5547),
    ),
    # 🔴 THE GROUND CUDEM LOST. Both boxes sit on the Tottenville / Ward Point headland,
    # which `cudem_nj` truncates at lat 40.49982 and backfills as -3 to -5.5 m of bay, and
    # which no other tier covers: `nj_10ft_dem` is NEW-JERSEY-ONLY and this is New York, so
    # without `coned_sw_raritan` the bed here falls to 50 m GMRT and reads ~0.
    #
    # These assert what the ground IS. Delete the CoNED tier, order it below `cudem_nj`,
    # mis-clip its box, or let a future stack edit shadow it, and the build stops here
    # instead of quietly flooding a public park and splitting the arthur_kill arm in two.
    #
    # Thresholds are well below the measured bed (CoNED reads +7.6 m minimum in the park
    # box, +1.6 m in the headland box) so these fail on a REGRESSION, not on resampling.
    dry_land_boxes_ll=(
        (
            "conference_house_park",
            (-74.2528, 40.5012, -74.2502, 40.5026),
            2.0,
            "Conference House Park, Tottenville — dry NYC parkland that the merged bed "
            "reported as -0.06 m (50 m GMRT) before the CoNED tier existed.",
        ),
        (
            "ward_point_headland",
            (-74.2492, 40.4983, -74.2465, 40.4996),
            0.5,
            "The Ward Point headland itself — the southernmost land in New York State, "
            "~230 m of which cudem_nj omits. The drawn ring runs along its shore, and "
            "when this reads as water the arthur_kill arm breaks into two runs.",
        ),
    ),
    # 🔴 The Raritan River cut is a DISCHARGE boundary, so a water-level BC across it is a
    # build-time error. An imposed ocean level across a tidal river PUMPS it — the mirror
    # of the free-outflow face that drained the Navesink — and it would also fight the
    # inflow. Deliberately NOT a `boundary_arms` entry: arms are where mask==2 is allowed,
    # and here it never is. Both mechanisms are wanted (the arm whitelist demotes; this is
    # the alarm that says the demotion still happened).
    #
    # ⚠️ The cut is at lon -74.2997, lat 40.5065..40.5115 — inside the segment NORTH of the
    # 1.79 km one that was long recorded as "the Raritan cut" and is dry ground end to end.
    no_waterlevel_boxes=(
        NoWaterLevelBox(
            "raritan_cut",
            (558_700, 4_484_000, 560_500, 4_485_000),
            why="The tidal Raritan River at the domain's west limit takes a river "
            "discharge, never an imposed level. Stops ~300 m clear of the arthur_kill "
            "arm box, which starts at easting 561,016.",
        ),
    ),
    discharge_geodataset="usgs_sandy_discharge_v1_5",
    hwm_geojson=DATA / "validation_v1_5" / "sandy_hwms_v1_5.geojson",
    # Own MOTF render: the archived sheet was rendered on the v1_monmouth bbox and
    # stops at lat 40.5283 — the Narrows and the upper SI shore were silently unscored.
    # Built by `NJ_DOMAIN=v1_5_raritan python scripts/download_sandy_motf_extent.py`.
    motf_tif=DATA / "validation_v1_5" / "sandy_motf_extent_v1_5.tif",
    # The MOTF source layer is NEW JERSEY ONLY and renders NY land as 0 = confidently
    # dry, so every model-wet pixel there booked a false alarm the sheet cannot
    # adjudicate. Boxes validated 2026-08-20 against the nj_10ft_dem footprint (an
    # NJ-only product, so its data extent IS the NJ-land discriminator): 0 NJ pixels
    # inside either box; Ward Point (40.4961) and all SI shore contained; Perth Amboy
    # (west of the Arthur Kill) untouched. 4.50 km² of scored land removed on the
    # archived sheet; the brooklyn_rockaway box only bites on the v1.5 render, which
    # reaches past lat 40.53.
    motf_exclude_boxes_ll=(
        (
            "staten_island",
            (-74.2525, 40.4870, -74.030, 40.6500),
            "NY land east of the Arthur Kill — outside the NJ-only MOTF layer, reads "
            "as fake-dry. West edge splits the Kill: Ward Point (SI, -74.249) in, "
            "Perth Amboy (NJ, -74.256 and west) out.",
        ),
        (
            "brooklyn_rockaway",
            (-74.0300, 40.5300, -73.850, 40.6500),
            "Brooklyn / Rockaway shore — NY land on the v1.5 render north of the "
            "archived sheet's 40.5283 cutoff.",
        ),
    ),
    hwm_rules=_V1_5_BASIN_RULES,
    # 🔴 THIS IS THE COUNT FOR THE **BASE** FORCING (`noaa_sandy_nj`), NOT FOR NACCS.
    # The template is built from BaseConfig, whose water level is the NOAA gauge set, and
    # each arm then swaps in its own source. hydromt picks NOAA gauges by BUFFERING the
    # region, so this is the number that catches an extra gauge silently appearing when
    # the domain is extended — which is exactly what it is for.
    # Measured during the 2026-08-14 template build: `[bnd] 2 water-level support point(s)`.
    #
    # ⚠️ The NACCS arms force from 71 points, and that number belongs on the ARM
    # (`Experiment.n_waterlevel_support`), never here: relaxing this value would disable
    # the guard for every other arm on the domain. It was briefly set to 71 here, and the
    # template build failed loudly rather than quietly forcing from the wrong set — the
    # guard working as designed.
    n_waterlevel_support=2,
    open_coast_max_y=4_476_000,
    plot_window=(556_000, 596_000, 4_476_000, 4_500_000),
    map_windows={
        "domain": None,
        "raritan": (556_000, 596_000, 4_476_000, 4_500_000),
        "narrows": (574_000, 586_000, 4_490_000, 4_500_000),
        "arthur_kill": (556_000, 570_000, 4_478_000, 4_490_000),
        "sandy_hook": (574_000, 592_000, 4_468_000, 4_486_000),
    },
    waterlevel_buffer=100_000,
)


# ═════════════════════════════════════════════════════════════════════════════
# v2_barnegat — FROZEN ARCHIVE FIXTURE, registered 2026-08-20 for SCORING ONLY
# ═════════════════════════════════════════════════════════════════════════════
# The archive's v1-plus-Barnegat-lobe domain (nj_coast_sfincs/nj_sfincs/domain.py:550).
# Its five kept runs (8.79 GB of sfincs_map.nc) had NO metrics.csv anywhere — their
# scores existed only as prose in the archived campaign logs, so trimming the maps
# would have made them unre-scorable forever. This entry exists so the bight scorer
# can bank a CSV first (scripts/score_v2_barnegat.py, retired 2026-10-15, in git history); the maps are then trimmable.
#
# frozen=True: staged and scored, never built — the frozen mesh was deliberately not
# ported (ARCHIVE.md). Only the fields the SCORER touches are populated; build-time
# fields (mask overrides, always-active boxes, refinement) stay in the archive with
# the mesh they describe. region is a data/ symlink into the read-only archive.
# The archived sandy_hwms.geojson (95 marks) and sandy_motf_extent.tif were both
# built on the V2 bbox (lat 39.69–40.53) — the defaults are exactly right here,
# which is also WHY v1_monmouth could score against them all along.

_BB_MANTOLOKING = ObsGauge(
    "usgs_tidal_bb_mantoloking",
    -74.0544444,
    40.0405556,
    "surge",
    "gtsm/usgs_sandy_tidal_nj.nc",
    None,
    1408168,
    survives_crest=True,
    note="Barnegat Bay at Mantoloking. 721 pts, complete through the peak. Observed "
    "peak 2.11 m NAVD88 at 2012-10-30 06:18 UTC — 0.52 m HIGHER and ~6 h LATER than "
    "Barnegat Light at the inlet; the pair constrains bay conveyance.",
)
_BB_BARNEGAT_LIGHT = ObsGauge(
    "usgs_tidal_bb_barnegat_light",
    -74.1105556,
    39.7608333,
    "surge",
    "gtsm/usgs_sandy_tidal_nj.nc",
    None,
    1409125,
    survives_crest=True,
    note="Barnegat Bay at Barnegat Light, just inside the inlet. Observed peak 1.59 m "
    "NAVD88 at 2012-10-30 00:24 UTC. Inside the 6 km buffer to the artificial "
    "Manahawkin south edge, so it is also the check on that boundary.",
)
_SSS_BARNEGAT_INLET = ObsGauge(
    "usgs_stormtide_barnegat_inlet",
    -74.104167,
    39.763611,
    "surge",
    "gtsm/sandy_storm_tide_nj.nc",
    "stormtide_m",
    2260,
    survives_crest=True,
    note="USGS SSS-NJ-OCE-001WV, in Barnegat Inlet itself. Peak 1.65 m NAVD88 at "
    "2012-10-30 00:00 — corroborates Barnegat Light (1.59 m at 00:24) from ~1 km.",
)

# Sloped divider fitted to the barrier's bay-side shore between Barnegat and
# Manasquan Inlets (x = 576,000 + 0.160*(y - 4,402,000)) — ported verbatim from the
# archive so the basin split reproduces its campaign's.
_S_BARRIER = dict(slope_x0=576_000, slope_y0=4_402_000, slope=0.160)
_V2_SOUTH_RULES = (
    BasinRule(
        "manasquan",
        xmax=582_600,
        ymin=4_434_000,
        ymax=4_443_000,
        why="Manasquan River estuary, behind the inlet — a conveyance basin.",
    ),
    BasinRule(
        "barnegat_barrier",
        ymax=4_444_000,
        side=+1,
        **_S_BARRIER,
        why="Ocean-front barrier: Island Beach, Bay Head/Mantoloking and the "
        "north end of LBI. Includes the Mantoloking breach zone.",
    ),
    BasinRule(
        "barnegat_bay",
        ymax=4_444_000,
        why="The lagoon and its mainland shore — behind-barrier, so the "
        "conveyance test for Barnegat and Manasquan Inlets.",
    ),
)

V2_BARNEGAT = Domain(
    name="v2_barnegat",
    region=DATA / "region_v2_barnegat.geojson",
    epsg=32618,
    latitude=40.11,  # domain mean, (39.70 + 40.52) / 2 — the archive's value
    frozen=True,
    obs_gauges=(
        _SANDY_HOOK,
        _SSS_SEA_BRIGHT,
        _USGS_SEA_BRIGHT,
        _USGS_SHARK,
        _BB_MANTOLOKING,
        _BB_BARNEGAT_LIGHT,
        _SSS_BARNEGAT_INLET,
    ),
    open_coast_max_y=4_476_000,
    hwm_rules=_V2_SOUTH_RULES + _V1_BASIN_RULES,
    plot_window=(578_500, 592_000, 4_462_000, 4_482_000),
    # Battery 20.0 km, AC 39.6 km, Cape May 99.1 km — 100 km would admit Cape May by
    # 0.9 km. The archive chose 60 km with ~20 km margin either side; kept verbatim.
    waterlevel_buffer=60_000,
    n_waterlevel_support=2,
)


# ═══════════════════════════════════════════════════════════════════════════════
# v3 — the full Jersey shore, Raritan Bay -> Cape May. BUILDING (polygon drawn, no mesh).
# ═══════════════════════════════════════════════════════════════════════════════
# The ring: `data/region_v3_EDITED_inland.geojson` (user, QGIS, 2026-08-24). v1.5's three
# FORCED cuts verbatim (ocean arm, Narrows, Arthur Kill mouth); the landward edge runs
# through the head of tide of every southern river (Metedeconk, Toms, Wading, Mullica,
# Great Egg, Tuckahoe) so every river crossing is DRY — no water-level BC on any river,
# discharge sources at the gauges, inside. ⚠️ A dry crossing is still an OUTFLOW edge
# (every dry edge cell is, OUTFLOW_MAX_BED) and drains once water reaches it — hence the
# Tuckahoe wall below and FINDINGS §50/§53. The Cape May Canal is NOT cut: the
# ring leaves land north of the canal's Delaware Bay mouth (NOAA 8536110 sits on it) and
# a forced wedge in Delaware Bay rounds Cape May Point. Gate: scripts/validate_region_v3.py (retired 2026-10-15, in git history)
# (exit 0, 17 declared reaches, zero river reaches). docs/STATUS.md has the measurements.
#
# ⚠️ `n_waterlevel_support` stays UNSET until hydromt selects on the real mesh: Cape May
# is INSIDE the ring (on the canal mouth), so the base NOAA count should become 3 —
# ASSERT it at the template build, do not declare it. `boundary_arms` come from the
# mesh probe (Step 2 of the build plan); `hwm_rules` from the v3 HWM pull.
#: v3 bed, top tier first (hydromt: earlier wins). Same ORDER as DEFAULT_ELEVATION_LIST
#: with the v3 pulls substituted; the archived carving tiers stay because they are
#: NoData outside their surveyed channels (ehydro_south = Barnegat Inlet + Manasquan +
#: Metedeconk channels, lat 39.66-40.11). ehydro_south_v3 goes on top: it is the only
#: measurement of the bed under the Cape May Canal, which the ring's forcing depends on.
V3_ELEVATION_LIST: tuple[dict, ...] = (
    {"elevation": "ehydro_south_v3"},
    {"elevation": "ehydro_raritan_ak"},
    {"elevation": "ehydro_nj"},
    {"elevation": "ehydro_south"},
    {"elevation": "shrewsbury_ehydro_2015"},
    {"elevation": "usace_nj_2010_v3"},
    {"elevation": "coned_sw_raritan"},
    {"elevation": "cudem_nj_v3"},  # the archive's 1/9" CUDEM, with local overviews
    {"elevation": "nj_10ft_dem_v3", "zmin": 0.001},
    {"elevation": "cudem13_v3"},
    {"elevation": "gmrt_v3"},
)


# ── v3 validation ─────────────────────────────────────────────────────────────
# Wired 2026-08-26 (the freeze). The northern eight are v1.5's VERBATIM (same files,
# same notes); the south is the 2026-08-24 pulls. Names are unique substrings for the
# his matcher. Pre-registration (STATUS): the interior holdouts are Atlantic City and
# the southern USGS/STN gauges; ⚠️ Cape May 8536110 sits ON the wedge forcing line at
# the canal mouth, so it is a FORCING diagnostic like the Battery on v1.5, never a
# holdout. Sluice Creek 1411435 is on the Delaware Bay side outside the ring — not
# listed. STN 2245 / 2261 read 4.47 / 4.45 m at their FIRST sample (STATUS 08-24): not a
# surge shape, not listed; 2248 has 3 h — not listed.
_V3_USGS = "gtsm/usgs_sandy_tidal_v3.nc"
_V3_STN = "gtsm/sandy_storm_tide_south.nc"
_NOAA_ATLANTIC_CITY = ObsGauge(
    "noaa_atlantic_city",
    -74.4181,
    39.3550,
    "surge",
    "gtsm/noaa_sandy_validation.nc",
    "waterlevel",
    8534720,
    survives_crest=True,
    series_source="his",
    note="NOAA CO-OPS 8534720, Steel Pier. ⭐ THE southern interior holdout: hourly, "
    "complete, observed peak 1.88 m NAVD88 at 10-30 00:00. Sits ~1.8 km inside the ocean "
    "arm, so it tests the nearshore/setup step the boundary product does not carry.",
)
_NOAA_CAPE_MAY = ObsGauge(
    "noaa_cape_may",
    -74.9600,
    38.9683,
    "surge",
    "gtsm/noaa_sandy_validation.nc",
    "waterlevel",
    8536110,
    survives_crest=True,
    series_source="his",
    note="NOAA CO-OPS 8536110, Cape May Harbor / canal mouth. ⚠️ ON THE WEDGE FORCING "
    "LINE — a forcing-product diagnostic (CLAUDE.md §6), NOT a model holdout. Observed "
    "peak 1.75 m at 10-29 13:00 (the Delaware Bay side peaks half a day before the coast).",
)


def _usgs_v3(
    name, lon, lat, sid, kind="surge", survives=True, record_ends=None, note=""
):
    return ObsGauge(
        name,
        lon,
        lat,
        kind,
        _V3_USGS,
        None,
        sid,
        survives_crest=survives,
        record_ends=record_ends,
        series_source="his",
        note=note,
    )


_V3_USGS_GAUGES = (
    _usgs_v3(
        "usgs_tidal_mantoloking",
        -74.0544,
        40.0406,
        1408168,
        note="01408168 Barnegat Bay at Mantoloking. Complete through the window; "
        "peak 2.11 m at 10-30 06:18 — the bay peaks HOURS after the coast, and the "
        "Mantoloking breach is 1 km away. Barnegat/Manasquan conveyance holdout.",
    ),
    _usgs_v3(
        "usgs_tidal_barnegat_light",
        -74.1106,
        39.7608,
        1409125,
        note="01409125 Barnegat Bay at Barnegat Light, inside the inlet. Peak 1.59 m "
        "at 10-30 00:24. Complete.",
    ),
    _usgs_v3(
        "usgs_tidal_ship_bottom",
        -74.1858,
        39.6542,
        1409146,
        note="01409146 East Thorofare at Ship Bottom (LBI bay side). ⚠️ 596 of 1081 "
        "samples and its recorded peak (1.02 m, 10-29 02:54) is the pre-storm tide — "
        "the crest is in a GAP. Score with care; the peak comparison is not valid.",
    ),
    _usgs_v3(
        "usgs_tidal_tuckerton",
        -74.3247,
        39.5089,
        1409335,
        note="01409335 Little Egg Inlet near Tuckerton. Peak 1.59 m at 10-30 04:00. "
        "841 samples, through the window.",
    ),
    _usgs_v3(
        "usgs_tidal_absecon_creek",
        -74.5000,
        39.4231,
        1410510,
        note="01410510 Absecon Creek at Absecon — head of the Absecon back bay. Peak "
        "1.87 m at 10-30 04:00 (Absecon src is upstream; check dist_nearest_src_m).",
    ),
    _usgs_v3(
        "usgs_tidal_inside_thorofare",
        -74.4569,
        39.3536,
        1410560,
        note="01410560 Inside Thorofare at Atlantic City — the AC back bay, 3.5 km "
        "from the NOAA ocean-side gauge: the ocean-vs-bay pair. Peak 1.71 m at "
        "10-30 04:00.",
    ),
    _usgs_v3(
        "usgs_tidal_absecon_channel",
        -74.4236,
        39.3778,
        1410600,
        kind="tide",
        survives=False,
        record_ends="2012-10-29 03:54",
        note="01410600 Absecon Channel at Atlantic City. DIED 10-29 03:54 on the "
        "rising limb — pre-storm tide only.",
    ),
    _usgs_v3(
        "usgs_tidal_ocean_city",
        -74.5756,
        39.2858,
        1411320,
        note="01411320 Great Egg Harbor Bay at Ocean City (9th St bridge). Peak "
        "2.21 m at 10-30 00:00 — the highest southern gauge. 601 samples.",
    ),
    _usgs_v3(
        "usgs_tidal_sea_isle",
        -74.6978,
        39.1578,
        1411350,
        note="01411350 Ludlum Thorofare at Sea Isle City. ⚠️ Recorded peak 1.58 m at "
        "10-29 01:18 is the pre-storm tide; the crest is likely in a gap (841 samples "
        "but check before scoring the peak).",
    ),
    _usgs_v3(
        "usgs_tidal_avalon",
        -74.7419,
        39.1086,
        1411355,
        note="01411355 Ingram Thorofare at Avalon. Peak 1.14 m at 10-30 04:00 — LOW "
        "for a back bay at the crest; 601 samples. Read the series before trusting.",
    ),
    _usgs_v3(
        "usgs_tidal_stone_harbor",
        -74.7650,
        39.0569,
        1411360,
        note="01411360 Great Channel at Stone Harbor. ⚠️ Recorded peak 1.55 m at "
        "10-29 01:12 — pre-storm tide; check for a crest gap.",
    ),
    _usgs_v3(
        "usgs_tidal_cape_may_harbor",
        -74.8889,
        38.9483,
        1411390,
        record_ends="2012-10-30 03:54",
        note="01411390 Cape May Harbor. Stops 10-30 03:54; peak 1.80 m at 10-29 "
        "12:42 — the Delaware-Bay-timed crest, which it does catch. 2.6 km from the "
        "canal-mouth forcing: half holdout, half forcing check.",
    ),
)
_V3_STN_GAUGES = (
    ObsGauge(
        "sss_great_bay",
        -74.4628,
        39.5533,
        "surge",
        _V3_STN,
        "stormtide_m",
        2244,
        survives_crest=True,
        series_source="his",
        note="NJATL00001, Great Bay / lower Mullica. Peak 2.39 m at 10-30 02:00; "
        "467 samples to 10-30 18:30. The Mullica conveyance holdout.",
    ),
    ObsGauge(
        "sss_great_egg",
        -74.6275,
        39.2883,
        "surge",
        _V3_STN,
        "stormtide_m",
        2246,
        survives_crest=True,
        series_source="his",
        note="NJCAP00001, Great Egg Harbor Bay. Peak 2.10 m at 10-30 00:36; 638 "
        "samples through 10-31.",
    ),
    ObsGauge(
        "sss_cape_may",
        -74.8656,
        38.9364,
        "surge",
        _V3_STN,
        "stormtide_m",
        2247,
        survives_crest=True,
        record_ends="2012-10-30 03:12",
        series_source="his",
        note="NJCAP00035, Cape May. 140 samples 10-29 .. 10-30 03:12, peak 2.24 m at "
        "10-29 13:48 — catches the Delaware-Bay-timed crest, then dies.",
    ),
)

# ── v3 HWM basins. FIRST MATCH WINS; the south is declared FIRST because v2's
# barnegat_* rules and v1's south_coast are open to the south (ymax only) and would
# otherwise swallow the whole shore. Boxes from the 185-mark pull (2026-08-24), read
# against the marks' descriptions/coordinates on 2026-08-26 — a first partition by
# county-scale basin, NOT yet an ocean-front/back-bay split south of LBI (n is small
# there: 5–12 marks per basin). Refine after the first score, never silently.
_LBI_LINE = dict(
    slope_x0=563_168, slope_y0=4_375_852, slope=0.340
)  # Holgate→Barnegat Light
_V3_SOUTH_RULES = (
    BasinRule(
        "delaware_bay_shore",
        xmax=515_000,
        ymin=4_318_000,
        ymax=4_345_000,
        why="Reeds Beach / Villas — the Delaware Bay shore inside the wedge. Water "
        "delivered by the bay, timed half a day before the coast.",
    ),
    BasinRule(
        "cape_may",
        ymax=4_320_000,
        why="Cape May city + Point: ocean-front beach marks and the town behind.",
    ),
    BasinRule(
        "cape_may_back_bays",
        ymin=4_320_000,
        ymax=4_340_000,
        why="Wildwood / Stone Harbor / Avalon behind Hereford and Townsends inlets — "
        "a conveyance basin on unsurveyed (non-federal) inlets.",
    ),
    BasinRule(
        "great_egg",
        ymin=4_340_000,
        ymax=4_352_000,
        why="Ocean City / Somers Point / Great Egg Harbor Bay.",
    ),
    BasinRule(
        "absecon_atlantic_city",
        ymin=4_352_000,
        ymax=4_367_000,
        why="Atlantic City, Ventnor, Margate, Brigantine, Absecon — ocean front and "
        "Absecon back bay together (split later if n allows).",
    ),
    BasinRule(
        "lbi_barrier",
        ymin=4_367_000,
        ymax=4_412_000,
        side=+1,
        **_LBI_LINE,
        why="Long Beach Island ocean front, Holgate to Barnegat Light: east of the "
        "Holgate→Barnegat Light line.",
    ),
    BasinRule(
        "great_bay_mullica",
        ymin=4_367_000,
        ymax=4_412_000,
        why="Mainland behind LBI: Tuckerton, Manahawkin, Great Bay, the Mullica up "
        "to Green Bank — fed through Little Egg Inlet, a conveyance test.",
    ),
)

#: The NOAA gauges' 6-MINUTE record (2026-10-20, user; scripts/download_noaa_sandy_wl.py
#: --six-minute). Identical to the hourly product at every whole hour (0.000 m at all 13
#: stations); between hours it holds the crest the hourly file misses — Atlantic City
#: 1.915 vs 1.877, Cape May 1.798 vs 1.755, and Sandy Hook, which kept reporting to 23:36,
#: 3.175 vs 2.808. v3 and the v4 family score from it; v1 / v1.5 / v2 keep the hourly file
#: (frozen, pinned by the port gate).
_NOAA_6MIN = "gtsm/noaa_sandy_validation_6min.nc"
_NOAA_HOURLY = ("gtsm/noaa_sandy_validation.nc", "gtsm/noaa_sandy_validation_v4.nc")


def _six_min(g: ObsGauge) -> ObsGauge:
    if g.obs_file not in _NOAA_HOURLY:
        return g
    g = replace(g, obs_file=_NOAA_6MIN, note=g.note + " Scored from the 6-min record.")
    if (
        g.name == "sandy_hook"
    ):  # its last 6-min sample, 36 min after the last hourly one
        g = replace(g, record_ends="2012-10-29 23:36")
    return g


#: Gauge facts established 2026-10-23 (user: apply both; v3 and the v4 family score with
#: them, v1 / v1.5 / v2 keep their frozen gauges). Observed-series corrections, m:
#:   sss_great_kills: STN site 7560's 2012 sensor elevation (1.902 m) is ~0.34 m HIGH — the
#:   co-located USGS rapid-deployment gage 403236074073983 on the same dock reads it
#:   +0.339 m (sd 0.016, n 21, 10-29 11:00–22:45 UTC; that gage vs Sandy Hook −0.04) and the
#:   sensor's wet/dry onsets put its orifice at 1.56–1.60 m. Baro, density, GEOID and a
#:   mid-storm move ruled out; which survey step failed is untestable. USGS never
#:   re-published (file "provisional, 12/18/2012"). logs/great_kills_offset_2026-10-23/.
_OBS_OFFSET_2026_10_23 = {"sss_great_kills": -0.34}
#: Published crests (m NAVD88, UTC) for the gauges whose crest is in the served record's
#: 2012-10-29 EDT hole (FINDINGS §60 (f)) or that merely LOOK like they die there (Shark
#: River, Sea Bright, Absecon Channel restart 11-02 / 11-02 / 2013-01-16). USGS OFR
#: 2013-1043 Table 4 (GMT); SIR 2016-5085 Table 3 and the NWIS peak file agree within
#: 0.05 ft. Sea Bright = OFR's REVISED 9.56 ft (the PDF still prints 13.0).
#: logs/usgs_gap_2026-10-23/peaks_recovered.csv.
_PUBLISHED_PEAKS_2026_10_23 = {
    "usgs_tidal_ship_bottom": (
        1.966,
        "2012-10-30 03:00",
        "OFR 2013-1043 T4: 6.45 ft, ESTIMATED",
    ),
    "usgs_tidal_tuckerton": (2.530, "2012-10-29 23:48", "OFR 2013-1043 T4: 8.30 ft"),
    "usgs_tidal_absecon_creek": (
        2.295,
        "2012-10-30 01:06",
        "OFR 2013-1043 T4: 7.53 ft",
    ),
    "usgs_tidal_inside_thorofare": (
        2.323,
        "2012-10-30 01:42",
        "OFR 2013-1043 T4: 7.62 ft",
    ),
    "usgs_tidal_sea_isle": (2.304, "2012-10-30 00:18", "OFR 2013-1043 T4: 7.56 ft"),
    "usgs_tidal_avalon": (2.179, "2012-10-29 23:24", "OFR 2013-1043 T4: 7.15 ft"),
    "usgs_tidal_stone_harbor": (2.051, "2012-10-30 01:36", "OFR 2013-1043 T4: 6.73 ft"),
    "usgs_tidal_bivalve": (2.146, "2012-10-30 02:30", "OFR 2013-1043 T4: 7.04 ft"),
    "usgs_tidal_greenwich": (1.801, "2012-10-30 05:00", "OFR 2013-1043 T4: 5.91 ft"),
    "usgs_tidal_pt_pleasant_canal": (
        1.710,
        "2012-10-30 03:48",
        "OFR 2013-1043 T4: 5.61 ft",
    ),
    "usgs_tidal_manasquan_pp": (2.896, "2012-10-30 00:36", "OFR 2013-1043 T4: 9.50 ft"),
    "usgs_tidal_keansburg": (4.197, "2012-10-30 00:54", "OFR 2013-1043 T4: 13.77 ft"),
    "usgs_tidal_shark_river": (3.335, "2012-10-29 23:18", "OFR 2013-1043 T4: 10.94 ft"),
    "usgs_tidal_sea_bright": (
        2.914,
        "2012-10-30 00:54",
        "OFR 2013-1043 T4: 9.56 ft (revised)",
    ),
    "usgs_tidal_absecon_channel": (
        2.380,
        "2012-10-30 00:54",
        "OFR 2013-1043 T4: 7.81 ft",
    ),
}


def _gauge_facts(g: ObsGauge) -> ObsGauge:
    """The 2026-10-23 gauge facts (idempotent: a gauge already carrying them is left)."""
    if g.name in _OBS_OFFSET_2026_10_23 and not g.obs_offset_m:
        off = _OBS_OFFSET_2026_10_23[g.name]
        g = replace(
            g,
            obs_offset_m=off,
            note=g.note
            + f" OBS CORRECTED {off:+.2f} m (sensor elevation; 2026-10-23).",
        )
    if g.name in _PUBLISHED_PEAKS_2026_10_23 and g.published_peak is None:
        g = replace(g, published_peak=_PUBLISHED_PEAKS_2026_10_23[g.name])
    return g


V3 = Domain(
    name="v3",
    region=DATA / "region_v3_EDITED_inland.geojson",
    refinement=DATA / "quadtree" / "refinement_v3.geojson",
    # ── Inherited from v1.5 VERBATIM: the northern ring is v1.5's, so its mask facts
    # are v3's. Measured 2026-08-24: without the two always-active boxes the Lower Bay /
    # Raritan Bay channels deeper than mask_zmin sever the whole Raritan lobe from the
    # ocean and `_drop_detached_islands` DROPS it (41k + 20k + 11k cells, bed -12..+30).
    boundary_arms=(
        # v1.5's three arms verbatim (its ocean box ends at its lat-40.150 south limit)…
        *V1_5_RARITAN.boundary_arms,
        # …plus everything south of it: the -10 m isobath to Cape May, the closure west
        # at lat 38.93, and the Delaware Bay wedge round Cape May Point to the canal
        # mouth. One contiguous run with v1.5's ocean arm (the probe counts them as one
        # run of ~6,700 cells across the two boxes). Counts are PROVISIONAL bounds from
        # the first clean probe (2026-08-24); tighten at the freeze.
        BoundaryArm(
            "ocean_south",
            (501_000, 4_298_500, 634_000, 4_443_729),
            min_cells=5_000,
            max_cells=6_200,  # measured 5,598 on the clean probe
            why="The Jersey shore south of v1.5's limit: isobath, Cape May closure, "
            "Delaware Bay wedge (NOAA 8536110 sits on the wedge at the canal mouth).",
        ),
    ),
    land_boxes=(
        (
            "tuckahoe_head_of_tide",
            (514_700, 4_350_500, 515_150, 4_351_300),
            "The ring crosses the Tuckahoe on dry ground 480 m upstream of the source "
            "at gauge 01411300, and hydromt puts FREE-OUTFLOW cells on that edge at "
            "+1.22..+2.97 m — low enough for injected discharge or a surge that reaches "
            "the head of tide to DRAIN out of the model (the Navesink failure). 13 edge "
            "cells -> inactive = a wall, which is what a head-of-tide crossing is. Every "
            "other river crossing's nearest outflow cell is above +7 m (measured "
            "2026-08-24); the Delaware Bay shore leg north of the canal carries 34 "
            "outflow cells at -0.94..+3 m and is left OPEN on purpose: water reaching "
            "them from inside would be leaving to an unmodelled bay, and a box there "
            "would deactivate Villas.",
        ),
    ),
    always_active_boxes_ll=V1_5_RARITAN.always_active_boxes_ll,
    dry_land_boxes_ll=V1_5_RARITAN.dry_land_boxes_ll,
    no_waterlevel_boxes=V1_5_RARITAN.no_waterlevel_boxes,  # the Raritan River cut
    # ── 🔴 THE NY EDGE IS A WALL, NOT A DRAIN (mask repair, 2026-09-22; STATUS 09-21).
    # `OUTFLOW_MAX_BED` makes every dry edge face a free-outflow BC on the argument that
    # it is "inert until water reaches it". On the Staten Island / Brooklyn shore the
    # water DID reach it: 349 of the 438 SI-shore edge faces sit below the 3.4 m surge
    # peak (p50 ≈ +1 m), and the `naccs-premier` map shows a supercritical overfall
    # into them — ≈ 40,000 m³/s north of lat 40.40 at the peak, the size of a second
    # Narrows, integrating to ~3 × 10⁸ m³ against ~2–3 × 10⁷ m³ of real SI flood
    # storage. Two faces ON WATER (subgrid z_zmin −2.35 / −1.43) 25 m from the Arthur
    # Kill arm poured the forced 4.05 m straight out (the AK-mouth gauge read 3.38).
    # Measured (waves-off, `mask-wall-outflow+naccs-nowaves`): walling = +0.25 m at the
    # AK mouth, +0.16 m on the Raritan Bay marks, NY-bay RMSE −0.11, Great Kills +0.06;
    # every face south of lat 40.3 identical to 3 dp. A wall ponds where the real flood
    # ponded against high ground; the drain erred ~10× the other way.
    # `frm=3 → to=1`: the edge face becomes ordinary active and the inactive ground
    # beyond it is SFINCS's default closed wall. Boxes are UTM 18N envelopes of
    # `motf_exclude_boxes_ll` (the same two NY windows), a corner at the Arthur Kill arm,
    # and — user decision 2026-09-22 — the Raritan River cut itself (see its entry).
    # Every face inside is 3 → 1 whatever its height (a +10 m wall is a no-op, and one
    # rule beats a threshold). The Delaware Bay shore leg and the Cheesequake marsh edge
    # (lon −74.282, lat 40.43–40.45, ~75 m³/s at the peak) are in no box and stay outflow.
    mask_overrides=(
        MaskOverride(
            "wall_staten_island",
            frm=3,
            to=1,
            box=(563_100, 4_482_000, 582_300, 4_500_400),
            why="Staten Island south shore (lon -74.2525..-74.030, lat 40.487..40.65): "
            "435 outflow faces, 351 below +5 m, drained ~17,000 m³/s at the peak.",
        ),
        MaskOverride(
            "wall_brooklyn_rockaway",
            frm=3,
            to=1,
            box=(582_000, 4_487_000, 597_500, 4_500_600),
            why="Brooklyn / Coney Island / Rockaway edge (lon -74.030..-73.850, "
            "lat 40.53..40.65): 135 outflow faces, 113 below +5 m, ~10,000 m³/s.",
        ),
        MaskOverride(
            "wall_arthur_kill_corner",
            frm=3,
            to=1,
            box=(561_000, 4_482_900, 563_400, 4_485_200),
            why="The corner between the Raritan River cut and the Arthur Kill arm, both "
            "banks (lon -74.28..-74.2518, lat 40.500..40.509; 14 faces at apply time, 8 "
            "below +5 m): the two wet faces 25 m from the arm (subgrid z_zmin -2.35 / "
            "-1.43, cell mean above the -1 m seal) that poured the forced 4 m out, plus "
            "the Perth Amboy / Tottenville edge faces beside them. Starts at easting "
            "561,000, EAST of the Raritan River cut, which has its own box below.",
        ),
        MaskOverride(
            "wall_raritan_cut",
            frm=3,
            to=1,
            box=(558_700, 4_482_600, 560_500, 4_485_200),
            why="The Raritan River crossing at the ring's west limit (x ~559.35 km, "
            "y 4483.0-4485.0 km, plus its two high corners; 35 outflow faces, the two "
            "channel faces at -0.92 / -0.12 m mean, banks +3..+6 m). Overlaps the "
            "`raritan_cut` NoWaterLevelBox ON PURPOSE. Open, it drained ~10,700 m3/s "
            "at the peak (a quarter of everything north of lat 40.40): the forced 4 m "
            "poured over the +3 m banks with no back-pressure. The real river reach to "
            "New Brunswick absorbed ~1,000 m3/s (tidal-prism estimate), so open erred "
            "~10x one way and a wall errs ~1x the other — the Tuckahoe head-of-tide "
            "rule applied here (user, 2026-09-22). A wall reflects: read the Perth "
            "Amboy series for sloshing. The right fix is v4 reaching New Brunswick.",
        ),
    ),
    elevation_list=V3_ELEVATION_LIST,
    coarse_elevation_list=({"elevation": "bed_v3_coarse_25m"},),
    # v1.5's value verbatim: the Raritan / Narrows / Arthur Kill limb is not open coast,
    # so its NACCS support is exempt from the 8 m depth screen. Left unset on 08-24 the
    # screen was applied to ALL 406 candidates and the ocean arm kept 29 points where
    # v1.5 keeps 43, the Narrows 4 vs 13 (found 2026-08-26 on the first v3 boundary
    # build). ⚠️ A northing cannot exempt the Delaware Bay wedge — that is a separate
    # question, see STATUS.
    open_coast_max_y=V1_5_RARITAN.open_coast_max_y,
    precip_dataset="aorc_sandy_v3",
    cn_dataset="cn_v3",
    cora_waves=DATA / "waves_v3" / "cora_waves_v3.nc",
    epsg=32618,
    latitude=39.74,  # (38.855 + 40.62) / 2, the drawn ring's mid-latitude
    # Plot metadata only — no bearing on the mesh or the fingerprint. The whole drawn
    # ring in UTM 18N as the default frame; v1.5's windows verbatim (the northern ring
    # is v1.5's) plus one window per southern back-bay compartment.
    plot_window=(498_000, 623_000, 4_301_000, 4_498_000),
    map_windows={
        **V1_5_RARITAN.map_windows,
        "barnegat": (564_000, 587_000, 4_395_000, 4_435_000),
        "great_bay": (543_000, 564_000, 4_367_000, 4_389_000),
        "absecon": (539_000, 559_000, 4_352_000, 4_367_000),
        "great_egg": (522_000, 541_000, 4_341_000, 4_356_000),
        "cape_may": (498_000, 524_000, 4_303_000, 4_328_000),
    },
    gallery_windows=(
        "raritan",
        "sandy_hook",
        "barnegat",
        "great_bay",
        "absecon",
        "cape_may",
    ),
    # FROZEN 2026-08-26: data/frozen_mesh_v3 (no mesh_key — one boundary depth so far),
    # fingerprint premier.V3 — moved 2026-09-22 by the mask repair above (same mesh,
    # `mask_overrides` re-derived by scripts/restage_mask_repair.py; the frozen mesh's
    # sfincs.nc carries the repaired mask). `building` cleared the same pass.
    # The BASE (NOAA) water-level selection on the template: noaa_sandy_nj holds the
    # Battery, Atlantic City and Cape May, all within the 100 km buffer of the line →
    # 3. Asserted at the template build. The arms override with the NACCS 224.
    n_waterlevel_support=3,
    discharge_geodataset="usgs_sandy_discharge_v3",
    hwm_geojson=DATA / "validation_v3" / "sandy_hwms_v3.geojson",
    obs_gauges=tuple(
        _gauge_facts(_six_min(g))
        for g in (
            *V1_5_RARITAN.obs_gauges,
            _NOAA_ATLANTIC_CITY,
            _NOAA_CAPE_MAY,
            *_V3_USGS_GAUGES,
            *_V3_STN_GAUGES,
        )
    ),
    # south first (bounded), then v2's Barnegat rules (ymax 4,444,000 → effectively
    # 4,412,000..4,444,000 after the south), then v1.5's northern rules + catch-all.
    hwm_rules=_V3_SOUTH_RULES + _V2_SOUTH_RULES + _V1_5_BASIN_RULES,
    # ⭐ Rendered on the acquisition RECTANGLE on purpose (2026-08-24): on v3 the MOTF
    # extent was a DOMAIN-DESIGN input — it decided how far up the Great Egg / Mullica
    # the ring had to reach — so it covers more ground than the ring. Scoring restricts
    # to the run's own `msk` (validate.simulated_mask), so a superset raster costs
    # nothing there. No re-render needed.
    motf_tif=DATA / "validation_v3" / "sandy_motf_extent_v3.tif",
    # v1.5's two NY-validity boxes VERBATIM (2026-09-01, STATUS 09-01 NEXT #4): the MOTF
    # source layer is NJ-only and renders NY land as confidently dry, and v3 shares
    # v1.5's northern geometry (Narrows + Arthur Kill cuts, ocean arm to Rockaway
    # Point). Quote `motf_km2_excluded_boxes` beside any CSI.
    motf_exclude_boxes_ll=V1_5_RARITAN.motf_exclude_boxes_ll,
)


# ── SnapWave-only domains with a GRID-ALIGNED stepped seaward boundary ────────────────
# See nj_sfincs/snapwave_domain.py for why (STATUS 2026-09-08: a wave boundary that
# follows an isobath across the quadtree is a staircase, and SnapWave zeroes every cell
# in an inner corner). Rows/columns are LEVEL-1 (200 m) indices of the frozen v3 mesh,
# 1-based like sfincs.nc: x ≈ x0 + (m - 0.5)·200 m, y ≈ y0 + (n - 0.5)·200 m, with
# x0 501149 / y0 4303462 and a 359.183° rotation that tilts a column ~2.85 m east per
# row (12.8 km over the mesh). Columns were chosen on the frozen mesh so every segment
# sits in 20–35 m of water (scripts/check_snapwave_domain.py prints the profile);
# re-run that script before trusting a changed table.
from nj_sfincs.snapwave_domain import SnapWaveSteps  # noqa: E402

SNAPWAVE_STEPS: dict[str, SnapWaveSteps] = {
    "v3_shelf_steps": SnapWaveSteps(
        name="v3_shelf_steps",
        # (row_lo, row_hi, max_column) — south to north. Four N–S segments, three steps.
        steps=(
            (1, 90, 275),  # y 4303–4322k: off Cape May / Wildwood, ~x 556 km
            (91, 190, 345),  # y 4322–4342k: off Avalon / Ocean City, ~x 570 km
            (191, 290, 435),  # y 4342–4362k: off Atlantic City / Brigantine, ~x 588 km
            (291, 883, 490),  # y 4362–4480k: LBI to Sandy Hook, ~x 599–601 km
        ),
        m_west=20,  # x >= ~505 km: keeps the Delaware Bay mouth west of Cape May Point out
        n_top=883,  # y ≈ 4480 km, just north of open_coast_max_y (4,476,000)
        why="v3's whole ocean edge at ~25–30 m depth with THREE inner corners instead of "
        "~2,400; the bottom row (y ≈ 4303.5 km) is forced too so Cape May is not in "
        "the shadow of waves from the south.",
    ),
    # 2026-09-13 (user, 09-08: "why not take it up to Brooklyn?"): the same band with the
    # east leg continued north past Sandy Hook to the Long Island shore. On v3_shelf_steps
    # the leg stops at row 883 (y ≈ 4480 km, the tip of the Hook) and the whole apron
    # between Sandy Hook and Rockaway (18–29 m deep, 1,671 CORA nodes) is SnapWave-
    # INACTIVE, so the Lower Bay entrance is fed only by what leaks north along the band
    # and nothing arrives from the E–SE; measured on the fixed engine the model's bay wave
    # sits 0.69 m under CORA's in Lower Bay N at the peak (STATUS 09-13 D2). Column 490
    # runs −29 m at row 884 → −12.8 m at row 940 → land at 958 (Long Beach); cells
    # shallower than BND_ZMAX (−12 m) are left closed, so the forced leg ends ≈ row 942 and
    # the last ~3 km to the beach is a closed edge, not a corner. ⚠️ Needs the arm to lift
    # `Domain.open_coast_max_y` (WaveConfig.open_coast_max_y = inf), which otherwise
    # demotes every boundary cell north of y 4,476,000.
    "v3_shelf_steps_apex": SnapWaveSteps(
        name="v3_shelf_steps_apex",
        steps=(
            (1, 90, 275),
            (91, 190, 345),
            (191, 290, 435),
            (291, 942, 490),  # y 4362–4492k: LBI to Long Beach NY, ~x 599–601 km
        ),
        m_west=20,
        n_top=942,
        why="v3_shelf_steps with the east leg extended 11.8 km north across the Sandy "
        "Hook–Rockaway apron so the Lower Bay entrance is forced from the E–SE too.",
    ),
    # 2026-09-29 (user: stepped band, waves on v3's area + Delaware Bay). v3's
    # apex steps REDRAWN on v4's own level-1 grid — v4 is rotated +0.925° (v3 −0.817°),
    # so a v3 column drifts ~4 km across v4's; each step keeps v3's easting (556 / 570 /
    # 588 / ~600 km) at its segment's middle. The first step is carried SOUTH to row 1
    # (y ≈ 4285 km, 38.715 N) so the bottom edge runs from Cape Henlopen's Atlantic
    # beach across the Delaware mouth approach: waves from the S–SE reach the mouth and
    # the bay. The band may sit outside the RING (the apron north of 40.44, the strip
    # south of the ring's slanted edge): SnapWave-only, on the mesh rectangle, in the
    # `sea_of_waterlevel_line` polygon or deeper than −10 m. n_top 1012: column 821
    # crosses −12 m there (Long Beach land at row 1026), as v3's apex leg did.
    "v4_shelf_steps": SnapWaveSteps(
        name="v4_shelf_steps",
        steps=(
            (1, 184, 587),  # y 4285–4322k: Henlopen / the mouth → off Wildwood, ~x 556
            (185, 284, 659),  # y 4322–4342k: off Avalon / Ocean City, ~x 570 km
            (285, 384, 750),  # y 4342–4362k: off Atlantic City / Brigantine, ~x 588 km
            (385, 1012, 821),  # y 4362–4490k: LBI → Long Beach NY, ~x 601 → 599 km
        ),
        m_west=245,  # x ≈ 488 km, inside the DE Atlantic beach; land / Rehoboth self-exclude
        n_top=1012,
        why="v3_shelf_steps_apex on v4's grid, its first step carried south across the "
        "Delaware mouth approach so Delaware Bay is forced from the S–SE.",
    ),
}


# ── A DRAWN water-level line (v4 on): read it, close it into the sea, cut it into arms ──
def read_waterlevel_line(path: Path) -> list[tuple[str, float, float]]:
    """``(name, lon, lat)`` per vertex of a named-vertex line CSV, in file order."""
    import csv

    with open(path, newline="") as f:
        rows = csv.DictReader(ln for ln in f if not ln.startswith("#"))
        return [(r["name"], float(r["lon"]), float(r["lat"])) for r in rows]


def sea_polygon(
    dom: "Domain",
) -> tuple[str, tuple[tuple[float, float], ...], str] | None:
    """The ring seaward of ``dom.waterlevel_line``, as an ``inactive_polygons_ll`` entry.

    The line in file order, then ``waterlevel_line_sea_closure_ll`` back to its start.
    ``None`` on a domain without a drawn line.
    """
    if dom.waterlevel_line is None:
        return None
    verts = [(lo, la) for _n, lo, la in read_waterlevel_line(dom.waterlevel_line)]
    verts += [(lo, la) for _n, lo, la in dom.waterlevel_line_sea_closure_ll]
    return (
        "sea_of_waterlevel_line",
        tuple(verts),
        f"Seaward of the drawn water-level line ({dom.waterlevel_line.name}): forced "
        "at the line, never computed.",
    )


def inactive_polygons(dom: "Domain") -> tuple:
    """``dom.inactive_polygons_ll``, plus the sea seaward of a drawn water-level line."""
    sea = sea_polygon(dom)
    return tuple(dom.inactive_polygons_ll) + ((sea,) if sea else ())


def waterlevel_line_arms(
    path: Path,
    epsg: int,
    sections: tuple[tuple[str, str, str], ...],
    corridor_m: float,
    counts: dict[str, tuple[int, int]] | None = None,
) -> tuple[BoundaryArm, ...]:
    """Cut a drawn water-level line into ``BoundaryArm`` sections.

    ``sections`` = ``((arm_name, first_vertex_name, why), ...)`` in line order; each runs
    from its first vertex to the next section's, the last to the line's end. The first
    must start at the line's first vertex, so every metre of the line is some arm's.
    ``counts`` = ``{arm_name: (min_cells, max_cells)}``; an arm not in it keeps the
    ``BoundaryArm`` defaults.
    """
    import numpy as np
    import shapely
    from pyproj import Transformer
    from shapely.ops import substring

    verts = read_waterlevel_line(path)
    names = [n for n, _lo, _la in verts]
    t = Transformer.from_crs(4326, epsg, always_xy=True)
    xy = tuple(
        (float(x), float(y))
        for x, y in zip(*t.transform([v[1] for v in verts], [v[2] for v in verts]))
    )
    ln = shapely.LineString(xy)
    s_v = np.r_[0.0, np.cumsum(np.hypot(*np.diff(np.array(xy), axis=0).T))]
    missing = [first for _a, first, _w in sections if first not in names]
    if missing:
        raise ValueError(
            f"{path.name}: section start vertices not on the line: {missing}"
        )
    starts = [float(s_v[names.index(first)]) for _a, first, _w in sections]
    if starts[0] != 0.0 or any(b <= a for a, b in zip(starts, starts[1:])):
        raise ValueError(
            f"{path.name}: sections must start at the line's first vertex and run in "
            f"line order (starts {starts})"
        )
    ends = starts[1:] + [ln.length]
    arms = []
    for (name, _first, why), s0, s1 in zip(sections, starts, ends):
        x0, y0, x1, y1 = substring(ln, s0, s1).buffer(corridor_m).bounds
        box = (
            float(np.floor(x0 / 100) * 100),
            float(np.floor(y0 / 100) * 100),
            float(np.ceil(x1 / 100) * 100),
            float(np.ceil(y1 / 100) * 100),
        )
        lo, hi = (counts or {}).get(name, (1, 10_000))
        arms.append(
            BoundaryArm(
                name,
                box,
                min_cells=lo,
                max_cells=hi,
                why=why,
                line=xy,
                span_m=(s0, s1),
                corridor_m=corridor_m,
            )
        )
    return tuple(arms)


# ═══════════════════════════════════════════════════════════════════════════════
# v4 — v3 + Delaware Bay and river, the Raritan to Manville, the Arthur Kill NJ shore,
# Newark Bay + the Meadowlands. FROZEN 2026-09-28 (premier.V4; ring drawn 09-25/26).
# ═══════════════════════════════════════════════════════════════════════════════
# The ring: `data/v4_design/region_v4_vertices.csv` (191 named vertices, hand-edited,
# SOURCE OF TRUTH) → `data/region_v4.geojson` by `scripts/ring_to_geojson.py`. Its rule
# (user, 2026-09-25): contain the NACCS Sandy peak + 3 m, connected from the ocean; rivers
# cut where that water ends; the neighbour basins with their own inlets (NY Upper Bay /
# Hudson, Jamaica Bay, Rehoboth Bay, the Chesapeake) shut off at declared lines. Audit:
# `scripts/audit_region_v4.py --ring <csv>`. Far banks (DE / PA / Staten Island) are
# COMPUTED, not walled. Track C: the shelf out to lon -73.55 is inside the ring for
# SnapWave only — SFINCS stops at the drawn water-level line (below).
#
# 🔴 THE WATER-LEVEL BOUNDARY IS DRAWN, NOT AN ISOBATH (user, 2026-09-27):
# `data/v4_design/waterlevel_line_v4.csv`, Cape Henlopen → the Delaware mouth → the NJ
# coast node to node through NACCS save points → the Lower Bay entrance → Rockaway Inlet
# → jamaica_wall_s. Everything inside the ring and landward of it is ACTIVE AT ANY DEPTH
# (the Delaware ship channel, KvK / Newark Bay at -16 m, the C&D at -13 m, Ambrose);
# everything seaward is inactive. That retires the 09-27 step-2 always-active boxes and
# the `delaware_sea` polygon, which existed only to undo the -10 m cut. See
# `Domain.waterlevel_line`.
#
# The other boxes below are the UTM 18N envelope of their line in
# `data/v4_design/v4_crossings.geojson` + 300 m, rounded out to 100 m;
# tests/test_domain_and_staging.py (TestV4Crossings) asserts each line still lies inside
# its box, so a moved line without a moved box fails the suite.
#
# Refinement (step 4, 09-27): `data/quadtree/refinement_v4.geojson`, WRITTEN by
# `scripts/build_refinement_v4.py` from the readable recipe in that script (which also
# diffs it by name against v3's) — edit the recipe, not the geojson.
#
# Arm cell counts are UNBRACKETED (the type's default 1..10,000) until the first clean
# mesh probe, then tightened as on v3 (08-24 probe → 08-26 freeze).

#: v4 bed, top tier first (hydromt: earlier wins). v3's order with v4's additions (step 3,
#: 2026-09-27):
#:  * the Passaic / Hackensack eHydro surveys on TOP: above lat ~40.72 CUDEM holds the
#:    WATER SURFACE there, not the bed (+3.7 / +8.5 m high).
#:  * `riverbeds_v4` BELOW every survey tier (the 2012 Raritan eHydro must beat the 1934
#:    H05647 soundings where they overlap, -74.331..-74.305) and ABOVE CUDEM (the surface).
#:  * CUDEM above `nj_10ft` (land-only, zmin 0.001) as on v3 — the 09-26 bridge probe found
#:    no deck in CUDEM at any of 21 v4 bridges, so under water CUDEM wins.
#:  * 3DEP 1/3" for the land outside NJ (PA / DE / NY), then GMRT for the shelf and the sea
#:    south of the Delaware mouth.
#: ⚠️ The first tier sets the merge lattice (CLAUDE.md §5) — a 5 m UTM carving tier, as on
#: v3 (ehydro_south_v3).
V4_ELEVATION_LIST: tuple[dict, ...] = (
    {"elevation": "ehydro_passaic_v4"},
    {"elevation": "ehydro_hackensack_v4"},
    {"elevation": "ehydro_south_v3"},
    {"elevation": "ehydro_raritan_ak"},
    {"elevation": "ehydro_nj"},
    {"elevation": "ehydro_south"},
    {"elevation": "shrewsbury_ehydro_2015"},
    {"elevation": "riverbeds_v4"},
    {"elevation": "usace_nj_2010_v3"},
    {"elevation": "coned_sw_raritan"},
    {"elevation": "cudem_nj_v3"},
    {"elevation": "cudem_delaware_v4"},
    {"elevation": "nj_10ft_dem_v4", "zmin": 0.001},
    {"elevation": "cudem13_v3"},
    {"elevation": "dep3_v4"},
    {"elevation": "gmrt_v4"},
)

#: The river heads the ring cuts (`kind: cut` in v4_crossings.geojson). Each is a head of
#: tide or the place the Sandy +3 m water ends: WALLED, never free outflow (FINDINGS §50;
#: v3's Tuckahoe and Raritan-cut rule), with a discharge source just inside it. Each box
#: yields a `MaskOverride` 3 → 1 (the dry banks) AND a `NoWaterLevelBox` (a river takes a
#: discharge, never an imposed level — an arm-less mask==2 there is demoted to a wall by
#: the whitelist; the box is the alarm that says so).
#: The drawn water-level line (see `Domain.waterlevel_line`), and how far from it an arm
#: section claims a forced cell: 2.5 base (200 m) faces — a face on the line is within
#: ~140 m of it, so this is margin, and nothing else forced lies within 3 km.
_V4_WATERLEVEL_LINE = DATA / "v4_design" / "waterlevel_line_v4.csv"
_V4_LINE_CORRIDOR_M = 500.0

# ── v4 gauges (2026-09-28): v3's 25 + the gauges the expansion brings inside. ─────────
# Placed on the 09-27 trial mesh (= the frozen mesh's grid): nearest cell, its subgrid
# z_zmin, distance to the forced line and to the nearest river source (all > 2.8 km, so
# none reads an injection — CLAUDE.md §5). NUDGES move a point only onto the nearest cell
# deep enough for what it scores, and only when that is within ~130 m. Crest coverage is
# measured, not assumed: five USGS records share a hole 10-29 03:54 → 10-30 04:00 (or
# later) that is REAL — the API returns nothing there in 72279 / 00065 / 62620 / 62619 —
# so their "peak" is pre-storm and they carry record_ends at the hole. Left out: the
# Battery (the Upper Bay is outside v4) and Rockaway Inlet 01311875 (seaward of the
# drawn line, on an inactive cell). ⚠️ Four creek gauges land where the channel is NOT
# in the bed (z_zmin ~0, the nearest cell below -1.2 m is 1.6–6.7 km away: Sluice Creek,
# Cohansey at Greenwich, Murderkill at Frederica, Christina at Newport) — lidar water
# surface, no bathymetry. Their pre-storm tide is an artefact the tide scorer refuses
# (never turns around); the crest is read at the bank, as ObsGauge allows.
# ── v4 HWM basins (2026-09-28). FIRST MATCH WINS: these eight come BEFORE v3's rules and
# are bounded so that NO mark inside v3's ring changes basin (checked on
# sandy_hwms_v4.geojson: 0 of 140 change; 0 of 166 in-ring marks unassigned —
# tests/test_v4_scoring.py pins both). v3's own rules label the v4-only marks
# absurdly (the Delaware at Camden as `barnegat_bay`, Bound Brook as
# `lower_bay_si_shore`) because they are bounded by northing only. The Delaware Bay's two
# shores are split by a SLOPED divide down the bay axis, (497,000, 4,300,000) toward
# Salem, dx/dy -0.494.
_V4_BAY_AXIS = dict(slope_x0=497_000, slope_y0=4_300_000, slope=-0.494)
_V4_BASIN_RULES = (
    BasinRule(
        "delaware_river_upper",
        xmin=505_000,
        xmax=525_000,
        ymin=4_420_000,
        ymax=4_470_000,
        why="Tidal Delaware, Burlington → the Trenton falls (both banks): the "
        "amplifying end of the river, peaks ~9 h after the coast.",
    ),
    BasinRule(
        "delaware_river",
        xmax=505_000,
        ymin=4_370_000,
        ymax=4_470_000,
        why="Tidal Delaware, Salem / New Castle → Philadelphia / Camden (both banks).",
    ),
    BasinRule(
        "delaware_bay_de",
        ymax=4_370_000,
        side=-1,
        **_V4_BAY_AXIS,
        why="Delaware Bay's DELAWARE shore, Lewes → Delaware City: a computed far bank "
        "(no MOTF; the HWM file has no marks here yet).",
    ),
    BasinRule(
        "delaware_bay_nj_upper",
        xmax=505_000,
        ymin=4_345_000,
        ymax=4_370_000,
        side=+1,
        **_V4_BAY_AXIS,
        why="Delaware Bay's NJ shore north of v3's `delaware_bay_shore` box: Fortescue, "
        "Greenwich, Salem Cove.",
    ),
    BasinRule(
        "raritan_river",
        xmax=559_000,
        ymin=4_478_000,
        ymax=4_500_000,
        why="The Raritan above v3's cut (-74.305) to Bound Brook, and the South River: "
        "COMPUTED on v4, forced/cut on v3. xmax sits 324 m west of a v3 raritan_bay mark.",
    ),
    BasinRule(
        "arthur_kill_nj",
        xmin=560_000,
        xmax=569_000,
        ymin=4_486_000,
        ymax=4_500_000,
        why="The Arthur Kill's NJ shore, Sewaren → Carteret / Linden: computed on v4, "
        "outside v3. ⚠️ Staten Island's west shore (x > 569 km) stays in v3's "
        "`lower_bay_si_shore`, so no v3 mark moves.",
    ),
    BasinRule(
        "newark_bay",
        xmin=565_000,
        xmax=590_000,
        ymin=4_500_000,
        why="Newark Bay, the Kills north of Elizabeth, the lower Passaic / Hackensack and "
        "the Meadowlands (no marks in the HWM file yet).",
    ),
    BasinRule(
        "brooklyn_breezy",
        xmin=588_000,
        ymin=4_486_000,
        why="South Brooklyn (Coney Island / Gravesend) and the Breezy Point tip — NY "
        "ground inside the v4 ring, east of v3's ocean arm.",
    ),
)

_V4_USGS = "gtsm/usgs_sandy_tidal_v4.nc"


def _v4_gauge(
    src, name, lon, lat, sid, kind="surge", survives=True, ends=None, note=""
):
    return ObsGauge(
        name,
        lon,
        lat,
        kind,
        _NOAA_6MIN if src == "noaa" else _V4_USGS,
        "waterlevel" if src == "noaa" else None,
        sid,
        survives_crest=survives,
        record_ends=ends,
        series_source="his",
        note=note,
    )


_MLLW_TIE = "⚠️ MLLW-tied (no CO-OPS NAVD88): own MSL-MLLW + neighbours' NAVD88-MSL"

_V4_NEW_GAUGES = (
    # ── NOAA CO-OPS, Delaware Bay and river (hourly) ──
    _v4_gauge(
        "noaa",
        "noaa_lewes",
        -75.1193,
        38.7828,
        8557380,
        note="8557380 Lewes DE. Complete; peak 1.85 m 10-29 13:00. ⚠️ 2.7 km inside the "
        "delaware_mouth forced line — a FORCING diagnostic, not a holdout (as Cape May "
        "is on v3).",
    ),
    _v4_gauge(
        "noaa",
        "noaa_brandywine_shoal",
        -75.1133,
        38.9867,
        8555889,
        survives=False,
        ends="2012-10-29 12:00",
        note=f"8555889 Brandywine Shoal Light, mid-bay. DIED 10-29 12:00 (37 of 96 h). "
        f"{_MLLW_TIE} (0.9255 m).",
    ),
    _v4_gauge(
        "noaa",
        "noaa_ship_john_shoal",
        -75.3767,
        39.3054,
        8537121,
        note=f"8537121 Ship John Shoal, upper bay. Complete; peak 1.90 m 10-30 04:00. "
        f"{_MLLW_TIE} (0.995 m) — the least certain tie, ~0.1 m; calm-period mean does "
        "not line up with its neighbours.",
    ),
    _v4_gauge(
        "noaa",
        "noaa_reedy_point",
        -75.57205,
        39.55868,
        8551910,
        note="8551910 Reedy Point (C&D Canal east mouth). Complete; peak 1.87 m 10-30 "
        "06:00. NUDGED 44 m from (-75.5719, 39.5583), a z_zmin +1.88 jetty cell, into the "
        "-8.3 m channel. 11 km E of the cd_canal forced line.",
    ),
    _v4_gauge(
        "noaa",
        "noaa_delaware_city",
        -75.5890,
        39.5822,
        8551762,
        note=f"8551762 Delaware City. Complete; peak 2.05 m 10-30 06:00 — 0.18 m above "
        f"Reedy Point 3 km away with calm means within 3 mm: real. {_MLLW_TIE} (0.916 m).",
    ),
    _v4_gauge(
        "noaa",
        "noaa_marcus_hook",
        -75.4095,
        39.8118,
        8540433,
        note="8540433 Marcus Hook PA. Complete; peak 2.17 m 10-30 07:00.",
    ),
    _v4_gauge(
        "noaa",
        "noaa_philadelphia",
        -75.14052,
        39.93307,
        8545240,
        note="8545240 Philadelphia PA. Complete; peak 2.29 m 10-30 08:00. NUDGED 127 m "
        "from (-75.1420, 39.9331), a z_zmin -0.10 pier cell, onto -4.3 m.",
    ),
    _v4_gauge(
        "noaa",
        "noaa_burlington",
        -74.8697,
        40.0817,
        8539094,
        note=f"8539094 Burlington NJ. Complete; peak 2.48 m 10-30 09:00. {_MLLW_TIE} "
        "(1.0755 m).",
    ),
    _v4_gauge(
        "noaa",
        "noaa_newbold",
        -74.7518,
        40.1373,
        8548989,
        note=f"8548989 Newbold PA, 11 km below the Trenton falls. Complete; peak 2.56 m "
        f"10-30 09:00 — the tidal river's amplification end. {_MLLW_TIE} (1.167 m).",
    ),
    # ── USGS tidal (6-min) ──
    _v4_gauge(
        "usgs",
        "usgs_tidal_sluice_creek",
        -74.8322,
        39.1617,
        1411435,
        note="01411435 Sluice Creek at South Dennis (Delaware Bay side of Cape May Co.). "
        "Peak 1.83 m 10-30 04:48; 1 h hole after it. ⚠️ Channel NOT in the bed (z_zmin "
        "+0.92, nearest cell below -1.2 m 2.4 km away): crest only.",
    ),
    _v4_gauge(
        "usgs",
        "usgs_tidal_bivalve",
        -75.0328,
        39.2325,
        1412150,
        kind="tide",
        survives=False,
        ends="2012-10-29 03:54",
        note="01412150 Maurice River at Bivalve. HOLE 10-29 03:54 → 10-31 04:00: no "
        "crest, pre-storm tide only.",
    ),
    _v4_gauge(
        "usgs",
        "usgs_tidal_greenwich",
        -75.3503,
        39.3836,
        1413038,
        kind="tide",
        survives=False,
        ends="2012-10-29 03:54",
        note="01413038 Cohansey River at Greenwich. HOLE 10-29 03:54 → 10-31 04:00 (no "
        "crest) AND the channel is NOT in the bed (z_zmin -0.08, nearest cell below "
        "-1.2 m 1.6 km away) — nothing here scores cleanly; kept as the model point.",
    ),
    _v4_gauge(
        "usgs",
        "usgs_tidal_waretown",
        -74.1819,
        39.7911,
        1409110,
        note="01409110 Barnegat Bay at Waretown. Complete (959/960); peak 1.68 m 10-30 "
        "03:30. A second Barnegat holdout beside Mantoloking (00065, gage datum 0 ft "
        "NAVD88).",
    ),
    _v4_gauge(
        "usgs",
        "usgs_tidal_pt_pleasant_canal",
        -74.0594,
        40.0708,
        1408043,
        kind="tide",
        survives=False,
        ends="2012-10-29 03:54",
        note="01408043 Point Pleasant Canal. HOLE 10-29 03:54 → 10-30 04:00: pre-storm "
        "tide only (00065, datum 0 ft NAVD88).",
    ),
    _v4_gauge(
        "usgs",
        "usgs_tidal_manasquan_pp",
        -74.0375,
        40.1017,
        1408050,
        kind="tide",
        survives=False,
        ends="2012-10-29 03:54",
        note="01408050 Manasquan River at Point Pleasant. HOLE 10-29 03:54 → 10-30 04:00: "
        "pre-storm tide only. 0.8 km from the forced ocean line.",
    ),
    _v4_gauge(
        "usgs",
        "usgs_tidal_keansburg",
        -74.14813,
        40.44923,
        1407081,
        kind="tide",
        survives=False,
        ends="2012-10-29 03:54",
        note="01407081 Raritan Bay at Keansburg. HOLE 10-29 03:54 → 10-30 04:00: "
        "pre-storm tide only. NUDGED 54 m from (-74.1475, 40.4492), z_zmin -0.49 (dries "
        "at low water), onto -1.28 m.",
    ),
    _v4_gauge(
        "usgs",
        "usgs_tidal_south_amboy",
        -74.28155,
        40.49241,
        1406710,
        ends="2012-10-30 04:00",
        note="01406710 Raritan River at South Amboy. Peak 4.09 m 10-30 00:42 — the "
        "highest in the set, at the Raritan mouth; record ends 10-30 04:00. NUDGED 27 m "
        "from (-74.2817, 40.4922), z_zmin -0.93, onto -1.28 m.",
    ),
    _v4_gauge(
        "usgs",
        "usgs_tidal_newark_bay",
        -74.1229,
        40.7113,
        1392650,
        note="01392650 Newark Bay at PVSC. Peak 3.70 m 10-30 01:30, then a hole 10-30 "
        "04:00 → 10-31 17:12. ⭐ The only gauge in COMPUTED Newark Bay (~8 km inside the "
        "kvk_east forced line).",
    ),
    _v4_gauge(
        "usgs",
        "usgs_tidal_murderkill_frederica",
        -75.4583,
        39.0105,
        1484080,
        note="01484080 Murderkill River at Frederica DE. Complete; peak 1.21 m. ⚠️ "
        "Channel NOT in the bed (z_zmin -0.04, nearest cell below -1.2 m 6.7 km away): "
        "crest only.",
    ),
    _v4_gauge(
        "usgs",
        "usgs_tidal_murderkill_bowers",
        -75.3976,
        39.0583,
        1484085,
        note="01484085 Murderkill River at Bowers DE, the mouth. Complete; peak 1.48 m "
        "10-29 14:36 (00065, datum 0 ft NAVD88).",
    ),
    _v4_gauge(
        "usgs",
        "usgs_tidal_new_castle",
        -75.5869,
        39.6514,
        1482170,
        survives=False,
        ends="2012-10-30 04:54",
        note="01482170 Delaware River at New Castle DE. DIED on the rising limb (last "
        "sample IS its max, 1.92 m at 10-30 04:54; Delaware City crested 06:00). z_zmin "
        "-0.65 and the channel is 579 m off — too far to call a nudge; a pre-failure "
        "peak reads at the bank.",
    ),
    _v4_gauge(
        "usgs",
        "usgs_tidal_christina_newport",
        -75.6087,
        39.7106,
        1480065,
        note="01480065 Christina River at Newport DE. Complete; peak 2.56 m 10-30 07:24. "
        "⚠️ Channel NOT in the bed (z_zmin -0.02, nearest cell below -1.2 m 4.4 km "
        "away): crest only.",
    ),
    _v4_gauge(
        "usgs",
        "usgs_tidal_christina_wilmington",
        -75.5406,
        39.7361,
        1480120,
        note="01480120 Christina River at Wilmington DE. Complete; peak 2.52 m 10-30 "
        "06:36.",
    ),
)

_V4_RIVER_CUTS: tuple[tuple[str, Box, str], ...] = (
    (
        "delaware_washington_crossing",
        (511_500, 4_457_800, 513_000, 4_458_800),
        "Delaware 4.7 km above the Trenton falls, where Sandy +3 m ends; Q = Trenton "
        "01463500 (inside the ring, 9.7 km below).",
    ),
    (
        "millstone_blackwells_mills",
        (535_000, 4_486_900, 536_100, 4_488_300),
        "Millstone above its Raritan confluence; Q = Blackwells Mills 01402000.",
    ),
    (
        "raritan_manville",
        (535_700, 4_488_400, 537_700, 4_489_800),
        "Raritan main stem at Manville; Q = Manville 01400500 (+ Blackwells Mills).",
    ),
    (
        "rahway",
        (558_500, 4_499_300, 559_400, 4_500_200),
        "Rahway, crossed once since the 09-26 vertex move (10+ m ground, 300 m span).",
    ),
    (
        "schuylkill_manayunk",
        (477_800, 4_432_200, 478_600, 4_433_200),
        "Schuylkill at the Flat Rock pool (surface 11.4 m); Fairmount is overtopped.",
    ),
    (
        "darby_creek",
        (476_200, 4_419_000, 477_400, 4_420_100),
        "Darby Creek at pa_delco_04 (walled 09-29 after the gate drained it at +2 / "
        "+3 m): CUDEM's ~0 m channel runs ~1 km past the ring to the Fall Line; "
        "outside, the +3 m water fills only that channel (2.3 ha), no land.",
    ),
    (
        "brandywine_wilmington",
        (451_700, 4_401_600, 452_700, 4_402_300),
        "Brandywine at Wilmington (surface 9.5 m).",
    ),
    (
        "white_clay",
        (441_200, 4_393_900, 442_100, 4_395_200),
        "White Clay Creek above the +3 m end.",
    ),
    (
        "christina_coochs",
        (438_800, 4_386_900, 439_800, 4_388_300),
        "Christina River at Cooch's Bridge, above the +3 m end.",
    ),
    (
        "red_clay",
        (444_900, 4_397_100, 446_100, 4_398_000),
        "Red Clay Creek above the +3 m end.",
    ),
    (
        "neshaminy",
        (506_200, 4_443_600, 507_000, 4_444_800),
        "Neshaminy Creek above the +3 m end.",
    ),
    (
        "cohansey_above_sunset_lake",
        (478_000, 4_367_900, 479_400, 4_368_800),
        "Cohansey above Sunset Lake (dam crest unchecked; the lake is inside).",
    ),
    (
        "maurice_above_union_lake",
        (492_500, 4_366_900, 493_400, 4_367_700),
        "Maurice above Union Lake, crossed once since the 09-26 apex move.",
    ),
    (
        "passaic_dundee",
        (572_500, 4_526_400, 573_500, 4_527_100),
        "Passaic at Dundee Dam: the 7.4 m pool holds against the 6.4 m level.",
    ),
    (
        "hackensack_rivervale",
        (584_500, 4_537_800, 585_600, 4_538_800),
        "Hackensack at Rivervale above Oradell Reservoir (the +3 m level overtops "
        "the 5.3 m spillway, so the reservoir is inside).",
    ),
    (
        "pascack",
        (583_200, 4_537_200, 584_500, 4_538_300),
        "Pascack Brook, the Oradell Reservoir's other inflow.",
    ),
)

V4 = Domain(
    name="v4",
    region=DATA / "region_v4.geojson",
    region_source=DATA / "v4_design" / "region_v4_vertices.csv",
    epsg=32618,
    nr_subgrid_pixels=16,  # user 09-27: brings the 50 m faces to the ~3 m lidar
    refinement=DATA / "quadtree" / "refinement_v4.geojson",
    latitude=39.86,  # (38.725 + 40.994) / 2, the drawn ring's mid-latitude
    # MHHW + lake pools (2026-10-19); inherited by every v4 mask variant via `replace`.
    normal_surface_dir=DATA / "normal_surface_v4",
    # BASE (noaa_sandy_nj) selection, measured on the frozen mesh 2026-09-28: Battery +
    # Atlantic City + Cape May in the 100 km buffer, as on v3. Arms force from NACCS 241.
    n_waterlevel_support=3,
    building=False,  # FROZEN 2026-09-28 — premier.V4 (4881654 / 4388 / 23ea65f8b81ee1bd)
    # ── The forced lines. Every mask==2 cell must sit in exactly one of these. ───────
    boundary_arms=(
        # The drawn sea line, as four SECTIONS (disjoint by construction — see
        # `BoundaryArm`). Each runs from its first vertex to the next one's.
        *waterlevel_line_arms(
            _V4_WATERLEVEL_LINE,
            32618,
            (
                (
                    "delaware_mouth",
                    "cape_henlopen",
                    "Cape Henlopen → NACCS 7171 (the cape tip, 24 m) → the ~10 m row "
                    "across the mouth → up the outside of the Cape May shoals (user "
                    "route 09-27, node picker). Delaware Bay and river COMPUTED behind "
                    "it (scope rule 1, the v1.5 structural argument). Starts on the "
                    "cape's land, which carries no BC.",
                ),
                (
                    "ocean",
                    "sp_5531",
                    "The NJ ocean coast off Cape May → off Sea Bright, node to node "
                    "through NACCS save points at ~10 m (traced once, hand-edited "
                    "09-27) — replaces v3's -10 m isobath staircase.",
                ),
                (
                    "lower_bay_entrance",
                    "sp_3767",
                    "East of Sandy Hook, across Ambrose, to the ocean side of Breezy "
                    "Point (user route 09-27) — replaces v1.5's straight closure at lon "
                    "-73.94. Lower, Raritan and Sandy Hook Bays COMPUTED behind it.",
                ),
                (
                    "rockaway_inlet",
                    "sp_3903",
                    "Over the Breezy Point tip (dry, no BC) → NACCS 14089 in the inlet "
                    "(3.3 m; kept: its Sandy peak is the inlet's own funnelled level) → "
                    "jamaica_wall_s. Shuts Jamaica Bay (its own inlet) out.",
                ),
            ),
            corridor_m=_V4_LINE_CORRIDOR_M,
            # As built on the 09-27 mesh probe WITH narrow_channels (61932060) and the
            # trial build (61932061): 606 / 3,372 / 360 / 69. Brackets ~±10 %, tight
            # enough that a split run or a stray corner shows (CLAUDE.md, v1.5 lesson).
            counts={
                "delaware_mouth": (550, 670),
                "ocean": (3_100, 3_650),
                "lower_bay_entrance": (320, 400),
                "rockaway_inlet": (55, 85),
            },
        ),
        BoundaryArm(
            "narrows",
            (579_600, 4_494_800, 582_500, 4_496_400),
            min_cells=45,
            max_cells=75,  # as built 09-27: 59 (v1.5's 61)
            why="The Verrazzano Narrows, v1.5's segment verbatim (narrows_w → "
            "narrows_e); a tighter box than v1.5's, which reached 1.7 km west onto "
            "Staten Island. 12 NACCS nodes, worst gap 0.71 km. Must stay a WATER-LEVEL "
            "boundary (see V1_5_RARITAN's narrows arm).",
        ),
        BoundaryArm(
            "kvk_east",
            (576_600, 4_499_400, 577_300, 4_501_200),
            min_cells=8,
            max_cells=16,  # as built 09-27: 11
            why="Kill van Kull east mouth, St George hill → Constable Hook (-16 m "
            "channel): Newark Bay, the Kills and the Arthur Kill are COMPUTED behind "
            "it. 11 NACCS nodes since the 09-26 pull, worst gap 0.34 km, peaks "
            "3.45–3.56 m.",
        ),
        BoundaryArm(
            "cd_canal",
            (439_600, 4_376_600, 440_300, 4_378_300),
            min_cells=3,
            max_cells=8,  # as built 09-27: 5
            why="C&D Canal at lon -75.699 (250 m of -13 m between 20 m banks): shuts the "
            "Chesapeake out. ⚠️ ONE NACCS node within 1.5 km, and the canal carries a "
            "0.6 m Sandy-peak gradient (Reedy Point 1.8 → Chesapeake City 1.15); the "
            "line sits ~1.5 m. Open question: move it ~770 m E onto SP10810.",
        ),
    ),
    # ── Walls: river cuts, then the three declared land lines. frm=3 → to=1 makes the
    # edge face ordinary active, so the inactive ground beyond is SFINCS's closed wall.
    mask_overrides=(
        *(
            MaskOverride(
                f"wall_{name}",
                frm=3,
                to=1,
                box=box,
                why=f"Walls river cut {name}: {why}",
            )
            for name, box, why in _V4_RIVER_CUTS
        ),
        MaskOverride(
            "wall_cape_henlopen",
            frm=3,
            to=1,
            box=(487_500, 4_285_900, 493_100, 4_286_700),
            why="Lat 38.725, lon -75.14..-75.083: the Lewes–Rehoboth lowland pinch "
            "(0.5 km below +2 m). Shuts Rehoboth Bay (its own inlet) out; Sandy +3 m "
            "reaches this line, so open it would drain into a basin the model omits.",
        ),
        MaskOverride(
            "wall_henlopen_atlantic",
            frm=3,
            to=1,
            box=(491_500, 4_287_000, 492_700, 4_294_500),
            why="Cape Henlopen's ATLANTIC side, Gordons Pond → the point (x ≈ 492 km, "
            "lat 38.74–38.80): the ring's edge against the switched-off sea came out as "
            "free outflow on −1.2..+2.6 m ground. The Delaware ocean beach is out of scope "
            "and was meant to be WALLED (user 09-27); at +2 / +3 m the flooded cape "
            "drained out here (~120 cells, v4 gate 09-28). Walls act on mask 3 only.",
        ),
        MaskOverride(
            "wall_jamaica_bay",
            frm=3,
            to=1,
            box=(591_400, 4_492_400, 593_300, 4_500_800),
            why="Brooklyn option B (user 09-26): 7.9 km, jamaica_wall_n → mid → s, "
            "Marine Park / Mill Basin at 0–6 m with water on BOTH sides at +3 m — no "
            "natural divide, so a declared wall. Its wet faces are demoted by the arm "
            "whitelist; this box walls the dry ones. Touches the rockaway_inlet arm "
            "box at its south end — harmless: walls act on mask 3, arms on mask 2.",
        ),
        MaskOverride(
            "wall_bayonne",
            frm=3,
            to=1,
            box=(574_500, 4_500_500, 577_300, 4_503_900),
            why="The Newark Bay side of the Bayonne spine, kvk_east's north end → lat "
            "40.679: ~3 km of 1.7–2.9 m ground Sandy wets between the KvK mouth and "
            "the spine. Open, it drains Newark Bay into the Upper Bay the model omits. "
            "Touches the kvk_east arm box — harmless, as above.",
        ),
    ),
    wall_outflow_near_sources_m=500.0,
    wall_outflow_near_forced_m=500.0,  # user 09-28, after the gate read
    no_waterlevel_boxes=tuple(
        NoWaterLevelBox(name, box, why="River head of tide: " + why)
        for name, box, why in _V4_RIVER_CUTS
    ),
    # ── THE DRAWN LINE (user 09-27): the whole ring is active at any depth, the ring
    # seaward of the line is inactive, so the forced cells form ON it. ────────────────
    waterlevel_line=_V4_WATERLEVEL_LINE,
    # From the line's end round the sea and back to its start. The last leg is Cape
    # Henlopen's Atlantic beach (ring edge -75.083 at 38.725 → the cape tip): ~8 km of
    # Delaware ocean beach is walled on its sea side — out of scope (v4 = NJ + Delaware
    # Bay), the bay side (Lewes) is computed.
    waterlevel_line_sea_closure_ll=(
        ("sea_ne", -73.40, 40.58),  # east of jamaica_wall_s, over Rockaway (outside)
        ("sea_se", -73.40, 38.60),  # past the ring's SE corner (-73.55, 38.855)
        ("sea_sw", -75.083, 38.60),  # below the ring's south edge (38.725)
        ("henlopen_beach_s", -75.083, 38.70),  # then up the beach to cape_henlopen
    ),
    # The Tottenville ground is still inside v4 and still New York (no nj_10ft_dem): the
    # positive check on whatever step 3's stack puts there.
    dry_land_boxes_ll=V1_5_RARITAN.dry_land_boxes_ll,
    # NACCS depth-screen exemption north of the Sandy Hook tip, as v1.5 / v3. ⚠️ A
    # northing cannot exempt the Delaware mouth or the C&D — the boundary builder's call.
    open_coast_max_y=V3.open_coast_max_y,
    elevation_list=V4_ELEVATION_LIST,
    # Refinement gating + face z from one pre-merged 25 m raster, as on v3 (a merge of
    # every native tier over this bbox would not fit in memory). Built from the list above
    # by `scripts/build_coarse_bed.py` (step 3, 09-27).
    coarse_elevation_list=({"elevation": "bed_v4_coarse_25m"},),
    precip_dataset="aorc_sandy_v4",  # re-pulled on the ring 09-28 (was 0.33° short N)
    cn_dataset="cn_v4",  # built 09-28 (build_cn_nj.py); SSURGO × NLCD 2012 v4
    landcover="nlcd_2012_v4",  # C1V1 on the v4 bbox; = nlcd_2012 where both valid
    infiltration=True,  # user 09-28; water CN 100, storecumprcp = 1 (model.py)
    cora_waves=DATA
    / "waves_v4"
    / "cora_waves_v4.nc",  # built 09-29 (build_cora_waves.py)
    discharge_geodataset="usgs_sandy_discharge_v4",
    # v3's 25 (all on active v4 faces, 3–23 m) + the 23 above. The frozen mesh was
    # built with the 25; `scripts/sync_obs_points.py --apply` adds the rest to it —
    # observation points never move a water level, so no rebuild.
    obs_gauges=(*V3.obs_gauges, *(_gauge_facts(g) for g in _V4_NEW_GAUGES)),
    hwm_rules=_V4_BASIN_RULES + V3.hwm_rules,
    hwm_geojson=DATA / "validation_v4" / "sandy_hwms_v4.geojson",
    # RE-RENDERED 2026-09-29 on the drawn ring's bbox (the 09-24 render stopped at lat
    # 40.62; the ring reaches 40.994 — Newark Bay / the Meadowlands were unscored). Its
    # source layer is NJ-only, so DE / PA / NY land reads confidently dry now that the
    # far banks are computed: scored only on NJ land (user 09-29), which replaces the
    # two NY boxes v4 inherited from v3 (they are NY land, so the raster covers them).
    motf_tif=DATA / "validation_v4" / "sandy_motf_extent_v4.tif",
    motf_valid_tif=DATA / "validation_v4" / "sandy_motf_valid_nj_v4.tif",
    # Found 2026-10-11 (status notebook): rectangular holes with 1.4 km straight seams over
    # the Salem County marshes; a seam scan finds no other on v4 (FINDINGS §37).
    motf_gap_boxes_xy=(
        (
            "salem_marshes",
            (445_000.0, 4_356_500.0, 466_300.0, 4_399_000.0),
            "Mad Horse Creek / Hancocks Bridge / Artificial Island: the sheet has "
            "rectangular holes here, marsh that flooded reads 0.",
        ),
    ),
    # Found 2026-11-13 (logs/motf_cutoff_jc_2026-11-13/README.md): the NJ MOTF layer is DRY
    # on ground Sandy flooded along Newark Bay and the Arthur Kill — straight cuts in FEMA's
    # own grid (identical in its depth grid and its final NJ+NY boundary), not our render.
    # Lon/lat boxes, scored out by `metrics.motf_exclude_mask` (no raster rebuild);
    # inherited by every v4 variant and nj2 via `replace`. Estimated on 1.1.0's native
    # class rasters: −2.33 km² FA, CSI +0.001; every MOTF row moves — re-score, not delta.
    motf_exclude_boxes_ll=(
        (
            "newark_bay_bergen_point",
            (-74.1480, 40.6400, -74.1246, 40.6593),
            "Bergen Point / Collins Park: FEMA dry, HWM 6087 3.54 m on 2.92 m ground "
            "(model 3.56).",
        ),
        (
            "newark_bay_bayonne_west",
            (-74.1323, 40.6593, -74.1114, 40.6889),
            "Bayonne's Newark Bay shore: FEMA dry on 1.6-3.2 m ground under a 3.5-3.7 m "
            "bay.",
        ),
        (
            "newark_bay_jc_route440",
            (-74.1183, 40.6889, -74.0986, 40.7077),
            "W Jersey City: FEMA's grid ends on a straight line, N 4,506,702 m x "
            "E 576,046 m, 0.2-0.37 m deep to the N, nothing to the S, same ground.",
        ),
        (
            "linden_arthur_kill",
            (-74.2082, 40.5875, -74.1984, 40.6222),
            "Linden shore E of a straight line at lon -74.209: NJ layer clipped near the "
            "NY line; FEMA's final NJ+NY boundary calls 86% of it wet. HWM 6211 3.69 m.",
        ),
    ),
    merged_dep_base_level=2,  # the 3.125 m scoring bed (1.56 m lev3 OOMs the scorer)
    # Where waves are computed (user 09-29): 3.23 M of the 3.97 M active faces — v3's
    # 1.90 M + the bay's 1.33 M (0.77 M wet bed, 0.56 M land). A +5 m cap on the bay's
    # land would save only 65 k (5 %), so none.
    snapwave_footprint_ll=(
        (
            "v3_area",
            V3.region,
            "Everything v3 computed waves on: the NJ Atlantic coast, the back bays, "
            "Raritan / Lower Bay — the open coast stays comparable to v3's premier.",
        ),
        (
            "delaware_bay",
            (
                ("liston_point_de", -75.585, 39.405),
                ("hope_creek_nj", -75.500, 39.460),
                ("ne", -74.850, 39.460),
                ("se", -74.850, 38.600),
                ("sw", -76.000, 38.600),
                ("nw", -76.000, 39.405),
            ),
            "Delaware Bay below its conventional head, the Liston Point – Hope Creek line "
            "(both vertices on land, the line square across the channel); loose outside "
            "the ring on purpose — only SFINCS-active faces count.",
        ),
    ),
    plot_window=(437_000, 626_000, 4_286_000, 4_539_000),
    # Plot metadata only (2026-10-19, the run gallery): v4's first-results zooms
    # (scripts/v4_first_results.py) + Newark Bay / the Raritan and the two Delaware reaches.
    # Inherited by every v4 mask variant through `replace`.
    map_windows={
        "domain": None,
        "ny_bays": (548_000, 600_000, 4_462_000, 4_500_000),
        "newark_raritan": (528_000, 590_000, 4_482_000, 4_525_000),
        "barnegat": (555_000, 592_000, 4_390_000, 4_440_000),
        "great_bay_absecon": (535_000, 575_000, 4_350_000, 4_392_000),
        "cape_may": (480_000, 535_000, 4_292_000, 4_345_000),
        "delaware_bay": (440_000, 520_000, 4_310_000, 4_400_000),
        "delaware_river": (445_000, 525_000, 4_390_000, 4_462_000),
    },
)

# ── v4_hot / v4_hot_plus — 2026-10-02 (user: build A and A+ on v4's mesh) ─────────────
# The river-cut decision memo (reports/river_cut_memo_2026-10-02.html): v4 with its river
# arms trimmed at TODAY'S HEAD OF TIDE (the 09-25 lines). v4_hot_plus (A+) keeps v4's
# +3 m reaches on the two soft tidal limits, the Cohansey and the Neshaminy, where v4's
# +3 m run rises 2.2-2.4 m above the line; at the dams and falls it rises 0-0.11 m.
# Raritan at Bound Brook (where Sandy's marks end), Maurice at the Union Lake dam (user
# 10-02). Rahway, Passaic, Brandywine, Darby and Red Clay keep v4's cut (nothing to gain).
# MASK-ONLY variants of v4's frozen mesh (same faces, same subgrid, new sha), staged with
# `scripts/setup_boundary_depth.py`. Rings: `data/v4_design/region_v4_hot[_plus]_vertices.csv`,
# spliced from v4's by `logs/v4_hot_2026-10-02/splice_ring.py` (hot_<river>_N vertices).
# Inflows: the same 61 v4 flows, the trimmed rivers' points moved onto the new cut.
_V4_HOT_CUTS: dict[str, tuple[Box, str, tuple[str, ...]]] = {
    # name: (wall box = the new edge + 150 m, why, v4 cuts it replaces)
    "delaware_trenton": (
        (513_400, 4_454_000, 520_000, 4_454_400),
        "Delaware at the Trenton falls (head of tide); Q = Trenton 01463500, 1.8 km below.",
        ("delaware_washington_crossing",),
    ),
    "raritan_bound_brook": (
        (540_500, 4_486_500, 540_800, 4_491_200),
        "Raritan at Bound Brook (lon -74.52), where Sandy's marks end; Q = Manville "
        "01400500 + Blackwells Mills 01402000 + Middle Brook 01403150, all placed here.",
        ("millstone_blackwells_mills", "raritan_manville"),
    ),
    "schuylkill_fairmount": (
        (481_000, 4_424_500, 485_800, 4_424_800),
        "Schuylkill at the Fairmount Dam = Philadelphia gauge 01474500.",
        ("schuylkill_manayunk",),
    ),
    "christina_white_clay": (
        (440_700, 4_387_600, 443_400, 4_397_000),
        "The bent 09-25 line across the Christina and White Clay Creek (head of tide); "
        "Q = 01478000 + 01479000 at their own crossings.",
        ("white_clay", "christina_coochs"),
    ),
    "maurice_millville": (
        (493_200, 4_361_300, 497_700, 4_361_700),
        "Maurice at the Union Lake dam, Millville (Union Lake and its fake-pit bed OUT).",
        ("maurice_above_union_lake",),
    ),
    "hackensack_new_milford": (
        (580_000, 4_533_400, 585_500, 4_533_700),
        "Hackensack below the Oradell dam (head of tide); Q = Rivervale 01377000 + "
        "Westwood 01377500 (Pascack) placed here.",
        ("hackensack_rivervale", "pascack"),
    ),
    # Soft tidal limits: in v4_hot only (v4_hot_plus keeps v4's reach).
    "neshaminy_hot": (
        (505_500, 4_440_000, 510_400, 4_440_300),
        "Neshaminy head of tide below Langhorne (soft limit: +3 m rises past it).",
        ("neshaminy",),
    ),
    "cohansey_bridgeton": (
        (477_900, 4_365_500, 481_600, 4_365_800),
        "Cohansey head of tide at Bridgeton (soft limit: +3 m rises past it).",
        ("cohansey_above_sunset_lake",),
    ),
}
_V4_HOT_SOFT = ("neshaminy_hot", "cohansey_bridgeton")
# v4_hot_plus only (user 2026-10-05, A+ chosen): the Maurice cut follows the Union Lake dam
# CREST (ring vertices hot_maurice_dam_* / _spillway_*; lidar crest ~10 m, lake 7.6 m) instead
# of the spliced straight line at lat 39.403, which sat ~100 m into the lake and kept 61 faces
# of its fake-pit bed (FINDINGS part 4). The wall box drops to cover the spillway.
# `v4_hot` keeps the 10-02 cut: its runs are the A-vs-A+ record.
_V4_HOT_PLUS_RECUT: dict[str, tuple[Box, str, tuple[str, ...]]] = {
    "maurice_millville": (
        (493_100, 4_361_000, 497_700, 4_361_850),
        "Maurice at the Union Lake dam crest, Millville (lake and its fake-pit bed OUT; "
        "Q placed in the channel 53 m below the spillway).",
        ("maurice_above_union_lake",),
    ),
}


def _v4_hot(name: str, keep_soft_reaches: bool, recut: dict | None = None) -> Domain:
    new = {
        k: v
        for k, v in {**_V4_HOT_CUTS, **(recut or {})}.items()
        if not (keep_soft_reaches and k in _V4_HOT_SOFT)
    }
    gone = {old for _, _, olds in new.values() for old in olds}
    cuts = tuple((n, b, w) for n, b, w in _V4_RIVER_CUTS if n not in gone) + tuple(
        (n, b, w) for n, (b, w, _) in new.items()
    )
    v4_walls = {f"wall_{n}" for n, _, _ in _V4_RIVER_CUTS}
    others = tuple(o for o in V4.mask_overrides if o.name not in v4_walls)
    return replace(
        V4,
        name=name,
        region=DATA / f"region_{name}.geojson",
        region_source=DATA / "v4_design" / f"region_{name}_vertices.csv",
        mesh_key="v4",  # = data/frozen_mesh_v4, v4's own mesh (V4 resolves it by name)
        mask_overrides=tuple(
            MaskOverride(
                f"wall_{n}", frm=3, to=1, box=b, why=f"Walls river cut {n}: {w}"
            )
            for n, b, w in cuts
        )
        + others,
        no_waterlevel_boxes=tuple(
            NoWaterLevelBox(n, b, why="River head of tide: " + w) for n, b, w in cuts
        ),
        discharge_geodataset=f"usgs_sandy_discharge_{name}",
    )


V4_HOT = _v4_hot("v4_hot", keep_soft_reaches=False)
V4_HOT_PLUS = _v4_hot("v4_hot_plus", keep_soft_reaches=True, recut=_V4_HOT_PLUS_RECUT)

# ── v4_hot_plus_walls — 2026-10-05 (user: fold the day's fixes into a second run) ──────
# A+ with the pre-freeze edge audit's leaks walled (logs/audit_v4_hot_plus_2026-10-05/
# edge_crossings/README.md §A real leaks A1–A6, §B marginal B1–B5) and the Cape Henlopen
# gap B6 closed (wall_henlopen_atlantic's y0 4,287,000 → 4,286,700, onto
# wall_cape_henlopen's top). Each box = the template's OUTFLOW edge cells at the site + 60 m
# (logs/bedfix_2026-10-05/walls/wall_boxes.py). Walls act on mask 3 only (frm=3 → to=1).
# MASK-ONLY variant of v4's frozen mesh like A+ (setup_boundary_depth.py; subgrid tables
# are mask-independent). A separate DOMAIN so A+'s template and runs stay untouched.
_V4_HOT_PLUS_LEAK_WALLS: tuple[tuple[str, Box, str], ...] = (
    (
        "breezy_point_tip",
        (592_263, 4_490_321, 592_436, 4_490_641),
        "A1: overtopped dry tip, 5 outflow cells wet at +0/+2/+3",
    ),
    (
        "leipsic_millpond",
        (451_929, 4_337_863, 452_254, 4_338_280),
        "A2: river inflow ponds and spills, wet at all levels",
    ),
    (
        "tuckahoe_head",
        (519_054, 4_373_860, 519_882, 4_374_470),
        "A3: river inflow ponds past its inflow wall, wet at all levels",
    ),
    (
        "toms_tributary",
        (563_652, 4_424_177, 563_875, 4_424_597),
        "A4: creek at nj_atlantic_n_05, wet at +3",
    ),
    (
        "raritan_mile_run",
        (543_433, 4_484_206, 543_553, 4_484_326),
        "A5: creek (culvert) on the Raritan side, wet at +2/+3",
    ),
    (
        "broadkill_headwater",
        (470_179, 4_291_452, 470_506, 4_291_969),
        "A6: Broadkill headwater creek, wet at +3",
    ),
    (
        "silver_lake_dover",
        (453_348, 4_330_482, 453_567, 4_331_004),
        "B1: lake straddles the ring, holds 3 cm",
    ),
    (
        "pennsauken_branch",
        (511_560, 4_423_434, 512_080, 4_423_560),
        "B2: creek branch, holds 2-5 cm",
    ),
    (
        "creek_burlington_09",
        (503_900, 4_420_910, 504_217, 4_421_233),
        "B3: creek at nj_burlington_09, holds 2.7 cm",
    ),
    (
        "bergen_rail_cut",
        (579_015, 4_510_184, 579_139, 4_510_504),
        "B4: rail cut to the tunnel portal, holds 8.7 cm",
    ),
    (
        "swimming_river_pond",
        (574_181, 4_462_507, 574_708, 4_463_020),
        "B5: inflow pond past the inflow wall, holds 2 cm",
    ),
)


def _henlopen_gap_closed(o: MaskOverride) -> MaskOverride:
    if o.name != "wall_henlopen_atlantic":
        return o
    x0, _, x1, y1 = o.box
    return replace(
        o, box=(x0, 4_286_700, x1, y1), why=o.why + " y0 4,286,700: B6 (10-05)."
    )


V4_HOT_PLUS_WALLS = replace(
    V4_HOT_PLUS,
    name="v4_hot_plus_walls",
    # + the four inflows moved into their channels (re-freeze list §1)
    discharge_geodataset="usgs_sandy_discharge_v4_hot_plus_walls",
    mask_overrides=tuple(_henlopen_gap_closed(o) for o in V4_HOT_PLUS.mask_overrides)
    + tuple(
        MaskOverride(f"wall_leak_{n}", frm=3, to=1, box=b, why=f"Leak wall {n}: {w}")
        for n, b, w in _V4_HOT_PLUS_LEAK_WALLS
    ),
)

# ── v4_refreeze — 2026-10-06 (user: THE re-frozen v4) ─────────────────────────────────
# = v4_hot_plus_walls + the Lewes ring edit (logs/refreeze_2026-10-05/lewes/; bed_candidates
# 4e): the sea closure's last leg ran INSIDE the Lewes–Rehoboth Canal (x ≈ 492.5 km) and
# cut 0.92 km² of canal-fed ground off at +3 m, so the edge moves ~250 m east onto the
# canal's east bank (two closure vertices) and `wall_henlopen_atlantic` widens with it
# (x1 492,700 → 493,050; y0 stays B6's 4,286,700). A MASK change on the same mesh: same faces
# and boundary edges, a new sha (test staging 62283012: active 3,965,068 → 3,965,303).
# Its OWN premier bed is `_subgrid_refreeze` (no `bed-` prefix: THE bed of this domain).
# Separate DOMAIN so run B (`v4_hot_plus_walls`) keeps its template and fingerprint.
# Also here, domain-level only (v3 / v4 / the other v4 variants keep their gauge objects):
#   * the seven USGS gauges with the crest HOLE (FINDINGS §60f; per-gauge last sample read
#     from gtsm/usgs_sandy_tidal_v3.nc) carry `record_ends` + survives_crest False;
#   * `usgs_tidal_absecon_creek` moves off its +2.92 m bank face into the creek channel.
_V4_REFREEZE_HOLE_ENDS = {
    # name: last good sample before the hole (the hole runs to 10-30 04:00 unless noted)
    "usgs_tidal_inside_thorofare": "2012-10-29 03:54",
    "usgs_tidal_tuckerton": "2012-10-29 03:54",
    "usgs_tidal_absecon_creek": "2012-10-29 03:54",
    "usgs_tidal_avalon": "2012-10-28 03:54",  # its hole starts a DAY earlier
    "usgs_tidal_ship_bottom": "2012-10-29 03:54",  # hole to 10-31 04:00
    "usgs_tidal_sea_isle": "2012-10-29 03:54",
    "usgs_tidal_stone_harbor": "2012-10-29 03:54",
}
#: (lon, lat) of the nudged Absecon Creek point: the published point sits on a 25 m bank /
#: bridge face (z_zmin +2.4, z_level +5.4, zmax +12.8 — the US-9 crossing); this is the
#: centre of the nearest active face below MLLW, 66 m ENE (z_zmin -1.09 on the re-freeze
#: bed; logs/refreeze_2026-10-06/v4_refreeze/absecon_obs_face.py).
_V4_REFREEZE_ABSECON_CREEK = (-74.49926, 39.42294)
#: name → (lon, lat, published coordinate, the face it left): gauges whose published point
#: sits on a mostly-dry face (zs at the bed for 33–43 % of the v4_refreeze premier's his
#: output, 2026-10-20). Each goes to the centre of the nearest active face the sea reaches
#: at −0.5 m through the subgrid sills (`sea_level.connected_initial_zs`) on the Phase 4 bed
#: `_subgrid_refreeze_lakes_min` (logs/gauge_nudge_2026-10-20/pick_faces.py).
#: usgs_tidal_sluice_creek (2026-10-22): on the `*_creeks` beds, which paint the creek at the
#: NJ 10 ft fill (−0.24 m at the gauge pool, an ASSUMED bed); the face is reached at −0.2 m
#: (the gauge's observed low water), not −0.5 — this creek's tide never goes that low
#: (logs/creek_beds_2026-10-20/pick_faces_creeks.txt + sluice_B.txt).
_V4_REFREEZE_NUDGED_2026_10_20 = {
    "noaa_cape_may": (-74.95975, 38.96809, "-74.9600, 38.9683", "z_zmin +1.29, 32 m"),
    "usgs_tidal_cape_may_harbor": (
        -74.88895,
        38.94843,
        "-74.8889, 38.9483",
        "z_zmin +1.66, 15 m",
    ),
    "usgs_tidal_barnegat_light": (
        -74.11105,
        39.76088,
        "-74.1106, 39.7608",
        "z_zmin +0.92, 39 m",
    ),
    "usgs_tidal_sluice_creek": (
        -74.83227,
        39.16199,
        "-74.8322, 39.1617",
        "z_zmin +0.92, 33 m",
    ),
}


def _refreeze_gauge(g: ObsGauge) -> ObsGauge:
    if g.name in _V4_REFREEZE_HOLE_ENDS:
        end = _V4_REFREEZE_HOLE_ENDS[g.name]
        g = replace(
            g,
            survives_crest=False,
            record_ends=end,
            note=g.note
            + f" v4_refreeze: crest in the record HOLE — record_ends {end}.",
        )
    if g.name == "usgs_tidal_absecon_creek":
        lon, lat = _V4_REFREEZE_ABSECON_CREEK
        g = replace(
            g,
            lon=lon,
            lat=lat,
            note=g.note + " v4_refreeze: NUDGED off the +2.92 m bank face "
            "(published -74.5000, 39.4231) into the creek channel.",
        )
    if g.name in _V4_REFREEZE_NUDGED_2026_10_20:
        lon, lat, published, left = _V4_REFREEZE_NUDGED_2026_10_20[g.name]
        g = replace(
            g,
            lon=lon,
            lat=lat,
            note=g.note + f" v4_refreeze: NUDGED 2026-10-20 off a mostly-dry face "
            f"({left} away; published {published}) onto the nearest sea-connected face.",
        )
    return g


def _lewes_wall(o: MaskOverride) -> MaskOverride:
    if o.name != "wall_henlopen_atlantic":
        return o
    x0, y0, x1, y1 = o.box
    assert (x0, x1) == (491_500, 492_700), o.box  # the Lewes edit moves THIS box
    return replace(
        o,
        box=(x0, y0, 493_050, y1),
        why=o.why + " x1 493,050: the Lewes edge on the canal's east bank (10-06).",
    )


V4_REFREEZE = replace(
    V4_HOT_PLUS_WALLS,
    name="v4_refreeze",
    mask_overrides=tuple(_lewes_wall(o) for o in V4_HOT_PLUS_WALLS.mask_overrides),
    waterlevel_line_sea_closure_ll=V4_HOT_PLUS_WALLS.waterlevel_line_sea_closure_ll
    + (
        # 2026-10-05 re-freeze (bed_candidates 4e): from henlopen_beach_s the leg to
        # cape_henlopen ran INSIDE the Lewes–Rehoboth Canal; edge moved ~250 m east.
        ("lewes_canal_e_s", -75.0822, 38.715),
        ("lewes_canal_e_n", -75.0848, 38.750),
    ),
    obs_gauges=tuple(_refreeze_gauge(g) for g in V4_HOT_PLUS_WALLS.obs_gauges),
    # 2026-10-15: the 12 coarse-face inflows moved down their creeks
    # (scripts/relocate_coarse_inflows.py; test logs/inflow_move_2026-10-11/), the walls
    # kept on the old points so the mask stays 378014e154b4ff41. Reaches a run only
    # through a RE-STAGED template (CLAUDE.md §5).
    discharge_geodataset="usgs_sandy_discharge_v4_refreeze",
    wall_sources_geodataset=V4_HOT_PLUS_WALLS.discharge_geodataset,
    ksat_dataset="ksat_v4_refreeze",  # cnb arms (2026-10-15)
)

#: v4_refreeze with SnapWave on the bed the flow uses (FINDINGS §63, user 2026-10-28): the
#: same mesh, mask and inputs; only the mesh's face ``z`` changes, to the Phase 4 bed's
#: subgrid mean ground on active faces (``scripts/setup_face_z.py``). ``z`` is half the
#: fingerprint, so this is a domain (new sha, same counts), not an arm.
V4_REFREEZE_SWZ = replace(
    V4_REFREEZE,
    name="v4_refreeze_swz",
    face_z_from="_subgrid_refreeze_lakes_min_creeks_cohansey",
)

#: The Wreck Pond breach arms with SnapWave on THEIR bed (user 2026-10-29): face ``z`` from
#: each breach bed's subgrid mean ground, so the waves see the breach too — on
#: ``v4_refreeze_swz`` they would see the intact dune (§63 (e)). One domain per bed.
V4_REFREEZE_SWZ_WK0 = replace(
    V4_REFREEZE_SWZ,
    name="v4_refreeze_swz_wk0",
    face_z_from="_subgrid_breach_wreck0_creeks_cohansey",
)
V4_REFREEZE_SWZ_WK165 = replace(
    V4_REFREEZE_SWZ,
    name="v4_refreeze_swz_wk165",
    face_z_from="_subgrid_breach_wreck165_creeks_cohansey",
)

#: SnapWave on BARE ground (user 2026-10-30, FINDINGS §55, §63 (h)): face ``z`` from the same
#: bed without the building burn, so the waves cross the blocks while the flow keeps them
#: (``p4-premier`` here keeps the premier's flow bed). Measures buildings in the WAVES.
V4_REFREEZE_SWZ_BARE = replace(
    V4_REFREEZE_SWZ,
    name="v4_refreeze_swz_bare",
    face_z_from="_subgrid_refreeze_lakes_min_nobuildings_creeks_cohansey",
)

#: Model v1.1 (2026-11-06): ``v4_refreeze_swz`` with face ``z`` from the v1.1c flow bed's subgrid
#: mean ground (``_subgrid_v1_1c``: v4e river beds + ``deck_fix_v4b`` + developed / channel n +
#: Alloway / Silver Lake pools + ``ehydro_fill_v4`` + ``nbi_open_v4``;
#: ``logs/nbi_crossings_2026-11-05/``), so SnapWave reads the bed the v1.1 flow uses (§63). Same
#: mesh, mask and inputs as 1.0.0; only face ``z`` moves. 1.x keeps the mesh (CLAUDE.md §6).
#: Marks: the 1.x file = the v4 file's 193 + the 13 the v4 pull missed inside the ring (9 q<=2;
#: user 11-03, a deliberate re-baseline, logs/v2_validation_2026-11-03/ "Decisions" 1).
V4_REFREEZE_SWZ_V11 = replace(
    V4_REFREEZE_SWZ,
    name="v4_refreeze_swz_v11",
    face_z_from="_subgrid_v1_1c",
    hwm_geojson=DATA / "validation_v4" / "sandy_hwms_v4_1x.geojson",
)


# ═══════════════════════════════════════════════════════════════════════════════
# nj2 — MODEL 2.0 (user 2026-11-14: domain name `nj2`). A NEW MESH (CLAUDE.md §6: 2.0 = a new
# mesh). BUILDING 2026-11-14; FROZEN 2026-11-15 (J2 63919024 pass 1) — premier.NJ2,
# 5,181,372 faces / 4,367 boundary edges / sha 5759f6fa6cca6826, data/frozen_mesh_nj2.
# ═══════════════════════════════════════════════════════════════════════════════
# = 1.1.0's domain (V4_REFREEZE_SWZ_V11: v4_refreeze's river cuts at today's head of tide,
# leak walls, the Lewes edge, Keansburg / Overpeck weirs as hand-placed files) with the Upper
# Bay, the Kill van Kull, the Hudson to 40.860 and the East River to Hell Gate COMPUTED:
#   * the `narrows` and `kvk_east` forced arms and the `wall_bayonne` wall are DROPPED;
#   * two short forced cuts instead, read from NACCS points on them: `hudson` (the Hudson at
#     40.860, hudson_w -> hudson_e, 1,941 m) and `hell_gate` (the East River just below the
#     Harlem's mouth, hellgate_w -> hellgate_e, 684 m). Structural argument, as the Narrows
#     move was: each cut is one short section read from NACCS points ON it, nothing is
#     interpolated across a basin (logs/hudson_design_2026-11-02/README.md, decisions 11-03);
#   * the ring (`data/nj2_design/region_nj2_vertices.csv`) follows the Manhattan spine and the
#     Queens / Brooklyn moraine; Manhattan, Brooklyn and Queens are computed COARSE (refinement
#     option B, NY side coarse; no NY buildings — user 11-03);
#   * two declared walls on low ring ground (`wall_e88`, `wall_hellgate_east`; user 11-03 /
#     11-04, walked at 1 m on 1/9" CUDEM: logs/v2_prep_2026-11-04/README.md §3).
# One registered MESH domain (`nj2`, face z = the coarse 25 m bed) and, after the freeze, one
# FACE-Z domain per bed — `nj2_bed2012`, `nj2_bed2026` (user 2026-11-14) — same faces, same
# boundary edges, only the sha differs (2.0.0 is ONE version with two bed options, user 11-03).
# Record: logs/nj2_freeze_2026-11-14/README.md.

#: The drawn SEA line (boundary agent, 2026-11-14): v4's vertices byte for byte under an nj2 header —
#: nj2 changes nothing south of the Narrows. Its four sections, brackets and sea closure carry over.
_NJ2_WATERLEVEL_LINE = DATA / "nj2_design" / "waterlevel_line_nj2.csv"
#: The two new cuts: SEPARATE two-vertex files (the sea line is one path that also closes the sea
#: polygon, so the cuts cannot be appended to it), each a one-section line arm (flat ends: the
#: walls they meet are nobody's).
_NJ2_CUT_HUDSON = DATA / "nj2_design" / "cut_hudson_nj2.csv"
_NJ2_CUT_HELL_GATE = DATA / "nj2_design" / "cut_hell_gate_nj2.csv"
#: v4's sea-line corridor (500 m; edges agent 11-14). 50 m water faces at both cuts, so a face on
#: the line is within ~35 m of it; nothing else forced lies within 9 km; the flat ends keep the
#: walls the cuts meet out of the forced set.
_NJ2_CUT_CORRIDOR_M = _V4_LINE_CORRIDOR_M
_NJ2_SEA_SECTIONS = (
    ("delaware_mouth", "cape_henlopen"),
    ("ocean", "sp_5531"),
    ("lower_bay_entrance", "sp_3767"),
    ("rockaway_inlet", "sp_3903"),
)
_V4_LINE_ARM = {a.name: a for a in V4.boundary_arms if a.line}
_NJ2_SEA_ARMS = waterlevel_line_arms(
    _NJ2_WATERLEVEL_LINE,
    32618,
    tuple((n, first, _V4_LINE_ARM[n].why) for n, first in _NJ2_SEA_SECTIONS),
    corridor_m=_V4_LINE_CORRIDOR_M,
    counts={n: (_V4_LINE_ARM[n].min_cells, _V4_LINE_ARM[n].max_cells) for n, _ in _NJ2_SEA_SECTIONS},
)
#: Cell counts from the first CLEAN nj2 mesh probe (J1b 63918563, 2026-11-14: hudson 28,
#: hell_gate 10 in all three variants — control, 2.0.0, 2.0.0 without the new-ground narrow
#: channels), bracketed as v4's small arms were (narrows 59 -> 45..75, kvk_east 11 -> 8..16).
_NJ2_CUT_ARMS = waterlevel_line_arms(
    _NJ2_CUT_HUDSON,
    32618,
    (
        (
            "hudson",
            "hudson_w",
            "The Hudson at 40.860, ~1 km above the GWB: hudson_w (-73.95753; 45 m W of the "
            "design vertex so the Palisades-foot bank is inside the line, user 11-04) -> hudson_e "
            "(Fort Tryon ridge), 1,941 m, ~1,400 m of it water. NACCS 4481 / 4471 / 4487 "
            "0.30-0.64 km off the line (logs/nj2_edges_2026-11-14/naccs_cuts_nj2.csv). 330 m of "
            "low bank inside the line is forced (accepted, user 11-03). Upriver is OUT; it acts "
            "only through NACCS here.",
        ),
    ),
    corridor_m=_NJ2_CUT_CORRIDOR_M,
    counts={"hudson": (22, 36)},
) + waterlevel_line_arms(
    _NJ2_CUT_HELL_GATE,
    32618,
    (
        (
            "hell_gate",
            "hellgate_w",
            "The East River at Hell Gate, just below the Harlem's mouth: hellgate_w (Carl "
            "Schurz Park) -> hellgate_e (Hallets Point), 684 m, ~544 m water. NACCS 19080 / "
            "11877 ON the line, 11892 0.33 km off. The Harlem and Long Island Sound are OUT. "
            "NACCS may run ~0.2 m high here (one mark; a 2.1 note, user 11-03).",
        ),
    ),
    corridor_m=_NJ2_CUT_CORRIDOR_M,
    counts={"hell_gate": (7, 14)},
)
#: Declared walls on low ring ground (frm 3 -> 1): the run's UTM envelope + 150 m, rounded out.
#: Both also lie within `wall_outflow_near_forced_m` (500 m) of a forced cut; declared anyway,
#: so they hold if that rule changes.
_NJ2_WALLS = (
    MaskOverride(
        "wall_e88",
        frm=3,
        to=1,
        box=(588_800, 4_514_300, 589_400, 4_514_800),
        why="e88 -> hellgate_w, 385-644 m of the 691 m leg: 261 m of 3.22 m ground (Yorkville / "
        "East End Ave). Reached from inside only at 8.4-10.4 m but from OUTSIDE at 6.44 m, so "
        "under the ring rule it stays a wall (user 11-03 decision 5).",
    ),
    MaskOverride(
        "wall_hellgate_east",
        frm=3,
        to=1,
        box=(589_700, 4_514_200, 590_300, 4_514_800),
        why="hellgate_e -> astoria, 0-300 m: Astoria's low bank (low point 2.02 m) beside the "
        "Hell Gate cut, the ONLY ring ground below 6.44 m reached from inside (1 m walk on 1/9\" "
        "CUDEM, logs/v2_prep_2026-11-04/README.md §3).",
    ),
)
#: Dropped from 1.1.0 (the Upper Bay is computed now).
_NJ2_DROPPED_ARMS = ("narrows", "kvk_east")
_NJ2_DROPPED_WALLS = ("wall_bayonne",)

#: Four HWM basin rules placed FIRST (logs/v2_validation_2026-11-03/README.md §1): without them
#: 64 of the 69 new marks (Manhattan, Brooklyn, Queens included) fall into `newark_bay`, which
#: has no east limit short of x 590 km. Checked: no 1.x mark changes basin
#: (basin_rules_check.py). The NJ / NY line is a straight fit between the marks on the two
#: banks, NOT the legal state line.
_NJ2_STATE_LINE = dict(slope_x0=582_800, slope_y0=4_510_000, slope=0.41)
_NJ2_SPINE = dict(slope_x0=583_600, slope_y0=4_506_400, slope=0.387)
_NJ2_BASIN_RULES = (
    BasinRule(
        "upper_bay_islands",
        xmin=580_300,
        xmax=581_400,
        ymin=4_504_600,
        ymax=4_506_100,
        why="Liberty + Ellis Islands: NY ground in NJ waters, west of the state line",
    ),
    BasinRule(
        "hudson_nj",
        xmin=579_000,
        ymin=4_504_500,
        ymax=4_520_000,
        side=-1,
        **_NJ2_STATE_LINE,
        why="NJ Hudson bank, Liberty State Park → Edgewater; Overpeck / Hackensack marks lie "
        "west of x 579 km or north of y 4 520 km",
    ),
    BasinRule(
        "east_river",
        ymin=4_506_300,
        ymax=4_516_000,
        side=+1,
        **_NJ2_SPINE,
        why="East of the Manhattan spine: Seaport, DUMBO, LES, Williamsburg, Newtown Creek, "
        "LIC, Astoria (Hell Gate cut at y ~4 514.6 km)",
    ),
    BasinRule(
        "upper_bay_ny",
        ymin=4_498_500,
        ymax=4_521_000,
        side=+1,
        **_NJ2_STATE_LINE,
        why="Brooklyn Upper Bay shore, the Battery, Manhattan's Hudson side",
    ),
)

#: Gauges the nj2 ring brings inside (the obs agent's table, data/nj2_design/obs_nj2.csv, "nj2 ADDED"
#: rows; 1.1.0's 48 unchanged). Two scored holdouts (the Battery, Bergen Point), three STN sensor
#: points with no pulled series (model output only), two boundary diagnostics ~110 m inside the cuts
#: (they read the imposed NACCS level: FORCING diagnostics, never holdouts). Not nudged: placed at the
#: published points; read their faces on the frozen mesh (CLAUDE.md §5) before scoring a tide.
_NJ2_NEW_GAUGES = (
    ObsGauge(
        "noaa_battery",
        -74.0142,
        40.7006,
        "surge",
        _NOAA_6MIN,
        "waterlevel",
        8518750,
        survives_crest=True,
        note="INTERIOR in nj2 (10.4 km from the Hell Gate cut, 18.3 km from the Hudson cut): a "
        "holdout of the MODEL, not of the boundary PRODUCT (NACCS was presumably validated "
        "against it; NACCS - obs peak -0.03 m). Peak 3.44 m NAVD88 10-30 01:24 UTC. Was a forcing "
        "input / outside on v1.5-v4.",
    ),
    ObsGauge(
        "noaa_bergen_point",
        -74.1463,
        40.6391,
        "surge",
        "nj2_design/obs_nj2_bergen_point_6min.nc",
        "waterlevel",
        8519483,
        survives_crest=True,
        note=_MLLW_TIE
        + ": NAVD88 = MLLW - 0.846 (station MSL-MLLW 1983-2001) + VDatum LMSL->NAVD88 at the "
        "point. KvK west mouth / Newark Bay: inside v4 too but unscored (no NAVD88). Peak 3.54 m "
        "(derived) 10-30 01:24; NACCS - obs -0.23 m. Position from CO-OPS metadata.",
    ),
    ObsGauge(
        "sss_gowanus",
        -73.98984,
        40.67688,
        note="USGS STN sensor SSS-NY-KIN (Gowanus), OFR 2013-1043: MODEL OUTPUT ONLY until its "
        "series is pulled. Published peak 3.38 m NAVD88 (11.08 ft).",
    ),
    ObsGauge(
        "sss_hoboken",
        -74.0232,
        40.7439,
        note="USGS STN SSS-NJ-HUD-001WL (Hoboken): sensor DAMAGED, no record (SIR 2016-5085 "
        "Table 4). Model output only, at the new NJ area's headline community.",
    ),
    ObsGauge(
        "sss_hackensack_hud002",
        -74.0661,
        40.7998,
        note="USGS STN SSS-NJ-HUD-002WL: peak 2.68 m NAVD88 (8.8 ft, SIR 2016-5085 Table 4), "
        "series not pulled; model output only. 180 m from mark 6095 (2.53 m).",
    ),
    ObsGauge(
        "bc_hudson_cut",
        -73.946,
        40.859,
        note="~110 m inside the hudson forced line: reads the imposed NACCS level. A FORCING "
        "diagnostic, never a holdout.",
    ),
    ObsGauge(
        "bc_hell_gate",
        -73.9385,
        40.776,
        note="~110 m inside the hell_gate forced line (the ~0.2 m NACCS question, hudson_design "
        "§6). A FORCING diagnostic, never a holdout.",
    ),
)

NJ2 = replace(
    V4_REFREEZE_SWZ_V11,
    name="nj2",
    region=DATA / "region_nj2.geojson",
    region_source=DATA / "nj2_design" / "region_nj2_vertices.csv",
    # 🔴 PLACEHOLDER path: the refinement agent's file (v4's recipe + Hudson band option B + a
    # Newark / Meadowlands NJ band + finer Cape May inlets, user 11-14). Read only at build.
    refinement=DATA / "nj2_design" / "refinement_nj2.geojson",
    mesh_key=None,  # its own data/frozen_mesh_nj2
    face_z_from=None,  # the mesh domain: face z = the coarse bed (the bed domains set it)
    building=False,  # FROZEN 2026-11-15 — premier.NJ2 (5181372 / 4367 / 5759f6fa6cca6826)
    # BASE (noaa_sandy_nj) selection on the frozen mask, 2026-11-15 (J2 step 4b,
    # logs/nj2_freeze_2026-11-14/base_support_nj2.txt): Battery 8518750 + Atlantic City
    # 8534720 + Cape May 8536110 in the 100 km buffer of the 5 forced lines — v4's three.
    # The arms force from NACCS 244 (`naccs_sandy_nj2`), declared on each Experiment.
    n_waterlevel_support=3,
    # Same tier list as v4 / 1.x: the NY ground is CUDEM 1/9" (cudem_nj_v3 holds the 2015v1 NY
    # tiles) over 3DEP / GMRT. The 2012 Hudson channel (HD_HUD), the Brooklyn creek carves and
    # the pier carves are OVERLAYS in the 2012-bed recipe, never prepended (CLAUDE.md §5).
    elevation_list=V4_ELEVATION_LIST,
    coarse_elevation_list=({"elevation": "bed_nj2_coarse_25m"},),
    waterlevel_line=_NJ2_WATERLEVEL_LINE,
    obs_gauges=V4_REFREEZE_SWZ_V11.obs_gauges + _NJ2_NEW_GAUGES,
    boundary_arms=_NJ2_SEA_ARMS
    + tuple(
        a
        for a in V4_REFREEZE_SWZ_V11.boundary_arms
        if not a.line and a.name not in _NJ2_DROPPED_ARMS
    )
    + _NJ2_CUT_ARMS,
    mask_overrides=tuple(
        o
        for o in V4_REFREEZE_SWZ_V11.mask_overrides
        if o.name not in _NJ2_DROPPED_WALLS
    )
    + _NJ2_WALLS,
    # Positive checks on the new ground (CLAUDE.md §5: only a positive check finds a bed that
    # is present and wrong). min over each box on CUDEM 1/9" 2026-11-14: Prospect Park 19.0 m
    # (its lake), Green-Wood 5.8 m (a pond; p1 5.8, median 38), Jersey City Heights 27.1 m.
    dry_land_boxes_ll=V4_REFREEZE_SWZ_V11.dry_land_boxes_ll
    + (
        (
            "prospect_park",
            (-73.9760, 40.6600, -73.9660, 40.6700),
            10.0,
            "Prospect Park, Brooklyn moraine (CUDEM min 19.0, median 42.4 m) — new NY "
            "ground inside the nj2 ring.",
        ),
        (
            "green_wood_cemetery",
            (-74.0000, 40.6500, -73.9880, 40.6580),
            5.0,
            "Green-Wood Cemetery (CUDEM min 5.8 m at a pond, median 38.2 m).",
        ),
        (
            "jersey_city_heights",
            (-74.0580, 40.7400, -74.0480, 40.7500),
            15.0,
            "Jersey City Heights on the Bergen ridge (CUDEM min 27.1, median 40.2 m) — was "
            "the v4 ring's edge, interior now.",
        ),
    ),
    hwm_rules=_NJ2_BASIN_RULES + V4_REFREEZE_SWZ_V11.hwm_rules,
    # 276 marks = the 1.x file's 206 + 70 (69 new-area + BER-415 from SIR 2016-5085 Table 5);
    # headline 163 (q <= 2 inside the ring). logs/v2_prep_2026-11-04/README.md §4 (promoted
    # there as sandy_hwms_v2.geojson; copied byte-identical, md5 1e0214e9…).
    hwm_geojson=DATA / "validation_nj2" / "sandy_hwms_nj2.geojson",
    # MOTF: unchanged (user 11-03 decision 5): the v4 render covers the new area, and the
    # NJ-validity raster already excludes NY ground; no NEW-AREA exclusion boxes. The four
    # Newark Bay / Arthur Kill product-cutoff boxes (V4, 2026-11-13) are inherited.
    # SnapWave: v4's footprint (v3's area + Delaware Bay) UNCHANGED — so the Upper New York
    # Bay, the KvK and the lower Hudson get NO waves, the same treatment as Newark Bay in 1.1.0
    # (user 2026-11-14). V3.region ends at the Narrows. Outside the fingerprint.
    map_windows={
        **V4_REFREEZE_SWZ_V11.map_windows,
        "upper_bay_hudson": (575_000, 595_000, 4_495_000, 4_526_000),
    },
    # The shared barrier / throat pair VERBATIM + `hudson_cut` / `hell_gate_cut` (the cut lines
    # moved 110 m inside, through bc_hudson_cut / bc_hell_gate) + `narrows` + `kvk` (computed
    # now). Built by logs/nj2_freeze_2026-11-14/make_crs_nj2.py; nj2_bed2012 inherits it.
    flux_crosssections=DATA / "nj2_design" / "flux_crosssections_nj2.crs",
)

#: J3 leak walls (2026-11-17, user "wall both"; logs/nj2_freeze_2026-11-14/j3_overflow_{2,3}m.txt).
#: The only WET OUTFLOW edge cells of J3 (none at +0): each box = the leaking cell + its low
#: outflow neighbours (z_zmin below the +3 m water there), envelope + 150 m, rounded out — the
#: _NJ2_WALLS rule. Ring cells only carry mask 3, so the box touches nothing else.
_NJ2W_WALLS = (
    MaskOverride(
        "wall_astoria_park",
        frm=3,
        to=1,
        box=(590_300, 4_513_700, 590_900, 4_514_300),
        why="Astoria Park, the 3 outflow cells SE of wall_hellgate_east's end: z_zmin 4.71 / 5.95 "
        "/ 6.48 m; J3 wet the 4.71 m cell (-73.9268, 40.7718) at +2 m (h 0.62) and +3 m (h 1.19) — "
        "the forced Hell Gate crest at +3 m is ~6.6 m. Dry at +0.",
    ),
    MaskOverride(
        "wall_millville_east",
        frm=3,
        to=1,
        box=(500_600, 4_359_500, 501_300, 4_360_000),
        why="ring ~4 km E of Millville (-74.989, 39.387): outflow cells z_zmin 4.50 / 4.75 m under "
        "a +3 m water level of 4.91-5.02 m; J3 wet the 4.50 m cell at +3 m only (h 0.13).",
    ),
)

#: MODEL 2.0.0 MASK (2026-11-17): nj2 + the two J3 leak walls. Same frozen mesh
#: (data/frozen_mesh_nj2): nj2's template with ONLY the mask swapped in from a restage_from_frozen_mesh copy
#: (logs/nj2_freeze_2026-11-14/j3_walls/{restage,assemble}_nj2w.py); same counts, new sha
#: (premier.NJ2W). nj2 and nj2_bed2012 stay as the J3 record.
NJ2W = replace(
    NJ2,
    name="nj2w",
    mesh_key="nj2",
    mask_overrides=NJ2.mask_overrides + _NJ2W_WALLS,
)

#: MODEL 2.0.0, 2012 bed, walled (2026-11-17): nj2w with face z = _subgrid_nj2_2012's mean ground
#: (scripts/setup_face_z.py --from nj2w). The 2.0 waves-on runs go here.
NJ2W_BED2012 = replace(
    NJ2W,
    name="nj2w_bed2012",
    face_z_from="_subgrid_nj2_2012",
)

#: MODEL 2.0.0, 2026 bed (estimated), walled (2026-11-18): nj2w with face z = _subgrid_nj2_2026's mean
#: ground (63997883's build, cp -al into nj2w with sfincs.nc relinked to nj2w's template; then
#: scripts/setup_face_z.py --from nj2w; logs/nj2_freeze_2026-11-14/j3_walls/setup_face_z_nj2w_bed2026.log).
#: cn_dataset = the NLCD 2025 curve number (logs/modern_round_c_2026-11-12/). ⚠️ The CN a run uses is the
#: ``scs`` variable INSIDE the template's sfincs.nc (create_cn at the nj2 template build, from cn_v4), which
#: setup_face_z carries over: this field alone does not change a staged run's soil. DONE 2026-11-18:
#: scripts/set_template_cn.py --check-from cn_v4 --cn cn_2025_v4 (job 64022176; cn_v4 reproduced the stored
#: scs bit for bit; 134,817 of 4,300,646 active faces changed; template cn_rewrite.json). 🔴 RE-RUN it after
#: any re-stage of this template (setup_face_z / setup_boundary_depth copy the 2012 scs back).
NJ2W_BED2026 = replace(
    NJ2W,
    name="nj2w_bed2026",
    face_z_from="_subgrid_nj2_2026",
    cn_dataset="cn_2025_v4",
)

# ── MODEL 2.0.2 (provisional label) FINAL BEDS — the paper's beds (2026-11-30, user decision D1) ──────────────────
# One method for both beds, differing only in survey dates: final2 (the 11-29 channel paints) + the 2012 bed's two
# additions. Face z = each bed's subgrid mean ground (scripts/setup_face_z.py --from nj2w_bed20xx), so SnapWave reads
# the bed the flow uses (the final2 tables had a stale face z). Built, gated, staged and fingerprint-checked by ONE job,
# logs/final_beds_2026-11-30/run_final_beds.slurm (README there). Same mesh, mask and counts as nj2w: the sha is the
# only tell (premier.NJ2W_BED20xx_FINAL). Arms must declare ``subgrid_from = face_z_from``: the sealed template's own
# sfincs_subgrid.nc is NEITHER bed (logs/bed_audit_fable_2026-11-29/README.md §7).

#: 2012 bed FINAL: ``_subgrid_nj2_2012_final3`` = _subgrid_nj2_2012_final2's recipe + ``water_lower_2012_nj2:min`` as
#: the first overlay (the 2026 recipe's lower-only water rule, inside NHD-mapped water, outside the 2012 survey tiers)
#: + ``seawall_notch_fix_2012`` LAST (the 11-22 raise-only dune / seawall notch fill). Every other field = nj2w_bed2012's.
NJ2W_BED2012_FINAL = replace(
    NJ2W_BED2012,
    name="nj2w_bed2012_final",
    face_z_from="_subgrid_nj2_2012_final3",
)

#: 2026 bed FINAL: ``_subgrid_nj2_2026_final2`` as built 11-29 (job 64562158, post-build gate PASS). Neither 2012
#: addition applies: its water rule is already in the recipe (modern_land_lower_nj2), and its dune line comes from the
#: 2015-2024 lidar, not the 2010 tier whose edge made the notches (the six flagged 2026 crests are real: 11-24 triage,
#: logs/notches_2026bed_2026-11-24/README.md). The template keeps nj2w_bed2026's NLCD 2025 ``scs`` (setup_face_z copies
#: the SOURCE template, which is already nj2w_bed2026's; the job re-checks it with set_template_cn.py).
NJ2W_BED2026_FINAL = replace(
    NJ2W_BED2026,
    name="nj2w_bed2026_final",
    face_z_from="_subgrid_nj2_2026_final2",
)

# ── nj3 — MODEL 3.0.0 (user 2026-12-01: a new mesh, ONE pre-Sandy + ONE December 2026 bed) ───────────────────
# nj2w's ring, forced lines, walls, gauges, marks and SnapWave footprint UNCHANGED; the mesh gains two things:
#   * the A12 river band at LEVEL 4 (12.5 m; 57 channels, 239 km, fed by 51 of 61 inflows — user 12-01,
#     logs/refine_rivers_2026-12-01/README.md), written into data/nj3_design/refinement_nj3.geojson by
#     scripts/build_refinement_nj3.py on top of nj2's frozen recipe (names diffed: 27 nj2 + 57 A12);
#   * a frame one level-0 cell longer and wider on its far side (`frame_pad_cells`; the 28 northern Bergen faces with
#     no merged bed on their outer half-cell, logs/level4_support_2026-12-14/PLAN.md). The origin and rotation are
#     nj2's, so every level-0 cell sits where nj2's does.
# merged_dep_base_level stays 2 (3.125 m scoring bed; level-4 strips are 4x4-meaned onto it). `building` until the
# freeze (premier.NJ3 then); bed domains `nj3_bed2012` / `nj3_bed2026` after it, as nj2's. The elevation tiers are
# nj2's until the ONE merge script lands (STATUS "NEW DIRECTION" step 3) — the freeze waits for that, not this entry.
# Recompute after the freeze: engine weir u/v per bed (A12 strips cross the Elizabeth / Rahway levees and the
# Cohansey gate), source_proximity.py, the frozen-mesh file list vs nj2's (CLAUDE.md §5), time step at the crest.
NJ3 = replace(
    NJ2W,
    name="nj3",
    refinement=DATA / "nj3_design" / "refinement_nj3.geojson",
    mesh_key=None,  # its own data/frozen_mesh_nj3, at the freeze
    n_waterlevel_support=None,  # asserted on the real mesh at the freeze (nj2w's is 3)
    face_z_from=None,
    building=True,
    frozen=False,
    frame_pad_cells=1,
    merged_dep_base_level=2,
)

# ── nj3r — MODEL 3.0, RULE-BUILT (user 2026-12-19, Goal 1: "describable in one paragraph, no hand edits") ───────
# Every geographic input is a Step 1 product deposited in data/nj3r_design/ (logs/grid_rules_2026-12-19/README.md,
# SYNTHESIS.md for the methods paragraph and Tables S1 / S3):
#   region     = the computed area: sea-reachable ground below the NACCS Sandy peak + 3 m on the lower of the two
#                beds (+ 500 m, split from neighbouring basins along the bed's divide) + every NHDPlus HR catchment
#                draining into it below the 65 inflow gauges (step1/build_c_domain.py; 55 holes = basins above
#                gauges);
#   frame      = region ∪ the offshore wave band (`frame_regions`; the mask is clipped to the region alone);
#   forced line = nj2's 99 vertices + NACCS sp_11325 off the Barnegat Inlet shoal, deposited; the sea arms are
#                re-cut on it with nj2's sections; the C&D, Hudson and Hell Gate cuts are nj2's;
#   edges      = the EDGE RULE (`edge_closed_below_tif`: outflow below the fill level closed, higher drains) + every
#                edge within 500 m of an inflow closed. NO mask_overrides, land boxes or inactive polygons: the 31
#                hand walls nj2w carries are what the edge rule replaces; the forced-line end walls are inside it
#                (the sea there is below the fill level);
#   refinement = the 6,179 rule polygons (Table S3, step1d/build_refinement_rules.py);
#   rivers     = USGS daily discharge at the rule's inflow points, no area scaling (usgs_sandy_discharge_nj3r);
#   SnapWave   = on the ocean-connected water + 1 km, plus the GMRT band seaward of the line with a rule-built
#                staircase edge (`snapwave_band`, WaveConfig.snapwave_domain = "rule").
# Checks inherited from nj3 stay (dry-land boxes, no-forcing zones, gauges, marks): they test a grid, never edit it.
# Beds: nj3's interim tiers until Step 2's ONE merge script; no fingerprint until the freeze.
_NJ3R = DATA / "nj3r_design"
_NJ3R_BED25 = Path("/scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj3r/bed25/bed25_min_lower.tif")
NJ3R = replace(
    NJ3,
    name="nj3r",
    region=_NJ3R / "region_nj3r.geojson",
    region_source=None,
    frame_regions=(_NJ3R / "wave_band_nj3r.geojson",),
    refinement=_NJ3R / "refinement_nj3r.geojson",
    waterlevel_line=_NJ3R / "waterlevel_line_nj3r.csv",
    boundary_arms=waterlevel_line_arms(
        _NJ3R / "waterlevel_line_nj3r.csv",
        32618,
        tuple((n, first, _V4_LINE_ARM[n].why) for n, first in _NJ2_SEA_SECTIONS),
        corridor_m=_V4_LINE_CORRIDOR_M,
        counts={
            n: (_V4_LINE_ARM[n].min_cells, _V4_LINE_ARM[n].max_cells)
            for n, _ in _NJ2_SEA_SECTIONS
        }
        # The rule's refinement puts Rockaway Inlet at 25 m (nj2: 50 m), so the same line
        # crosses ~twice the cells: 144 on the 12-19 scratch build (117 of them at 25 m),
        # 146 on the frozen mesh (12-20). Bracket = 144 +-20 %, nj2's margin.
        | {"rockaway_inlet": (115, 175)},
    )
    + tuple(a for a in NJ3.boundary_arms if a.name in ("cd_canal", "hudson", "hell_gate")),
    mask_overrides=(),
    land_boxes=(),
    inactive_polygons_ll=(),
    always_active_boxes_ll=(),
    wall_outflow_near_sources_m=500.0,
    wall_sources_geodataset=None,
    wall_outflow_near_forced_m=0.0,
    edge_closed_below_tif=_NJ3R / "fill_level_nj3r.tif",
    discharge_geodataset="usgs_sandy_discharge_nj3r",
    snapwave_footprint_ll=(
        (
            "snapwave_area",
            _NJ3R / "snapwave_area_nj3r.geojson",
            "every ocean-connected water cell (bed < 0 m, connected to the forced line) + 1 km (step1c_tables.py)",
        ),
    ),
    snapwave_band=_NJ3R / "wave_band_nj3r.geojson",
    mesh_key=None,  # its own data/frozen_mesh_nj3r
    building=False,  # FROZEN 2026-12-20 — premier.NJ3R (7265990 / 4416 / 4f914000cb49a7e3)
    # BASE (noaa_sandy_nj) selection on the frozen mask, 2026-12-20 (logs/nj3r_freeze_2026-12-20/
    # base_support_nj3r.txt): Battery 8518750 + Atlantic City 8534720 + Cape May 8536110 in the 100 km
    # buffer of the 6 forced lines — nj2's three.
    n_waterlevel_support=3,
    # The mesh bed (Step 2, 2026-12-20): the per-cell minimum of the two rule beds (2012-10-29, 2026-12-31) at 25 m,
    # each min-pooled from 3.125 m (scripts/build_bed_rules.py --stage bed25 --date lower), then GMRT v4 where it
    # has no data. The refinement gates on the rule bed alone. The SUBGRID never reads these: one table set per bed
    # date from scripts/build_subgrid_compose.py.
    coarse_elevation_list=(
        {"elevation": str(_NJ3R_BED25)},
        {"elevation": str(DATA / "elevation_v4" / "gmrt_v4.tif")},
    ),
    gate_elevation_list=({"elevation": str(_NJ3R_BED25)},),
)

#: nj3r with face z = the 2012 rule bed's subgrid MEAN ground (``_subgrid_nj3r_2012``, S3 job 65629450;
#: scripts/setup_face_z.py --from nj3r). The first Model 3.0 runs (logs/nj3r_first_runs_2026-12-20/README.md).
#: Same mesh, mask and counts as nj3r; the sha is the only tell (premier.NJ3R_BED2012, printed by setup_face_z).
NJ3R_BED2012 = replace(
    NJ3R,
    name="nj3r_bed2012",
    mesh_key="nj3r",
    face_z_from="_subgrid_nj3r_2012",
)

#: nj3r with face z = the 2012 rule bed REBUILT with rule C-T (user 2026-12-21: an eHydro survey > 2 m below R2's
#: lidar wins — a water-surface return; ``bedrules.LIDAR_SURFACE_GAP_M``), ``_subgrid_nj3r_2012b``. Fixes the Shark
#: River throat the first bed paved (logs/shark_river_2026-12-21/README.md); nj3r_bed2012 stays as that first run's
#: record. Same mesh, mask and counts; the sha is the only tell (premier.NJ3R_BED2012B).
NJ3R_BED2012B = replace(
    NJ3R,
    name="nj3r_bed2012b",
    mesh_key="nj3r",
    face_z_from="_subgrid_nj3r_2012b",
)

#: nj3r with face z = the 2012 rule bed REBUILT with the fixed chart-depth rule (12-21: nearest charted soundings, only
#: where the DEM stands > 0.25 m above the depth area's shallow limit; logs/chart_rule_2026-12-21/README.md),
#: ``_subgrid_nj3r_2012c``. nj3r_bed2012b stays as run 2's record. Same mesh, mask and counts; the sha is the only tell.
NJ3R_BED2012C = replace(
    NJ3R,
    name="nj3r_bed2012c",
    mesh_key="nj3r",
    face_z_from="_subgrid_nj3r_2012c",
)

#: Gauge points moved for the rebuilt 3.0 (2026-12-22, logs/gauge_points_2026-12-22/README.md). New Castle's published spot
#: falls on a shallow bank cell cut off from the river below about -0.1 m, so it reads 1.33 m of a 1.57 m tide. Moved 160 m to
#: the nearest cell that reads the river's tide. The Battery was a candidate too; the 2012c bed already fixed its cell.
#: For ``nj30`` only: earlier domains keep the published points. Re-check on the new mesh with ``check_points.py``.
NJ30_MOVED_GAUGES = {"usgs_tidal_new_castle": (-75.58703, 39.64996)}


def _nj30_gauge(g: ObsGauge) -> ObsGauge:
    """``g`` at its moved point, if it has one (see ``NJ30_MOVED_GAUGES``)."""
    if g.name not in NJ30_MOVED_GAUGES:
        return g
    lon, lat = NJ30_MOVED_GAUGES[g.name]
    note = f"{g.note} Point moved from {g.lon}, {g.lat} (shallow bank cell, clipped low water; 2026-12-22)."
    return replace(g, lon=lon, lat=lat, note=note.strip())


# ── nj30 — MODEL 3.0 REBUILT (user 2026-12-22: "one rebuild" with every agreed fix, docs/ISSUES_3.0.md) ─────────
# nj3r's rules, re-run on the new beds (sloping rivers if the river test supports them, lakes at their own level, bridge
# decks lowered to the final channel), plus the 100 m waterfront buffer, the smoothed 25 m coastal band and New Castle's
# gauge point. A new name, so nj3r and its runs stay checkable. Forced line, wave band, inflows and discharge are nj3r's
# files: the rebuild REFUSES if its own copies differ. Built by logs/rebuild_nj30_2026-12-22/ into data/nj30_design/ and
# bed_rules_nj30/. FROZEN 2026-12-28 (user; logs/nj30_freeze_2026-12-28/README.md) with ONE edit after the rebuild:
#   the forced line's shore end 3 km down the Atlantic beach from Cape Henlopen (user 12-27; at the headland tip the
#   forced level pumped a false 13.8 m/s jet, logs/henlopen_2026-12-27/). Declared in `waterlevel_line` and `region`
#   (= the rule's region + the strip); on the mesh it is 599 mask flags, data/nj30_design/mask_cape_3km.csv.
# 🔴 A new build from the rules is not known to give those flags cell for cell: compare it with the frozen mask.
_NJ30 = DATA / "nj30_design"
_NJ30_BED25 = Path("/scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj30/bed25/bed25_min_lower.tif")
#: v4's bracket was 3,100-3,650.
NJ30_OCEAN_MAX_CELLS = 3_850
NJ30 = replace(
    NJ3R,
    name="nj30",
    region=_NJ30 / "region_nj30_cape.geojson",
    waterlevel_line=_NJ30 / "waterlevel_line_nj30.csv",
    refinement=_NJ30 / "refinement_nj30.geojson",
    edge_closed_below_tif=_NJ30 / "fill_level_nj30.tif",
    snapwave_footprint_ll=(
        (
            "snapwave_area",
            _NJ30 / "snapwave_area_nj30.geojson",
            "every ocean-connected water cell (bed < 0 m, connected to the forced line) + 1 km (step1c_tables.py)",
        ),
    ),
    obs_gauges=tuple(_nj30_gauge(g) for g in NJ3R.obs_gauges),
    coarse_elevation_list=(
        {"elevation": str(_NJ30_BED25)},
        {"elevation": str(DATA / "elevation_v4" / "gmrt_v4.tif")},
    ),
    gate_elevation_list=({"elevation": str(_NJ30_BED25)},),
    # nj3r's arms cut on nj30's own line, the ocean one with a higher maximum (user 2026-12-24): part of it off Monmouth
    # now has 25 m cells instead of 50 m, so 3,666 forced cells (nj3r 3,516). logs/rebuild_nj30_2026-12-22/boundary_check.py
    boundary_arms=waterlevel_line_arms(
        _NJ30 / "waterlevel_line_nj30.csv",
        32618,
        tuple((n, first, _V4_LINE_ARM[n].why) for n, first in _NJ2_SEA_SECTIONS),
        corridor_m=_V4_LINE_CORRIDOR_M,
        counts={
            a.name: (a.min_cells, NJ30_OCEAN_MAX_CELLS if a.name == "ocean" else a.max_cells)
            for a in NJ3R.boundary_arms
            if a.line and a.name in dict(_NJ2_SEA_SECTIONS)
        },
    )
    + tuple(a for a in NJ3R.boundary_arms if a.name not in dict(_NJ2_SEA_SECTIONS)),
    n_waterlevel_support=3,  # the BASE (NOAA) selection: Battery, Atlantic City, Cape May, as nj3r. Arms force from 561.
    building=False,  # FROZEN 2026-12-28 — premier.NJ30 (7591091 / 4416 / 24fc07325316bd57)
)

#: MODEL 3.0, 2012 bed: nj30 with face z = the 2012 rule bed's subgrid MEAN ground (``_subgrid_nj30_2012``). Same mesh,
#: mask and counts; the sha is the only tell. NJ30_BED2026 is its twin.
NJ30_BED2012 = replace(
    NJ30,
    name="nj30_bed2012",
    mesh_key="nj30",
    face_z_from="_subgrid_nj30_2012",
)

#: MODEL 3.0, December 2026 bed: the same mesh, face z from the 2026 rule tables, Long Slip (Hoboken) filled
#: (logs/bed2026_finish_2026-12-28/). Its tables were built without the ground rasters.
NJ30_BED2026 = replace(
    NJ30,
    name="nj30_bed2026",
    mesh_key="nj30",
    face_z_from="_subgrid_nj30_2026",
)

# ── nj2w_oldcut: Model 1.1.0's FORCED LINES on Model 2.0's MESH (2026-11-22, user-approved Experiment 1) ──────
# The harbour CSI-dip test (logs/csi_dip_design_2026-11-22/README.md): nj2w's mesh + 2012 bed + weirs, but 1.1.0's
# ring and boundary — the Upper Bay, Hudson and East River INACTIVE again, the `narrows` and `kvk_east` arms forced
# (from naccs_sandy_v4, declared on the arm), `wall_bayonne` back. Paired with nj2w_bed2012's waves-off twin it
# isolates the computed harbour; paired with 1.1.0's waves-off run it isolates the mesh (the 25 m
# `newark_meadowlands` band). A MASK variant of the frozen nj2 mesh (no freeze): same faces, new sha, new
# boundary-edge count. Two registrations as nj2w -> nj2w_bed2012. A DIAGNOSTIC domain, never a candidate model.
#: Cell counts of the two 1.1.0 arms ON THE nj2 MESH: in-memory probe 2026-11-22
#: (logs/csi_dip_design_2026-11-22/probe_fingerprint.py -> probe_nj2w_oldcut.log): narrows 30 (v4: 59 — the Narrows
#: runs at 50 m on nj2, `narrows_cut` dropped, so v4's [45, 75] would refuse), kvk_east 12 (v4: 11, its [8, 16] kept).
_NJ2W_OLDCUT_ARM_COUNTS = {"narrows": (23, 38), "kvk_east": (8, 16)}
#: 2.0 gauges kept (active inside 1.1.0's ring): Bergen Point (scored) + the Hackensack HUD-002 sensor (output only).
_NJ2W_OLDCUT_EXTRA_GAUGES = ("noaa_bergen_point", "sss_hackensack_hud002")
NJ2W_OLDCUT = replace(
    NJ2W,
    name="nj2w_oldcut",
    mesh_key="nj2",
    region=V4_REFREEZE_SWZ_V11.region,
    region_source=V4_REFREEZE_SWZ_V11.region_source,
    boundary_arms=_NJ2_SEA_ARMS
    + tuple(
        replace(
            a,
            min_cells=_NJ2W_OLDCUT_ARM_COUNTS[a.name][0],
            max_cells=_NJ2W_OLDCUT_ARM_COUNTS[a.name][1],
        )
        if a.name in _NJ2W_OLDCUT_ARM_COUNTS
        else a
        for a in V4_REFREEZE_SWZ_V11.boundary_arms
        if not a.line
    ),
    mask_overrides=V4_REFREEZE_SWZ_V11.mask_overrides
    + tuple(o for o in _NJ2W_WALLS if o.name == "wall_millville_east"),
    obs_gauges=V4_REFREEZE_SWZ_V11.obs_gauges
    + tuple(g for g in _NJ2_NEW_GAUGES if g.name in _NJ2W_OLDCUT_EXTRA_GAUGES),
    dry_land_boxes_ll=V4_REFREEZE_SWZ_V11.dry_land_boxes_ll,
    # barrier / throat / kvk verbatim from nj2's file + `newark_bay_s` (lat 40.670, north of both Kills: the net
    # flow into Newark Bay) + `arthur_kill_carteret` (lat 40.600). Outside the fingerprint.
    flux_crosssections=DATA / "nj2_design" / "flux_crosssections_nj2_oldcut.crs",
)
#: nj2w_oldcut with face z = _subgrid_nj2_2012's mean ground (scripts/setup_face_z.py --from nj2w_oldcut).
NJ2W_OLDCUT_BED2012 = replace(
    NJ2W_OLDCUT,
    name="nj2w_oldcut_bed2012",
    face_z_from="_subgrid_nj2_2012",
)

#: MODEL 2.0.0, 2012 bed (GATE 2, 2026-11-16): nj2's mesh with face ``z`` = the 2012 bed's
#: subgrid mean ground (``_subgrid_nj2_2012``, J2 63941532 pass 2: v1.1c's tiers + HD_HUD 2012
#: paint + the v1.2a five + the Brooklyn creek / upper Gowanus / pile-pier carves;
#: logs/nj2_freeze_2026-11-14/README.md §5), staged by ``scripts/setup_face_z.py --from nj2``,
#: so SnapWave reads the bed the flow uses (§63). Same mesh, mask and counts as nj2 — the sha is
#: the only tell (premier.NJ2_BED2012). Every other field = nj2's. Arms: the 2.0 design gate (J3).
NJ2_BED2012 = replace(
    NJ2,
    name="nj2_bed2012",
    mesh_key="nj2",  # = data/frozen_mesh_nj2
    face_z_from="_subgrid_nj2_2012",
)


DOMAINS: dict[str, Domain] = {
    d.name: d
    for d in (
        V1_MONMOUTH,
        V1_5_RARITAN,
        V2_BARNEGAT,
        V3,
        V4,
        V4_HOT,
        V4_HOT_PLUS,
        V4_HOT_PLUS_WALLS,
        V4_REFREEZE,
        V4_REFREEZE_SWZ,
        V4_REFREEZE_SWZ_WK0,
        V4_REFREEZE_SWZ_WK165,
        V4_REFREEZE_SWZ_BARE,
        V4_REFREEZE_SWZ_V11,
        NJ2,
        NJ2_BED2012,
        NJ2W,
        NJ2W_BED2012,
        NJ2W_BED2026,
        NJ2W_BED2012_FINAL,
        NJ2W_BED2026_FINAL,
        NJ3,
        NJ3R,
        NJ3R_BED2012,
        NJ3R_BED2012B,
        NJ3R_BED2012C,
        NJ30,
        NJ30_BED2012,
        NJ30_BED2026,
        NJ2W_OLDCUT,
        NJ2W_OLDCUT_BED2012,
    )
}


def _check_acquisition_only(dom: "Domain") -> None:
    """An acquisition-only domain must be INERT: extent resolution and nothing else.

    Called at import for every registered domain. The three registry guards that an
    acquisition-only domain skips (fingerprint, per-domain fingerprint resolution, basin
    rules) are replaced by these, which are strictly harder to satisfy by accident.
    """
    if not dom.acquisition_only:
        return
    bad = []
    if dom.mesh_key is not None:
        bad.append("mesh_key is set — an acquisition-only domain has no mesh")
    if dom.frozen:
        bad.append("frozen is set — frozen means staged-and-scored, the opposite")
    if dom.boundary_arms:
        bad.append("boundary_arms are declared — there is no boundary to whitelist")
    if dom.hwm_rules:
        bad.append("hwm_rules are declared — there is nothing to score")
    if dom.n_waterlevel_support is not None:
        bad.append(
            "n_waterlevel_support is declared — it must be asserted against hydromt's "
            "own selection on the real mesh, not guessed from a rectangle"
        )
    if bad:
        raise ValueError(
            f"domain {dom.name!r} is acquisition_only but: " + "; ".join(bad)
        )


def _check_building(dom: "Domain") -> None:
    """A building domain has a REAL polygon and NO mesh. Both halves are asserted.

    The first half is what separates it from ``acquisition_only`` (a rectangle); the
    second is what separates it from sealed (a fingerprint). A domain that is both
    flags at once is a contradiction.
    """
    if not dom.building:
        return
    bad = []
    if dom.acquisition_only:
        bad.append("acquisition_only is ALSO set — a domain is one state, not two")
    if "PROVISIONAL" in dom.region.name:
        bad.append(f"region is still the provisional rectangle ({dom.region.name})")
    if dom.mesh_key is not None:
        bad.append("mesh_key is set — building means no frozen mesh yet")
    if dom.frozen:
        bad.append("frozen is set — freeze clears `building`, not the other way round")
    if bad:
        raise ValueError(f"domain {dom.name!r} is building but: " + "; ".join(bad))


for _d in DOMAINS.values():
    _check_acquisition_only(_d)
    _check_building(_d)


#: Domains whose elevation/precip/etc. tiers are the READ-ONLY archive's
#: (``data/elevation`` and friends: since 2026-11-07 real directories here whose files
#: are HARD LINKS to ``~/nj_coast_sfincs/data`` — same inodes, mode ``dr-xr-xr-x`` /
#: ``r--r--r--`` carried over; before that, symlinks into it). A puller must never target
#: these: the freeze is what keeps their fingerprints reproducible, on disk it simply
#: returns EPERM, and a chmod'ed write would land in the archive's copy too.
ARCHIVED_TIER_DOMAINS = ("v1_monmouth", "v1_5_raritan", "v2_barnegat")


def acquisition_dir(kind: str, dom: "Domain | None" = None) -> Path:
    """``data/<kind>_<domain>`` for a domain being assembled. Refuses the built ones.

    Every acquisition script used to write a FIXED path under ``data/<kind>/`` — which
    is a symlink into the frozen archive, so all of them failed EPERM the moment a new
    domain needed data. This is the one place that decides where a new domain's pulls
    land, so a sixth puller cannot quietly reintroduce the fixed path.

    ⚠️ Returns the directory only; it is NOT created here. The caller creates it when it
    is about to write, so a script that dies in its argument parsing leaves no empty
    directory behind to look like a completed pull.
    """
    dom = dom or active()
    if dom.frozen or dom.name in ARCHIVED_TIER_DOMAINS:
        raise SystemExit(
            f"refusing to acquire {kind!r} for domain {dom.name!r}: its tiers are the "
            f"archived, read-only data/{kind}/. Run under the NEW domain being "
            "assembled (e.g. NJ_DOMAIN=v3)."
        )
    return DATA / f"{kind}_{dom.name}"


def assert_buildable(dom: "Domain | None" = None) -> "Domain":
    """Refuse to build/stage/probe/freeze an acquisition-only domain.

    The failure this prevents is not subtle but it IS silent: a rectangle resolves a
    bbox perfectly well, so a build launched on one produces a plausible mesh over open
    ocean and inland NJ, and nothing in the numbers says so.
    """
    dom = dom or active()
    if dom.acquisition_only:
        raise RuntimeError(
            f"domain {dom.name!r} is acquisition_only: its region is a PROVISIONAL "
            f"bbox rectangle ({dom.region.name}), not a modelling polygon. It may "
            "resolve a download extent and nothing else. Draw the polygon, point "
            "`region` at it and clear `acquisition_only` first."
        )
    stale = region_source_mismatch(dom)
    if stale:
        raise RuntimeError(stale)
    return dom


def region_source_mismatch(dom: "Domain") -> str | None:
    """Why ``dom.region`` is not a faithful copy of ``dom.region_source``, or ``None``.

    The GeoJSON records the sha256 of the CSV it was written from
    (``scripts/ring_to_geojson.py``); a hand edit to the CSV without a re-run leaves the
    old ring on disk, which every reader would then use without complaint.
    """
    if dom.region_source is None:
        return None
    import hashlib
    import json

    def _rel(p: Path) -> Path:
        return p.relative_to(ROOT) if p.is_relative_to(ROOT) else p

    fix = (
        f"re-run `python scripts/ring_to_geojson.py {_rel(dom.region_source)} "
        f"{_rel(dom.region)}`"
    )
    if not dom.region.exists():
        return f"domain {dom.name!r}: {dom.region} does not exist — {fix}"
    props = json.loads(dom.region.read_text())["features"][0]["properties"]
    have = hashlib.sha256(dom.region_source.read_bytes()).hexdigest()
    if props.get("source_sha256") != have:
        return (
            f"domain {dom.name!r}: {dom.region.name} was written from a different "
            f"{dom.region_source.name} (recorded {str(props.get('source_sha256'))[:16]}, "
            f"on disk {have[:16]}) — {fix}"
        )
    return None


def classify_hwm_basin(x, y, dom: "Domain | None" = None):
    """Label each HWM (easting/northing in the domain CRS) by hydraulic basin.

    First matching rule wins; anything unmatched is ``"unassigned"`` rather than being
    silently folded into a real basin, so a mark that falls outside every rule shows up
    as a visible bucket instead of quietly biasing a neighbour.
    """
    import numpy as np

    dom = dom or active()
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    basin = np.full(x.shape, "unassigned", dtype=object)
    todo = np.ones(x.shape, dtype=bool)
    for rule in dom.hwm_rules:
        if not todo.any():
            break
        hit = todo & rule.matches(x, y)
        basin[hit] = rule.name
        todo &= ~hit
    return basin


def hwm_basin_names(dom: "Domain | None" = None) -> tuple[str, ...]:
    dom = dom or active()
    return tuple(r.name for r in dom.hwm_rules)


def map_windows(dom: "Domain | None" = None) -> dict:
    dom = dom or active()
    return dict(dom.map_windows)


def active() -> Domain:
    """The domain this process is working on (``NJ_DOMAIN`` env var). NO default
    (user, 2026-10-01): a default goes stale as the working domain moves on, and the
    domain a process runs on unasked is how a sweep once came out void (CLAUDE.md §2)."""
    name = os.environ.get("NJ_DOMAIN")
    if not name:
        raise RuntimeError(
            f"NJ_DOMAIN is not set — say which domain, e.g. NJ_DOMAIN=v3. "
            f"Known: {sorted(DOMAINS)}"
        )
    if name not in DOMAINS:
        raise KeyError(
            f"NJ_DOMAIN={name!r} is not a known domain. Known: {sorted(DOMAINS)}"
        )
    view = _SCORING_VIEW.get()
    if view is not None and view.name == name:
        return view
    return DOMAINS[name]


#: ``scoring_view``'s domain, or None. A ContextVar so the view ends with its ``with`` block (and per thread).
_SCORING_VIEW: "ContextVar[Domain | None]" = ContextVar("nj_scoring_view", default=None)


@contextmanager
def scoring_view(view: Domain):
    """Inside the block, :func:`active` returns ``view`` — the active domain with SCORING fields replaced.

    For a run of ANOTHER STORM on this domain (``nj_sfincs/storm.py``, 2026-11-24): ``obs_gauges``, ``hwm_geojson``
    are Sandy facts, so the scorer reads the storm's own through this view while every geographic field (mesh,
    region, boxes, fingerprint name) stays the domain's. Refuses a view of another domain: a view never changes
    WHICH domain is active, only what it is scored against.
    """
    cur = active()
    if view.name != cur.name:
        raise ValueError(f"scoring_view: {view.name!r} is not the active domain {cur.name!r}")
    tok = _SCORING_VIEW.set(view)
    try:
        yield view
    finally:
        _SCORING_VIEW.reset(tok)
