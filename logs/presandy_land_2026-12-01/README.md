# Pre-Sandy USGS 1/9″ land vs the 2012 bed's land (2026-12-01)

**Question (user decision 12-01).** Should the 2012 bed take its LAND above high tide from the ready-made
USGS NED 1/9″ DEMs built from pre-Sandy lidar (found by the 12-01 fetchez scout,
`logs/ncei_tools_2026-12-01/README.md`), instead of today's land tiers? Water, channels and the back-bay floor
stay as they are. This is the comparison the user asked for before deciding. **No bed was changed**; nothing in
`data/`, `nj_sfincs/`, `scripts/`, `docs/`, `hpc/` or `experiments/` was touched; no SLURM job.

## The short answer

**Swap with conditions — and expect it to change little.** Over 4 sample tiles (≈ 1,240 km² of land compared)
the pre-Sandy land and today's land agree to a median of 0–4 cm once the geoid is accounted for, with a typical
spread (NMAD) of 6–12 cm. Most of the land that would be swapped is either **the same survey already** (CUDEM on
the Ocean / Atlantic mainland *is* the April 2010 lidar: 28 % of pixels within 1 cm, NMAD 5.6 cm) or ground that
Sandy did not move. The places where the swap does something real are few and small:

* **Development between the two flights** (NE NJ: 6.7 % of land differs by > 0.5 m; clusters are warehouse pads,
  tank farms, landfills, new plants). Two power sites in NE NJ stand 0.6–0.8 m higher in today's bed than in 2007:
  **Kearny Substation** (2.2 → 3.1 m) and **Newark Energy Center** (substation 3.1 → 3.7 m; the plant was built
  around 2013–15). Whether that ground was raised before or after October 2012 needs an imagery check, not a rule.
* **The barrier islands' bay side and the back-bay marsh**, where today's land is NGS 2014 post-Sandy lidar. At
  Mantoloking the difference on that land is small (median −3 cm); the breach itself is NOT in today's 2012 bed —
  the beach/dune there is the 2010 NCMP tier, and the CUDEM behind it is the 2014 repaired barrier, so both surfaces
  show an intact barrier (figure 4).

Conditions (details in "How it would enter the recipe"):

1. a tier **below** the NCMP 2010 beach/dune tier, CoNED and every channel tier, **above** CUDEM / NJ 10 ft;
2. only where **both** surfaces are ≥ MHHW and outside NHD-mapped water (the marsh-edge disagreement is real: on the
   Cape May tile 20 km² is above MHHW today but below it in 2008);
3. a per-project **geoid shift** (+2.5 cm NE NJ 2007, ≈ 0 for Ocean 2010, +1.3 to +3.5 cm Cape May 2008);
4. **hard seams, no feathering** (the median offset is a few cm; feathering would invent a surface no survey saw);
5. the NE NJ 2007 tile is the one judgment call: it is 5.8 years *before* Sandy while today's NE NJ land (inferred
   Nov 2013 – Jun 2014) is 1–1.7 years *after*. Sandy barely moved urban ground, so "pre-Sandy" there mostly means
   "older". Swapping NE NJ is defensible for a one-rule recipe ("land: the last lidar before the storm"), but it
   removes 2007–12 development too. Recommended: swap, and list the named > 0.25 m power-site changes as exceptions
   to check on historical imagery.

## What was compared

| sample area (tile, 0.25° × 0.25°) | pre-Sandy product (flown) | today's 2012-bed land there |
|---|---|---|
| **NE NJ waterfront** `n40x75_w074x25`: Newark, Port Newark / Elizabeth, Bayonne, Jersey City, Linden, Carteret | `nj_northeast_2007` = 2006–07 NGA Metro NJ (5 Dec 2006 – 10 Feb 2007) | CUDEM 2015v1 (land inferred Nov 2013 – Jun 2014) 99.95 %, CoNED 0.05 % |
| **Ocean Co. north** `n40x25_w074x25`: Mantoloking, Bay Head, Brick, Pt Pleasant, Lakewood, Howell | `nj_3coastalcounties_2011` = 2010 USGS/FEMA ARRA (1–10 Apr 2010) | CUDEM 2018v2 97.4 %, NCMP 2010 2.6 % |
| **Ocean Co. south** `n40x00_w074x25`: Seaside, Toms River, Island Beach, Barnegat Bay west shore | same | CUDEM 2018v2 / NCMP 2010 |
| **Cape May bay shore** `n39x25_w075x00`: Villas, Reeds Beach, Cape May Court House, Wildwood back side | `nj_south_2008` = 2008 USGS/NJDEP statewide lidar, Cape May Co. (Apr 2008) | CUDEM 2018v2 98.5 %, NCMP 2010 1.5 % |

