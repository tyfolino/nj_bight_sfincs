#!/usr/bin/env python
"""Build the public flood-map website (v2, 2026-12-01): one dark map, one menu of four maps, one About page.

    python scripts/build_site_v2.py depth [id ...]   per scenario: NJ-dry depth raster + its numbers  (srun, ~30 G)
    python scripts/build_site_v2.py tiles [id ...]   per scenario: XYZ PNG tiles z ZMIN..ZMAX           (srun, 8 cores)
    python scripts/build_site_v2.py landcover [id ...]  per scenario: wetland / built-up share of the NJ area (~1 min)
    python scripts/build_site_v2.py validation       gauge series + high-water marks for the Sandy 2012-bed map (~1 min)
    python scripts/build_site_v2.py site             HTML / CSS / JS / fonts / config (seconds, any node)
    python scripts/build_site_v2.py check            every tile the config names exists; sizes, budget, leak grep, legend
    python scripts/build_site_v2.py all              depth + tiles + landcover + validation + site + check

Output: ``--out`` (default /scratch/tpj8/site_v2_preview), a static site for GitHub Pages; the work rasters go to
``--work`` (default /scratch/tpj8/site_v2_work). Preview: ``python -m http.server 8000 -d /scratch/tpj8/site_v2_preview``.

THE CONFIG TABLE IS ``SCENARIOS`` (below). A scenario's map, numbers and power count all come from the paths in its row;
swapping a model version is a path change there, then ``all`` (or ``depth``/``tiles`` for the changed ids + ``site``).

What a map pixel shows (CLAUDE.md §6, "flood depth"): peak water depth above the PIXEL ground, on NORMALLY-DRY land
only (``nj_sfincs.normal_surface.normally_dry``: not NHD-mapped water, not a lake pool, ground >= VDatum MHHW, or
>= 0 m NAVD88 where MHHW is undefined), drawn where it is >= 0.15 m (``validate.DEPTH_MIN``, the scorer's and the power
count's wet rule).

* storm scenarios read the DE-ROTATED native 3.125 m floodmap ``experiments/<domain>/floodmaps/<arm>_hmax_lev3.tif``
  (depth above the run's own bed); the ground for the normally-dry test is the run's rotated subgrid bed nearest-warped
  onto that lattice THROUGH ITS AFFINE (``gallery.Rasters``; CLAUDE.md §5); the ``downscale_floodmap`` bleed is dropped
  with ``validate.simulated_mask`` (the run's own active faces).
* still-water scenarios read a depth product that is already normally-dry, sea-connected and bleed-free (e.g.
  ``logs/slr_2_0_2026-11-22``'s ``mhhw_plus{2,4}ft_stillwater_nj2bed2026_depth.tif``); only the 0.15 m floor is applied.

Land area on a card = pixels of that raster that are >= 0.15 m AND in New Jersey (nearest Census 2023 state polygon,
on a 100 m lookup grid, so a pixel in a bay or river goes to the nearer shore) x the pixel area. Beside it, the share of
that area that NLCD 2012 calls wetland (classes 90 + 95) and built-up (21-24), so "normally-dry land" is not read as
"neighbourhoods" (site audit 12-01 S1: most of it is high marsh above MHHW).

Tiles: each z = ZMAX tile is a SUPER x SUPER supersampled nearest warp of the native raster into Web Mercator; a display
pixel is coloured when >= half of its samples are wet, with the MEAN depth of its wet samples; lower zooms aggregate
the same two numbers (wet share, depth sum) 2 x 2. Colour = cmocean "ice" (Thyng et al. 2016, MIT), 0.40 -> 0.96 of
the map, in five depth classes: one hue family, monotonically lighter with depth, so the order survives every form
of colour-vision deficiency; it brightens towards white, i.e. it "glows" on the dark basemap.

FADED (user 12-01): on the STORM maps a pixel whose peak water LEVEL (depth + pixel ground) is above SEA_REACH_M
(derived in ``sea_reach()``: the highest measured Sandy sea level, rounded up) is stored with FADED_BIT in
depth_cm.tif and drawn in its own hatched grey-blue pyramid, tiles/<id>-faded/ (own pane, no glow). The area totals
and the power counts include it; the card adds its share.

Animation (Sandy, 2012 bed): the hourly frames (scripts/site_animation_frames.py, same faded rule per frame) and
the wind the model used (scripts/site_wind_frames.py, leaflet-velocity JSON), copied into assets/anim, assets/wind.

Power counts: NJ sites the Sandy runs compute (state wet / dry / on_water in BOTH Sandy rows: the 186 of Model 2.0.1);
a site counts when its CSV state is "wet" (``exposure_poster.py``'s rule: any normally-dry footprint pixel >= 0.15 m),
worded on the site as "water somewhere on the site", not "flooded" (audit S2: one pixel counts; depth is not failure).
COUNTS ONLY: no site location, name or marker goes onto the website; ``check`` greps the published text files for the
site names, paths, job ids and coordinates.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import resource
import shutil
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# ─────────────────────────────── THE CONFIG TABLE ───────────────────────────────────────────────────────────────
MODEL_VERSION = "2.0.1"  # shown on the About page; bump with the maps
EXP = "experiments"
POSTER_EXP = "reports/poster_2026-11-13/exposure"
AGU_MAPS = "reports/agu_2026-12/maps"

#: One row per map. ``event`` "sandy" | "sea"; ``ground`` "2012" | "today"; ``rise_ft`` only for "sea".
#: Visitors read the grounds as "2012 bed" / "2026 bed" (user 12-01).
#: ``source``: {"kind": "storm", "domain", "arm"} (reads EXP/<domain>/floodmaps/<arm>_hmax_lev3.tif + the run dir)
#:          or {"kind": "still", "tif": <depth product, normally-dry, sea-connected>}.
#: ``label``: the menu text (ONE menu, one entry per row, in row order; user 12-01). ``ground_line``: the card's
#: second line (which ground / which datum).
#: ``assets``: the per-site CSV whose ``state`` column says wet / dry / on_water / ... for that scenario.
SCENARIOS = [
    {
        "id": "sandy-2012",
        "event": "sandy",
        "ground": "2012",
        "source": {
            "kind": "storm",
            "domain": "nj2w_bed2012",
            "arm": "p4-premier+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright",
        },
        "assets": f"{POSTER_EXP}/v201_2012bed_assets.csv",
        "label": "Sandy (2012), 2012 bed",
        "ground_line": "2012 bed: the ground as Sandy found it",
        "sentence": "Hurricane Sandy's peak flooding as the model recreates it, on the 2012 bed (the ground as "
        "Sandy found it): storm tide, waves, wind, rain and rivers together.",
    },
    {
        "id": "sandy-today",
        "event": "sandy",
        "ground": "today",
        "source": {
            "kind": "storm",
            "domain": "nj2w_bed2026",
            "arm": "p4-premier+struct-cohansey-checkvalve+weir-dikes-levees+weir-nwbulkhead+weir-seabright",
        },
        "assets": f"{POSTER_EXP}/v201_2026bed_assets.csv",
        "label": "Sandy (2012), 2026 bed",
        "ground_line": "2026 bed (today's ground), Sandy's own sea level",
        "sentence": "The same storm on the 2026 bed, our estimate of today's ground: land surveyed since 2012, "
        "the dunes and flood walls built since, and Sandy's own sea level.",
    },
    {
        "id": "sea-2ft",
        "event": "sea",
        "rise_ft": 2,
        "ground": "today",
        "source": {
            "kind": "still",
            "tif": f"{EXP}/nj2w_bed2026/floodmaps/slr_2_0/mhhw_plus2ft_stillwater_nj2bed2026_depth.tif",
        },
        "assets": f"{AGU_MAPS}/slr_plus2ft_still_assets.csv",
        "label": "Sea 2 ft higher, no storm (2026 bed)",
        "ground_line": "2026 bed; sea 2 ft above its 1983–2001 average",
        "sentence": "No storm, no waves: still water at the average daily higher high tide on a sea 2 ft (0.6 m) "
        "above its 1983–2001 average (about 1¼ ft above today's), everywhere that water can reach from the ocean.",
    },
    {
        "id": "sea-4ft",
        "event": "sea",
        "rise_ft": 4,
        "ground": "today",
        "source": {
            "kind": "still",
            "tif": f"{EXP}/nj2w_bed2026/floodmaps/slr_2_0/mhhw_plus4ft_stillwater_nj2bed2026_depth.tif",
        },
        "assets": f"{AGU_MAPS}/slr_plus4ft_still_assets.csv",
        "label": "Sea 4 ft higher, no storm (2026 bed)",
        "ground_line": "2026 bed; sea 4 ft above its 1983–2001 average",
        "sentence": "No storm, no waves: still water at the average daily higher high tide on a sea 4 ft (1.2 m) "
        "above its 1983–2001 average (about 3¼ ft above today's), everywhere that water can reach from the ocean.",
    },
]

#: Validation lines for the About page (numbers from reports/agu_2026-12/scores/numbers.json + motf_rainoff.json).
VALIDATION = {
    "hwm_rmse_m": 0.32,
    "hwm_n": 163,
    "motf_pod_pct": 76,
}
#: Gauges + high-water marks on the map (user 12-01): only on this scenario's map. Model series = ``point_zs`` of
#: the scenario's own run (+ the waves-off twin, dashed); observed = ``validate.metrics._obs_series`` exactly as
#: ``reports/agu_2026-12/fig_validation_gauges.py`` reads it; peak errors / basis = the frozen scoring table.
VALIDATION_SCENARIO = "sandy-2012"
GAUGE_TWIN_ARM = (
    "p4-nowaves+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright"
)
GAUGE_TABLE = "reports/agu_2026-12/scores/gauge_per_gauge_rainon.csv"
HWM_TABLE = "reports/agu_2026-12/scores/hwm_per_mark_rainon.csv"
SERIES_T0, SERIES_T1, SERIES_DT_MIN = "2012-10-28 00:00", "2012-10-31 00:00", 20
#: Paul Tol's colour-blind-safe diverging "BuRd" (personal.sron.nl/~pault, 2021), 9 steps: model lower (blue) ->
#: model higher (red), -0.5 .. +0.5 m, saturating at the ends.
HWM_COLOURS = [
    "#2166AC",
    "#4393C3",
    "#92C5DE",
    "#D1E5F0",
    "#F7F7F7",
    "#FDDBC7",
    "#F4A582",
    "#D6604D",
    "#B2182B",
]
#: Visitor-facing gauge names: name -> (label, kind). Station ids are the agencies' public ids.
GAUGE_LABELS = {
    "sss_great_kills": ("Great Kills Harbor, Staten Island", "USGS storm-tide sensor"),
    "sss_arthur_kill_mouth": ("Arthur Kill mouth", "USGS storm-tide sensor"),
    "sss_narrows_si": ("The Narrows, Staten Island", "USGS storm-tide sensor"),
    "sss_narrows_bkln": ("The Narrows, Brooklyn", "USGS storm-tide sensor"),
    "sandy_hook": ("Sandy Hook", "NOAA tide gauge 8531680"),
    "usgs_stormtide_sea_bright": ("Sea Bright, ocean side", "USGS storm-tide sensor"),
    "usgs_tidal_sea_bright": (
        "Shrewsbury River, Sea Bright",
        "USGS tide gauge 01407600",
    ),
    "usgs_tidal_shark_river": ("Shark River", "USGS tide gauge 01407770"),
    "noaa_atlantic_city": ("Atlantic City", "NOAA tide gauge 8534720"),
    "noaa_cape_may": ("Cape May", "NOAA tide gauge 8536110"),
    "usgs_tidal_mantoloking": ("Barnegat Bay, Mantoloking", "USGS tide gauge 01408168"),
    "usgs_tidal_barnegat_light": ("Barnegat Light", "USGS tide gauge 01409125"),
    "usgs_tidal_ship_bottom": ("Ship Bottom", "USGS tide gauge 01409146"),
    "usgs_tidal_tuckerton": ("Tuckerton Creek", "USGS tide gauge 01409335"),
    "usgs_tidal_absecon_creek": ("Absecon Creek", "USGS tide gauge 01410510"),
    "usgs_tidal_inside_thorofare": (
        "Inside Thorofare, Atlantic City",
        "USGS tide gauge 01410560",
    ),
    "usgs_tidal_absecon_channel": ("Absecon Channel", "USGS tide gauge 01410600"),
    "usgs_tidal_ocean_city": (
        "Great Egg Harbor Bay, Ocean City",
        "USGS tide gauge 01411320",
    ),
    "usgs_tidal_sea_isle": ("Sea Isle City", "USGS tide gauge 01411350"),
    "usgs_tidal_avalon": ("Avalon", "USGS tide gauge 01411355"),
    "usgs_tidal_stone_harbor": ("Stone Harbor", "USGS tide gauge 01411360"),
    "usgs_tidal_cape_may_harbor": ("Cape May Harbor", "USGS tide gauge 01411390"),
    "sss_great_bay": ("Great Bay", "USGS storm-tide sensor"),
    "sss_great_egg": ("Great Egg Harbor", "USGS storm-tide sensor"),
    "sss_cape_may": ("Cape May", "USGS storm-tide sensor"),
    "noaa_lewes": ("Lewes, Delaware", "NOAA tide gauge 8557380"),
    "noaa_brandywine_shoal": ("Brandywine Shoal Light", "NOAA tide gauge 8555889"),
    "noaa_ship_john_shoal": ("Ship John Shoal", "NOAA tide gauge 8537121"),
    "noaa_reedy_point": ("Reedy Point, Delaware", "NOAA tide gauge 8551910"),
    "noaa_delaware_city": ("Delaware City", "NOAA tide gauge 8551762"),
    "noaa_marcus_hook": ("Marcus Hook, Pennsylvania", "NOAA tide gauge 8540433"),
    "noaa_philadelphia": ("Philadelphia", "NOAA tide gauge 8545240"),
    "noaa_burlington": ("Burlington", "NOAA tide gauge 8539094"),
    "noaa_newbold": ("Newbold", "NOAA tide gauge 8548989"),
    "usgs_tidal_sluice_creek": ("Sluice Creek", "USGS tide gauge 01411435"),
    "usgs_tidal_bivalve": ("Maurice River, Bivalve", "USGS tide gauge 01412150"),
    "usgs_tidal_greenwich": ("Cohansey River, Greenwich", "USGS tide gauge 01413038"),
    "usgs_tidal_waretown": ("Barnegat Bay, Waretown", "USGS tide gauge 01409110"),
    "usgs_tidal_pt_pleasant_canal": (
        "Point Pleasant Canal",
        "USGS tide gauge 01408043",
    ),
    "usgs_tidal_manasquan_pp": (
        "Manasquan River, Point Pleasant",
        "USGS tide gauge 01408050",
    ),
    "usgs_tidal_keansburg": ("Keansburg", "USGS tide gauge 01407081"),
    "usgs_tidal_south_amboy": ("Raritan Bay, South Amboy", "USGS tide gauge 01406710"),
    "usgs_tidal_newark_bay": ("Newark Bay", "USGS tide gauge 01392650"),
    "usgs_tidal_murderkill_frederica": (
        "Murderkill River, Frederica",
        "USGS tide gauge 01484080",
    ),
    "usgs_tidal_murderkill_bowers": (
        "Murderkill River, Bowers",
        "USGS tide gauge 01484085",
    ),
    "usgs_tidal_new_castle": ("Delaware River, New Castle", "USGS tide gauge 01482170"),
    "usgs_tidal_christina_newport": (
        "Christina River, Newport",
        "USGS tide gauge 01480065",
    ),
    "usgs_tidal_christina_wilmington": (
        "Christina River, Wilmington",
        "USGS tide gauge 01480120",
    ),
    "noaa_battery": ("The Battery, New York", "NOAA tide gauge 8518750"),
    "noaa_bergen_point": ("Bergen Point, Kill van Kull", "NOAA tide gauge 8519483"),
}
#: FADED class (user 12-01): on the two STORM maps, a wet pixel whose peak water LEVEL (depth + the pixel ground
#: ``gallery.Rasters.dep``) stands above the highest level Sandy's SEA reached is drawn in one muted, hatched
#: grey-blue class, "River / rain water (less certain)", not in the depth classes: water there came from a river
#: or from rain, and a river the 25-50 m grid cannot carry spills onto its floodplain (Vincentown, S Br Rancocas:
#: a 19 m3/s inflow into a ~15 m creek; the surface climbs 2.0 m NAVD88 at Lumberton -> 6.9 m at Vincentown).
#: SEA_REACH_M is DERIVED (``sea_reach()``, asserted in depth()): the highest measured Sandy sea level, rounded UP
#: to 0.1 m, over (a) the scored gauges / storm-tide sensors (Keansburg 4.197 m, USGS published peak) and (b) the
#: scored coastal USGS high-water marks (6415, Staten Island, 4.663 m). Gauges alone would give 4.2 m, below the
#: model's own sea-reached peaks at Union Beach (marks 6159/6160: observed 4.42, model 4.20 m), so the marks are in.
#: Still-water sea maps are sea-connected by construction: never faded. Power counts are unchanged (they count
#: rain ponding on purpose).
SEA_REACH_M = 4.7
FADED_BIT = 0x8000  # depth_cm.tif: a faded pixel stores its depth (cm) | FADED_BIT
FADED_COLOURS = [
    "#9aa3b5",
    "#5f6882",
]  # hatch: light / dark diagonal stripes (slate, no hue; reads as "uncertain")
FADED_LABEL = "River / rain water (less certain)"
#: Animation (Sandy, 2012 bed): hourly frames from scripts/site_animation_frames.py (WORK/anim) and the winds the
#: model used, one leaflet-velocity JSON per hour (WORK/wind; scripts/site_wind_frames.py), same index = same hour.
ANIM_SCENARIO = "sandy-2012"
ANIM_MS = 250  # per frame
VELOCITY = {  # leaflet-velocity (Dan Wilson / onaci, MIT), loaded only when Wind is switched on
    "js": "https://unpkg.com/leaflet-velocity@2.1.4/dist/leaflet-velocity.min.js",
    "js_sri": "sha384-b85lDC0R/ZnDE6BRX2EtR/xRZkf9gN3t4x9Y63gB7Z+zJpZjgoa/9LEiMSVSVpAe",
}
WIND_MAX_MS = 30


def sea_reach():
    """(threshold m, source text): ceil to 0.1 m of the highest MEASURED Sandy sea level (scored gauges + sensors,
    scored coastal high-water marks)."""
    import pandas as pd

    g = pd.read_csv(ROOT / GAUGE_TABLE)
    g = g[g.basis != "not_scored"].sort_values("obs_peak_m", ascending=False).iloc[0]
    h = pd.read_csv(ROOT / HWM_TABLE, dtype={"hwm_id": str})
    h = (
        h[h.scored & (h.environment == "Coastal")]
        .sort_values("obs_m", ascending=False)
        .iloc[0]
    )
    top = max(float(g.obs_peak_m), float(h.obs_m))
    thr = math.ceil(top * 10 - 1e-9) / 10
    src = (
        f"highest measured Sandy sea level: gauge {g.gauge} {g.obs_peak_m:.3f} m, coastal high-water mark "
        f"{h.hwm_id} {h.obs_m:.3f} m NAVD88 -> rounded up to {thr:.1f} m"
    )
    return thr, src


#: docs/MODEL.md §10 (D3): present-day sea 0.233 m above the 1983–2001 MHHW the sea-level steps start from, so
#: +2 ft (0.61 m) is ~1¼ ft above today and +4 ft (1.22 m) ~3¼ ft (asserted in site()).
PRESENT_SEA_M = 0.233
CONTACT = {
    "name": "Tyler P. Janoski",
    "email": "tyler.janoski@rutgers.edu",
    "org": "Rutgers University",
}

# ─────────────────────────────── fixed choices ──────────────────────────────────────────────────────────────────
OUT = Path("/scratch/tpj8/site_v2_preview")
WORK = Path("/scratch/tpj8/site_v2_work")
DEPTH_MIN = 0.15  # m; = nj_sfincs.validate.DEPTH_MIN (asserted in depth())
ZMIN, ZMAX = (
    7,
    15,
)  # z15 = ~3.7 m display pixels at 40 N (~ the native 3.125 m); z16 would be ~3x the bytes
SUPER = 2  # samples per display pixel along each axis at ZMAX (~1.8 m at z15)
FRAC_MIN = 0.5  # a display pixel is coloured when >= this share of its samples is wet
BINS_M = (0.5, 1.0, 2.0, 3.0)  # class edges above DEPTH_MIN
TICKS_M = [
    "0.15",
    "0.5",
    "1",
    "2",
    "3 m +",
]  # the LOWER edge of each class (the last class is open-ended)
TICKS_FT = ["½", "1½", "3", "6½", "10 ft +"]
ICE_RANGE = (0.40, 0.96)  # the part of cmocean "ice" the five classes sample
#: cmocean "ice" (Thyng et al. 2016; github.com/matplotlib/cmocean, MIT), sampled at ICE_RANGE in 5 steps
#: (logs/site_v2_2026-12-01/dl_cmocean/ice-rgb.txt; OKLab L 0.50 -> 0.94, monotonic).
DEPTH_COLOURS = ["#3e5ea9", "#4786bb", "#64abc9", "#95d0d8", "#d8f2f4"]
NLCD = ROOT / "data/roughness_v4/nlcd_2012_v4.tif"  # NLCD 2012 (USGS MRLC), 30 m
NLCD_WETLAND, NLCD_BUILT = (90, 95), (21, 22, 23, 24)
KM2_PER_MI2 = 2.589988
CENSUS = ROOT / "logs/power_exposure_v11_2026-11-09/census/cb_2023_us_state_500k.zip"
FONTS = ROOT / "reports/agu_2026-12/fonts"
LEAFLET = {
    "js": "https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js",
    "js_sri": "sha512-puJW3E/qXDqYp9IfhAI54BJEaWIfloJ7JWs7OeD5i6ruC9JZL1gERT1wjtwXFlh7CjE7ZJ+/vcRZRkIYIb6p4g==",
    "css": "https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css",
    "css_sri": "sha512-h9FcoyWjHcOcmEVkxOfTLnmZFWIH0iZhZT1H2TbOq55xssQGEJHEaIm+PgoUaZbRvQTNTluNOEfb1ZRy6D3BOw==",
}
#: Basemap: Esri World Dark Gray Canvas (base + reference labels), no key needed. CARTO Dark Matter
#: (basemaps.cartocdn.com) answered with "API KEY REQUIRED" tiles on 2026-12-01; with a CARTO / Stadia key, swap the
#: URLs + attribution here.
BASEMAP = "https://services.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}"
LABELS = "https://services.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Reference/MapServer/tile/{z}/{y}/{x}"
BASEMAP_MAXNATIVE = 16
#: Esri attribution: "Powered by Esri" + the services' own copyrightText (both layers, f=pjson, 2026-12-01:
#: "Esri, HERE, Garmin, (c) OpenStreetMap contributors, and the GIS user community").
BASEMAP_ATTRIB = (
    'Powered by <a href="https://www.esri.com" target="_blank" rel="noopener">Esri</a> &middot; '
    'Basemap: Esri, HERE, Garmin, &copy; <a href="https://www.openstreetmap.org/copyright" '
    'target="_blank" rel="noopener">OpenStreetMap</a> contributors, and the GIS user community'
)
BUDGET_MB, FILE_MAX_MB = 400, 50
T0 = time.time()


def log(*a):
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6
    print(f"[{time.time() - T0:7.1f}s {rss:5.1f} G]", *a, flush=True)


def scen(ids=None):
    rows = [s for s in SCENARIOS if not ids or s["id"] in ids]
    if ids and len(rows) != len(set(ids)):
        raise SystemExit(
            f"unknown scenario id in {ids}; known: {[s['id'] for s in SCENARIOS]}"
        )
    return rows


def src_paths(s):
    """(depth raster, run dir or None) for a scenario row."""
    src = s["source"]
    if src["kind"] == "storm":
        tif = ROOT / EXP / src["domain"] / "floodmaps" / f"{src['arm']}_hmax_lev3.tif"
        return tif, ROOT / EXP / src["domain"] / src["arm"]
    return ROOT / src["tif"], None


def fingerprint(p: Path) -> dict:
    st = p.stat()
    return {
        "path": str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p),
        "bytes": st.st_size,
        "mtime": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(st.st_mtime)),
    }


# ─────────────────────────────── depth: the NJ-dry depth raster + its area ──────────────────────────────────────
def state_lookup(T, shape, cell=100.0):
    """1 = New Jersey, 0 = elsewhere, on a ``cell`` m grid over the lattice; every cell (water too) goes to the
    NEAREST Census state polygon. Returns (array, x0, y_top, cell)."""
    import geopandas as gpd
    from rasterio.features import rasterize
    from rasterio.transform import from_origin
    from scipy.ndimage import distance_transform_edt

    H, W = shape
    x0, y1 = T.c, T.f
    x1, y0 = T.c + W * T.a, T.f + H * T.e
    nx, ny = int(math.ceil((x1 - x0) / cell)), int(math.ceil((y1 - y0) / cell))
    st = gpd.read_file(f"zip://{CENSUS}").to_crs(32618)
    st = st[st.STUSPS.isin(["NJ", "NY", "PA", "DE", "MD", "CT"])]
    codes = {k: i + 1 for i, k in enumerate(sorted(st.STUSPS))}
    lab = rasterize(
        ((g, codes[k]) for g, k in zip(st.geometry, st.STUSPS)),
        out_shape=(ny, nx),
        transform=from_origin(x0, y1, cell, cell),
        fill=0,
        dtype="uint8",
    )
    _, (ri, ci) = distance_transform_edt(lab == 0, return_indices=True)
    lab = lab[ri, ci]
    return (lab == codes["NJ"]).astype("uint8"), x0, y1, cell


def depth(ids):
    import rasterio
    from rasterio.windows import Window

    import nj_sfincs  # noqa: F401  (pyproj before hydromt)
    from nj_sfincs import gallery as G
    from nj_sfincs import normal_surface as NS
    from nj_sfincs.validate import DEPTH_MIN as DM
    from nj_sfincs.validate import simulated_mask

    assert abs(DM - DEPTH_MIN) < 1e-9, (DM, DEPTH_MIN)
    thr, thr_src = sea_reach()
    assert abs(thr - SEA_REACH_M) < 1e-9, (thr, SEA_REACH_M, thr_src)
    for s in scen(ids):
        tif, rd = src_paths(s)
        wd = WORK / s["id"]
        wd.mkdir(parents=True, exist_ok=True)
        log(s["id"], "reading", tif)
        storm = s["source"]["kind"] == "storm"
        meta = {
            "id": s["id"],
            "source": s["source"],
            "raster": fingerprint(tif),
            "depth_min_m": DEPTH_MIN,
        }
        if storm:
            dom = s["source"]["domain"]
            fresh = G.gallery_tif_fresh(rd, tif)
            meta["gallery_tif_fresh"] = bool(fresh)
            if not fresh:
                log(
                    "WARNING: the floodmap is older than the run's floodmap cache (gallery_tif_fresh False)"
                )
            R = G.Rasters(rd, tif)
            T, (H, W), crs = R.T, R.shape, R.crs
            with rasterio.open(NS.mhhw_path(dom)) as m:
                a = m.read(1, masked=True).astype("float64").filled(np.nan)
                gmin = min(
                    0.0, float(np.nanmin(a))
                )  # ground below this is normally wet under any branch
            log("simulated mask", (H, W))
            sim = simulated_mask(rd, (H, W), T)
            meta["ground_prefilter_m"] = gmin
        else:
            R = rasterio.open(tif)
            T, (H, W), crs = R.transform, R.shape, R.crs
        if abs(T.b) > 1e-9 or abs(T.d) > 1e-9:
            raise SystemExit(
                f"{tif} is ROTATED (b={T.b}, d={T.d}); the site needs the de-rotated product"
            )
        nj, sx0, sy1, scell = state_lookup(T, (H, W))
        px_km2 = abs(T.a * T.e) / 1e6
        prof = dict(
            driver="GTiff",
            height=H,
            width=W,
            count=1,
            dtype="uint16",
            crs=crs,
            transform=T,
            nodata=0,
            compress="deflate",
            predictor=2,
            tiled=True,
            blockxsize=512,
            blockysize=512,
            BIGTIFF="YES",
        )
        out = wd / "depth_cm.tif"
        tmp = wd / f".depth_cm.partial.{os.getpid()}.tif"
        STRIP = 1024
        occ = np.zeros(((H + 511) // 512, (W + 511) // 512), bool)
        n_all = n_nj = f_all = f_nj = 0
        hist = np.zeros(len(BINS_M) + 1, "int64")
        with rasterio.open(tmp, "w", **prof) as dst:
            for r0 in range(0, H, STRIP):
                r1 = min(H, r0 + STRIP)
                if storm:
                    h = R.hmax(r0, r1, 0, W)
                    wet = np.isfinite(h) & (h >= DEPTH_MIN) & sim[r0:r1]
                else:
                    h = (
                        R.read(1, window=Window(0, r0, W, r1 - r0), masked=True)
                        .astype("float32")
                        .filled(np.nan)
                    )
                    wet = np.isfinite(h) & (h >= DEPTH_MIN)
                if not wet.any():
                    continue
                cols = np.flatnonzero(wet.any(0))
                c0, c1 = int(cols[0]), int(cols[-1]) + 1
                if storm:
                    g = R.dep(r0, r1, c0, c1)
                    w = wet[:, c0:c1]
                    w &= np.isfinite(g) & (g >= gmin)
                    rr, cc = np.nonzero(w)
                    x, y = T * (cc + c0 + 0.5, rr + r0 + 0.5)
                    dry = NS.normally_dry(x, y, g[rr, cc], dom)
                    keep = np.zeros_like(w)
                    keep[rr[dry], cc[dry]] = True
                    # FADED: peak level (depth + pixel ground) above the sea's reach
                    kr, kc = rr[dry], cc[dry]
                    fad = np.zeros_like(wet)
                    fad[kr, kc + c0] = (h[kr, kc + c0] + g[kr, kc]) > SEA_REACH_M
                    wet = np.zeros_like(wet)
                    wet[:, c0:c1] = keep
                    del g, w, keep, x, y, dry, kr, kc
                rr, cc = np.nonzero(wet)
                if rr.size == 0:
                    continue
                d = h[rr, cc]
                cm = np.clip(np.rint(d * 100.0), 1, FADED_BIT - 1).astype("uint16")
                x, y = T * (cc + 0.5, rr + r0 + 0.5)
                ix = np.clip(((x - sx0) / scell).astype(int), 0, nj.shape[1] - 1)
                iy = np.clip(((sy1 - y) / scell).astype(int), 0, nj.shape[0] - 1)
                in_nj = nj[iy, ix] == 1
                if storm:
                    f = fad[rr, cc]
                    cm[f] |= FADED_BIT
                    f_all += int(f.sum())
                    f_nj += int((f & in_nj).sum())
                    del f, fad
                blk = np.zeros((r1 - r0, W), "uint16")
                blk[rr, cc] = cm
                dst.write(blk, 1, window=Window(0, r0, W, r1 - r0))
                occ[(rr + r0) // 512, cc // 512] = True
                n_all += rr.size
                n_nj += int(in_nj.sum())
                hist += np.bincount(
                    np.digitize(d[in_nj], BINS_M), minlength=len(BINS_M) + 1
                )
                del h, wet, rr, cc, d, cm, blk, x, y, ix, iy, in_nj
                if (r0 // STRIP) % 10 == 0:
                    log(f"  rows {r0}/{H}  wet px so far {n_all:,}")
        R.close()
        os.replace(tmp, out)
        np.save(wd / "occupancy_512px.npy", occ)
        meta.update(
            km2_all=round(n_all * px_km2, 2),
            km2_nj=round(n_nj * px_km2, 2),
            km2_nj_by_class=[round(int(v) * px_km2, 2) for v in hist],
            km2_all_faded=round(f_all * px_km2, 2),
            km2_nj_faded=round(f_nj * px_km2, 2),
            sea_reach_m=SEA_REACH_M if storm else None,
            sea_reach_source=thr_src if storm else None,
            pixel_m=round(math.hypot(T.a, T.d), 4),
            area_rule=f"pixels >= {DEPTH_MIN} m on normally-dry land, nearest Census 2023 state polygon = NJ",
            built=time.strftime("%Y-%m-%d %H:%M"),
        )
        (wd / "stats.json").write_text(json.dumps(meta, indent=1) + "\n")
        log(s["id"], "NJ km2", meta["km2_nj"], "all km2", meta["km2_all"], "->", out)


# ─────────────────────────────── tiles ──────────────────────────────────────────────────────────────────────────
_SRC = None


def _init_worker(path, sup):
    global _SRC, SUPER  # noqa: PLW0603  (one dataset per worker; Python 3.14 workers do not inherit globals)
    import rasterio

    _SRC = rasterio.open(path)
    SUPER = sup


def _zmax_tile(xyz):
    """(x, y, sea wet share, sea depth sum / samples, faded share) of one ZMAX tile, or None when dry."""
    import mercantile
    import rasterio
    from rasterio.transform import from_bounds
    from rasterio.warp import Resampling, reproject

    x, y, z = xyz
    b = mercantile.xy_bounds(x, y, z)
    n = 256 * SUPER
    arr = np.zeros((n, n), "uint16")
    reproject(
        source=rasterio.band(_SRC, 1),
        destination=arr,
        src_nodata=0,
        dst_nodata=0,
        dst_transform=from_bounds(b.left, b.bottom, b.right, b.top, n, n),
        dst_crs="EPSG:3857",
        resampling=Resampling.nearest,
        init_dest_nodata=True,
    )
    if not arr.any():
        return None
    fad = arr >= FADED_BIT
    sea = (arr > 0) & ~fad
    frac = sea.reshape(256, SUPER, 256, SUPER).mean(axis=(1, 3), dtype="float32")
    dsum = (
        np.where(sea, (arr & (FADED_BIT - 1)).astype("float32") / 100.0, 0.0)
        .reshape(256, SUPER, 256, SUPER)
        .mean(axis=(1, 3), dtype="float32")
    )
    ffr = fad.reshape(256, SUPER, 256, SUPER).mean(axis=(1, 3), dtype="float32")
    return x, y, frac, dsum, ffr


def _png(frac, dsum, ffr, path: Path, faded=False, xy=(0, 0)):
    """A display pixel is shown when its wet share (sea + faded) >= FRAC_MIN; it goes to the FADED layer when the
    faded share is the larger. Sea pixels: the depth class of the mean sea depth. Faded pixels: a two-tone diagonal
    hatch on the GLOBAL pixel grid (tile x, y), so stripes run on across tile edges."""
    from PIL import Image

    show = (frac + ffr) >= FRAC_MIN
    cls = np.zeros(frac.shape, "uint8")
    if faded:
        sel = show & (ffr > frac)
        gx = xy[0] * 256 + np.arange(256)[None, :]
        gy = xy[1] * 256 + np.arange(256)[:, None]
        stripe = ((gx + gy) % 6) < 3
        cls[sel & stripe] = 1
        cls[sel & ~stripe] = 2
        colours = FADED_COLOURS
    else:
        sel = show & (frac >= ffr)
        with np.errstate(invalid="ignore", divide="ignore"):
            dep = dsum / frac
        cls[sel] = (np.digitize(dep[sel], BINS_M) + 1).astype("uint8")
        colours = DEPTH_COLOURS
    if not cls.any():
        return False
    im = Image.fromarray(cls, "P")
    pal = [0, 0, 0]
    for h in colours:
        pal += [int(h[i : i + 2], 16) for i in (1, 3, 5)]
    im.putpalette(pal)
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path, optimize=True, transparency=0, bits=4)
    return True


def tiles(ids, zmax=ZMAX, workers=None):
    import mercantile
    import rasterio
    from pyproj import Transformer
    from rasterio.warp import transform_bounds

    workers = workers or len(os.sched_getaffinity(0))
    for s in scen(ids):
        wd = WORK / s["id"]
        src = wd / "depth_cm.tif"
        occ = np.load(wd / "occupancy_512px.npy")
        with rasterio.open(src) as r:
            T = r.transform
            west, south, east, north = transform_bounds(r.crs, "EPSG:4326", *r.bounds)
        to_utm = Transformer.from_crs(3857, 32618, always_xy=True)
        todo = []
        for t in mercantile.tiles(west, south, east, north, zooms=[zmax]):
            b = mercantile.xy_bounds(t)
            xs, ys = to_utm.transform(
                [b.left, b.right, b.left, b.right], [b.bottom, b.bottom, b.top, b.top]
            )
            c = (np.array(xs) - T.c) / T.a / 512
            r_ = (np.array(ys) - T.f) / T.e / 512
            c0, c1 = max(0, int(c.min()) - 1), min(occ.shape[1], int(c.max()) + 2)
            q0, q1 = max(0, int(r_.min()) - 1), min(occ.shape[0], int(r_.max()) + 2)
            if c0 < c1 and q0 < q1 and occ[q0:q1, c0:c1].any():
                todo.append((t.x, t.y, zmax))
        log(s["id"], f"z{zmax}: {len(todo)} candidate tiles, {workers} workers")
        level = {}
        with Pool(
            workers, initializer=_init_worker, initargs=(str(src), SUPER)
        ) as pool:
            for res in pool.imap_unordered(_zmax_tile, todo, chunksize=4):
                if res is not None:
                    level[(res[0], res[1])] = (res[2], res[3], res[4])
        log(s["id"], f"z{zmax}: {len(level)} wet tiles")
        has_faded = any(bool(v[2].any()) for v in level.values())
        dest = OUT / "tiles" / s["id"]
        dest_f = OUT / "tiles" / f"{s['id']}-faded"
        for dd in (dest, dest_f):
            if dd.exists():
                shutil.rmtree(dd)
        index, index_f = {}, {}
        z = zmax
        while True:
            for faded, dd, ix in ((False, dest, index), (True, dest_f, index_f)):
                if faded and not has_faded:
                    continue
                written = []
                for (x, y), (f, d, ff) in level.items():
                    if _png(f, d, ff, dd / str(z) / str(x) / f"{y}.png", faded, (x, y)):
                        written.append((x, y))
                idx = {}
                for x, y in written:
                    idx.setdefault(str(x), []).append(y)
                ix[str(z)] = {k: sorted(v) for k, v in idx.items()}
                log(
                    s["id"],
                    f"z{z}: wrote {len(written)} {'faded ' if faded else ''}tiles",
                )
            if z == ZMIN:
                break
            parents = {}
            for (x, y), fd in level.items():
                parents.setdefault((x // 2, y // 2), []).append((x % 2, y % 2, fd))
            new = {}
            for key, kids in parents.items():
                A = [np.zeros((512, 512), "float32") for _ in range(3)]
                for dx, dy, arrs in kids:
                    for a_, v in zip(A, arrs):
                        a_[dy * 256 : dy * 256 + 256, dx * 256 : dx * 256 + 256] = v
                new[key] = tuple(
                    a_.reshape(256, 2, 256, 2).mean(axis=(1, 3)) for a_ in A
                )
            level = new
            z -= 1
        dest.mkdir(parents=True, exist_ok=True)
        (dest / "index.json").write_text(json.dumps(index, separators=(",", ":")))
        if has_faded:
            (dest_f / "index.json").write_text(
                json.dumps(index_f, separators=(",", ":"))
            )
        info = {
            "zmin": ZMIN,
            "zmax": zmax,
            "super": SUPER,
            "frac_min": FRAC_MIN,
            "bounds": [round(v, 5) for v in (west, south, east, north)],
            "faded": has_faded,
            "source": fingerprint(src),
            "built": time.strftime("%Y-%m-%d %H:%M"),
        }
        (wd / "tiles.json").write_text(json.dumps(info, indent=1) + "\n")
        n = sum(1 for _ in dest.rglob("*.png"))
        mb = sum(p.stat().st_size for p in dest.rglob("*")) / 1e6
        log(s["id"], f"tiles: {n} files, {mb:.1f} MB -> {dest}")


# ─────────────────────────────── landcover: what kind of land the NJ area is ────────────────────────────────────
def landcover(ids):
    """Share of each scenario's NJ wet area that NLCD 2012 calls wetland / built-up: every wet pixel of
    ``depth_cm.tif`` (exact count, no sampling), NLCD nearest-warped once onto a 30 m UTM grid over the lattice,
    NJ by the same nearest-state lookup as the area. Writes WORK/<id>/landcover.json."""
    import rasterio
    from rasterio.transform import from_origin
    from rasterio.warp import Resampling, reproject
    from rasterio.windows import Window

    for s in scen(ids):
        wd = WORK / s["id"]
        with rasterio.open(wd / "depth_cm.tif") as r:
            T, (H, W), crs = r.transform, r.shape, r.crs
            nj, sx0, sy1, scell = state_lookup(T, (H, W))
            cell = 30.0
            nx, ny = int(math.ceil(W * T.a / cell)), int(math.ceil(H * -T.e / cell))
            lc = np.zeros((ny, nx), "uint8")
            with rasterio.open(NLCD) as src:
                reproject(
                    source=rasterio.band(src, 1),
                    destination=lc,
                    dst_transform=from_origin(T.c, T.f, cell, cell),
                    dst_crs=crs,
                    resampling=Resampling.nearest,
                    dst_nodata=0,
                )
            counts = np.zeros(256, "int64")
            for r0 in range(0, H, 1024):
                r1 = min(H, r0 + 1024)
                blk = r.read(1, window=Window(0, r0, W, r1 - r0))
                rr, cc = np.nonzero(blk)
                if rr.size == 0:
                    continue
                x, y = T * (cc + 0.5, rr + r0 + 0.5)
                ix = np.clip(((x - sx0) / scell).astype(int), 0, nj.shape[1] - 1)
                iy = np.clip(((sy1 - y) / scell).astype(int), 0, nj.shape[0] - 1)
                keep = nj[iy, ix] == 1
                jx = np.clip(((x[keep] - T.c) / cell).astype(int), 0, nx - 1)
                jy = np.clip(((T.f - y[keep]) / cell).astype(int), 0, ny - 1)
                counts += np.bincount(lc[jy, jx], minlength=256)
        n = int(counts.sum())
        wet_s = float(counts[list(NLCD_WETLAND)].sum()) / n
        built = float(counts[list(NLCD_BUILT)].sum()) / n
        out = {
            "id": s["id"],
            "nlcd": str(NLCD.relative_to(ROOT)),
            "n_px_nj": n,
            "wetland_share": round(wet_s, 4),
            "built_share": round(built, 4),
            "no_class_share": round(float(counts[0]) / n, 4),
            "by_class": {str(k): int(v) for k, v in enumerate(counts) if v},
            "built": time.strftime("%Y-%m-%d %H:%M"),
        }
        (wd / "landcover.json").write_text(json.dumps(out, indent=1) + "\n")
        log(
            s["id"],
            f"NJ wet px {n:,}: wetland {wet_s:.1%}, built-up {built:.1%}, no class {out['no_class_share']:.1%}",
        )


# ─────────────────────────────── numbers ────────────────────────────────────────────────────────────────────────
def power_counts():
    """{scenario id: (wet, of)} on the one universe: NJ sites computed (wet/dry/on_water) in EVERY Sandy row."""
    import pandas as pd

    computed = ("wet", "dry", "on_water")
    tabs = {
        s["id"]: pd.read_csv(ROOT / s["assets"], index_col="asset") for s in SCENARIOS
    }
    uni = None
    for s in SCENARIOS:
        if s["event"] != "sandy":
            continue
        t = tabs[s["id"]]
        u = set(t.index[(t.us_state == "NJ") & t.state.isin(computed)])
        uni = u if uni is None else uni & u
    uni = sorted(uni)
    out = {}
    for s in SCENARIOS:
        t = tabs[s["id"]].reindex(uni)
        missing = int((~t.state.isin(computed)).sum())
        if missing:
            log(
                f"WARNING {s['id']}: {missing} of the {len(uni)} sites are not computed in {s['assets']}"
            )
        out[s["id"]] = (int((t.state == "wet").sum()), len(uni))
    return out


def card(s, stats, power, lc):
    km2 = stats["km2_nj"]
    mi2 = km2 / KM2_PER_MI2
    wet, of = power
    pw, pb = round(100 * lc["wetland_share"]), round(100 * lc["built_share"])
    fk = stats.get("km2_nj_faded") or 0.0
    faded = (
        f". Of it, river / rain water above the sea's reach: {fk:,.0f} km² ({fk / KM2_PER_MI2:,.0f} sq mi)"
        if s["source"]["kind"] == "storm" and fk > 0
        else ""
    )
    nums = [
        {
            "value": f"{km2:,.0f} km²",
            "alt": f"{mi2:,.0f} sq mi",
            "text": f"of New Jersey land above the normal high-tide line under at least 15 cm (6 in) of water: "
            f"{pw} % of it marsh and wetland, {pb} % built-up{faded}",
        },
        {
            "value": f"{wet} of {of}",
            "alt": None,
            "text": "New Jersey power plants and substations in the model with water somewhere on the site"
            + (" at the average daily higher high tide" if s["event"] == "sea" else ""),
        },
    ]
    if s["id"] == "sandy-2012":
        nums.append(
            {
                "value": f"{VALIDATION['hwm_rmse_m']:.2f} m",
                "alt": f"{VALIDATION['hwm_rmse_m'] / 0.3048:.1f} ft",
                "text": f"typical difference from {VALIDATION['hwm_n']} high-water marks the U.S. Geological "
                "Survey measured after Sandy",
            }
        )
    return nums


# ─────────────────────────────── validation layers: gauges + high-water marks ───────────────────────────────────
def validation():
    """WORK/validation/{gauges,hwm}.json for the Sandy 2012-bed map (user 12-01).

    Gauges: every domain gauge with an observed record. Series on a SERIES_DT_MIN grid from SERIES_T0 (UTC), in
    integer cm NAVD88; observed = the mean of the samples within +-dt/2 of each grid time (no sample -> null, so
    gaps stay gaps); model = ``point_zs`` at the grid times (10-min his). Peak error / basis from GAUGE_TABLE (the
    frozen scoring table, not recomputed). Not-scored gauges are shown with a note, not hidden.
    High-water marks: GAUGE_TABLE's sibling HWM_TABLE, ``scored`` rows (n 163; the estimator: median flooded water
    level within the scorer's 50 m window of each mark)."""
    import pandas as pd
    import xarray as xr

    s0 = next(s for s in SCENARIOS if s["id"] == VALIDATION_SCENARIO)
    os.environ["NJ_DOMAIN"] = s0["source"]["domain"]
    from nj_sfincs import domain
    from nj_sfincs.validate.metrics import _obs_series

    run = ROOT / EXP / s0["source"]["domain"] / s0["source"]["arm"]
    twin = ROOT / EXP / s0["source"]["domain"] / GAUGE_TWIN_ARM
    t0, t1 = pd.Timestamp(SERIES_T0), pd.Timestamp(SERIES_T1)
    dt = pd.Timedelta(minutes=SERIES_DT_MIN)
    grid = pd.date_range(t0, t1, freq=dt)
    n = len(grid)

    def his(path):
        with xr.open_dataset(path / "sfincs_his.nc") as h:
            names = [
                v.decode().strip() if isinstance(v, bytes) else str(v).strip()
                for v in h["station_name"].values
            ]
            tt = pd.to_datetime(h["time"].values)
            zs = np.asarray(h["point_zs"].values, float)  # (time, stations)
        pos = tt.get_indexer(grid)
        assert (pos >= 0).all(), "his times do not cover the series grid"
        return {nm: zs[pos, i] for i, nm in enumerate(names)}

    def cm(a):
        return [None if not np.isfinite(v) else int(round(v * 100)) for v in a]

    m_run, m_twin = his(run), his(twin)
    tab = pd.read_csv(ROOT / GAUGE_TABLE).set_index("gauge")
    out = []
    for g in domain.active().obs_gauges:
        r = _obs_series(g)
        if r is None:
            continue
        if g.name not in GAUGE_LABELS:
            raise SystemExit(f"gauge {g.name}: add a visitor label to GAUGE_LABELS")
        t, v = r
        o = pd.Series(v, index=pd.to_datetime(t)).dropna()
        k = np.floor(((o.index - t0) + dt / 2) / dt).astype(int)
        o = o.groupby(k).mean().reindex(range(n))
        row = tab.loc[g.name]
        basis = str(row.basis)
        if basis == "not_scored":
            note = (
                "The gauge stopped recording before the peak; not scored."
                if isinstance(row.record_ends, str) and row.record_ends
                else "Not scored (record incomplete or unreliable at the peak)."
            )
            err = None
        else:
            err = round(float(row.peak_err_m), 2)
            note = {
                "published": "Peak compared with the agency's published peak.",
                "prefail": "Peak compared with the highest reading before the gauge failed.",
            }.get(basis, "")
        if bool(row.stormtide_sensor):
            note = (note + " Storm-tide sensor: compared as a 30-minute mean.").strip()
        if bool(row.creek_unresolved):
            note = (
                note + " The creek here is narrower than the model's cells."
            ).strip()
        label, kind = GAUGE_LABELS[g.name]
        out.append(
            {
                "name": label,
                "kind": kind,
                "lat": round(float(g.lat), 4),
                "lon": round(float(g.lon), 4),
                "err_m": err,
                "note": note,
                "obs": cm(o.to_numpy()),
                "model": cm(m_run[g.name]),
                "nowaves": cm(m_twin[g.name]),
            }
        )
    gauges = {
        "t0_utc": t0.strftime("%Y-%m-%dT%H:%MZ"),
        "dt_min": SERIES_DT_MIN,
        "n": n,
        "units": "cm NAVD88",
        "gauges": out,
    }
    h = pd.read_csv(ROOT / HWM_TABLE, dtype={"hwm_id": str})
    h = h[h.scored].copy()
    res = (h.model_m - h.obs_m).to_numpy()
    rmse, bias = float(np.sqrt(np.mean(res**2))), float(np.mean(res))
    assert (
        len(h) == VALIDATION["hwm_n"] and abs(rmse - VALIDATION["hwm_rmse_m"]) < 0.005
    ), (len(h), rmse)
    hwm = {
        "n": int(len(h)),
        "rmse_m": round(rmse, 2),
        "bias_m": round(bias, 2),
        "within_05_pct": round(100 * float(np.mean(np.abs(res) <= 0.5)), 1),
        "marks": [
            [
                str(r.hwm_id),
                round(float(r.lon), 4),
                round(float(r.lat), 4),
                int(round(r.obs_m * 100)),
                int(round(r.model_m * 100)),
                1 if bool(r.lake_outlet_blocked) else 0,
            ]
            for r in h.itertuples()
        ],
    }
    d = WORK / "validation"
    d.mkdir(parents=True, exist_ok=True)
    for name, obj in (("gauges", gauges), ("hwm", hwm)):
        (d / f"{name}.json").write_text(json.dumps(obj, separators=(",", ":")))
    log(
        f"validation: {len(out)} gauges ({sum(g['err_m'] is not None for g in out)} scored), "
        f"{hwm['n']} marks, RMSE {rmse:.3f} m, bias {bias:+.3f} m"
    )


