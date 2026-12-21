# North-up grid fix + re-score of the first nj3r Sandy run (2026-12-21)

## The bug
`validate.core._open_north_up` de-rotated the run's floodmap with `rio.reproject(crs)` and let
rioxarray choose the north-up grid. rioxarray takes a rotated raster's bounds as
`(c, f, c + a*W, f + e*H)`, dropping the rotation terms `b` / `d`, so the grid covered only the
frame's diagonal box:

| frame | rotation | what the north-up map lost |
|---|---|---|
| nj3r | 39.17 deg (320.833) | most of the domain: it kept 76.3–74.75 W; job 65636670 scored 2 of 251 marks, CSI 0.18 |
| nj2 / nj2w (Model 2.x) | 0.8 deg | 2,431 of 4.3 M active faces (upper Hackensack 40.93–40.95 N; 155 near 75.7 W); **0 marks** within 50 m of the cut edge |
| v1_monmouth (port fixture) | 0.73 deg | 2 marks + 5.4 km² of scored MOTF pixels |

A second, older defect sat behind it: `motf_metrics` CLIPPED an off-map MOTF pixel's index to
the map's edge pixel, so those pixels read edge values. On v1_monmouth this was nearly all of
the 3.6 km² "unsimulated, model wet" figure that `tests/test_motf_simulated_mask.py` pinned as
downscale bleed (FINDINGS §37's v1_monmouth bleed number should be re-checked against this).

## The fix
- `validate.core.north_up_grid`: the grid covers the raster's TRUE footprint (four corners),
  cut to the run's active faces + 5 km (`active_bounds`). Within 2 deg of north-up it is
  EXACTLY rioxarray's old lattice (GDAL's suggested pixel, ~|a|) extended by whole pixels, so
  old domains' pixels and values do not move (`test_open_north_up_keeps_rioxarray_lattice_and_values`);
  past 2 deg, the native pixel (3.125 m on nj3r: a 4.70 Gpx grid, nj2w's new grid 4.16 Gpx).
- `_open_north_up` reads only the source window a grid needs (through the affine).
- `plots.load_cached_floodmap` uses the same path (its `clip_box` + `reproject` had the bug).
- `motf_metrics`: a MOTF pixel off the model map is NOT scored; `motf_km2_off_map` reports it.
- Port gate re-baselined (`scripts/verify_port.py` `REBASELINED_NORTHUP`): CSI 0.680426 →
  0.680298, POD 0.791444 → 0.788060, FAR 0.170919 → 0.167364, HWM n 38 → 40, bias −0.3614 →
  −0.3789, RMSE 0.5689 → 0.5776. Gauge / phase keys untouched. Port VERIFIED; suite 805 tests.

## The re-score (job 65674094, `rescore.slurm`)
1a nj3r row → `rows/` (⚠️ scored BEFORE the off-map MOTF rule landed; not used), 1b nj3r
`metrics.csv` row (replaces the void 12-21 row), 2 nj2w twin row → `rows/` (published row left
alone), 3 `compare.py` → `compare.md` (nj3r from 1b), 4 `paired.txt` (paired HWM bootstrap,
nj3r − nj2w, by basin).

Known before reading: the nj3r 2012 bed has the Shark River inlet throat paved shut
(`logs/shark_river_2026-12-21/README.md`), so Shark River marks / gauges read that, not the model.