Two more tiles (Meadowlands `n41x00_w074x25`, Fortescue / Port Norris `n39x50_w075x25`) were dropped: the node's
download rate was ~0.3 MB/s and they were 210 MB each. Total downloaded: 498 MB of zips (deleted afterwards).

**"Today's 2012-bed land"** = the base tiers of `_subgrid_nj2_2012_final3` (`nj2w_bed2012_final`) in the recipe's
priority order, land tiers only: `usace_nj_2010_v3` (NCMP 2010) > `coned_sw_raritan` > `cudem_nj_v3` (the CUDEM
tile itself) > `nj_10ft_dem_v4` (zmin 0.001). The eHydro / riverbed tiers above them are channel beds and do not
reach land; the overlays (buildings +10 m, lower-only water rules, decks, …) would sit on top of either land source
the same way and were left out. **Only the SOURCE rasters were read** (no rotated subgrid tif): every layer was
warped with nearest-neighbour onto the CUDEM tile's own north-up 1/9″ grid (CUDEM and NED 1/9″ tiles share the
same 0.25° + 6 px layout, so the pre-Sandy tile is a pixel-for-pixel copy).

**"Land above high tide"** = the project's normally-dry rule (`nj_sfincs/normal_surface.py`, data in
`data/normal_surface_v4/`), applied to BOTH surfaces: not NHD-mapped water, no lake pool, ground ≥ VDatum MHHW
(≥ 0 m NAVD88 where MHHW is undefined, i.e. > 2 km inland). Δ = pre-Sandy − today (red = pre-Sandy higher).

## Datums

Both products are NAD83 geographic + NAVD88 metres. The tiles' own metadata says only "NAVD88" (vertical and
horizontal accuracy reports are "N/A" in all three projects' tile metadata), so the geoid is inferred from the
date: GEOID09 was released in 2009, so the 2006–07 and 2008 flights were very likely converted with GEOID03 and
the 2010 flight with GEOID09. Today's land (2013–14 lidar, NJ 10 ft 2014–19) is GEOID12A/B. Separations from the
NOAA grids (`geoid_offsets.py`, `geoid_offsets.csv`, PROJ CDN):

| site | GEOID03 → 12B (add) | GEOID09 → 12B (add) | 12B → 18 (add) |
|---|---|---|---|
| Newark / Elizabeth | +2.7 cm | +1.6 cm | −0.3 cm |
| Jersey City | +2.3 | +1.7 | −0.1 |
| Meadowlands | +2.8 | +1.7 | +0.1 |
| Seaside / Toms River | +0.9 | −0.0 | −0.3 |
| Mantoloking | +1.8 | +0.7 | −0.9 |
| Lakewood | +1.8 | −0.7 | −0.5 |
| Villas (Cape May bay side) | +3.5 | +1.3 | −1.5 |
| Fortescue / Port Norris | +2.2 | +1.3 | −0.4 |

**The data confirm it where they can.** NE NJ raw median Δ is −2.8 cm; adding the GEOID03 shift (+2.5 cm) brings it
to −0.3 cm. In the Ocean tiles CUDEM *is* the 2010 lidar on the mainland (Δ exactly 0 at the Lakewood power sites),
so no shift is visible there — consistent with GEOID09 ≈ GEOID12B (≤ 1 cm). Cape May is ambiguous: raw median
+0.2 cm, +3.7 cm after a GEOID03 shift, +1.5 cm after GEOID09 — both are well inside the 11 cm NMAD. The geoid term
is real but small (≤ 3.5 cm); apply it per project as the project reports state, and do not tune it to the data.

## Results

Δ = pre-Sandy − today on land above MHHW (both surfaces), m. Raw = as published; geoid-corrected = + the
per-project constant (column 1). `stats/*_stats.json` has p25 / p75 / mean and the in-building subset.