# ─────────────────────────────── site ───────────────────────────────────────────────────────────────────────────
def fonts(dst: Path):
    from fontTools import subset

    dst.mkdir(parents=True, exist_ok=True)
    uni = (
        "U+0000-00FF,U+0131,U+0152-0153,U+02C6,U+02DA,U+02DC,U+2009,U+2013-2014,U+2018-201F,U+2022,U+2026,"
        "U+2032-2033,U+2190-2193,U+2212,U+2248,U+2264-2265,U+00B2,U+00BD"
    )
    for w, name in ((400, "Regular"), (600, "Semibold"), (700, "Bold")):
        out = dst / f"SourceSans3-{name}.woff2"
        subset.main(
            [
                str(FONTS / f"SourceSans3-{name}.ttf"),
                f"--unicodes={uni}",
                "--flavor=woff2",
                f"--output-file={out}",
                "--layout-features=*",
            ]
        )
    shutil.copy(FONTS / "LICENSE.md", dst / "LICENSE-SourceSans3.md")


def site():
    for s in SCENARIOS:
        if (
            not (WORK / s["id"] / "stats.json").is_file()
            or not (OUT / "tiles" / s["id"] / "index.json").is_file()
        ):
            raise SystemExit(f"{s['id']}: run `depth` and `tiles` first")
    for s in SCENARIOS:
        if not (WORK / s["id"] / "landcover.json").is_file():
            raise SystemExit(f"{s['id']}: run `landcover` first")
        if (
            s["event"] == "sea"
        ):  # the "(about N ft above today's)" in the sentence = rise - PRESENT_SEA_M
            above = (s["rise_ft"] * 0.3048 - PRESENT_SEA_M) / 0.3048
            q = {1.25: "1¼", 3.25: "3¼"}.get(round(above * 4) / 4, f"{above:.1f}")
            assert f"about {q} ft above today's" in s["sentence"], (
                s["id"],
                above,
                s["sentence"],
            )
    assert len(TICKS_M) == len(TICKS_FT) == len(DEPTH_COLOURS) == len(BINS_M) + 1, (
        "legend ticks != classes"
    )
    for f in ("gauges", "hwm"):
        if not (WORK / "validation" / f"{f}.json").is_file():
            raise SystemExit("run `validation` first")
    power = power_counts()
    hwm = json.loads((WORK / "validation" / "hwm.json").read_text())
    cfg = {
        "model": MODEL_VERSION,
        "scenarios": [],
        "colours": DEPTH_COLOURS,
        "ticks_m": TICKS_M,
        "ticks_ft": TICKS_FT,
        "basemap": BASEMAP,
        "labels": LABELS,
        "basemap_maxnative": BASEMAP_MAXNATIVE,
        "basemap_attribution": BASEMAP_ATTRIB,
        "validation": {
            "scenario": VALIDATION_SCENARIO,
            "gauges": "assets/data/gauges.json",
            "hwm": "assets/data/hwm.json",
            "hwm_stats": {
                k: hwm[k] for k in ("n", "rmse_m", "bias_m", "within_05_pct")
            },
            "hwm_colours": HWM_COLOURS,
        },
        "faded": {
            "colours": FADED_COLOURS,
            "label": FADED_LABEL,
            "sea_reach_m": SEA_REACH_M,
        },
    }
    man = json.loads((WORK / "anim" / "manifest.json").read_text())
    winds = sorted(p_.name for p_ in (WORK / "wind").glob("wind_*.json"))
    assert len(winds) == len(man["frames"]), (len(winds), len(man["frames"]))
    cfg["anim"] = {
        "scenario": ANIM_SCENARIO,
        "frames": [f"assets/anim/{f}" for f in man["frames"]],
        "bounds": man["bounds"],
        "labels": man["labels_edt"],
        "start": man["frame_most_wet"],
        "ms": ANIM_MS,
        "wind": [f"assets/wind/{f}" for f in winds],
        "wind_max": WIND_MAX_MS,
        "velocity_js": VELOCITY["js"],
        "velocity_sri": VELOCITY["js_sri"],
    }
    for s in SCENARIOS:
        st = json.loads((WORK / s["id"] / "stats.json").read_text())
        ti = json.loads((WORK / s["id"] / "tiles.json").read_text())
        lc = json.loads((WORK / s["id"] / "landcover.json").read_text())
        cfg["scenarios"].append(
            {
                "id": s["id"],
                "label": s["label"],
                "ground_line": s["ground_line"],
                "sentence": s["sentence"],
                "numbers": card(s, st, power[s["id"]], lc),
                "tiles": f"tiles/{s['id']}/{{z}}/{{x}}/{{y}}.png",
                "index": f"tiles/{s['id']}/index.json",
                "zmin": ti["zmin"],
                "zmax": ti["zmax"],
                "bounds": ti["bounds"],
            }
        )
        if ti.get("faded"):
            cfg["scenarios"][-1].update(
                faded_tiles=f"tiles/{s['id']}-faded/{{z}}/{{x}}/{{y}}.png",
                faded_index=f"tiles/{s['id']}-faded/index.json",
            )
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "assets").mkdir(exist_ok=True)
    (OUT / "assets" / "data").mkdir(exist_ok=True)
    for f in ("gauges", "hwm"):
        shutil.copy(
            WORK / "validation" / f"{f}.json", OUT / "assets" / "data" / f"{f}.json"
        )
    for sub, pat in (("anim", "frame_*.png"), ("wind", "wind_*.json")):
        dd = OUT / "assets" / sub
        if dd.exists():
            shutil.rmtree(dd)
        dd.mkdir()
        for f in sorted((WORK / sub).glob(pat)):
            shutil.copy(f, dd / f.name)
    fonts(OUT / "assets" / "fonts")
    js = "window.SITE = " + json.dumps(cfg, indent=1, ensure_ascii=False) + ";\n"
    (OUT / "assets" / "config.js").write_text(js)
    (OUT / "assets" / "site.css").write_text(CSS)
    (OUT / "assets" / "app.js").write_text(APP_JS)
    ver = hashlib.md5((CSS + APP_JS + js).encode()).hexdigest()[:8]  # cache-buster
    (OUT / "index.html").write_text(
        INDEX_HTML.replace("{V}", ver)
        .replace("{LEAFLET_JS}", LEAFLET["js"])
        .replace("{LEAFLET_JS_SRI}", LEAFLET["js_sri"])
        .replace("{LEAFLET_CSS}", LEAFLET["css"])
        .replace("{LEAFLET_CSS_SRI}", LEAFLET["css_sri"])
    )
    (OUT / "about.html").write_text(about_html(ver, power))
    (OUT / ".nojekyll").write_text("")
    (OUT / "favicon.svg").write_text(FAVICON)
    numbers = {
        s["id"]: json.loads((WORK / s["id"] / "stats.json").read_text())
        for s in SCENARIOS
    }
    for k, v in numbers.items():
        v["power_wet_of"] = power[k]
        v["landcover"] = json.loads((WORK / k / "landcover.json").read_text())
    (WORK / "site_numbers.json").write_text(json.dumps(numbers, indent=1) + "\n")
    log("site written ->", OUT)


