# River, lake and bridge rules: 2012 test beds and a calm-tide test (2026-12-22)

Step 3 of the plan the user approved 12-22 (issues B1–B3 in `docs/ISSUES_3.0.md`). **Job 65743696** (`test.slurm` → `steps.sh`, 48 cores, 6 h limit;
~3.5 h expected). Read `read_test.txt`.

## What is tested
Same mesh, forcing and engine as run 3 (`nj3r_bed2012c`, waves off), first 38 h. Run 3 is the reference and is not re-run. Two beds:
| bed | rivers | also in both |
|---|---|---|
| `river_slope` | every unsurveyed tidal channel slopes from its last measured depth to 1.2 m (section mean) below MLLW at the head of tide, rounded section | lakes: tidal only if the lidar pool is ≤ MHHW + 0.25 m; bridges: decks lowered to the FINAL channel |
| `river_width` | same, floor 1.2 / 1.5 / 1.7 / 2.6 m by channel width (< 100 / 200 / 400 / more m) | same |

## How the winner is picked (written before the run)
1. Tide range closest to observed at the gauges now below 0.8 (Greenwich, Christina Newport, Frederica, Sluice Creek, Waretown; Barnegat Light and
   Atlantic City are in that group too but are not river gauges, so expect no change).
2. No other gauge moves > 0.05 further from observed; none newly above 1.1.
3. The Cohansey crowd-sourced soundings (not used in 3.0) as an independent depth check.
4. A tie goes to the single 1.2 m floor. If neither beats run 3: flat rule stays, lake fix stays.

## Small-area check before the job (Cohansey, Union Lake)
- **A flaw found and fixed.** The rule took a DEM bed ≥ 0.5 m below MLLW as measured. On the Cohansey km 4–7 the DEM reads 0.51 m (the water
  surface) where soundings read medians of 4.5–9.4 m, and that cut the slope off at the mouth. Now a DEM bed counts as measured only where it is
  deeper than the assumed channel (`bedrules.r5_measured`), and unmeasured sections take the assumed channel wherever it is deeper.
- After the fix the Cohansey is 7.0 m deep mid-channel at km 6 and falls evenly to 2.2 m at km 36 (old rule: 0.5–1.2 m throughout).
- Union Lake holds its pool, +8.1 m.
- The table builder with the live 2012 products gives run 3's tables exactly on a 3 km box (4,494 faces, max difference 0).
- ⚠️ The first small builds rewrote `products/2012/vrt_r2/` (lidar index files) through a link. Checked: all 33 complete, the 32 with an untouched
  12-20 copy identical; no raster touched. `build.py` now refuses to write through a link.

Baseline (`read_test.py` on run 3): mean |ratio − 1| 0.341 at the 7 low gauges, 0.088 at the other 36; 280 km² of tidal water below 0.8 of the open range;
Cohansey bed 4.9 m too shallow (median, n 7,634).

## Not tested here
Sandy's peak, waves, the 2026 bed, the new mesh. Disk: `/scratch/tpj8/engine_gate/river_test_2026-12-22/` and `…/bed_rules_nj3r/products_river_2026-12-22/`.
