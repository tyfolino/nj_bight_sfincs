# Step 1: the computed area, inflows, forced line and wave band by rule (2026-12-19)

**Current state (12-19 late, after the Fable review + re-check):** run in this order —
`forced_line_nj3.py` → `flood_fill_domain.py dilate` (fill at the 6 Table S1 lines + the bed divide) →
`gauges_rule_nj3.py` (65 gauges) → `build_c_domain.py` (catchments; **15,745 km2**, 62 km2 with no bed yet) →
`step1c_tables.py` (inflows 65/65, Table S1, SnapWave area 8,066 km2) → `wave_band_nj3.py` (GMRT band 9,945 km2).
The sections below are the day's record in order; numbers in them are from the run they describe.

## Step 1a (first pass)

`flood_fill_domain.py [dilate|close]`: flood fill on the per-pixel minimum of the two current final beds (merged
subgrid rasters, 25 m, Resampling.min), from the forced line, below NACCS Sandy peak (NAVD88, nearest wet save
point) + 3 m, stopped at the Table S1 lines. (First pass: also at today's river-cut boxes and a hand NYC box; both
replaced 12-19 by rules.) Logs in `out/`, `out_close/`; map `out/rule_vs_ring.png`.

First-run bugs fixed: the level-0 raster holds only level-0 cells (Delaware Bay read as no data) -> merged
raster; MOTF reprojection dtype bug (20,000 km2 "wet") -> WarpedVRT, value 1.

| | today's ring | A: fill + 500 m | B: fill + 500 m + notches < ~5 km closed (09-25 rule) |
|---|---|---|---|
| area (land side of the forced line) | 11,254 km2 | 9,508 | 10,352 |
| in rule, not in ring | | 51 km2 (pieces <= 3.3 km2) | 63 km2 (<= 7.7 km2) |
| in ring, not in rule | | 1,797 km2 | 964 km2 |
| MOTF wet land outside (of 1,273 km2) | 0.24 km2 | 0.26 | 0.26 |
| HWMs inside (of 276) | 251 | 251 | 251 |