def check():
    """Every file the pages / config name exists; the size budget; no file over FILE_MAX_MB."""
    ok = True
    html = (OUT / "index.html").read_text() + (OUT / "about.html").read_text()
    for ref in re.findall(r'(?:href|src)="([^"#:]+?)(?:\?[^"]*)?"', html):
        if not (OUT / ref).exists():
            print("MISSING page ref", ref)
            ok = False
    cfg = json.loads(
        (OUT / "assets" / "config.js")
        .read_text()
        .removeprefix("window.SITE = ")
        .rstrip()
        .rstrip(";")
    )
    n_tiles = 0
    pyramids = [(s["id"], s["index"], s["zmin"], s["zmax"]) for s in cfg["scenarios"]]
    pyramids += [
        (f"{s['id']}-faded", s["faded_index"], s["zmin"], s["zmax"])
        for s in cfg["scenarios"]
        if s.get("faded_index")
    ]
    for sid, sindex, szmin, szmax in pyramids:
        s = {"id": sid, "index": sindex, "zmin": szmin, "zmax": szmax}
        idx = json.loads((OUT / s["index"]).read_text())
        on_disk = {
            p.relative_to(OUT / "tiles" / s["id"]).as_posix()
            for p in (OUT / "tiles" / s["id"]).rglob("*.png")
        }
        named = {
            f"{z}/{x}/{y}.png"
            for z, xs in idx.items()
            for x, ys in xs.items()
            for y in ys
        }
        if named - on_disk:
            print(s["id"], "index names missing tiles:", sorted(named - on_disk)[:5])
            ok = False
        if on_disk - named:
            print(
                s["id"], "tiles on disk not in the index:", sorted(on_disk - named)[:5]
            )
            ok = False
        n_tiles += len(named)
        mb = sum((OUT / "tiles" / s["id"] / t).stat().st_size for t in named) / 1e6
        print(
            f"  {s['id']:12s} {len(named):6d} tiles {mb:7.1f} MB  z{s['zmin']}-{s['zmax']}"
        )
    for ref in cfg["anim"]["frames"] + cfg["anim"]["wind"]:
        if not (OUT / ref).is_file():
            print("MISSING animation file", ref)
            ok = False
    print(
        f"  animation: {len(cfg['anim']['frames'])} frames "
        f"{sum((OUT / f).stat().st_size for f in cfg['anim']['frames']) / 1e6:.1f} MB, "
        f"{len(cfg['anim']['wind'])} wind files "
        f"{sum((OUT / f).stat().st_size for f in cfg['anim']['wind']) / 1e6:.1f} MB"
    )
    for ref in (cfg["validation"]["gauges"], cfg["validation"]["hwm"]):
        if not (OUT / ref).is_file():
            print("MISSING validation data", ref)
            ok = False
    files = [p for p in OUT.rglob("*") if p.is_file()]
    ok &= leak_check(files, cfg)
    if not (
        len(cfg["ticks_m"])
        == len(cfg["ticks_ft"])
        == len(cfg["colours"])
        == len(BINS_M) + 1
    ):
        print(
            "LEGEND: ticks",
            len(cfg["ticks_m"]),
            len(cfg["ticks_ft"]),
            "colours",
            len(cfg["colours"]),
        )
        ok = False
    total = sum(p.stat().st_size for p in files) / 1e6
    big = [
        (p, p.stat().st_size / 1e6)
        for p in files
        if p.stat().st_size / 1e6 > FILE_MAX_MB
    ]
    biggest = max(files, key=lambda p: p.stat().st_size)
    print(
        f"site: {len(files)} files ({n_tiles} tiles), {total:.1f} MB; largest {biggest.relative_to(OUT)} "
        f"{biggest.stat().st_size / 1e6:.2f} MB; budget {BUDGET_MB} MB, {FILE_MAX_MB} MB per file"
    )
    if total > BUDGET_MB or big:
        print("OVER BUDGET", big)
        ok = False
    print("CHECK", "OK" if ok else "FAILED")
    return ok


