"""Build parameters for the NJ Bight SFINCS model.

Two frozen dataclasses:

* ``BaseConfig`` — everything INVARIANT across the experiments (paths, grid, subgrid,
  elevation merge, simulation window, the water-level boundary source).
* ``WaveConfig`` — the SnapWave knobs, which is most of what an experiment varies.

``Experiment`` binds a name to a set of knobs. The experiment LIBRARY lives in
``experiments.py`` and is keyed by domain — see the module docstring there for why a flat
namespace was wrong.

Paths resolve against the repo root, overridable with ``NJ_ROOT``, so the CLI and a
notebook work regardless of CWD. ``nj_sfincs/__init__.py`` asserts that ``NJ_ROOT``, when
set, is this package's OWN parent.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path

ROOT = Path(os.environ.get("NJ_ROOT", Path(__file__).resolve().parents[1]))
DATA = ROOT / "data"

from . import domain as _domain  # noqa: E402  (geography registry; see domain.py)


def exp_root() -> Path:
    """``experiments/<domain>`` — the run tree for the ACTIVE domain.

    Experiment names are domain-relative on purpose: ``naccs-premier`` and
    ``_template_sealed`` name the same *configuration* on every domain, so the same name
    exists once per domain and means a different model each time. Before this split they
    lived in one flat ``experiments/``, where a merge would have silently destroyed one of
    them.

    A function, not a module constant, because ``NJ_DOMAIN`` is read at call time — a
    constant would freeze whichever domain happened to be active at import.
    """
    return ROOT / "experiments" / _domain.active().name


# Elevation merge, top → bottom; first dataset with data wins.
#
# ⚠️ ORDER IS THE WHOLE POINT. The eHydro tiers MUST outrank `usace_nj_2010`. The 2010
# lidar is green (bathymetric) and returns the real bed in clear shallow water — but in
# deep or turbid water it fails to penetrate and returns the WATER SURFACE (~0 to +2 m),
# which is indistinguishable from land. Ranked first, those bogus returns shadow CUDEM's
# correct bed and SEAL THE CHANNEL SHUT. That is what dammed Shark River Inlet (real bed
# −4.6 to −10.8 m; lidar +0.4 to +2.2 m) and left the whole Shark estuary at exactly
# +0.00 m — never flooding — through Hurricane Sandy. An eHydro survey is a boat with an
# echo sounder: the only source here that measures the bed UNDER the water, so it goes on
# top. See data/data_catalog.yml for per-layer provenance.
#
# ⚠️ `nj_10ft_dem` IS NEW-JERSEY-ONLY. Any domain reaching Staten Island, the Narrows or
# the Rockaway shore falls through it to CUDEM/3DEP there. `build_static` asserts no
# active cell has NoData in the merged bed, which is what turns that from a silent hole
# into a build error.
DEFAULT_ELEVATION_LIST: tuple[dict, ...] = (
    # v1.5's western cuts. CUDEM has no tile west of lon -74.25, so without this the
    # Arthur Kill mouth and the Raritan River fall through to gmrt_nj (~50 m). Carving
    # tier: channel only, ~37% / ~14% of each cut's wet width; the flanks stay on GMRT.
    # ⚠️ Harmless to v1_monmouth — it is a frozen mesh with a frozen subgrid, and this
    # raster is NoData everywhere outside the two surveyed channels.
    {"elevation": "ehydro_raritan_ak"},
    {"elevation": "ehydro_nj"},
    {"elevation": "shrewsbury_ehydro_2015"},
    {
        "elevation": "usace_nj_2010"
    },  # 1 m PRE-Sandy topobathy (fails in deep/turbid water)
    # 🔴 MUST sit ABOVE cudem_nj. CUDEM is MISSING the Ward Point headland — its land stops
    # at lat 40.49982 in every column and the missing ~230 m of New York State is backfilled
    # as -3 to -5.5 m of bay — and it has no tile west of lon -74.2504 at all, so Conference
    # House Park falls through to 50 m GMRT and reads -0.06 m. That phantom water is a
    # VALUE, not NoData, so a tier BELOW cudem_nj would change nothing there, and the
    # no-NoData assert is structurally blind to it. 1 m CoNED, clipped to a declared box:
    # the product is POST-Sandy, so it is kept off erodible pre-storm shoreline on purpose.
    # See scripts/build_coned_sw_raritan.py and scripts/sweep_cudem_flatfill.py (retired 2026-10-15, in git history).
    {"elevation": "coned_sw_raritan"},
    {"elevation": "cudem_nj"},  # 3 m fill: inlets + shelf + Raritan Bay
    {"elevation": "nj_10ft_dem", "zmin": 0.001},  # 3 m fill: inland land, NJ ONLY
    {
        "elevation": "cudem13_nj"
    },  # ~10 m fill: nearshore ocean the 1/9" product never tiled
    {"elevation": "gmrt_nj"},  # ~50 m GMRT offshore tail
)


@dataclass(frozen=True)
class BaseConfig:
    """Forcing-independent build parameters (shared by every experiment)."""

    # ── Paths ────────────────────────────────────────────────────────────────
    data_catalog: Path = DATA / "data_catalog.yml"
    domain: str = field(default_factory=lambda: _domain.active().name)
    region: Path = field(default_factory=lambda: _domain.active().region)
    refinement: Path | None = field(
        default_factory=lambda: (
            (ROOT / os.environ["NJ_REFINEMENT"])
            if os.environ.get("NJ_REFINEMENT")
            else _domain.active().refinement
        )
    )
    reclass_table: Path = DATA / "roughness" / "NLCD_CONUS_mapping.csv"
    # The land-cover raster the roughness + subgrid tables are reclassified from. A knob
    # rather than a literal in model.py so a bed-roughness arm can swap in a recoded
    # raster.
    # ⚠️ Roughness feeds `quadtree_subgrid.create`, so changing it requires a TEMPLATE
    # REBUILD — it is NOT a `prepare_experiment` swap like `waterlevel_geodataset`. The
    # domain seal is sha(z, mask) and does NOT include roughness, so a rebuilt template
    # still audits as the same domain. That is the point: comparable by construction.
    # Defaults to the domain's land cover (Domain.landcover); an arm may still override it.
    roughness_lulc: str = field(default_factory=lambda: _domain.active().landcover)

    # Reproducibility: if set to a pre-built static-mesh dir, build_static COPIES it
    # instead of rebuilding the quadtree (which is environment-sensitive — two builds of
    # identical code can differ by ~18 cells, worth ~0.04 of CSI). Keyed on the domain's
    # `mesh_key`, so the wrong mesh cannot be selected by omission; at worst the path does
    # not exist yet and build_static says so.
    #
    # ⚠️ TWO DOMAINS SHARE A MESH when they differ only in `mask_zmin` (see
    # Domain.mesh_key). The mask is re-derived on a COPY and the subgrid tables are
    # reused — every face already has them — so the boundary-depth pair costs no rebuild.
    frozen_mesh: Path | None = field(
        default_factory=lambda: (
            (ROOT / os.environ["NJ_FROZEN_MESH"])
            if os.environ.get("NJ_FROZEN_MESH")
            else _domain.active().frozen_mesh_dir()
        )
    )

    # ── Grid ─────────────────────────────────────────────────────────────────
    crs: str = "utm"  # let hydromt pick the UTM zone (→ 32618 here)
    base_res: int = 200  # level-0 cell size [m]; refined down to ~25 m
    rotated: bool = True  # rotate the grid to hug the coastline

    # ── Subgrid / mask ───────────────────────────────────────────────────────
    #: Subgrid pixels per cell EDGE, at every level (pixel = cell size / this). Read from
    #: the domain — see Domain.nr_subgrid_pixels.
    nr_subgrid_pixels: int = field(
        default_factory=lambda: _domain.active().nr_subgrid_pixels
    )

    #: 🔴 READ FROM THE DOMAIN, not set here. `mask_zmin` is half of `sha(z, mask)` — the
    #: domain fingerprint — so an "arm" that changed it would fail `assert_sealed_domain`
    #: on its own staged copy. Boundary depth is a DOMAIN axis; see Domain.mask_zmin.
    mask_zmin: float = field(default_factory=lambda: _domain.active().mask_zmin)

    # ── Elevation merge ──────────────────────────────────────────────────────
    elevation_list: tuple[dict, ...] = field(
        default_factory=lambda: (
            _domain.active().elevation_list or DEFAULT_ELEVATION_LIST
        )
    )

    #: See Domain.coarse_elevation_list. Falls back to `elevation_list`.
    coarse_elevation_list: tuple[dict, ...] | None = field(
        default_factory=lambda: _domain.active().coarse_elevation_list
    )
    #: See Domain.gate_elevation_list. Falls back to `coarse_elevation_list`.
    gate_elevation_list: tuple[dict, ...] | None = field(
        default_factory=lambda: _domain.active().gate_elevation_list
    )
    # ── Simulation window (Hurricane Sandy) ──────────────────────────────────
    tref: datetime = datetime(2012, 10, 28)
    tstart: datetime = datetime(2012, 10, 28)
    tstop: datetime = datetime(2012, 10, 31)
    latitude: float = field(default_factory=lambda: _domain.active().latitude)

    # ── Water-level boundary ─────────────────────────────────────────────────
    waterlevel_geodataset: str = "noaa_sandy_nj"
    # Resolved from the domain registry, like `region` and `refinement`: which rivers
    # enter the model is a consequence of where the boundary was drawn, so it is a
    # domain fact rather than a global default.
    discharge_geodataset: str = field(
        default_factory=lambda: _domain.active().discharge_geodataset
    )
    waterlevel_buffer: int = field(
        default_factory=lambda: _domain.active().waterlevel_buffer
    )

    @property
    def data_libs(self) -> list[str]:
        return [str(self.data_catalog)]

    def elevation(self) -> list[dict]:
        """A fresh mutable copy of the elevation list for the hydromt API."""
        return [dict(d) for d in self.elevation_list]

    def coarse_elevation(self) -> list[dict]:
        """The list face z is merged from (the bed itself by default)."""
        return [dict(d) for d in (self.coarse_elevation_list or self.elevation_list)]

    def gate_elevation(self) -> list[dict]:
        """The list the refinement zmin/zmax gate reads (the face-z list by default)."""
        if self.gate_elevation_list:
            return [dict(d) for d in self.gate_elevation_list]
        return self.coarse_elevation()


@dataclass(frozen=True)
class WaveConfig:
    """The SnapWave knobs.

    Atlantic swell cannot diffract into a bay lee, so bay waves have to be *generated*
    there: via local wind-wave growth (``wave_wind``) or injected as infragravity energy
    (``wave_igwaves`` / ``wavemaker``).
    """

    use_waves: bool = False
    wave_wind: bool = False  # local wind-wave growth (routes model wind; sector→360)
    wave_igwaves: bool = False  # infragravity balance (long-period back-bay runup)
    wavemaker: bool = False  # inject waves along the ocean-side wavemaker line

    # Wave boundary forcing (ERA5-coupled support points)
    wave_geodataset: str = "era5_waves_nj"
    wave_era5_node: tuple[float, float] = (-74.0, 40.0)  # nearest valid offshore node
    wave_n_support: int = 7  # alongshore support points on the boundary

    # ── Per-support-point wave forcing ───────────────────────────────────────
    # When set, the wave boundary is read from an UNSTRUCTURED POINT file — dims
    # (time, node) with lon/lat/depth coords — and every support point gets its own
    # NEAREST node instead of one node broadcast alongshore.
    #
    # ⭐ SETTLED, and the reason this field exists. The ERA5 path CANNOT express
    # alongshore structure: a 31 km ERA5 cell cannot resolve a 25 km boundary, so all 7
    # support points receive byte-identical Hs. Worse, it is physically inadmissible at
    # the boundary depth — measured, ERA5 imposes 8.624 m in ~9.9 m of water
    # (gamma 0.86–0.89, ABOVE the 0.78 depth-limited breaking cap) at 7 of 7 points, while
    # CORA's shelf-resolving SWAN imposes 4.98–6.11 m there (gamma 0.50–0.63, admissible)
    # with 1.14 m of alongshore spread. CORA is the adopted wave boundary.
    #
    # ⚠️ CORA is not a gold standard: against NDBC 44025 at the buoy's own location and
    # depth it runs +0.49 m HIGH. That cuts in its favour rather than against it — biased
    # high offshore and STILL only asking ~5–6 m at the 10 m contour means the reduction
    # is shelf transformation, not a low source. Quote the direction, not the value.
    #
    # Path rather than a catalog key on purpose: hydromt's RasterDataset/GeoDataset drivers
    # do not describe an unstructured ADCIRC/SWAN node set.
    wave_point_dataset: Path | None = None
    #: The OPERATIONAL alternative (2026-11-23): a REGULAR lon/lat wave grid — a NetCDF
    #: with hs / tp / wd on (time, lat, lon), e.g. GFS-Wave atlocn.0p16 written by
    #: ``python -m nj_sfincs.wave_grid``. Each support point is interpolated bilinearly
    #: over its WET corners, inverse-distance beyond the coast (nj_sfincs/wave_grid.py).
    #: Mutually exclusive with ``wave_point_dataset``; both None = the ERA5 path.
    wave_grid_dataset: Path | None = field(default=None, repr=False)

    # ── SnapWave / SFINCS boundary DECOUPLING ────────────────────────────────
    # Sharing the SFINCS mesh pins the wave boundary to the WATER-LEVEL boundary at
    # `Domain.mask_zmin`. Setting `decouple_snapwave` lets the SnapWave mask run out to
    # `snapwave_mask_zmin` while the SFINCS mask (and therefore the tide/surge boundary)
    # stays exactly where it is. Seal-safe: premier.py deliberately EXCLUDES snapwave_mask
    # from the domain hash, so only one variable moves.
    decouple_snapwave: bool = False
    snapwave_mask_zmin: float = -30.0  # SnapWave-only depth cut [m]
    # ── GRID-ALIGNED stepped SnapWave boundary (STATUS 2026-09-08) ───────────
    # Name of a `SnapWaveSteps` table in `nj_sfincs.domain.SNAPWAVE_STEPS`. When set, the
    # SnapWave mask is the SFINCS mask PLUS the submerged band out to a boundary drawn
    # along quadtree rows/columns, and the wave boundary is that band's seaward edge.
    # Exists because SnapWave zeroes every cell touching >= 2 boundary cells, and an
    # isobath boundary on an axis-aligned quadtree is a staircase of exactly those
    # corners (43 % of the ring on v3's diagonal south coast). Takes precedence over
    # `decouple_snapwave`. Support points are sampled along the stepped line instead of
    # binned by northing, so the E-W steps and the bottom edge are forced too.
    snapwave_domain: str | None = None
    #: Per-ARM override of ``Domain.open_coast_max_y`` (the northing above which wave-
    #: boundary cells are demoted and no support point is taken). ``None`` = the domain's;
    #: ``inf`` = the whole seaward edge is open coast. Exists for `wave-apex` (2026-09-13):
    #: the v3 rule (y 4,476,000, the tip of Sandy Hook) was written for a blow-up later
    #: traced to support points outside the mesh, and a band that continues to the Long
    #: Island shore needs it lifted for THAT ARM ONLY — never edit the Domain value.
    open_coast_max_y: float | None = None
    #: Names of the ``Domain.boundary_arms`` whose wave-boundary cells carry INCIDENT
    #: waves; every other ``snapwave_mask == 2`` cell is demoted to interior and no support
    #: point is taken from it. ``None`` = no arm filter (the northing rule alone). Exists
    #: for a COUPLED wave boundary (2026-09-28, `wave-coupled`): with the northing rule
    #: lifted, the coupled mask would otherwise impose Atlantic swell on the Narrows and
    #: Arthur Kill cross-sections, which are water-level cuts INSIDE the harbour.
    wave_boundary_arms: tuple[str, ...] | None = None
    wavemaker_line: Path = DATA / "wavemakers" / "wavemaker_line.geojson"
    dtwave: float = 1800.0  # SnapWave coupling interval [s]

    # SnapWave physics parameters. Only emitted when ``tune_physics`` is True.
    tune_physics: bool = False
    snapwave_alpha: float = 1.0  # Baldock breaking alpha
    snapwave_gamma: float = 0.78  # Baldock breaking gamma (breaking depth)
    snapwave_hmin: float = 0.01  # min water depth for SnapWave [m]
    snapwave_dtheta: int = 5  # direction bin size [deg]
    snapwave_fw: float = 0.02  # wave bottom-friction factor
    snapwave_niter: int = 100  # max iterations (÷4 internal sweeps)
    storefw: int = 1  # store extra wave output
    #: Explicit `snapwave_sector` [deg]. ``None`` = derive from ``wave_wind`` (360 with
    #: wind growth, else 180). Exists so a wind-OFF arm can keep the full 360° directional
    #: grid the premier runs on — without it, switching wind off would ALSO narrow the
    #: sector to ±90° around the boundary mean direction, and a one-flag test would be two.
    snapwave_sector: int | None = None
    #: ENGINE keys of our patched SnapWave (the ``…-miche-2`` build; 2026-12-21, the Model 3.0 premier). Written only
    #: when set, so every pre-existing arm's inp is unchanged; ``repr=False`` keeps their repr byte-identical. An
    #: engine without the patch ignores both keys, so the arm must be solved on the miche-2 binary (the job states it).
    #: ``snapwave_nj_fluxform`` 1 = the flux-form update (FINDINGS §64, the 12-18 3.0 setup); ``snapwave_gammax`` =
    #: the height ceiling Hrms <= gammax * h, the engine's default 2.0 when None (§64: a NUMERICAL SAFEGUARD).
    snapwave_nj_fluxform: int = field(default=0, repr=False)
    snapwave_gammax: float | None = field(default=None, repr=False)

    def sector(self) -> int:
        """Directional sector: full circle when wind can grow waves any way."""
        if self.snapwave_sector is not None:
            return int(self.snapwave_sector)
        return 360 if self.wave_wind else 180


@dataclass(frozen=True)
class CalmForcing:
    """A run with no weather: only the sea, on its own window (``nj_sfincs/calm.py``).

    ``boundary`` = ``"mhhw"`` holds the boundary at VDatum MHHW + ``offset_m`` at each point,
    with a start on the same sloped surface; a path = an engine-format boundary file that
    already carries the offset (the tidal twin), with a connected start at ``level_m``.
    Times are sfincs.inp strings (``YYYYMMDD HHMMSS``); ``tref`` = ``tstart``.
    """

    offset_m: float
    boundary: str
    tstart: str
    tstop: str
    level_m: float | None = None
    dtmapout: float = 3600.0
    dtmaxout: float = 21600.0
    #: A CSV of CONSTANT river flows, one row per source of the staged template (``station, x, y, q_used``; 2026-11-27,
    #: ``nj_sfincs/calm.py: write_baseflow``). ``None`` = rivers off (every calm arm so far). Only a TIDE arm (a path
    #: boundary) may carry it: a still arm's start is the map.
    baseflow: str | None = None


@dataclass(frozen=True)
class ColdStart:
    """A cold start LATER than the template's, on the template's own forcing (``spin-*`` arms, 2026-11-23).

    The spin-up lead test (logs/spinup_test_2026-11-23/README.md): how long before a storm's peak must an
    operational run start cold for the peak to forget the start? Only ``tstart`` moves (``tref``, ``tstop`` and every
    forcing file stay the template's, so the engine reads the same series from a later instant), and the start is
    the template's own: ``zsini`` / ``inifile`` as staged, the boundary ramped from ``zsini`` over ``tspinup`` after
    the NEW ``tstart`` (sfincs_input.f90: ``tspinup = t0 + tspinup``), meteo not ramped (``spinup_meteo`` 0), the
    curve-number soil empty. ``dtmaxout`` puts zsmax on an hourly lattice from each arm's own start, so arms starting
    on different whole hours share block edges and their peaks compare over a common window. Times are sfincs.inp
    strings (``YYYYMMDD HHMMSS``)."""

    tstart: str
    dtmaxout: float = 3600.0


@dataclass(frozen=True)
class BoundaryPointOffsets:
    """A per-SUPPORT-POINT offset table for the forced water level (``nj_sfincs/boundary_points.py``, 2026-11-24).

    ``table`` = a CSV, one row per support point, matched by COORDINATE (``lon``/``lat`` or model-CRS ``x``/``y``)
    within ``tol_m``; ``column`` = the metres column to add (constant over the whole series). A table with more rows
    than the line has points refuses unless ``extra_rows_ok`` (a deliberate superset: every point must still match).
    """

    table: str
    column: str
    tol_m: float = 5.0
    extra_rows_ok: bool = False


@dataclass(frozen=True)
class StormValidation:
    """What a storm is scored against (``nj_sfincs/storm.py``: ``scoring_domain``).

    The domain's gauges are SANDY gauges: their ``obs_file`` names Sandy records, and ``record_ends`` /
    ``obs_offset_m`` / ``published_peak`` / ``survives_crest`` are facts about those records. For another storm
    every gauge keeps its position and name (the his point is the same) but those facts are CLEARED, and its
    ``obs_file`` is re-pointed by ``obs_files`` (template file -> storm file, both relative to ``data/``; a file
    not in the map leaves the gauge model-only). ``extra_gauges`` are new his points (the storm's own STN
    sensors, extra stations) appended to the staged ``sfincs.obs`` and scored like any gauge; any per-gauge
    handling the scorer applies by ``obs_var`` (e.g. a storm-tide sensor's still-water mean) applies to them too.
    ``hwm_geojson`` ``None`` = no HWM scoring. ``extent`` = a MOTF-like extent exists for this storm (none do
    yet; ``False`` skips the MOTF + FA keys). ``peak_floor`` (``YYYY-MM-DD HH:MM`` UTC) replaces the Sandy
    ``PEAK_FLOOR`` for gauge peaks: samples before it are spin-up, never the storm.
    """

    peak_floor: str
    obs_files: tuple[tuple[str, str], ...] = ()
    extra_gauges: tuple = ()
    hwm_geojson: Path | None = None
    extent: bool = False


@dataclass(frozen=True)
class StormForcing:
    """Another storm on the same domain (``nj_sfincs/storm.py``; first use Irene 2011, 2026-11-24).

    Applied on the STAGED copy: the window (``tref`` = ``tstart``) and every time-varying forcing are replaced —
    the water-level boundary (``waterlevel_geodataset``, re-run on the template's boundary cells; the arm still
    declares ``n_waterlevel_support``), wind + pressure (``meteo_from``: an engine-ready pair, corner-convention
    marked, like ``Experiment.meteo_from``), rain (``precip_dataset``; ``None`` = this storm has none, so the arm
    must be rain-off), rivers (``discharge_geodataset``; its points must be the template's inflow points or a
    subset — the inflow WALLS are the mask and stay), SnapWave boundary (``wave_point_dataset``, the same
    support-point rule as the premier's CORA file; ``None`` = waves-off arms only). Everything else — mesh, bed,
    weirs, drainage, curve numbers, the template's cold start (``zsini`` + the Overpeck regional ``inifile``,
    ``tspinup``) — is the template's / the arm's, so the domain fingerprint does not move. Times are sfincs.inp
    strings (``YYYYMMDD HHMMSS``).
    """

    name: str
    tstart: str
    tstop: str
    waterlevel_geodataset: str
    meteo_from: Path
    discharge_geodataset: str
    validation: StormValidation
    precip_dataset: str | None = None
    wave_point_dataset: Path | None = None
    #: Catalog key of the boundary whose support points this storm's must be a SUBSET of: the Sandy twin's
    #: ``waterlevel_geodataset`` (the template's own boundary may be another product: nj2w_bed2012's template
    #: carries the 3-gauge ``noaa_sandy_nj`` and the premier swaps in NACCS at 244). ``None`` = the template's.
    support_reference: str | None = None
    note: str = ""


@dataclass(frozen=True)
class Experiment:
    """A named experiment = a label + the knobs to apply to a staged template.

    ``waterlevel_geodataset`` optionally OVERRIDES the base water-level forcing source for
    this experiment only (``None`` = inherit ``BaseConfig``). The override is applied on
    the copied template by re-running ``sf.water_level.create(..., merge=False)`` —
    everything else (mask, subgrid, waves) is identical, so a set of experiments differing
    only in this field is a clean forcing A/B.
    """

    name: str
    waves: WaveConfig
    description: str = ""
    waterlevel_geodataset: str | None = None

    #: Number of water-level support points THIS arm expects, overriding
    #: ``Domain.n_waterlevel_support`` for this arm only. Leave ``None`` unless the arm's
    #: whole point is a different node count.
    #: ⚠️ Never fix a support-point assertion by relaxing the DOMAIN value: that invariant
    #: guards every arm on the domain, and an unintended extra node is silent by nature
    #: (it cost one retired arm +0.18 m of HWM bias). Declaring it here keeps the count
    #: visible next to the arm's description. See ``model.check_waterlevel_support``.
    n_waterlevel_support: int | None = None

    #: BRACKET ONLY. Key into ``premier.BRACKETS``. A bracket is a DELIBERATELY
    #: INADMISSIBLE domain built to BOUND a quantity — never a candidate configuration.
    #: Setting this makes the runner refuse to stage it without ``NJ_ALLOW_BRACKET``,
    #: excludes it from ``--experiments all``, and keeps its metrics out of metrics.csv.
    bracket: str | None = None

    #: Rain ON by default. ``False`` stages the arm WITHOUT the precipitation forcing:
    #: ``finalize`` drops the ``netamprfile`` line from ``sfincs.inp`` and removes the
    #: copied ``sfincs_netampr.nc``, so the solver is never handed the field. Everything
    #: else (mesh, mask, tide, wind, pressure, discharge, waves) is the template's — the
    #: same recipe as the v1.5 ``diag-premier-norain`` diagnostic (FINDINGS §39), now
    #: declared on the arm instead of hand-edited. ⚠️ Not a wave switch: a rain-off
    #: arm with waves on is a legitimate configuration, and its extent metrics stay
    #: ``extent_admissible=True``. What changes is the QUESTION the CSI answers — MOTF
    #: is a surge-only reference, so rain-off measures how much of the model's
    #: false-alarm area was rain the reference structurally cannot contain.
    rain: bool = True

    #: Infiltration ON by default (where the DOMAIN has it, ``Domain.infiltration``).
    #: ``False`` stages the arm with rain but WITHOUT the curve-number infiltration keys
    #: (``model._infiltration_keys(on=False)``), so every drop of rain runs off — v3's
    #: configuration (no infiltration). Rain-off arms carry no infiltration either way.
    #: Written on the staged copy like ``rain``: the template has it ON, so "not adding"
    #: it would inherit it. ``rain-noinfil`` arms (2026-10-08, the v4-vs-v3 rain-pond
    #: marks, FINDINGS part 4 (d)).
    infiltration: bool = True

    #: ``None`` = the domain's ``cna`` curve number. A float stages ``cnb`` (curve number
    #: WITH recovery, ``nj_sfincs/infiltration.py``) from the same CN map, with this
    #: antecedent-moisture factor on S: 1.0 = AMC II, 1.5 = the 2012 estimate, 2.38 = AMC I
    #: (logs/soil_moisture_2026-10-11/README.md §5). Needs ``Domain.ksat_dataset``.
    #: Ignored when infiltration is off (rain-off / ``infiltration=False``).
    cnb_effective: float | None = None

    #: ``bed-*`` ARMS ONLY. Name of a dir under ``experiments/<domain>/`` (convention
    #: ``_subgrid_<what>``, made by ``scripts/rebuild_subgrid.py``) whose
    #: ``sfincs_subgrid.nc`` and ``subgrid/`` REPLACE the sealed template's after staging.
    #: A bed or roughness edit can only enter a run this way: ``build_static`` copies the
    #: frozen mesh and returns early, so a "rebuilt" template is a no-op (CLAUDE.md §5).
    #: The mesh (``sfincs.nc``) stays the template's, so the fingerprint is unchanged and
    #: the staging guard still proves the arm is on the domain; the runner additionally
    #: refuses a subgrid dir whose own ``sfincs.nc`` is not the sealed mesh.
    subgrid_from: str | None = None

    #: ``wind-*`` ARMS ONLY. Multiplies the 10 m wind field (both components) on the
    #: STAGED copy before ``sf.write()`` (``model.finalize``), so ``sfincs_netamuv.nc``
    #: carries the scaled wind and SnapWave's wind growth sees the same field. Pressure
    #: is untouched. A forcing-sensitivity probe (STATUS 2026-09-20: ERA5 is ~10 % low
    #: at the exposed harbour stations, spot-on at the buoys), not a candidate config —
    #: the metrics row carries the MEASURED staged/template ratio
    #: (``provenance.wind_scale_label``), never this number.
    wind_scale: float = 1.0

    #: ``wind-*`` ARMS ONLY. A directory holding a complete engine-ready pair
    #: ``sfincs_netamuv.nc`` + ``sfincs_netamp.nc`` (``scripts/build_wind_naccs_blend.py``)
    #: that REPLACES the staged copy's after ``sf.write()`` (``model.finalize``), byte for
    #: byte, as fresh inodes. The files must carry the engine corner-convention marker
    #: and cover every active face; finalize refuses otherwise. Not combinable with
    #: ``wind_scale``. The template keeps its own meteo, so the pair differs only here.
    meteo_from: Path | None = None

    #: ``slr-*`` ARMS ONLY. Metres added to the boundary water level on the STAGED copy
    #: (``model.finalize``), with a matching start: the offset on every cell the sea
    #: reaches at that level through the subgrid sills, dry elsewhere (``inifile``, and
    #: ``zsini`` = the offset for the boundary ramp) — ``nj_sfincs/sea_level.py`` says why
    #: ``zsini`` alone is wrong. ``None`` = the template's start (``zsini`` 0, no inifile);
    #: ``0.0`` = the same connected start at +0, so a +0/+2/+3 ladder differs ONLY in the
    #: offset. The metrics row carries the MEASURED staged − template boundary mean
    #: (``provenance.sea_level_offset_label``), never this number.
    sea_level_offset_m: float | None = None

    #: ``tide-*`` ARMS (2026-11-18, the Hell Gate forcing test). ``((arm, metres), ...)``: a CONSTANT added to
    #: the whole water-level series of the support points that force each named ``Domain.boundary_arms`` arm,
    #: on the staged copy before ``sf.write()`` (``model.apply_boundary_arm_offsets``). The points are picked by
    #: the ENGINE's rule (each ``mask==2`` cell reads its two nearest support points), and staging REFUSES when
    #: a picked point also forces another arm's cells, so the offset stays on that arm. Unlike
    #: ``sea_level_offset_m`` the start is NOT changed (the template's). Recorded in the staged
    #: ``boundary_arm_offsets.json`` + ``provenance.txt``. ``()`` = the forcing file as built.
    boundary_arm_offsets: tuple[tuple[str, float], ...] = ()

    #: ``src-*`` ARMS ONLY (2026-10-17). A GeoDataset NetCDF of EXTRA point sources
    #: (``discharge(time, index)`` m3/s; ``lon``/``lat`` or model-CRS ``x``/``y``; optional
    #: ``name``) APPENDED to the staged ``netsrcdisfile`` after the write
    #: (``model.append_extra_discharge``). The template's sources, mask and fingerprint are
    #: untouched — ``discharge_geodataset`` is a domain field that reaches a run only through
    #: the template, and builds the inflow walls where ``wall_sources_geodataset`` is unset.
    #: First use: the EurOtop wave-overtopping inflow into Deal Lake
    #: (``scripts/eurotop_overtopping.py``, logs/overtopping_2026-10-17/). The metrics row
    #: carries ``provenance.extra_discharge_label`` (names, peak, volume, sha), read from the
    #: staged sidecar, never this path.
    extra_discharge: Path | None = None

    #: ``river-*`` ARMS (2026-11-30, paper audit A2 F5). A complete ENGINE-FORMAT ``sfincs_netsrcdisfile.nc`` that
    #: REPLACES the staged one byte for byte after the write (``model.replace_discharge_from``, a new inode), like
    #: ``meteo_from`` for wind. It must carry the staged file's sources exactly (same ``stations``, ``x``, ``y``) and
    #: cover the run window; staging refuses otherwise. So only the FLOW SERIES change: the Sandy 15-min USGS
    #: instantaneous record instead of the template's daily means stamped at 00:00 UTC, or zero flow at every source
    #: (the rivers-off twin). Recorded in the staged ``discharge_from.json``. ``None`` = the template's discharge.
    #: ``repr=False`` keeps every pre-existing arm's repr byte-identical.
    discharge_from: Path | None = field(default=None, repr=False)

    #: ``weir-*`` ARMS ONLY (2026-11-03). A complete SFINCS weir file that REPLACES the staged
    #: ``sfincs.weir`` byte for byte (``model.finalize``, through ``restore_weir``, so it lands
    #: after ``sf.write()`` as a new inode). A structure assumption (the Overpeck dam open or
    #: closed) is then an arm, not a template edit, and a re-stage reproduces it. The metrics row
    #: carries ``provenance.weir_label`` (md5 + polyline names of the STAGED file), never this
    #: path. ``None`` = the template's weirs.
    weir_from: Path | None = None

    #: ``struct-*`` ARMS ONLY (2026-11-12). A SFINCS drainage-structure file (``drnfile``: one line per structure,
    #: ``x_in y_in x_out y_out type par1``; type 1 pump / 2 culvert / 3 check valve, sfincs_discharges.f90) copied
    #: into the staged dir as ``sfincs.drn`` (a NEW inode) and keyed in ``sfincs.inp`` after every writer
    #: (``model.apply_drainage``). The template has none; the mesh, bed and fingerprint are untouched, so an open
    #: culvert under an embankment the bed reads as solid is an arm, not a bed edit. Types 4 / 5 (controlled gates)
    #: are REFUSED: with both levels under the sill the engine divides 0 by 0 and sets both faces to their bed
    #: every step (logs/culverts_drn_2026-11-12/toy). The metrics row carries ``provenance.drainage_label`` (md5,
    #: count, types, and the engine log's own count), never this path. ``None`` = no drainage structures.
    drn_from: Path | None = None

    #: ``null-*`` ARMS ONLY (2026-10-19). Air density written to the staged ``sfincs.inp``
    #: (``rhoa``; the template's is 1.25) after every writer, so nothing restores 1.25 over
    #: it. A NULL perturbation, not a physics knob: ±0.01 % moves the wind stress by the
    #: same, far below anything measurable, so a pair of these copies reads the waves-on
    #: run-to-run noise band through the peak (FINDINGS §44 (e); user 2026-10-17).
    rhoa: float | None = None

    #: ``still-*`` / ``tide-*`` ARMS ONLY (2026-11-01). Applied LAST on the staged copy
    #: (``calm.apply``): wind, pressure, rain and discharge come out, the boundary and window
    #: are replaced, and the start is a connected one that respects the weirs.
    calm: CalmForcing | None = None

    #: WAVES-OFF ARMS ONLY (2026-11-09, the Cape May inlet-setup bracket). A directory holding the engine's
    #: wavemaker TIME-SERIES set (``keys.json`` + the ``wvmfile`` / ``wfpfile`` / ``whifile`` / ``wtifile`` /
    #: ``wstfile`` it names), copied into the staged dir and keyed in ``sfincs.inp`` after every writer
    #: (``model.apply_wavemaker_setup``). Each polyline is a weakly reflective internal boundary that holds the
    #: water on its LEFT at the level on its right + the ``wst`` set-up (sfincs_wavemaker.f90); with ``whi`` = 0
    #: no IG is injected. Refused on a waves-on arm: with a ``wfpfile`` the engine drives EVERY wavemaker line
    #: from the files, so it would also take the SnapWave-fed coastal wavemaker over. ``None`` = nothing added.
    wavemaker_setup_from: Path | None = None

    #: ``spin-*`` ARMS ONLY (2026-11-23, the spin-up lead test). Applied LAST on the staged copy
    #: (``model.apply_cold_start``): ``tstart`` (and ``dtmaxout``) rewritten, nothing else. ``None`` = the template's
    #: window. ``repr=False`` keeps every pre-existing arm's repr byte-identical; the arm's name and the staged
    #: ``cold_start.json`` / ``provenance.txt`` line carry it. Not combinable with ``calm`` (which sets its own window).
    cold_start: ColdStart | None = field(default=None, repr=False)

    #: Per-SUPPORT-POINT boundary offsets (2026-11-24; ``nj_sfincs/boundary_points.py``). A CSV keyed by point
    #: coordinate whose named column (m) is added to each support point's whole water-level series, on the WRITTEN
    #: ``sfincs_netbndbzsbzifile.nc`` after every other boundary writer (finalize, ``calm``, ``cold_start``), so it
    #: stacks on ``boundary_arm_offsets`` and on a calm arm's tide file. Unlike ``boundary_arm_offsets`` a point may
    #: force several arms' cells: which arms read each point is RECORDED in ``boundary_point_offsets.json`` (+ one
    #: ``provenance.txt`` line), not refused. The start is not changed. ``repr=False`` keeps every pre-existing arm's
    #: repr byte-identical. ``None`` = the boundary as built.
    boundary_point_offsets: BoundaryPointOffsets | None = field(
        default=None, repr=False
    )
    #: ``storm-*`` ARMS ONLY (2026-11-24, Irene on Model 2.0.0). Another storm's window and forcing on the
    #: template's domain (``nj_sfincs/storm.py``): every forcing file is REPLACED on the staged copy and checked
    #: (``storm.verify_staged``: window, coverage, no template forcing file survives), the storm's validation
    #: replaces Sandy's at scoring (``storm.json`` in the run dir). ``None`` = Sandy, the template's storm.
    #: Not combinable with ``calm`` / ``cold_start`` / ``meteo_from`` / ``waterlevel_geodataset`` /
    #: ``sea_level_offset_m`` / ``extra_discharge`` / ``discharge_from`` / ``boundary_arm_offsets`` /
    #: ``boundary_point_offsets`` (each would mix two storms).
    #: ``repr=False`` keeps every pre-existing arm's repr byte-identical.
    storm: StormForcing | None = field(default=None, repr=False)


def with_window(base: BaseConfig, tstop: datetime) -> BaseConfig:
    """Return a copy of ``base`` with a shorter run window (for smoke tests)."""
    return replace(base, tstop=tstop)
