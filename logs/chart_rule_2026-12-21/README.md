# A better chart-depth rule for the 3.0 beds (2026-12-21)

**The rule (R3, chart tier), as the paper can state it:** *In mapped water with no survey, where the DEM stands more than
0.25 m above the shallow limit of the NOAA chart's depth area, the bed is the inverse-distance-squared mean of the (up to six) nearest
charted soundings within 1 km in the same depth area, never above that limit; where there is none, the middle of the
area's depth range, at most 2 m below the shallow limit.* Dredged areas without a sounding keep their one charted depth.

Before: the bed was the shallow limit itself (DRVAL1), which cost the Hackensack its surge
(`logs/nybays_3v2_2026-12-21/README.md`). Code: `bedrules.chart_depth`, `chart_acts`, `CHART_*`; `build_bed_rules.py` stage
`r3n` (new products `r3_enc_soundings.parquet`, `r3_enc_limit.tif`). A product folder without the limit raster composes as before.

## Scores against withheld surveys (bed − survey, median / RMSE in m, + = too shallow; points cluster, n is not independent)
Chart depth alone (`score_final.txt`, the production function; before the DEM test below):
| set | n | old | new |
|---|---|---|---|
| BlueTopo, survey above −6 m | 29,065 | +1.03 / 1.27 | +0.15 / 0.60 |
| BlueTopo, mapped rivers | 1,729 | +1.07 / 2.16 | +0.12 / 1.23 |
| eHydro, mapped rivers | 1,254 | +2.30 / 3.68 | +1.38 / 2.42 |
| eHydro, dredged areas (unchanged) | 2,054 | +1.82 / 3.46 | +1.82 / 3.46 |

DEM and chart combined (`combine.txt`, 700 tiles; T = the rule adopted):
| set | n | DEM alone | old | deeper of the two, new depth | **T** |
|---|---|---|---|---|---|
| mapped rivers | 1,768 | +0.04 / 2.85 | +0.03 / 1.32 | −0.06 / 1.09 | **−0.01 / 1.04** |
| .. DEM above the limit | 476 | +2.60 / 5.36 | +1.10 / 2.26 | +0.19 / 1.63 | **+0.19 / 1.63** |
| .. DEM inside the range | 1,292 | −0.04 / 0.71 | −0.04 / 0.71 | −0.11 / 0.81 | **−0.04 / 0.71** |
| BlueTopo > −6 m, DEM above the limit | 993 | +1.32 / 2.11 | +0.58 / 1.20 | +0.01 / 1.05 | **+0.01 / 1.05** |

⚠️ CUDEM was partly built from the same surveys, so "DEM alone" is flattered at these points.

## What was tried and dropped
- Range midpoint alone (first idea): wrong for wide ranges. Soundings + contours interpolated (TIN): the banks' contours
  flatten a narrow channel to the bank value (Hackensack stayed at −3.0 m) (`score2.txt`).
- No distance limit: a coarse chart's 0–18 m area carried 14 m bay soundings up the Mullica and Fresh Kills; found on the
  first test build. Soundings beat the midpoint to ~1 km in shallow areas; the limit costs some accuracy in deep water (RMSE
  1.37 → 1.66 m below −6 m; the old rule had 5.64) (`distance.txt`, `limit.txt`).
- "Deeper of DEM and chart" with an unbiased chart depth: lowered 693 km², ~250 km² of it shallow water by ~0.7 m vs 2.x.
- Testing the DEM on the product's 10 m pixels: left a 0 m ridge along a DEM seam off Cape Henlopen; now on composed pixels.
- BlueTopo's own gap fill ("NBS Generalization"): only 11 points to judge it on; not used.

## Test build, 2012 (job 65702609; `products/2012_chart`, the live `products/2012` untouched)
233 km² change by > 5 cm: 228 deeper, 5 shallower; median −0.90 m (`test_build_65702609.out`, `rivers_built.txt`, `shallower.txt`).
| flow area below 0 m, share of the 2.x bed | old | new |
|---|---|---|
| Hackensack 40.785–.92 (tightest tenth of sections, m²; 2.x 239) | 87 % (193) | 95 % (245) |
| Passaic 40.77–.86 (2.x 327) | 57 % (174) | 86 % (280) |
| Maurice / Cohansey / Schuylkill (whole boxes) | 76 / 74 / 81 % | 95 / 83 / 124 % |

The 2.x bed is a comparison, not the truth (its Hackensack is the 1915 survey H03725 + hand paints). Bays: 127 km² of
shallow water is now ~1.0 m deeper than 2.x; the withheld surveys support it (row "DEM above the limit"), no run does yet.

> **Superseded in part (later 12-21, `logs/bed_leftovers_2026-12-21/README.md`):** the DEM test got a 0.25 m tolerance and `2012_chart` was
> rebuilt; the scores and km² above are without it. The left-overs below were settled there.

## Not done
- No SFINCS run, no subgrid tables, no 2026 products with this rule. Whether the Hackensack surge comes back is untested.
- Left over: mid-Hackensack median still −2.3 vs −5.3 m (`r3_dem_lower`, R5 and chart about a quarter each); the Cohansey
  (no soundings on the chart); dredged areas ~1.8 m too shallow vs eHydro.
- `r1_base`: 3DEP reads a flat 0.0 m over open sea and outranks GMRT (−15 m) where CUDEM ends: the 5.4 km² block off Cape
  May (38.741, −74.735), where there is no chart either (`zero_patch.txt`). Needs its own fix; whether it is active is unchecked.

Order: `score_rules.py` → `score2.py`, `fallback.py`, `distance.py` → `test_build.slurm` → `limit.py`, `score_final.py`,
`combine.py` → `rivers_built.py`, `shallower.py` (via `onframe.py`). Caches: `/scratch/tpj8/chart_rule_2026-12-21/` (deleted 12-22 with products `2012_chart`; re-run to rebuild).