LEAK_PATTERNS = [
    r"/home/",
    r"/scratch",
    r"/cache/",
    r"tpj8",
    r"amarel",
    r"\bhalk?\d{4}\b",
    r"\b6\d{7}\b",
    r"\bnj2w?_bed\d",
    r"experiments/",
]


def leak_check(files, cfg):
    """COUNTS ONLY + privacy (owner's rules, site audit 12-01): no paths / host / job ids / run names, no power-site
    name, no coordinate beyond the published map bounds and the NJ view box, in any published non-PNG file; PNGs carry
    no text chunks and only the depth palette."""
    import pandas as pd

    ok = True
    names = set()
    for s in SCENARIOS:
        t = pd.read_csv(ROOT / s["assets"], usecols=["name"])
        names |= {str(n).strip() for n in t.name.dropna() if len(str(n).strip()) >= 8}
    allowed = {f"{v:.5f}".rstrip("0") for s in cfg["scenarios"] for v in s["bounds"]}
    allowed |= {
        f"{v:.5f}".rstrip("0")
        for ll in cfg.get("anim", {}).get("bounds", [])
        for v in ll
    }
    # public measurement sites (NOAA / USGS gauges, USGS high-water marks) may carry coordinates; power sites may not
    vd = OUT / "assets" / "data"
    if (vd / "gauges.json").is_file():
        for g in json.loads((vd / "gauges.json").read_text())["gauges"]:
            allowed |= {f"{g['lon']:.5f}".rstrip("0"), f"{g['lat']:.5f}".rstrip("0")}
    if (vd / "hwm.json").is_file():
        for m in json.loads((vd / "hwm.json").read_text())["marks"]:
            allowed |= {f"{m[1]:.5f}".rstrip("0"), f"{m[2]:.5f}".rstrip("0")}
    texts = [
        p
        for p in files
        if p.suffix.lower() in (".html", ".js", ".css", ".json", ".svg", ".md", ".txt")
    ]
    for p in texts:
        if p.name == "index.json" and p.parent.parent.name == "tiles":
            continue  # tile x/y lists: integers only
        t = p.read_text(errors="replace")
        rel = p.relative_to(OUT)
        for pat in LEAK_PATTERNS:
            for m in re.finditer(pat, t):
                print(
                    f"LEAK {rel}: /{pat}/ -> {t[max(0, m.start() - 30) : m.end() + 30]!r}"
                )
                ok = False
        low = t.lower()
        for n in names:
            if n.lower() in low:
                print(f"LEAK {rel}: power-site name {n!r}")
                ok = False
        for m in re.finditer(r"-?\b(?:7[3-6]|3[89]|4[01])\.\d{3,}", t):
            v = m.group(0)
            if f"{float(v):.5f}".rstrip("0") not in allowed:
                print(
                    f"LEAK {rel}: coordinate-like number {v} not among the map bounds"
                )
                ok = False
    for p in [p for p in files if p.suffix == ".png"][::50]:
        b = p.read_bytes()
        if any(c in b for c in (b"tEXt", b"iTXt", b"zTXt")):
            print(f"LEAK {p.relative_to(OUT)}: PNG text chunk")
            ok = False
    print(
        f"leak check: {len(texts)} text files, {len(names)} site names, every 50th PNG -> {'clean' if ok else 'LEAKS'}"
    )
    return ok