| area / subset | km² | median raw | median geoid-corr. | p5 | p95 | NMAD | abs Δ > 0.5 m |
|---|---|---|---|---|---|---|---|
| **NE NJ waterfront (Newark, Elizabeth, Bayonne, Jersey City, Linden)** (nj_northeast_2007, GEOID03 +2.5 cm) — all land > MHHW | 191.1 | -0.028 | -0.003 | -0.42 | +0.27 | 0.118 | 6.7 % |
| &nbsp;&nbsp;land < 5 m NAVD88 | 90.5 | -0.028 | -0.003 | -0.42 | +0.26 | 0.119 | 6.6 % |
| &nbsp;&nbsp;outside building footprints | 154.5 | -0.025 | +0.000 | -0.41 | +0.25 | 0.115 | 6.6 % |
| &nbsp;&nbsp;today's source = CoNED | 0.1 | +0.020 | +0.045 | -0.25 | +0.24 | 0.106 | 2.3 % |
| &nbsp;&nbsp;today's source = CUDEM | 191.0 | -0.028 | -0.003 | -0.42 | +0.27 | 0.118 | 6.7 % |
| **Ocean Co. north (Mantoloking, Brick, Pt Pleasant, Lakewood)** (nj_3coastalcounties_2011, GEOID09 +0.0 cm) — all land > MHHW | 487.2 | -0.002 | -0.002 | -0.17 | +0.13 | 0.058 | 1.1 % |
| &nbsp;&nbsp;land < 5 m NAVD88 | 72.2 | -0.044 | -0.044 | -0.22 | +0.13 | 0.073 | 1.8 % |
| &nbsp;&nbsp;outside building footprints | 453.7 | -0.002 | -0.002 | -0.16 | +0.13 | 0.057 | 1.0 % |
| &nbsp;&nbsp;today's source = NCMP2010 | 12.8 | -0.108 | -0.108 | -0.57 | +0.06 | 0.091 | 6.3 % |
| &nbsp;&nbsp;today's source = CUDEM | 474.4 | -0.001 | -0.001 | -0.15 | +0.14 | 0.056 | 0.9 % |
| **Ocean Co. (Seaside, Toms River, Island Beach)** (nj_3coastalcounties_2011, GEOID09 +0.0 cm) — all land > MHHW | 254.4 | -0.003 | -0.003 | -0.17 | +0.15 | 0.059 | 1.5 % |
| &nbsp;&nbsp;land < 5 m NAVD88 | 88.9 | -0.018 | -0.018 | -0.21 | +0.17 | 0.075 | 2.2 % |
| &nbsp;&nbsp;outside building footprints | 239.3 | -0.003 | -0.003 | -0.16 | +0.15 | 0.058 | 1.5 % |
| &nbsp;&nbsp;today's source = NCMP2010 | 13.4 | -0.088 | -0.088 | -0.89 | +0.23 | 0.146 | 10.6 % |
| &nbsp;&nbsp;today's source = CUDEM | 240.9 | -0.002 | -0.002 | -0.15 | +0.14 | 0.055 | 0.9 % |
| **Cape May bay shore (Villas, Reeds Beach, Cape May CH)** (nj_south_2008, GEOID03 +3.5 cm) — all land > MHHW | 307.5 | +0.002 | +0.037 | -0.18 | +0.27 | 0.110 | 1.7 % |
| &nbsp;&nbsp;land < 5 m NAVD88 | 204.7 | +0.002 | +0.037 | -0.18 | +0.27 | 0.110 | 1.5 % |
| &nbsp;&nbsp;outside building footprints | 302.0 | +0.003 | +0.038 | -0.17 | +0.27 | 0.109 | 1.7 % |
| &nbsp;&nbsp;today's source = NCMP2010 | 4.5 | -0.305 | -0.270 | -0.65 | +0.00 | 0.123 | 13.0 % |
| &nbsp;&nbsp;today's source = CUDEM | 303.0 | +0.003 | +0.038 | -0.16 | +0.27 | 0.108 | 1.6 % |

| tile | pre-Sandy nodata (tile) | land compared km² | land today only (pre < MHHW) km² | land pre only km² | flat share in mapped water: pre / CUDEM |
|---|---|---|---|---|---|
| n40x75_w074x25 | 64 % | 191.07 | 0.749 | 0.621 | 0.6661 / 0.0399 |
| n40x25_w074x25 | 11 % | 487.22 | 0.961 | 1.003 | 0.8292 / 0.0582 |
| n40x00_w074x25 | 32 % | 254.36 | 1.634 | 2.415 | 0.7915 / 0.0065 |
| n39x25_w075x00 | 28 % | 307.5 | 19.899 | 7.722 | 0.3 / 0.0003 |

