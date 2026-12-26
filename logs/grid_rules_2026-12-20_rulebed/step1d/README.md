# Step 1d: refinement rules + the real mesh probe (2026-12-19)

Goal 1: the Model 3.0 cell sizes come from rules on public data (Table S3 in `../SYNTHESIS.md`). The hand list of
named polygons in nj2/nj3 (bay_fringe, newark_meadowlands, ...) is replaced by these rules.

## Rules (`build_refinement_rules.py` → `out/refinement_rules.geojson`, 6,097 rows)

| level | size | family | rows | gate (bed, m) | source |
|---|---|---|---|---|---|
| 1 | 100 m | `r1_below_10m` (10 km tiles of the computed area) | 327 | −100 to +10 | merged bed |
| 2 | 50 m | `r2_below_3m` (same tiles) | 327 | −100 to +3 | merged bed |
| 2 | 50 m | `r2_nhd_rivers`: whole NHD StreamRiver / CanalDitch polygons that reach above +3 m | 426 | none | NHDPlus HR NHDArea |
| 3 | 25 m | `narrow_channels`: NHD channels < 50 m wide | 1,572 | −100 to +3 | NHDPlus HR (`rivers/`) |
| 3 | 25 m | `r3_built_low`: NLCD developed (2012 OR 2025, classes 21–24), **every state** | 3,013 | −1 to +5 | NLCD |
| 3 | 25 m | `r3_surf_dune`: within 6 km of the forced line | 46 | −8 to +3 | forced line |
| 4 | 12.5 m | `river_4` (A12): gauged inflow channels < 25 m wide, gauge to open water | 386 | none (bed ≥ −4.5 m at selection) | NHDPlus HR; Bieger 2015; physio divisions (`rivers/`) |

Pre-filters on `r3_built_low` keep hydromt's per-polygon cost down: 31,029 raw polygons became 3,013 after a 150 m
minimum filter on the bed (≤ +5 m), a closing merge and a < 4-pixel sliver drop. Each hydromt `refine_cells` call is
O(N), so the row count sets the build time.

## Emulator (`refine_emulator.py`, `loss_map.py`)

This script emulates hydromt's corner-gate rule on the 25 m bed, so many variants can be compared in minutes. Its
calibration on today's recipe: 4.51 M active cells, against 4.44 M in the real nj3 probe. Variants and results are
in `out/emulator.txt` and `out/loss_map_*.png`. Rejected variants:
- U (25 m within X m of open water): 7.8 M cells, because the distance counted the bay floor.
- S (shoreline band): lost 252 km² of the surf zone.

## Real mesh probe (job 65565860, hal0385, 2 h 02, 8.3 GB; `probe_rules.py`, `out/probe_rules.txt`)

The probe uses build_static's own call (`model.create_quadtree_frame`: 200 m, rotated, pad 1), gated on
`bed_nj2_coarse_25m`, on the step-1 computed area. A cell counts as active if its centre is inside the area.

| | faces | active | 200 m | 100 m | 50 m | 25 m | 12.5 m (active) |
|---|---|---|---|---|---|---|---|
| rule mesh | 6,716,589 | **6,217,292** | 160,493 | 205,561 | 2,058,250 | 3,637,468 | 155,520 |
| nj3 probe (65440725, hand recipe + A12) | 5,322,004 | 4,438,838 | 51,134 | 248,066 | 2,240,489 | 1,769,451 | 129,698 |

That is **+40 % active cells**, nearly all at 25 m. The smallest cell (12.5 m) is the same in both meshes, so the
time step should not shrink; runtime should grow roughly with the cell count.

**SnapWave cells:** 4,117,959 with the three wave lines (6,066 km²), 5,433,466 without (8,031 km²), **+32 %**.
nj2's wave grid was 3.39 M nodes. On the production engine SnapWave is about a third of the runtime, so dropping
the lines costs about 10 % of total runtime.

**Against today's mesh, inside both areas (11,052 km²):** the rule mesh is the same on 8,954 km², finer on
1,846 km² and coarser on 252 km². Of the coarser area:
- 129 km² was at 25 m in today's mesh. The emulator splits this among bay_fringe (~34), surf_dune edges (~35),
  newark_meadowlands (~26), the Cape May canal (~13), Cape May inlets (~9), the Arthur Kill cut (~6),
  Shrewsbury / Navesink (~5) and narrow channels (~5).
- 87 km² was at 100 m and goes to 200 m: upland above +10 m.

By HU8 the largest coarser areas are Sandy Hook–Staten Island (52 km²), Great Egg (35), Cohansey–Maurice (34),
Hackensack–Passaic (28) and Mullica–Toms (26). Per basin: `out/probe_rules_by_hu8.csv`.

## Decisions (user 12-19)

- The built-up rule applies in **every state** (no state clause). It covers the Staten Island shore, where
  FINDINGS §41 found that coarse cells cause spurious wave setup.
- The SnapWave lines are **DROPPED**. The SnapWave area is now all ocean-connected water below 0 m plus 1 km
  (`../step1/out_c/snapwave_area_nj3.geojson`, 8,031 km²), and `step1c_tables.py` no longer draws the lines.
- The 25 m losses above are left for the step-4 acceptance test (rule mesh + 2012 bed vs `nj2w_bed2012_final`) to
  judge. No new rule is added to patch them.

## Files

`build_refinement_rules.py`, `refine_emulator.py`, `loss_map.py`, `probe_rules.py` (+ `probe_rules.slurm`,
`probe_expected.md5`), `rivers/` (narrow channels and A12; see its README). Outputs are in `out/`.
`out/probe_rules.npz` holds face x, y, level, active and both SnapWave masks.

## Re-probe after the Fable review fixes (job 65573107, hal0392, 2 h 09; `out/probe_rules_65573107.txt`)

Changes against the first probe: the frame covers computed area + the offshore wave band (`../step1/wave_band_nj3.py`,
8,966 km2); the gate bed is the per-pixel lower of the two current final beds (Table S3), not v4's coarse bed;
refinement rebuilt on the 15,843 km2 area (6,191 rows); no SnapWave lines.

| | faces | active | 200 m | 100 m | 50 m | 25 m | 12.5 m (active) |
|---|---|---|---|---|---|---|---|
| rule mesh (re-probe) | 7,213,802 | **6,486,349** | 151,451 | 204,641 | 2,122,918 | 3,851,414 | 155,925 |
| nj3 probe (hand recipe + A12) | 5,322,004 | 4,438,838 | 51,134 | 248,066 | 2,240,489 | 1,769,451 | 129,698 |

- **SnapWave cells 5,819,520:** 5,586,082 on computed-area water + 1 km and 233,438 in the offshore band, nearly
  all of those at 200 m. nj2's wave grid had 3,386 k nodes, so this is +72 %.
- **Inside both areas (11,100 km2):** the rule mesh is coarser on 206 km2, 143 of them at today's 25 m, and finer on
  2,247 km2.
- **Why the active count rose from the first probe's 6.22 M:** the lower-bed gate puts more cells into the 25 m bands.
- **The area has changed since:** it was rebuilt with the 65-gauge rule and the bed-divide clause (15,569 km2, about
  −270 km2), so these counts run high by about 2 %. The final probe comes after step 2, on the real beds.

**After the re-probe (12-19 late):** area rebuilt with the gauge rule, the bed divide and without the canal clause
(15,745 km2); refinement rebuilt: **6,179 rows** (r1/r2 tiles 319 each, NHD rivers 439, narrow channels 1,582,
built-up 3,074, surf 47, 12.5 m 399). The rules table at the top of this file shows the first build (6,097 rows).