# ─────────────────────────────── page templates ─────────────────────────────────────────────────────────────────
FAVICON = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect width="32" height="32" rx="7" fill="#212946"/>
<path d="M4 19c3 0 3-2.5 6-2.5s3 2.5 6 2.5 3-2.5 6-2.5 3 2.5 6 2.5" fill="none" stroke="#08F7FE" stroke-width="2.6" stroke-linecap="round"/>
<path d="M4 25c3 0 3-2.5 6-2.5s3 2.5 6 2.5 3-2.5 6-2.5 3 2.5 6 2.5" fill="none" stroke="#FE53BB" stroke-width="2.6" stroke-linecap="round"/></svg>
"""

INDEX_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>New Jersey Flood Map</title>
<meta name="description" content="Where Hurricane Sandy flooded New Jersey, on the 2012 bed and the 2026 bed (today's ground), and what a higher sea would cover with no storm at all. Rutgers University.">
<meta name="theme-color" content="#212946">
<link rel="icon" href="favicon.svg" type="image/svg+xml">
<link rel="preload" href="assets/fonts/SourceSans3-Regular.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{LEAFLET_CSS}" integrity="{LEAFLET_CSS_SRI}" crossorigin="anonymous" referrerpolicy="no-referrer">
<link rel="stylesheet" href="assets/site.css?v={V}">
</head>
<body class="map-page">
<h1 class="sr-only">New Jersey Flood Map</h1>
<noscript><p class="noscript">This map needs JavaScript. <a href="about.html">About the map</a></p></noscript>
<div id="map" role="region" aria-label="Flood depth map"></div>

<header class="brand">
  <span class="brand-mark" aria-hidden="true"></span>
  <span class="brand-text">New Jersey Flood Map</span>
  <a class="brand-about" href="about.html">About</a>
</header>

<aside id="panel" class="panel" aria-label="Map controls">
  <button id="grab" class="grab" type="button" aria-expanded="true" aria-controls="panel-body">
    <span class="grab-bar" aria-hidden="true"></span><span class="sr-only">Show or hide the details</span>
  </button>
  <label class="field">
    <span class="field-label">Show</span>
    <select id="sel-map"></select>
  </label>
  <div id="layers" class="layers" hidden>
    <span class="field-label">On the map</span>
    <div class="chips">
      <button id="tg-gauges" class="chip" type="button" aria-pressed="true"><span class="chip-dot dot-gauge" aria-hidden="true"></span>Tide gauges</button>
      <button id="tg-hwm" class="chip" type="button" aria-pressed="false"><span class="chip-dot dot-hwm" aria-hidden="true"></span>High-water marks</button>
    </div>
    <div class="chips">
      <button id="anim-play" class="chip" type="button" aria-pressed="false"><svg class="ico" viewBox="0 0 12 12" aria-hidden="true"><path id="anim-ico" d="M3 1.5v9l7.5-4.5z"/></svg><span id="anim-play-text">Play the storm</span></button>
      <button id="tg-wind" class="chip" type="button" aria-pressed="false"><span class="chip-dot dot-wind" aria-hidden="true"></span>Wind</button>
      <button id="anim-exit" class="chip chip-quiet" type="button" hidden>Back to the peak</button>
    </div>
    <div id="anim-row" class="anim-row" hidden>
      <input id="anim-slider" type="range" min="0" max="72" step="1" aria-label="Hour of the storm">
      <span id="anim-time" class="anim-time" aria-live="off"></span>
    </div>
    <p id="wind-key" class="wind-key" hidden><span class="wk-bar" aria-hidden="true"></span>Wind the model used: faint &asymp; calm &hellip; bright &asymp; 30 m/s (67 mph)</p>
  </div>
  <p id="note" class="note" role="status" aria-live="polite"></p>
  <div id="panel-body" class="panel-body">
    <p id="ground-line" class="ground-line"></p>
    <p id="sentence" class="sentence"></p>
    <ul id="numbers" class="numbers"></ul>
    <p class="fineprint">Model results, not a forecast or an official flood map. <a href="about.html">How this was made</a></p>
  </div>
</aside>

<div class="legend" role="img" aria-label="Legend: water depth above the ground, from 0.15 m (blue) to over 3 m (near white)">
  <div class="legend-title">Water depth above the ground</div>
  <div id="legend-bar" class="legend-bar"></div>
  <div id="legend-m" class="legend-ticks"></div>
  <div id="legend-ft" class="legend-ticks ft"></div>
  <div id="legend-faded" class="legend-faded" hidden><span class="sw-faded" aria-hidden="true"></span><span id="legend-faded-text"></span></div>
</div>

<section id="hwm-drawer" class="drawer" hidden aria-label="High-water marks: model against measured">
  <div id="hwm-plot" class="drawer-plot"></div>
  <div class="drawer-text">
    <div class="field-label">High-water marks, Sandy (2012), 2012 bed</div>
    <p id="hwm-stats" class="drawer-stats"></p>
    <p class="drawer-note">After Sandy the U.S. Geological Survey surveyed the marks the water left on buildings and
    trees. Each dot is one mark: what was measured against the model's peak there (the middle of the flooded water
    levels within 50 m of the mark). Open circles: marks at lakes the model cuts off from the sea.</p>
    <div class="div-legend"><div id="hwm-bar" class="div-bar"></div>
      <div class="div-ticks"><span>model 0.5 m lower</span><span>matches</span><span>0.5 m higher</span></div></div>
  </div>
  <button id="drawer-close" class="drawer-close" type="button" aria-label="Hide the high-water marks">&times;</button>
</section>

<button id="locate" class="locate" type="button" aria-label="Show my location" title="Show my location">
  <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3"/><circle cx="12" cy="12" r="8" fill="none"/></svg>
</button>

<script src="{LEAFLET_JS}" integrity="{LEAFLET_JS_SRI}" crossorigin="anonymous" referrerpolicy="no-referrer"></script>
<script src="assets/config.js?v={V}"></script>
<script src="assets/app.js?v={V}"></script>
</body>
</html>
"""