The 25 HWMs outside are Long Island / Rockaway (outside today's model too). MOTF misses are slivers on the Hudson
above the cut and NYC (<= 0.04 km2 each). What both rules drop is upland the sea cannot reach (Cape May County
interior 175-235 km2, Middletown-Holmdel 47-115 km2, ...): it matters only for RAIN runoff into the bays.

## Option C measured (`measure_c.py`, `out/measure_c.txt`, map `out/option_c_vs_b.png`)

HU12 watersheds (WBD, ~100 km2) routed by `tohuc`; 61 inflow gauges at their USGS positions.

| | area | added cells vs B | inflows that move up to their gauge |
|---|---|---|---|
| B | 10,352 km2 | — | 0 |
| C1: + every HU12 draining to the fill, below gauges and river cuts (A+ kept) | ~15,300–15,800 km2 | ~145–158 k (+2.7–3.0 %) | ~45–50 of 61 |
| C2: rivers up to their gauges | ~16,600–17,200 km2 | ~177–194 k (+3.3–3.6 %) | 51–59 |

Caveats: HU12 granularity (a build would use NHDPlus HR catchments); C is CLIPPED at today's bed frame on the
west (DE / MD / PA), so it is larger there; the 12.5 m band would extend upriver with the moved inflows (not
counted). Real cost of C = the bed: road embankments across upland streams act as dams under rain-on-grid unless
the streams are burned through (a new hydro-conditioning rule for both beds); more lakes / mill dams.

## Step 1b: option C built from NHDPlus HR (`build_c_domain.py`, `out_c/`)

NHDPlus HR Beta GDB, HU4 0203 + 0204 (staged 2023-12-20; zip md5 73ca1cf7… / 6849bc9d…), 389,301 catchments,
routed upstream with NHDPlusFlow from every catchment touching the fill. Routing stops at (a) the 61 gauges and
(b) the catchments crossing the neighbour-water lines (Hudson / Hell Gate / C&D forced cuts, Jamaica Bay, Cape
Henlopen): water from beyond a forced cut already enters through the NACCS level.

- **Gauge snap:** the nearest flowline within 500 m whose divergence-routed drainage area (DivDASqKm) matches the
  USGS area within 10 %, else 25 %, else the closest match. All 61: ratio 0.80–1.21, snap ≤ 193 m (p50 17 m).
  (TotDASqKm counts the D&R Canal as Delaware drainage: Millstone / Assunpink read ×25 / ×70.)
- **A gauge's basin** (cut out) climbs NHDPlusFlow but stops at minor-divergence flowlines (`Divergence = 2`).
- **Computed area 15,843 km2** (after the Fable review fixes, 12-19 evening: fill stopped only at the 6 Table S1
  lines, gauge cut on catchments only, canals not climbed, the 3.0 forced line; A 9,585); 317 km2 outside today's
  bed frame. Before the fixes: 15,920 km2 (and 15,608 before the Lewes fix).
  Base cells (100 m below +10 m, 200 m above) ~1.07 M vs A ~0.89 M. (Was 15,608 until the gauge-basin walk
  was seeded from gauges only: seeding it from the neighbour-line crossings cut out Lewes / the Broadkill, ~103 km2 of fill.)
- 56 of 61 gauges lie on a computed cell; the other five are 25–146 m off (dams / lake outlets).
- Bugs fixed on the way (12-19): gauges first snapped by position (7 bad: side catchments, the D&R Canal); then by
  best area match in a 500 m catchment window, which put Great Egg at Folsom on a reach starting 2.5 km downstream
  and Elizabeth below a confluence; the Hudson basin entered through the long estuary catchment at the cut until
  routing stopped at the neighbour lines; the gauge-basin walk climbed divergences (Oswego / Mullica into the West
  Branch Wading: 97 km2; Trenton / Millstone / Assunpink through the D&R Canal: 53 km2), cutting real ground out.

## Step 1c: tables, inflows, SnapWave area, forced line (`step1c_tables.py`, `out_c/`)

| output | what | result |
|---|---|---|
| `inflows_nj3.csv` | inflow = where the gauge's flowline, followed downstream from the gauge, first enters the area | 61/61; gauge → inflow p50 17 m, p90 78 m, max 193 m (Trenton) |
| `table_s1.csv` | where the model ends on water | 6 neighbour-water rows + 61 gauge rows |
| `snapwave_area_nj3.geojson` | ocean-connected water (min bed < 0 m) + 1 km (no wave lines since 12-19) | 8,066 km2 (after the review fixes); all ten probe points IN (Upper Bay, Newark Bay, Arthur Kill and the Delaware above Liston were OUT under the dropped lines, 6,066 km2) |
| `waterlevel_line_nj3.csv` | nj2's deposited line + NACCS sp_11325 between 5751 and 5754 | Barnegat ebb shoal: shallowest forced bed −4.8 → −11.3 m |
| `active_c.png` | the map (redrawn every run) | |

Wave lines end on ground above +2 m on both sides. The first Liston Point – Hope Creek line stopped in the marsh,
and the wave area leaked round it up the Delaware (7,342 km2). Carried to (−75.6088, 39.3814) – (−75.4767, 39.5241)
it holds. NACCS support rule for the 3.0 boundary-set builder: points within 2 km of a forced cell AND the two
nearest per forced arm (C&D: adds sp_10809, 2.9 km west of the cut).

## Review fixes (12-19 evening, `../review_step1/REPORT.md`)

- `forced_line_nj3.py` runs FIRST and writes the 3.0 line (sp_11325 with its own peak, 2.424 m); every script reads
  it through `nj3_domain()`.
- The fill stops only at the six Table S1 lines (the 14 inherited river-cut boxes are gone).
- The gauge cut removes catchments only: the fill + 500 m always stays (user 12-19).
- The catchment walk does not climb minor divergences or canals mapped as NHD CanalDitch areas (the D&R Canal thread:
  68 → 27 km2 in its corridor box, the rest is fill + margin; variants `CANAL=none|areas|all` measured 16,039 /
  15,843 / 15,762 km2; "areas" taken: "all" also cuts ~80 km2 of farm-ditch drainage).
- `wave_band_nj3.py`: the offshore band the frame must include (8,966 km2; 63 of today's 69 boundary points, the
  other 6 deeper than −35 m or isolated).