**Read:** on Ocean County land the swap moves the median by ≤ 0.3 cm overall, and by −4.4 cm (north) / −1.8 cm
(south) on land below 5 m — the barrier bay side and marsh fringe, where today's land is the 2014 post-Sandy
lidar. In NE NJ the median is 0 after the geoid shift but the tails are 3× wider (p5 −0.42 m): five more
years of development between the flights. On the ocean beach (today's NCMP 2010 tier) the pre-Sandy flights
read 9–31 cm lower; that land is NOT part of the proposed swap.

Pixel shares that are **identical** (|Δ| < 1 cm): NE NJ 7 %, Ocean north 28 %, Ocean south 27 %, Cape May 13 % — the Ocean figure is
CUDEM carrying the same ARRA 2010 lidar on the mainland (`logs/modern_bed_2026-10-28/cudem_survey_dates.md` found
292 km² of it; this confirms it pixel by pixel).

### Hydro-flattening and nodata

* `nj_northeast_2007` and `nj_3coastalcounties_2011` are **hydro-flattened**: 67 % / 83 % of pixels inside NHD-mapped
  water are exactly flat (CUDEM: 4 % / 6 %). Newark Bay, the Arthur Kill and NY are **nodata** (the NE tile is 64 %
  nodata: Staten Island, the bays, Brooklyn). Creeks too small for the NHD mask appear in the pre-Sandy DEM as flat
  water surfaces above CUDEM's bathymetry (the red creeks in figures 2–3); they are excluded by the MHHW test.
* `nj_south_2008` is **NOT hydro-enforced**: its metadata says the gridded product "was rejected because of poor
  hydro enforcement" and was re-gridded from LAS "without hydro-enforcement", voids filled. Its water surfaces are
  interpolated (30 % flat in mapped water). It also shows **NE–SW striping** of ±0.1–0.2 m on the upland
  (figure 1d) — flight-line differences in one of the two products.
* Land never compared: wherever the pre-Sandy tile is nodata (outside NJ, open water) the swap would fall through
  to today's tiers.

### Where the large differences are, and why

| where | Δ | what it is |
|---|---|---|
| NE NJ: rectangular blocks, Kearny / South Kearny, Port Newark, Linden (Tremley Point), Bayonne | −1 to −7 m (pre lower) | **real change 2007→2014**: warehouse pads and new buildings (both products are bare earth, but a large flat roof misclassified as ground looks the same — one or the other kept it), a new raised cell or structure at Tremley Point (−7.4 m; tall blocks in today's surface), new plants (Newark Energy Center) |
| NE NJ: a few linear features (probably elevated roads / ramps / rail) | ±0.5–3 m | **bridges and overpasses** likely kept in one product and removed in the other (not checked one by one) — the C3 deck overlays still apply on top |
| NE NJ: river and creek banks (Passaic, Hackensack, Rahway, Elizabeth) | +1 to +3 m in the water, ±0.5 m at the bulkhead | **hydro-flattened water vs CUDEM bathymetry**; one-pixel bank shifts. Excluded by the land mask |
| Ocean north: Wall / Howell area (40.20–40.24 N, −74.11) | −4 to +10 m | compact blocks well inland, most likely pits / fill / construction (real change); far above any flood level, not checked on imagery |
| Ocean / Cape May: ocean beach and Island Beach dunes (NCMP 2010 tier) | median −0.11 / −0.09 m (Ocean N / S), −0.31 m (Cape May); p5 −0.57 … −0.89 m | **real seasonal / nourishment change** between the April 2010 / April 2008 flights and the Aug–Sep 2010 NCMP flight. The swap tier must stay BELOW NCMP so the 2010 beach and dune are kept |
| Cape May tile: upland near 39.23 N, −74.78 | −10 to +5 m | compact blocks inland, most likely sand-pit mining (real change); not checked on imagery |
| Cape May: diagonal stripes on the upland | ±0.1–0.2 m | **artefact** (flight-line striping) |
| Cape May marsh edge | 20 km² above MHHW today, below it in 2008 | **mixed**: marsh accretion / different lidar penetration into marsh grass; a marsh at MHHW flips class on ±10 cm |

**Mantoloking (figure 4).** Both surfaces show an intact barrier at the October 2012 breach (profile at 40.043 N). The
2012 bed's dune there is the NCMP 2010 tier (green strip in the profile) and the CUDEM land behind it is the 2014,
repaired barrier, so the bed already has the pre-storm barrier. On the barrier (40.00–40.07 N, east of the bay;
3.8 km²): Δ median −0.09 m overall, −0.03 m on the CUDEM part (bay side, streets), −0.12 m on the NCMP part
(p5 −0.89 m: the beach face). The swap would not change the breach story. The Route 528 bridge deck is in CUDEM but
not in the pre-Sandy tile (the existing deck overlay handles it either way).

**Lakewood / inland development (Ocean north).** Lakewood and Howell are in the tile. CUDEM there IS the 2010
lidar: Δ = 0.00 m at the Lakewood, NAEA Lakewood, NAEA Ocean Peaking, Leisure Village and Lakewood Cheddar sites.
Swapping changes nothing there. (Lakewood development after 2010 is not visible in either surface.)

### Power sites (data/power_infra, footprints touching the sample tiles)

50 plant / substation footprints were sampled (`*_power_sites.json` in the scratch work dir; listed here with
|Δ| ≥ 0.2 m; all other sites are within ±0.15 m):

| site | today (m) | pre-Sandy (m) | Δ (raw) | note |
|---|---|---|---|---|
| Kearny Substation (PSE&G) | 3.12 | 2.23 | **−0.82** | low-lying Hackensack site; raised or rebuilt between 2007 and 2014? check imagery |
| Newark Energy Center substation | 3.71 | 3.06 | **−0.61** | the plant was built around 2013–15: site works may predate or follow Sandy |
| Newark Energy Center plant | 3.76 | 3.35 | −0.25 | same |
| Jersey City DWP | 6.94 | 6.77 | −0.31 | |
| Linden Solar Farm | 2.21 | 2.01 | −0.21 | landfill cap |
| IOS-ERW9 solar | 7.62 | 8.01 | +0.24 | |
| Linden Hawk Rise solar, McCarter switching | 32 / 52 | | +0.35 / +0.40 | far above any flood level |
| Seaside Heights Power Plant | 1.19 | 0.99 | −0.19 | on the barrier; today's value is the NCMP 2010 tier, which the swap keeps |

Low-lying NE NJ sites that flooded in Sandy — Linden GS, Sewaren GS, Bayway, Essex, Marion, Kearny GS, Newport, South
Waterfront — agree to within −0.11 … +0.02 m.

## Vertical accuracy

| product | stated accuracy | where found |
|---|---|---|
| NED 1/9″ tiles (all three projects) | "N/A" in the tile metadata | tile `_meta.txt` |
| 2006–07 NGA Metro NJ | 18 cm RMSE (quoted by the 12-01 scout; not re-verified) | `logs/ncei_tools_2026-12-01/README.md` |
| 2010 USGS/FEMA ARRA, 2008 USGS/NJDEP | not found here (NOAA DAV pages refused or 404 from this node) | — |
| today: NGS 2014 topobathy, USGS CMGP 2014, NJ 10 ft (2014–19 QL2) | ~10 cm RMSEz class (QL2 spec) | not re-read today |

What the comparison measures directly is better than any stated number: between two independent surveys of the
same ground, NMAD 11–12 cm (NE NJ, Cape May), i.e. each is ~8 cm if they share the error equally. Older 2006–08
lidar is typically quoted at 15–18.5 cm RMSEz (pre-QL2 FEMA spec). **Ask for the project reports** (USGS
lidar project reports / NOAA DAV metadata for DAV 4868 and the 2008 NJ statewide collections) before the paper
quotes them.

## How it would enter the bed recipe (if the user confirms)

* **Catalog:** one VRT per project family (`nj_northeast_2007`, `nj_3coastalcounties_2011`, `nj_south_2008`, and the
  2006–08 county tiles), each with its geoid shift baked in (a +0.025 m / 0 / +0.035 m constant per project is within
  1 cm of the grid difference over a tile; or apply the GEOID grids).
* **Order:** a new base tier `presandy_land_ned19` between `coned_sw_raritan` and `cudem_nj_v3` (below NCMP 2010,
  CoNED and every eHydro / riverbed tier).
* **Mask:** only where both it and today's bed are ≥ MHHW and outside the NHD water mask (one-pixel buffer); NoData
  elsewhere so the tier falls through. Build the mask once as a raster and record its md5. This is rule B2/B3's
  "last lidar before the storm" applied to land: one sentence in BED_QUALITY §1, no exceptions table except the
  named imagery checks.
* **No feathering.** Hard seams at project / state edges (median offsets 0–4 cm).
* **Everything else unchanged:** buildings +10 m, water rules, decks (C3), weirs. A subgrid rebuild on the frozen
  mesh is needed (a bed change), and per CLAUDE.md, diff `z_volmax`, not `z_zmin`.
* **Expected effect on the hindcast:** small — the land that matters for Sandy (low ground near the water) is
  either the same survey, or within ±0.2 m (p5–p95) of it, outside a few named sites.

## Figures

1. `figs/map_n40x75_w074x25.png`, `figs/map_n40x25_w074x25.png`, `figs/map_n40x00_w074x25.png`,
   `figs/map_n39x25_w075x00.png` — pre-Sandy, today, Δ on land above MHHW, per tile.
2. `figs/zoom_kearny-newark-jersey_city_waterfront.png` — rectangular development blocks, hydro-flattened rivers.
3. `figs/zoom_linden-tremley_point.png` — a new fill / tank cell (−7 m), flattened creeks.
4. `figs/zoom_mantoloking.png` — the breach area and a cross-barrier profile with today's source strip.
5. `figs/hist_all.png` — distribution of Δ per area (log density).

## Files

* `compare_tile.py` — one tile: warp the tiers, build the land mask, stats, clusters, power sites, decimated arrays.
* `run_all.sh` — waits for each download, unzips, runs `compare_tile.py` with geoid shift 0 (raw).
* `summarize.py` — the results table (adds the per-project geoid constant).
* `plot_figures.py`, `zooms.json` — figures.
* `geoid_offsets.py`, `geoid_offsets.csv` — the geoid table.
* `stats/` — the per-tile `*_stats.json` and `*_power_sites.json` (copied from the scratch work dir).
* Run in the `/scratch/tpj8/envs/cudem` env (`source /scratch/tpj8/ncei_tools_scratch/env.sh`), ~1 min and ~4 GB per
  tile on hal0401. Downloads and work arrays were in `/scratch/tpj8/presandy_land_sample/` and were deleted.

**Not done (would need an allocation or more time):** the Meadowlands and Fortescue tiles; the county tiles
(Middlesex 2006, Somerset 2008, Mercer, Gloucester, Hunterdon); an imagery check of the named sites; the stated
accuracies from the project reports. A full-domain version is the same script over the ~40 NJ tiles (~10 GB of
zips at this node's ~0.3 MB/s is ~9 h of download — fetch from a node with a faster link, or ask the user to pull).

## Imagery checks (user, Google Earth, 2026-12-14)

- **Kearny Substation** (footprint = the NORTH switchyard, 40.7370–40.7387 N, −74.0996..−74.0974): June 2012 imagery shows
  the yard mid-rebuild (old racks coming down, new steel going up); 2026 a finished yard. The +0.8 m (today vs 2007)
  cannot be dated from above. Sandy's peak there (~3.6–3.8 m) floods it on either ground, and the Dec 2026 bed keeps
  today's ground anyway → **no exception: the plain swap rule applies**; note "rebuilt c. 2012, timing of any raise
  uncertain". (The yard by the river, a paved lot + helipad in 2012, is new since Sandy; not in this footprint.)
- **Newark Energy Center**: an open dirt plot in 2012 (plant built c. 2013–15) → **no exception**: the 2007 ground is
  the right 2012 ground.

## DECISION (user, 2026-12-14): swap, with conditions

The 2012 bed takes its land from the pre-Sandy USGS NED 1/9″ DEMs ("land = the last lidar before the storm"), on the five
conditions above: a tier below NCMP 2010, CoNED and every channel tier, above CUDEM / NJ 10 ft; only where both surfaces
are ≥ MHHW and outside NHD water; a per-project geoid shift; hard seams, no feathering; NE NJ 2007 swapped too. No named
exceptions (both imagery checks above → the plain rule). Enters the Model 3.0 2012 bed through the ONE merge script.
Still to do then: the full-domain tile pull (~40 NJ tiles, ~10 GB; a node with a faster link, or the user), the project
reports' stated accuracies.