CSS = r"""/* NJ flood map, v2. Dark navy + neon after mplcyberpunk (Dominik Haitz, MIT). Font: Source Sans 3 (OFL). */
@font-face { font-family: "Source Sans 3"; font-weight: 400; font-style: normal; font-display: swap;
  src: url("fonts/SourceSans3-Regular.woff2") format("woff2"); }
@font-face { font-family: "Source Sans 3"; font-weight: 600; font-style: normal; font-display: swap;
  src: url("fonts/SourceSans3-Semibold.woff2") format("woff2"); }
@font-face { font-family: "Source Sans 3"; font-weight: 700; font-style: normal; font-display: swap;
  src: url("fonts/SourceSans3-Bold.woff2") format("woff2"); }

:root {
  --bg: #212946;          /* mplcyberpunk background */
  --bg-deep: #171d33;
  --panel: rgba(27, 33, 58, 0.80);
  --panel-solid: #1b213a;
  --line: rgba(8, 247, 254, 0.28);
  --ink: #e8ecf8;
  --ink-2: #b4bdd8;
  --ink-3: #8790b0;
  --cyan: #08F7FE;        /* mplcyberpunk neon */
  --pink: #FE53BB;
  --green: #00ff41;
  --yellow: #F5D300;
  --glow-c: 0 0 6px rgba(8, 247, 254, .55), 0 0 18px rgba(8, 247, 254, .25);
  --glow-p: 0 0 6px rgba(254, 83, 187, .55), 0 0 18px rgba(254, 83, 187, .25);
  --radius: 16px;
  --gutter: 16px;
  color-scheme: dark;
}
* { box-sizing: border-box; }
html, body { margin: 0; height: 100%; background: var(--bg); color: var(--ink);
  font-family: "Source Sans 3", system-ui, -apple-system, "Segoe UI", sans-serif; font-size: 16px; line-height: 1.4;
  -webkit-text-size-adjust: 100%; }
a { color: var(--cyan); text-decoration-thickness: 1px; text-underline-offset: 2px; }
a:hover { text-shadow: var(--glow-c); }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
:focus-visible { outline: 2px solid var(--cyan); outline-offset: 2px; }

/* ── map ── */
.map-page { overflow: hidden; }
#map { position: fixed; inset: 0; background: var(--bg); }
.leaflet-container { background: var(--bg); font-family: inherit; }
/* grey -> navy, and DARK: the shallowest depth class (#3e5ea9) must stand off the land (audit S4: 1.16:1 at
   brightness 1.08). The filter only recolours Esri's tiles; the attribution is unchanged. */
.basemap-pane { filter: sepia(0.55) hue-rotate(185deg) saturate(2.1) brightness(0.65); }
.labels-pane { opacity: 0.8; pointer-events: none; }
/* the water "glows": a soft halo in the ramp's own cyan around every flooded pixel (styling, not encoding) */
.flood-pane { filter: drop-shadow(0 0 2px rgba(120, 220, 240, .55)) drop-shadow(0 0 7px rgba(8, 247, 254, .28)); }
.flood-pane img.leaflet-tile { image-rendering: pixelated; }
.leaflet-control-attribution { background: rgba(23, 29, 51, .78) !important; color: var(--ink-3) !important;
  font-size: 11px; line-height: 1.35; padding: 2px 8px !important; border-top-left-radius: 8px; max-width: 70vw; }
.leaflet-control-attribution a { color: var(--ink-2) !important; }
.leaflet-control-zoom { border: 1px solid var(--line) !important; border-radius: 12px !important; overflow: hidden;
  box-shadow: var(--glow-c) !important; }
.leaflet-control-zoom a { background: var(--panel-solid) !important; color: var(--cyan) !important;
  width: 40px !important; height: 40px !important; line-height: 38px !important; font-size: 22px !important;
  border-bottom-color: var(--line) !important; }
.leaflet-control-zoom a:hover { background: #26305a !important; }
.leaflet-control-zoom a.leaflet-disabled { color: var(--ink-3) !important; }

/* ── brand chip ── */
.brand { position: fixed; z-index: 1000; top: calc(env(safe-area-inset-top) + 12px); left: var(--gutter);
  display: flex; align-items: center; gap: 10px; padding: 8px 8px 8px 14px; border-radius: 999px;
  background: var(--panel); border: 1px solid var(--line); box-shadow: 0 6px 24px rgba(0,0,0,.35);
  -webkit-backdrop-filter: blur(10px); backdrop-filter: blur(10px); max-width: calc(100vw - 2 * var(--gutter) - 56px); }
.brand-mark { width: 10px; height: 10px; border-radius: 50%; background: var(--cyan); box-shadow: var(--glow-c); flex: none; }
.brand-text { font-weight: 700; letter-spacing: .01em; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  text-shadow: 0 0 10px rgba(8, 247, 254, .35); }
.brand-about { flex: none; text-decoration: none; font-weight: 600; color: var(--pink); padding: 6px 12px;
  border-radius: 999px; border: 1px solid rgba(254, 83, 187, .45); min-height: 32px; display: inline-flex; align-items: center; }
.brand-about:hover { box-shadow: var(--glow-p); text-shadow: none; }

/* ── control panel: a bottom sheet on phones, a floating card on wide screens ── */
.panel { position: fixed; z-index: 1000; left: var(--gutter); right: var(--gutter);
  bottom: calc(env(safe-area-inset-bottom) + 10px); max-height: 62dvh; overflow: auto;
  padding: 6px 16px 14px; border-radius: var(--radius);
  background: var(--panel); border: 1px solid var(--line);
  box-shadow: 0 0 0 1px rgba(8,247,254,.06), 0 10px 40px rgba(0,0,0,.5), 0 0 24px rgba(8,247,254,.10);
  -webkit-backdrop-filter: blur(12px) saturate(1.2); backdrop-filter: blur(12px) saturate(1.2); }
.grab { display: block; width: 100%; height: 22px; background: none; border: 0; padding: 0; cursor: pointer; }
.grab-bar { display: block; width: 44px; height: 4px; margin: 6px auto; border-radius: 4px; background: var(--ink-3); }
.panel.collapsed .panel-body { display: none; }
.field { display: flex; flex-direction: column; gap: 4px; min-width: 0; }
.field-label { font-size: 12px; font-weight: 600; letter-spacing: .08em; text-transform: uppercase; color: var(--cyan);
  text-shadow: 0 0 8px rgba(8, 247, 254, .45); }
select { appearance: none; -webkit-appearance: none; width: 100%; min-height: 46px; padding: 10px 30px 10px 11px;
  font: inherit; font-size: 16px; font-weight: 600; color: var(--ink); border-radius: 12px; cursor: pointer;
  background: #151a30 url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='8'%3E%3Cpath d='M1 1l5 5 5-5' fill='none' stroke='%2308F7FE' stroke-width='2'/%3E%3C/svg%3E") no-repeat right 11px center;
  border: 1px solid rgba(8, 247, 254, .45); box-shadow: inset 0 0 12px rgba(8, 247, 254, .08); }
select:hover, select:focus { border-color: var(--cyan); box-shadow: inset 0 0 12px rgba(8,247,254,.12), var(--glow-c); outline: none; }
option { background: #151a30; color: var(--ink); }
option:disabled { color: #5d6588; }
.note { margin: 6px 2px 0; min-height: 0; font-size: 13px; color: var(--yellow); }
.note:empty { display: none; }
.ground-line { margin: 10px 0 0; font-size: 13px; font-weight: 600; letter-spacing: .02em; color: var(--cyan); }
.noscript { position: fixed; z-index: 2000; top: 80px; left: var(--gutter); right: var(--gutter); padding: 12px;
  background: var(--panel-solid); border-radius: 12px; }
.sentence { margin: 12px 0 10px; font-size: 16px; color: var(--ink); }
.numbers { list-style: none; margin: 0 0 12px; padding: 0; display: grid; gap: 8px; }
.numbers li { display: grid; grid-template-columns: auto 1fr; gap: 2px 12px; align-items: baseline;
  padding: 8px 12px; border-radius: 12px; background: rgba(13, 17, 33, .45); border-left: 3px solid var(--pink);
  box-shadow: -4px 0 12px -6px rgba(254, 83, 187, .8); }
.num-value { font-size: 24px; font-weight: 700; color: #fff; white-space: nowrap;
  text-shadow: 0 0 8px rgba(254, 83, 187, .55), 0 0 20px rgba(254, 83, 187, .25); }
.num-alt { display: block; font-size: 12px; font-weight: 600; color: var(--ink-3); text-shadow: none; }
.num-text { font-size: 14px; color: var(--ink-2); }
.fineprint { margin: 10px 0 0; font-size: 12.5px; color: var(--ink-3); }

/* ── legend: floating; under the title chip on phones, bottom-right on wide screens ── */
.legend { position: fixed; z-index: 999; left: var(--gutter); right: var(--gutter);
  top: calc(env(safe-area-inset-top) + 66px); padding: 7px 18px 5px; border-radius: 12px;
  background: var(--panel); border: 1px solid var(--line); box-shadow: 0 6px 24px rgba(0,0,0,.35);
  -webkit-backdrop-filter: blur(10px); backdrop-filter: blur(10px); }
.legend-title { font-size: 11.5px; font-weight: 600; letter-spacing: .08em; text-transform: uppercase; color: var(--cyan);
  text-shadow: 0 0 8px rgba(8, 247, 254, .45); margin-bottom: 5px; }
.legend-bar { display: grid; grid-template-columns: repeat(5, 1fr); gap: 2px; height: 10px; }
.legend-bar span { border-radius: 3px; }
.legend-ticks { position: relative; height: 15px; font-size: 12px; line-height: 15px; font-weight: 600;
  color: var(--ink-2); margin-top: 2px; }
.legend-ticks span { position: absolute; transform: translateX(-50%); white-space: nowrap; }
.legend-ticks span:first-child { transform: none; }
.legend-ticks span:last-child { transform: translateX(-100%); }
.legend-ticks.ft { font-weight: 400; color: var(--ink-3); margin-top: 0; }

.locate { position: fixed; z-index: 1000; right: var(--gutter); top: calc(env(safe-area-inset-top) + 12px);
  width: 44px; height: 44px; border-radius: 12px; display: grid; place-items: center; cursor: pointer;
  background: var(--panel); border: 1px solid var(--line); box-shadow: var(--glow-c);
  -webkit-backdrop-filter: blur(10px); backdrop-filter: blur(10px); }
.locate svg { width: 22px; height: 22px; stroke: var(--cyan); stroke-width: 2; fill: var(--cyan); }
.locate svg path, .locate svg circle + path { fill: none; }
.locate svg circle:last-child { fill: none; }
.you-are-here { width: 16px; height: 16px; border-radius: 50%; background: var(--yellow); border: 2px solid #fff;
  box-shadow: 0 0 10px rgba(245, 211, 0, .9); }

@media (min-width: 760px) {
  .panel { left: var(--gutter); right: auto; top: calc(env(safe-area-inset-top) + 70px); bottom: auto;
    width: 390px; max-height: calc(100dvh - 100px); }
  .grab { display: none; }
  .leaflet-top.leaflet-right { top: 56px; }
  .legend { left: auto; top: auto; right: var(--gutter); bottom: 40px; width: 320px; }
}
@media (max-width: 759px) {
  .leaflet-control-zoom { display: none; }  /* pinch to zoom on phones */
  .leaflet-control-attribution { font-size: 10.5px; line-height: 1.25; max-width: 100vw; border-radius: 0; }
  .panel { bottom: calc(env(safe-area-inset-bottom) + 30px); padding: 2px 12px 10px; max-height: 56dvh; }
  .panel.collapsed { padding-bottom: 12px; }
  .grab { height: 18px; }
  .grab-bar { margin: 5px auto; }
  .sentence { font-size: 15px; margin: 4px 0 8px; line-height: 1.35; }
  .ground-line { margin-top: 6px; font-size: 12.5px; }
  .numbers { gap: 6px; margin-bottom: 4px; }
  .numbers li { grid-template-columns: 92px 1fr; padding: 6px 10px; gap: 0 10px; align-items: center; }
  .num-value { font-size: 19px; white-space: normal; line-height: 1.15; }
  .num-alt { font-size: 11.5px; }
  .num-text { font-size: 13.5px; line-height: 1.3; }
  .fineprint { font-size: 11.5px; margin-top: 6px; }
}
/* ── checks against Sandy: gauge + high-water-mark toggles, popups, the scatter drawer ── */
.layers { margin-top: 10px; display: flex; flex-direction: column; gap: 6px; }
.layers[hidden] { display: none; }
.chips { display: flex; flex-wrap: wrap; gap: 8px; }
.chip { display: inline-flex; align-items: center; gap: 8px; min-height: 38px; padding: 6px 12px; border-radius: 999px;
  font: inherit; font-size: 14.5px; font-weight: 600; color: var(--ink-2); cursor: pointer;
  background: #151a30; border: 1px solid rgba(135, 144, 176, .45); }
.chip[aria-pressed="true"] { color: var(--ink); border-color: var(--cyan); box-shadow: inset 0 0 10px rgba(8,247,254,.12), var(--glow-c); }
.chip-dot { width: 11px; height: 11px; flex: none; }
.dot-gauge { background: var(--yellow); transform: rotate(45deg); box-shadow: 0 0 6px rgba(245,211,0,.8); }
.dot-hwm { border-radius: 50%; background: linear-gradient(90deg, #2166AC, #F7F7F7, #B2182B); }
/* Leaflet owns the marker element's transform (its position), so the diamond is an inner span */
.gauge-pin { background: none; border: 0; cursor: pointer; }
.gauge-pin span { display: block; width: 100%; height: 100%; background: var(--yellow); border: 2px solid #171d33;
  transform: rotate(45deg); box-shadow: 0 0 8px rgba(245, 211, 0, .85); }
.gauge-pin:hover span { box-shadow: 0 0 14px rgba(245, 211, 0, 1); }
.panel, .drawer-text { scrollbar-width: thin; scrollbar-color: rgba(8, 247, 254, .35) transparent; }
.leaflet-popup-content-wrapper, .leaflet-popup-tip { background: var(--panel-solid); color: var(--ink);
  border: 1px solid var(--line); box-shadow: 0 10px 40px rgba(0,0,0,.55), 0 0 20px rgba(8,247,254,.12); }
.leaflet-popup-content-wrapper { border-radius: 14px; }
.leaflet-popup-content { margin: 12px 14px; font-size: 14px; line-height: 1.35; }
.leaflet-container a.leaflet-popup-close-button { color: var(--ink-3); font-size: 20px; }
.gp-title { font-size: 17px; font-weight: 700; color: #fff; }
.gp-sub { font-size: 12.5px; color: var(--ink-3); margin-bottom: 6px; }
.gp-err { font-weight: 600; color: var(--ink); }
.gp-err b { color: #fff; text-shadow: 0 0 8px rgba(254, 83, 187, .55); }
.gp-note { font-size: 12.5px; color: var(--ink-2); margin-top: 4px; }
.gp svg { display: block; width: 100%; height: auto; margin-top: 6px; }
.gp svg text { font-family: inherit; font-size: 11px; fill: var(--ink-3); }
.gp-key { display: flex; flex-wrap: wrap; gap: 4px 12px; font-size: 12px; color: var(--ink-2); margin-top: 2px; }
.gp-key i { display: inline-block; width: 16px; height: 0; border-top: 2.5px solid; vertical-align: middle; margin-right: 4px; }
.drawer { position: fixed; z-index: 1001; left: 0; right: 0; bottom: 0; height: 300px; display: flex; gap: 22px;
  align-items: stretch; padding: 14px 56px 14px 22px; background: rgba(23, 29, 51, .96); border-top: 1px solid var(--line);
  box-shadow: 0 -10px 40px rgba(0,0,0,.45), 0 -1px 18px rgba(8,247,254,.12); }
.drawer[hidden] { display: none; }
.drawer-plot { flex: none; width: 272px; }
.drawer-plot svg { display: block; width: 100%; height: 100%; }
.drawer-plot svg text { font-family: inherit; font-size: 11.5px; fill: var(--ink-3); }
.drawer-text { flex: 1; min-width: 0; max-width: 640px; overflow: auto; }
.drawer-stats { margin: 6px 0; font-size: 15px; color: var(--ink-2); }
.drawer-stats b { font-size: 24px; color: #fff; text-shadow: 0 0 8px rgba(254, 83, 187, .55); margin-right: 2px; }
.drawer-note { margin: 4px 0 10px; font-size: 14px; color: var(--ink-2); }
.div-bar { display: grid; grid-template-columns: repeat(9, 1fr); gap: 2px; height: 10px; max-width: 360px; }
.div-bar span { border-radius: 3px; }
.div-ticks { display: flex; justify-content: space-between; max-width: 360px; font-size: 12px; color: var(--ink-3); margin-top: 3px; }
.drawer-close { position: absolute; top: 10px; right: 14px; width: 38px; height: 38px; border-radius: 10px; cursor: pointer;
  font-size: 24px; line-height: 1; color: var(--ink-2); background: #151a30; border: 1px solid var(--line); }
.hwm-dot-sel { stroke: #fff; stroke-width: 2.5; }
/* faded class: its own pane, NO glow (the .flood-pane filter would make "less certain" water shine) */
.faded-pane { opacity: .92; }
.faded-pane img.leaflet-tile { image-rendering: pixelated; }
.legend-faded { display: flex; align-items: center; gap: 8px; margin: 6px 0 2px; font-size: 12px; font-weight: 600; color: var(--ink-2); }
.legend-faded[hidden] { display: none; }
.sw-faded { width: 26px; height: 10px; border-radius: 3px; flex: none;
  background: repeating-linear-gradient(135deg, #9aa3b5 0 3px, #5f6882 3px 6px); }
/* animation: the hourly frames replace the peak tiles while shown */
.anim-on .flood-pane, .anim-on .faded-pane { display: none; }
.anim-pane { filter: drop-shadow(0 0 2px rgba(120, 220, 240, .45)); }
.anim-pane img { image-rendering: pixelated; }
.ico { width: 12px; height: 12px; fill: var(--cyan); flex: none; }
.chip-quiet { font-weight: 600; color: var(--pink); border-color: rgba(254, 83, 187, .45); }
.chip[hidden] { display: none; }
.dot-wind { width: 14px; height: 4px; border-radius: 2px; background: linear-gradient(90deg, rgba(200,215,240,.3), var(--cyan)); }
.anim-row { display: flex; align-items: center; gap: 10px; margin-top: 2px; }
.anim-row[hidden] { display: none; }
.anim-row input[type=range] { flex: 1; min-width: 0; accent-color: var(--cyan); height: 28px; }
.anim-time { flex: none; min-width: 128px; font-weight: 700; font-size: 15px; color: #fff; text-align: right;
  text-shadow: 0 0 8px rgba(8, 247, 254, .5); font-variant-numeric: tabular-nums; }
.wind-key { margin: 2px 0 0; font-size: 12.5px; color: var(--ink-2); display: flex; align-items: center; gap: 8px; }
.wind-key[hidden] { display: none; }
.wk-bar { width: 44px; height: 6px; border-radius: 3px; flex: none;
  background: linear-gradient(90deg, rgba(180, 200, 230, .25), rgba(200, 235, 245, .7), #08F7FE); }
.wind-pane canvas { opacity: .9; }
@media (min-width: 760px) {
  body.drawer-open #map { bottom: 300px; }
  body.drawer-open .legend { bottom: 340px; }
  body.drawer-open .panel { max-height: calc(100dvh - 400px); }
}
@media (max-width: 759px) {
  /* phones: the drawer lives inside the bottom sheet, under the numbers */
  .panel .drawer { position: static; height: auto; flex-direction: column; gap: 6px; padding: 10px 0 0; margin-top: 6px;
    background: none; border-top: 1px solid var(--line); box-shadow: none; }
  .panel .drawer-plot { width: 100%; max-width: 300px; margin: 0 auto; }
  .panel .drawer-close { display: none; }
  .leaflet-popup-content { margin: 10px 12px; }
}
@media (prefers-reduced-motion: no-preference) {
  .panel, select, .brand-about, .chip { transition: box-shadow .2s, border-color .2s; }
}

/* ── About page ── */
.about-page { min-height: 100%; background:
  radial-gradient(1200px 600px at 10% -10%, rgba(8,247,254,.10), transparent 60%),
  radial-gradient(900px 500px at 110% 10%, rgba(254,83,187,.10), transparent 60%), var(--bg); }
.about { max-width: 720px; margin: 0 auto; padding: 28px var(--gutter) 40px; }
.about .back { display: inline-flex; align-items: center; gap: 6px; min-height: 44px; font-weight: 600; text-decoration: none; }
.about h1 { font-size: clamp(30px, 7vw, 44px); line-height: 1.1; margin: 18px 0 8px; color: #fff;
  text-shadow: 0 0 10px rgba(8,247,254,.6), 0 0 30px rgba(8,247,254,.3); }
.about .lede { font-size: 19px; color: var(--ink-2); margin: 0 0 24px; }
.about h2 { font-size: 15px; font-weight: 700; letter-spacing: .1em; text-transform: uppercase; color: var(--pink);
  text-shadow: 0 0 8px rgba(254,83,187,.55); margin: 30px 0 8px; }
.about p, .about li { color: var(--ink); font-size: 17px; }
.about ul { padding-left: 20px; }
.about .card { padding: 16px 18px; border-radius: var(--radius); background: rgba(27,33,58,.72);
  border: 1px solid var(--line); box-shadow: 0 0 24px rgba(8,247,254,.08); }
.about .big { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin: 12px 0 4px; }
.about .big div { padding: 12px 14px; border-radius: 12px; background: rgba(13,17,33,.5); border-left: 3px solid var(--cyan); }
.about .big b { display: block; font-size: 28px; color: #fff; text-shadow: 0 0 10px rgba(8,247,254,.55); }
.about .big span { font-size: 14px; color: var(--ink-2); }
.about .sources li { font-size: 15.5px; margin: 4px 0; color: var(--ink-2); }
.about footer { margin-top: 36px; padding-top: 16px; border-top: 1px solid var(--line); font-size: 13.5px; color: var(--ink-3); }
.about footer p { font-size: 13.5px; color: var(--ink-3); margin: 6px 0; }
@media (max-width: 480px) { .about .big { grid-template-columns: 1fr; } }
"""

APP_JS = r"""// NJ flood map, v2. Config in assets/config.js (written by scripts/build_site_v2.py).
(function () {
  "use strict";
  var S = window.SITE;
  var byId = {};
  var sel = document.getElementById("sel-map");
  var note = document.getElementById("note");
  S.scenarios.forEach(function (s) {
    byId[s.id] = s;
    var o = document.createElement("option");
    o.value = s.id; o.textContent = s.label; sel.appendChild(o);
  });

  // ── map ──
  var map = L.map("map", { zoomControl: false, minZoom: 6, maxZoom: 17, zoomSnap: 0.5,
    worldCopyJump: false, attributionControl: true, preferCanvas: false });
  L.control.zoom({ position: "topright" }).addTo(map);
  window.__map = map;
  map.attributionControl.setPrefix('<a href="https://leafletjs.com" target="_blank" rel="noopener">Leaflet</a>');
  ["basemap", "flood", "labels"].forEach(function (n, i) {
    var p = map.createPane(n);
    p.classList.add(n + "-pane");
    p.style.zIndex = 200 + i * 100;
  });
  L.tileLayer(S.basemap, { pane: "basemap", maxZoom: 17, maxNativeZoom: S.basemap_maxnative,
    attribution: S.basemap_attribution }).addTo(map);
  L.tileLayer(S.labels, { pane: "labels", maxZoom: 17, maxNativeZoom: S.basemap_maxnative }).addTo(map);
  map.attributionControl.addAttribution('Flood model: <a href="about.html">Rutgers</a>');

  var EMPTY = "data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7";
  var FloodLayer = L.TileLayer.extend({
    initialize: function (s, index, url, pane) {
      this._index = index;
      L.TileLayer.prototype.initialize.call(this, url || s.tiles, { pane: pane || "flood", minZoom: 6, maxZoom: 17,
        maxNativeZoom: s.zmax, minNativeZoom: s.zmin, tileSize: 256, keepBuffer: 3, updateWhenZooming: false,
        bounds: L.latLngBounds([s.bounds[1], s.bounds[0]], [s.bounds[3], s.bounds[2]]) });
    },
    getTileUrl: function (c) {
      var z = this._getZoomForUrl(), zi = this._index[String(z)], col = zi && zi[String(c.x)];
      if (!col || col.indexOf(c.y) < 0) return EMPTY;
      return L.TileLayer.prototype.getTileUrl.call(this, c);
    }
  });

  var indexCache = {}, layers = {}, current = null, currentLayer = null, fadedLayers = {}, currentFaded = null;
  function getIndex(s) {
    if (!indexCache[s.id]) indexCache[s.id] = fetch(s.index).then(function (r) { return r.json(); });
    return indexCache[s.id];
  }
  // the FADED class (river / rain water above the sea's reach): its own tiles, its own pane, no glow
  var fadedPane = map.createPane("faded"); fadedPane.classList.add("faded-pane"); fadedPane.style.zIndex = 310;
  document.getElementById("legend-faded-text").textContent = S.faded.label;
  function showFaded(s) {
    document.getElementById("legend-faded").hidden = !s.faded_index;
    if (currentFaded) { map.removeLayer(currentFaded); currentFaded = null; }
    if (!s.faded_index) return;
    if (!indexCache[s.id + "-faded"]) indexCache[s.id + "-faded"] = fetch(s.faded_index).then(function (r) { return r.json(); });
    indexCache[s.id + "-faded"].then(function (idx) {
      if (current !== s) return;
      var lyr = fadedLayers[s.id] || (fadedLayers[s.id] = new FloodLayer(s, idx, s.faded_tiles, "faded"));
      if (currentFaded && currentFaded !== lyr) map.removeLayer(currentFaded);
      lyr.addTo(map); currentFaded = lyr;
    });
  }

  // ── legend: one segmented bar, the class edges as ticks (m, then ft) ──
  var bar = document.getElementById("legend-bar");
  S.colours.forEach(function (c) {
    var sp = document.createElement("span"); sp.style.background = c; sp.style.boxShadow = "0 0 8px " + c + "aa";
    bar.appendChild(sp);
  });
  function ticks(id, labels) {
    var el = document.getElementById(id);
    labels.forEach(function (t, i) {
      var sp = document.createElement("span"); sp.textContent = t; sp.style.left = (100 * i / S.colours.length) + "%";  // tick i = the LOWER edge of class i (5 equal segments)
      el.appendChild(sp);
    });
  }
  ticks("legend-m", S.ticks_m);
  ticks("legend-ft", S.ticks_ft);

  function esc(t) { var d = document.createElement("div"); d.textContent = t; return d.innerHTML; }

  function show(s) {
    current = s;
    note.textContent = "";
    document.getElementById("ground-line").textContent = s.ground_line;
    document.getElementById("sentence").textContent = s.sentence;
    var ul = document.getElementById("numbers"); ul.innerHTML = "";
    s.numbers.forEach(function (n) {
      var li = document.createElement("li");
      li.innerHTML = '<span class="num-value">' + esc(n.value) +
        (n.alt ? '<span class="num-alt">' + esc(n.alt) + "</span>" : "") + "</span>" +
        '<span class="num-text">' + esc(n.text) + "</span>";
      ul.appendChild(li);
    });
    getIndex(s).then(function (idx) {
      if (current !== s) return;
      var lyr = layers[s.id] || (layers[s.id] = new FloodLayer(s, idx));
      if (currentLayer && currentLayer !== lyr) map.removeLayer(currentLayer);
      if (!map.hasLayer(lyr)) lyr.addTo(map);
      currentLayer = lyr;
    });
    showFaded(s);
    try { history.replaceState(null, "", "#" + s.id); } catch (e) {}
    if (typeof syncValidation === "function") syncValidation();
  }

  sel.addEventListener("change", function () { show(byId[sel.value]); });
  window.addEventListener("hashchange", function () {
    var s = byId[(location.hash || "").slice(1)];
    if (s && s !== current) { sel.value = s.id; show(s); }
  });

  // start: #id in the URL (deep link), else the first map
  var start = byId[(location.hash || "").slice(1)] || S.scenarios[0];
  sel.value = start.id;

  var phone = window.matchMedia("(max-width: 759px)").matches;

  // ── checks against Sandy (Sandy 2012-bed map only): tide gauges with their series, high-water marks + scatter ──
  var V = S.validation, vData = null, gaugeLayer = null, hwmLayer = null, hwmDots = [];
  var layersEl = document.getElementById("layers");
  var tgG = document.getElementById("tg-gauges"), tgH = document.getElementById("tg-hwm");
  var drawer = document.getElementById("hwm-drawer");
  var hwmPane = map.createPane("hwm"); hwmPane.style.zIndex = 450;
  var NS = "http://www.w3.org/2000/svg";
  function on(btn) { return btn.getAttribute("aria-pressed") === "true"; }
  function fmtM(cm) { return (cm / 100).toFixed(2).replace("-", "−"); }
  function hwmColour(dcm) {
    var c = V.hwm_colours, k = Math.round((Math.max(-50, Math.min(50, dcm)) + 50) / 100 * (c.length - 1));
    return c[k];
  }
  function loadV() {
    if (!vData) vData = Promise.all([fetch(V.gauges).then(function (r) { return r.json(); }),
                                     fetch(V.hwm).then(function (r) { return r.json(); })]);
    return vData;
  }

  function gaugeSvg(G, g) {
    var W = 340, H = 180, ml = 34, mr = 8, mt = 8, mb = 22, pw = W - ml - mr, ph = H - mt - mb, n = G.n;
    var vals = [];
    [g.obs, g.model, g.nowaves].forEach(function (a) { a.forEach(function (v) { if (v !== null) vals.push(v); }); });
    var lo = Math.floor(Math.min.apply(null, vals) / 100), hi = Math.ceil(Math.max.apply(null, vals) / 100);
    if (hi - lo < 2) hi = lo + 2;
    function X(i) { return ml + pw * i / (n - 1); }
    function Y(c) { return mt + ph * (1 - (c / 100 - lo) / (hi - lo)); }
    function path(a) {
      var d = "", pen = false;
      for (var i = 0; i < a.length; i++) {
        if (a[i] === null) { pen = false; continue; }
        d += (pen ? "L" : "M") + X(i).toFixed(1) + " " + Y(a[i]).toFixed(1); pen = true;
      }
      return d;
    }
    var s = '<svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="Water level at this gauge, measured and modelled">';
    for (var m = lo; m <= hi; m++) {
      s += '<line x1="' + ml + '" x2="' + (W - mr) + '" y1="' + Y(m * 100) + '" y2="' + Y(m * 100) +
        '" stroke="rgba(135,144,176,.22)"/><text x="' + (ml - 5) + '" y="' + (Y(m * 100) + 4) + '" text-anchor="end">' +
        (m < 0 ? "−" + (-m) : m) + "</text>";
    }
    // local midnights (EDT = UTC - 4): 29 and 30 Oct
    var per_h = 60 / G.dt_min;
    [[28, "29 Oct"], [52, "30 Oct"]].forEach(function (t) {
      var x = X(t[0] * per_h);
      s += '<line x1="' + x + '" x2="' + x + '" y1="' + mt + '" y2="' + (H - mb) + '" stroke="rgba(135,144,176,.22)"/>' +
        '<text x="' + x + '" y="' + (H - 6) + '" text-anchor="middle">' + t[1] + "</text>";
    });
    s += '<text x="4" y="' + (mt + 8) + '">m</text>';
    s += '<path d="' + path(g.nowaves) + '" fill="none" stroke="#FE53BB" stroke-width="1.4" stroke-dasharray="4 3" opacity=".85"/>';
    s += '<path d="' + path(g.model) + '" fill="none" stroke="#08F7FE" stroke-width="2.2" style="filter:drop-shadow(0 0 3px rgba(8,247,254,.6))"/>';
    s += '<path d="' + path(g.obs) + '" fill="none" stroke="#ffffff" stroke-width="1.8"/>';
    return s + "</svg>";
  }

  function gaugePopup(G, g) {
    var err;
    if (g.err_m === null) err = "";
    else if (Math.abs(g.err_m) < 0.005) err = '<div class="gp-err">Peak: the model <b>matches</b> the measured peak</div>';
    else err = '<div class="gp-err">Peak: model <b>' + Math.abs(g.err_m).toFixed(2) + " m</b> (" +
      (Math.abs(g.err_m) / 0.3048).toFixed(1) + " ft) " + (g.err_m > 0 ? "higher" : "lower") + " than measured</div>";
    return '<div class="gp"><div class="gp-title">' + esc(g.name) + '</div><div class="gp-sub">' + esc(g.kind) +
      " &middot; m NAVD88 &middot; times EDT</div>" + err + (g.note ? '<div class="gp-note">' + esc(g.note) + "</div>" : "") +
      gaugeSvg(G, g) + '<div class="gp-key"><span><i style="border-color:#fff"></i>Measured</span>' +
      '<span><i style="border-color:#08F7FE"></i>Model</span><span><i style="border-color:#FE53BB;border-top-style:dashed"></i>Model, no waves</span></div></div>';
  }

  function buildGauges(G) {
    gaugeLayer = L.layerGroup();
    G.gauges.forEach(function (g) {
      var mk = L.marker([g.lat, g.lon], { icon: L.divIcon({ className: "gauge-pin", html: "<span></span>", iconSize: phone ? [10, 10] : [12, 12] }),
        title: g.name, keyboard: true, riseOnHover: true });
      mk.bindPopup(function () { return gaugePopup(G, g); },
        { maxWidth: phone ? Math.min(330, window.innerWidth - 40) : 370, minWidth: phone ? 240 : 330, autoPanPadding: [20, 80] });
      gaugeLayer.addLayer(mk);
    });
    window.__gauges = gaugeLayer;  // like window.__map: for checks and screenshots
  }

  function buildHwm(Hm) {
    hwmLayer = L.layerGroup();
    var st = V.hwm_stats;
    document.getElementById("hwm-stats").innerHTML = "<b>" + st.rmse_m.toFixed(2) + " m</b> typical difference (RMSE) &middot; <b>" +
      fmtM(st.bias_m * 100) + " m</b> average &middot; <b>" + st.n + "</b> marks, " + st.within_05_pct + " % within 0.5 m";
    var bar = document.getElementById("hwm-bar");
    V.hwm_colours.forEach(function (c) { var sp = document.createElement("span"); sp.style.background = c; bar.appendChild(sp); });
    // scatter: model vs measured, 1:1 line, +-0.5 m band
    var W = 272, Hh = 272, ml = 36, mr = 8, mt = 8, mb = 34, lo = 0.5, hi = 4.75, pw = W - ml - mr, ph = Hh - mt - mb;
    function X(m) { return ml + pw * (m - lo) / (hi - lo); }
    function Y(m) { return mt + ph * (1 - (m - lo) / (hi - lo)); }
    var svg = document.createElementNS(NS, "svg");
    svg.setAttribute("viewBox", "0 0 " + W + " " + Hh);
    svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", "Model peak against measured high-water mark, metres NAVD88");
    var g0 = '<polygon points="' + [X(lo), Y(lo + .5), X(hi - .5), Y(hi), X(hi), Y(hi), X(hi), Y(hi - .5), X(lo + .5), Y(lo), X(lo), Y(lo)].join(" ") +
      '" fill="rgba(135,144,176,.16)"/><line x1="' + X(lo) + '" y1="' + Y(lo) + '" x2="' + X(hi) + '" y2="' + Y(hi) + '" stroke="rgba(232,236,248,.55)" stroke-width="1.2"/>';
    [1, 2, 3, 4].forEach(function (t) {
      g0 += '<text x="' + X(t) + '" y="' + (Hh - mb + 14) + '" text-anchor="middle">' + t + "</text>" +
        '<text x="' + (ml - 6) + '" y="' + (Y(t) + 4) + '" text-anchor="end">' + t + "</text>";
    });
    g0 += '<rect x="' + ml + '" y="' + mt + '" width="' + pw + '" height="' + ph + '" fill="none" stroke="rgba(135,144,176,.45)"/>' +
      '<text x="' + (ml + pw / 2) + '" y="' + (Hh - 4) + '" text-anchor="middle">Measured (m NAVD88)</text>' +
      '<text transform="translate(11 ' + (mt + ph / 2) + ') rotate(-90)" text-anchor="middle">Model (m NAVD88)</text>';
    svg.innerHTML = g0;
    Hm.marks.forEach(function (r, i) {
      var id = r[0], obs = r[3], mod = r[4], lake = r[5], d = mod - obs, col = hwmColour(d);
      var cm = L.circleMarker([r[2], r[1]], { pane: "hwm", radius: 5.5, weight: lake ? 2.2 : 1, color: lake ? col : "#171d33",
        fillColor: col, fillOpacity: lake ? 0 : 0.95 });
      var txt = '<div class="gp"><div class="gp-title">High-water mark ' + esc(id) + '</div><div class="gp-sub">USGS, surveyed after Sandy &middot; m NAVD88</div>' +
        "Measured <b>" + fmtM(obs) + " m</b> &middot; model <b>" + fmtM(mod) + " m</b><div class=\"gp-err\">Model " +
        (Math.abs(d) < 1 ? "matches" : (Math.abs(d) / 100).toFixed(2) + " m " + (d > 0 ? "higher" : "lower")) + "</div>" +
        (lake ? '<div class="gp-note">At a lake the model cuts off from the sea.</div>' : "") + "</div>";
      cm.bindPopup(txt, { maxWidth: 280 });
      var c = document.createElementNS(NS, "circle");
      c.setAttribute("cx", X(obs / 100)); c.setAttribute("cy", Y(Math.max(lo, Math.min(hi, mod / 100))));
      c.setAttribute("r", 4.2);
      c.setAttribute("fill", lake ? "none" : col);
      c.setAttribute("stroke", lake ? col : "#171d33");
      c.setAttribute("stroke-width", lake ? 1.8 : 0.8);
      svg.appendChild(c);
      hwmDots.push(c);
      cm.on("popupopen", function () { hwmDots.forEach(function (x) { x.classList.remove("hwm-dot-sel"); });
        c.classList.add("hwm-dot-sel"); svg.appendChild(c); });
      hwmLayer.addLayer(cm);
    });
    document.getElementById("hwm-plot").appendChild(svg);
  }


  // ── the storm, hour by hour (Sandy 2012-bed map only): flood frames + the wind the model used ──
  var A = S.anim, nF = A.frames.length, kF = A.start, timer = null, animOn = false, overlay = null, preloaded = false;
  var animPane = map.createPane("anim"); animPane.classList.add("anim-pane"); animPane.style.zIndex = 305;
  var windPane = map.createPane("wind"); windPane.classList.add("wind-pane"); windPane.style.zIndex = 420;
  windPane.style.pointerEvents = "none";
  var playBtn = document.getElementById("anim-play"), playTxt = document.getElementById("anim-play-text");
  var playIco = document.getElementById("anim-ico"), exitBtn = document.getElementById("anim-exit");
  var tgW = document.getElementById("tg-wind"), slider = document.getElementById("anim-slider");
  var tLabel = document.getElementById("anim-time"), animRow = document.getElementById("anim-row");
  var windKey = document.getElementById("wind-key");
  slider.max = String(nF - 1);
  var windLayer = null, windCache = {}, velocityReady = null, windShownK = -1;
  var animBounds = L.latLngBounds(A.bounds[0], A.bounds[1]);
  function loadVelocity() {
    if (!velocityReady) velocityReady = new Promise(function (ok, bad) {
      var sc = document.createElement("script");
      sc.src = A.velocity_js; sc.integrity = A.velocity_sri; sc.crossOrigin = "anonymous"; sc.referrerPolicy = "no-referrer";
      sc.onload = ok; sc.onerror = bad; document.head.appendChild(sc);
    });
    return velocityReady;
  }
  function windData(k) {
    if (!windCache[k]) windCache[k] = fetch(A.wind[k]).then(function (r) { return r.json(); });
    return windCache[k];
  }
  function showWind(k) {
    if (!on(tgW) || !animOn) return;
    Promise.all([loadVelocity(), windData(k)]).then(function (r) {
      if (!on(tgW) || !animOn || k !== kF) return;
      if (!windLayer) {
        windLayer = L.velocityLayer({ displayValues: false, data: r[1], paneName: "wind", maxVelocity: A.wind_max,
          minVelocity: 0, velocityScale: 0.006, lineWidth: 1.1, particleAge: 70, particleMultiplier: 1 / 350,
          frameRate: 20, opacity: 0.85,
          colorScale: ["rgba(180,200,230,0.18)", "rgba(190,210,235,0.3)", "rgba(200,222,240,0.45)",
                       "rgba(205,235,245,0.6)", "rgba(170,240,250,0.75)", "rgba(110,245,252,0.85)", "rgba(8,247,254,0.95)"] });
        windLayer.addTo(map);
      } else if (windShownK !== k) {
        windLayer.setData(r[1]);
      }
      windShownK = k;
    }).catch(function () { note.textContent = "The wind layer could not load."; });
  }
  function hideWind() { if (windLayer) { map.removeLayer(windLayer); windLayer = null; windShownK = -1; } }
  function setFrame(k) {
    kF = k; slider.value = String(k); tLabel.textContent = A.labels[k];
    if (overlay) overlay.setUrl(A.frames[k]);
    // wind follows the hour, but not faster than every 3rd frame while playing (each update restarts the particles)
    if (on(tgW) && (!timer || k % 3 === 0)) showWind(k);
  }
  function enterAnim() {
    if (animOn) return;
    animOn = true;
    if (!preloaded) { A.frames.forEach(function (u) { var im = new Image(); im.src = u; }); preloaded = true; }
    overlay = L.imageOverlay(A.frames[kF], animBounds, { pane: "anim", interactive: false }).addTo(map);
    document.body.classList.add("anim-on");
    animRow.hidden = false; exitBtn.hidden = false;
    setFrame(kF);
  }
  function pause() {
    if (timer) { clearInterval(timer); timer = null; }
    playBtn.setAttribute("aria-pressed", "false"); playTxt.textContent = "Play the storm";
    playIco.setAttribute("d", "M3 1.5v9l7.5-4.5z");
    if (on(tgW)) showWind(kF);
  }
  function play() {
    enterAnim();
    if (timer) return;
    playBtn.setAttribute("aria-pressed", "true"); playTxt.textContent = "Pause";
    playIco.setAttribute("d", "M2.5 1.5h2.5v9H2.5zM7 1.5h2.5v9H7z");
    timer = setInterval(function () { setFrame((kF + 1) % nF); }, A.ms);
  }
  function exitAnim() {
    pause();
    animOn = false;
    if (overlay) { map.removeLayer(overlay); overlay = null; }
    hideWind();
    tgW.setAttribute("aria-pressed", "false"); windKey.hidden = true;
    document.body.classList.remove("anim-on");
    animRow.hidden = true; exitBtn.hidden = true;
  }
  playBtn.addEventListener("click", function () { if (timer) pause(); else play(); });
  exitBtn.addEventListener("click", exitAnim);
  slider.addEventListener("input", function () {
    var v = +slider.value;  // read first: entering the animation re-sets the slider to the current frame
    kF = v; enterAnim(); pause(); setFrame(v);
  });
  tgW.addEventListener("click", function () {
    var w = !on(tgW);
    tgW.setAttribute("aria-pressed", w ? "true" : "false"); windKey.hidden = !w;
    if (w) { enterAnim(); showWind(kF); } else hideWind();
  });

  function placeDrawer() {  // phones: inside the bottom sheet; wider screens: docked under the map
    var host = phone ? document.getElementById("panel-body") : document.body;
    if (drawer.parentNode !== host) host.appendChild(drawer);
  }

  function syncValidation() {
    var here = current && current.id === V.scenario;
    layersEl.hidden = !here;
    if (!here) {
      exitAnim();
      if (gaugeLayer) map.removeLayer(gaugeLayer);
      if (hwmLayer) map.removeLayer(hwmLayer);
      drawer.hidden = true; document.body.classList.remove("drawer-open");
      map.invalidateSize();
      return;
    }
    loadV().then(function (d) {
      if (!gaugeLayer) buildGauges(d[0]);
      if (!hwmLayer) buildHwm(d[1]);
      if (!(current && current.id === V.scenario)) return;
      if (on(tgG)) gaugeLayer.addTo(map); else map.removeLayer(gaugeLayer);
      var h = on(tgH);
      if (h) hwmLayer.addTo(map); else map.removeLayer(hwmLayer);
      placeDrawer();
      drawer.hidden = !h;
      document.body.classList.toggle("drawer-open", h && !phone);
      map.invalidateSize();
    });
  }
  [tgG, tgH].forEach(function (b) {
    b.addEventListener("click", function () { b.setAttribute("aria-pressed", on(b) ? "false" : "true"); syncValidation(); });
  });
  document.getElementById("drawer-close").addEventListener("click", function () {
    tgH.setAttribute("aria-pressed", "false"); syncValidation();
  });

  var nj = L.latLngBounds([38.92, -75.55], [40.92, -73.9]);
  function fit() {
    var panel = document.getElementById("panel");
    var pad = phone ? { paddingTopLeft: [6, 136], paddingBottomRight: [6, panel.offsetHeight + 36] }
                    : { paddingTopLeft: [panel.offsetWidth + 30, 60], paddingBottomRight: [30, 20] };
    map.fitBounds(nj, pad);
  }
  show(start);
  fit();

  // bottom sheet: tap the handle to fold the details away
  var panel = document.getElementById("panel"), grab = document.getElementById("grab");
  grab.addEventListener("click", function () {
    var c = panel.classList.toggle("collapsed");
    grab.setAttribute("aria-expanded", c ? "false" : "true");
  });

  // locate me (stays in the browser; nothing is sent anywhere)
  var you = null;
  document.getElementById("locate").addEventListener("click", function () {
    map.locate({ setView: true, maxZoom: 14, enableHighAccuracy: false });
  });
  map.on("locationfound", function (ev) {
    if (you) map.removeLayer(you);
    you = L.marker(ev.latlng, { icon: L.divIcon({ className: "you-are-here", iconSize: [16, 16] }), keyboard: false,
      interactive: false }).addTo(map);
  });
  map.on("locationerror", function () { note.textContent = "Your location is not available."; });
})();
"""


def about_html(ver, power):
    sandy = [s for s in SCENARIOS if s["event"] == "sandy"]
    of = power[sandy[0]["id"]][1]
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>About the Flood Map</title>
<meta name="description" content="How the New Jersey flood map was made: a computer model of Hurricane Sandy and of higher seas, checked against what was measured. Rutgers University.">
<meta name="theme-color" content="#212946">
<link rel="icon" href="favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="assets/site.css?v={ver}">
</head>
<body class="about-page">
<main class="about">
  <a class="back" href="index.html">&larr; Back to the map</a>
  <h1>About this map</h1>
  <p class="lede">A computer model of the New Jersey coast that recreates how Hurricane Sandy flooded it in October 2012,
  and asks what the same storm would do on today's ground (the 2026 bed), or what a higher sea would cover with no
  storm at all.</p>

  <h2>What the model is</h2>
  <p>We built a flood model of the coast from Cape May to New York Harbor, the Raritan and Delaware Bays and their
  tidal rivers, with the free SFINCS software from Deltares. It moves water across a detailed map of the ground
  (cells 25 to 200 m across, with 3 m detail inside each cell), driven by everything that piled water onto the coast
  during Sandy at once: the storm tide from the ocean, waves, wind, rain and river flow. Levees, dikes and flood walls
  are in it.</p>
  <p>The model's ground is its "bed". The <b>2012 bed</b> is the ground as Sandy found it. The <b>2026 bed</b> is our
  estimate of today's ground: 2015&ndash;2024 lidar surveys with the rebuilt dunes and the flood defences built since
  Sandy. The storm on the 2026 bed keeps Sandy's own sea level, and the sea-level maps use the 2026 bed.</p>
  <p>On the map of Sandy on the 2012 bed, the yellow diamonds are tide gauges and storm-tide sensors (NOAA and
  USGS): tap one to see the water level it measured through the storm against the model's. The &ldquo;High-water
  marks&rdquo; switch shows the {VALIDATION["hwm_n"]} marks USGS surveyed after Sandy, coloured by how far the
  model's peak was above or below each, with a plot of all of them. &ldquo;Play the storm&rdquo; runs the flood hour by
  hour from 27 Oct, 8 pm to 30 Oct, 8 pm EDT (each frame on a 60 m grid, so coarser than the peak map), and
  &ldquo;Wind&rdquo; shows the winds the model was driven with at that hour.</p>
  <p>On the two Sandy maps, water that stood higher than Sandy's sea ever reached is drawn in a hatched grey-blue,
  &ldquo;{FADED_LABEL}&rdquo;. Sandy's sea reached at most {SEA_REACH_M:.1f} m above NAVD88 (the highest storm tide
  measured at a tide gauge or sensor, 4.20 m at Keansburg, or left as a high-water mark on the coast, 4.66 m on
  Staten Island, rounded up), so water above that level came from rain or rivers. Those are the model's least
  certain results: a small river or creek narrower than the model's cells cannot carry its flow and spills onto its
  floodplain (for example the South Branch of Rancocas Creek at Vincentown). The power-site counts include these
  places, as they include rain ponding.</p>
  <p>The sea-level maps have no storm, waves, wind or rain. They are still-water maps: the sea held level at the average
  daily higher high tide (NOAA's mean higher high water, the 1983–2001 average) raised by 2 or 4 ft, reaching
  everywhere it can flow to from the ocean. Today's sea already stands about 0.8 ft above that average, so "2 ft
  higher" is about 1¼ ft above today's sea and "4 ft higher" about 3¼ ft. On about half of all days the highest tide
  stays below the average, and on the others it goes above it.</p>
  <p>The colours show how deep the water stood above the ground at its peak, only on land that is normally dry
  (water deeper than 15 cm, or 6 inches). Bays, rivers, lakes and ground below the normal high-tide line are left out.
  Much of the land just above that line is high marsh, so each map's numbers say how much of the flooded area is marsh
  and wetland and how much is built-up (USGS National Land Cover Database 2012). Buildings are solid blocks in the model that water flows around, so they show as small gaps in the
  colour. The power-site numbers are counts of the {of} New Jersey power plants and substations inside the model
  area. A site counts when water at least 15 cm deep reaches any part of its ground, even one corner. We do not know
  floor heights, walls or how each site is protected, so this counts the sites the water reaches, not the sites that
  would fail.</p>

  <h2>How well it matches Sandy</h2>
  <div class="card">
    <div class="big">
      <div><b>{VALIDATION["hwm_rmse_m"]:.2f} m</b><span>typical difference (root-mean-square error) from
      {VALIDATION["hwm_n"]} high-water marks the U.S. Geological Survey measured after Sandy</span></div>
      <div><b>{VALIDATION["motf_pod_pct"]} %</b><span>of the normally-dry New Jersey land FEMA mapped as flooded by
      Sandy's surge is flooded in the model (run without rain, since FEMA's map is surge only)</span></div>
    </div>
  </div>
  <p>These are model results for research and education, not a forecast and not an official flood map. For flood
  insurance and building rules, use <a href="https://msc.fema.gov/portal/home" target="_blank" rel="noopener">FEMA's
  flood maps</a>.</p>

  <h2>Data</h2>
  <ul class="sources">
    <li>Storm tide and wind: U.S. Army Corps of Engineers North Atlantic Coast Comprehensive Study (Coastal Hazards System); ECMWF ERA5 (Copernicus)</li>
    <li>Rain: NOAA Analysis of Record for Calibration (AORC). Rivers: USGS stream gauges. Waves: NOAA CORA</li>
    <li>Ground and channels: NOAA continuously updated DEMs and nautical surveys, USGS 3DEP and CoNED lidar, New Jersey Office of GIS, USACE eHydro channel surveys, GMRT (Lamont-Doherty)</li>
    <li>Buildings: NJDEP, FEMA / ORNL USA Structures, Microsoft building footprints (ODbL). Levees: USACE National Levee Database. Water bodies and land cover: USGS NHD and NLCD</li>
    <li>Checks: USGS high-water marks and storm-tide sensors, NOAA tide gauges and VDatum tidal datums, FEMA's Sandy surge extent</li>
    <li>Power plants and substations: outlines &copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a> contributors (ODbL); counts only, no locations are shown</li>
  </ul>

  <h2>Contact</h2>
  <p>{CONTACT["name"]}, {CONTACT["org"]} &middot; <a href="mailto:{CONTACT["email"]}">{CONTACT["email"]}</a></p>
  <p>Model {MODEL_VERSION}. Built with Nithila Darmeshwaran, James B. Shope, Robert Mieth and Terence Ahn (Rutgers University).</p>

  <footer>
    <p><b>Credits.</b> Map: <a href="https://leafletjs.com" target="_blank" rel="noopener">Leaflet</a> (Volodymyr Agafonkin and contributors, BSD-2).
    Basemap: World Dark Gray Canvas, powered by <a href="https://www.esri.com" target="_blank" rel="noopener">Esri</a>;
    Esri, HERE, Garmin, &copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a>
    contributors, and the GIS user community (recoloured for this site).
    Depth colours: <a href="https://matplotlib.org/cmocean/" target="_blank" rel="noopener">cmocean</a> &ldquo;ice&rdquo;
    (Kristen Thyng et al., Oceanography 2016, MIT licence).
    High-water-mark colours: Paul Tol&rsquo;s colour-blind-safe &ldquo;BuRd&rdquo; scheme
    (<a href="https://personal.sron.nl/~pault/" target="_blank" rel="noopener">SRON</a>).
    Animated wind: <a href="https://github.com/onaci/leaflet-velocity" target="_blank" rel="noopener">leaflet-velocity</a> (Onaci, MIT)
    &middot; winds the model used: USACE NACCS Sandy simulation blended into ERA5 (Copernicus C3S).
    Type: <a href="https://github.com/adobe-fonts/source-sans" target="_blank" rel="noopener">Source Sans 3</a> (Paul D. Hunt, Adobe, SIL Open Font License).
    Look: inspired by <a href="https://github.com/dhaitz/mplcyberpunk" target="_blank" rel="noopener">mplcyberpunk</a> (Dominik Haitz, MIT).
    Flood model: <a href="https://www.deltares.nl/en/software-and-data/products/sfincs" target="_blank" rel="noopener">SFINCS</a> and HydroMT-SFINCS (Deltares).</p>
    <p><b>Privacy.</b> &ldquo;Show my location&rdquo; works in your browser only; your location is not sent to us or
    stored. The basemap tiles (Esri) and the map software (cdnjs; unpkg for the wind layer) are fetched from their
    servers, which see your visit as any website would.</p>
  </footer>
</main>
</body>
</html>
"""


def main(argv=None):
    global OUT, WORK, SUPER
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument(
        "step",
        choices=["depth", "tiles", "landcover", "validation", "site", "check", "all"],
    )
    ap.add_argument("ids", nargs="*", help="scenario ids (default: all)")
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--work", type=Path, default=WORK)
    ap.add_argument("--zmax", type=int, default=ZMAX)
    ap.add_argument(
        "--super",
        type=int,
        default=SUPER,
        help="samples per display pixel per axis at zmax",
    )
    a = ap.parse_args(argv)
    OUT, WORK, SUPER = a.out, a.work, a.super
    if a.step in ("depth", "all"):
        depth(a.ids)
    if a.step in ("tiles", "all"):
        tiles(a.ids, a.zmax)
    if a.step in ("landcover", "all"):
        landcover(a.ids)
    if a.step in ("validation", "all"):
        validation()
    if a.step in ("site", "all"):
        site()
    if a.step in ("check", "all"):
        return 0 if check() else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
