# Independent review: north-up grid fix + MOTF off-map rule (2026-12-21)

Reviewer: Fable subagent, read-only. Code at HEAD `da14db0` (the change is in `8e20464`).
Evidence beside this file: `attribution_65684987.out` (MOTF), `attribution_hwm_65685025.out` (HWM),
both v1_monmouth, 8 GB, run by sbatch on hal0385 (reads only; nothing written to `experiments/`).
Synthetic tests were run from the session scratchpad (not kept). Unit tests: 11 run, OK, 2 skipped.

**Verdict: the fix is correct. I found no error in the new grid, the crop or the MOTF rule.**
What needs action is around it: published 2.x MOTF rows are on the old rule, one diagnostic key
changed meaning, and the "downscale bleed" numbers in the docs are mostly this bug.

## Findings, by severity

### A. Changes published numbers

**A1. Published 2.x MOTF rows are on the old rule; only the waves-off twin was re-scored.**
`experiments/nj2w_bed2012_final/metrics.csv` vs `logs/nj3r_rescore_2026-12-21/rows/nj2w…csv`,
same run (`p4-nowaves+river-iv+…+weir-seabright`), every differing key:

| key | published | fixed | Δ |
|---|---|---|---|
| motf_csi | 0.778678 | 0.778954 | +0.00028 |
| motf_pod | 0.827224 | 0.827368 | +0.00014 |
| motf_far | 0.070084 | 0.069873 | −0.00021 |
| motf_km2_fa_connected | 29.846 | 29.566 | −0.28 km² |
| motf_km2_unsim_modwet | 0.803 | 0.052 | −0.75 km² |
| motf_km2_unsimulated | 21938.5 | 20184.1 | −1754 km² |

All `p26_motf_*` keys move by the same size. Every HWM key is bit-identical (0 marks affected).
The 2.0 premier and its rain-off twin in that `metrics.csv` were NOT re-scored.
*Fix:* before the 3.0-vs-2.0 MOTF comparison, re-score those two rows with the fixed code into
`rows/` (as was done for the waves-off twin). The shift is small (3e-4 CSI) but it is the same
size as some arm deltas quoted to 4 dp.

**A2. `motf_km2_unsimulated` (and `_unsim_motfwet` / `_unsim_modwet`) changed meaning.**
`metrics.py:1139` puts `on_map` in `footprint`, and the map is now cut to active faces + 5 km, so
the key counts unsimulated MOTF ground *inside that box* only. It depends on `NORTH_UP_PAD_M`.
v1_monmouth: 30.92 → 10.40 km²; nj2w: 21938 → 20184 km². Not comparable with any pre-12-21 row
or across domains (nj3r 9247 vs nj2w 20184 in `compare.md` is two different boxes).
Unsimulated MOTF pixels off the map are now in no key (`motf_km2_off_map` counts simulated ones
only, `metrics.py:1180`). *Fix:* say so in the key's comment and FINDINGS §37, or add
`motf_km2_unsim_off_map`; do not quote the key across the 12-21 boundary.

**A3. The "downscale bleed" figures in the docs are almost all the edge-clip defect.**
Measured on v1_monmouth (native floodmap): `unsim_modwet` = 3.571 km² on the old grid with the
old clip, of which **0.0027 km²** is on the map; on the fixed grid 0.0027 km². nj2w: 0.80 → 0.05.
Still stated as fact: `CLAUDE.md:405-406` (3.68 km², 1.45 km outside the mask), `docs/FINDINGS.md:353,359`,
`validate/core.py:494-496`, `validate/metrics.py:1093-1094`, `scripts/verify_port.py:71-74`.
(Those were measured 08-20 on first-overview maps; I measured the native map.) `simulated_mask`
is still the right screen; the size of the bleed it removes is ~1000× smaller than documented.
Also the comment at `metrics.py:1121` says 3.9 km², the README 3.6; measured 3.57.

### B. Could change a number later

**B1. Three MOTF gathers still use the old rule** (`astype(int)` + clip, no `on_map`):
`plots.py:431-432`, `plots.py:551-552`, `gallery.py:1761-1762`. Today they agree with the row
because `motf_km2_off_map` is 0.000 on v1_monmouth, nj2w and nj3r (on v1 the on-map rule is a
no-op on the fixed grid: rows C and D of the attribution are identical). They diverge silently the
day a map does not cover the simulated area. *Fix:* one shared gather helper returning
`(dep_at, h_at, on_map)`, used by `motf_metrics`, `fa_decomposition` and these three.

**B2. Two non-scoring paths still build the rotation-blind grid** via rioxarray's
`_make_dst_affine`: `scripts/tide_assets.py:99-110` and `logs/mhhw_v2_2026-11-12/mhhw_maps.py:303-309`.
Fine at 0.8°; on nj3r they would lose most of the domain. *Fix:* call `core.north_up_grid`
before any nj3r MHHW / asset product.

### C. Cosmetic

- The < 2° branch is NOT exact for a rotated raster with `e < 0` (rioxarray takes a different
  resolution there: synthetic 0.8°, old pixel 3.125, new 3.12470). No such raster exists here
  (every hydromt raster checked has `e > 0`); the docstring's "EXACTLY" should say "for e > 0".
- HWM lookups truncate with `int()` not floor (`metrics.py:832`, `paired_hwm_bootstrap.py:191`,
  `gallery.py:1368`, `plots.py:255`): a mark < 1 px left of / above the map reads pixel 0.
  Unreachable with the 5 km pad.
- `active_bounds` infers 1-based indexing from `nanmin(fn) == 1` rather than the `start_index`
  attribute (same idiom as `simulated_mask`; the files have `start_index = 1`, no fill values).
- `plots.load_cached_floodmap(window=…)` raises `ValueError` when the window misses the raster;
  its docstring promises `(None, None)` for expected absences.
- `scripts/export_share_floodmap.py` has its own `north_up_grid` / `active_bounds` on a
  different lattice (absolute multiples of the pixel). Correct at any rotation; confusing name.
- `verify_port.py:250-253` pass message names two re-baselines; there are three.

## The seven questions

**1. Grid correct for any rotation? Yes.** `core.py:799-806` takes all four corners, then cuts to
bounds; `822-827` extends by whole pixels with a 1e-6 px tolerance. Synthetic rasters valued
`row*W+col`, compared pixel by pixel with a brute-force inverse-affine nearest lookup: 0
mismatches at −39.167°, +39.167°, 140°, 2.5°, with `e > 0` and `e < 0`, odd sizes, square and
2:1 pixels, bounds partly outside (a miss raises). All four corners covered every time.
At 39° a same-size nearest warp keeps 83.4% of source pixels and duplicates the rest: unbiased
in area, patchy for 1-pixel features; hmax and dep pick the same source pixel (checked identical).

**2. Old lattice reproduced below 2°? Yes, for the rasters this repo has.** Synthetic, `e > 0`,
rotations +0.737, −0.817, +0.925, +1.9, 0 and a 2:1 pixel: same pixel size to the last bit,
whole-pixel offset, 0 differing values on the old extent. Real data (v1_monmouth, 0.737°): old
origin at (170, 151) new pixels, **0 of 151.5 M overlapping pixels differ** in hmax and in dep.
Above 2°, anchoring on the raster origin with the native pixel is sound: arms on one mesh share
the anchor, so their maps are pixel-aligned whatever their bounds.

**3. Crop can drop or misplace pixels? No.** `_source_window` maps the four bounds corners
through the inverse affine (linear, so their pixel bbox covers the box), pads 2, clamps. The
shifted transform `full_t * translation(c0, r0)` is right for a rotated affine. Window reads
equal the whole-raster read on shared pixels in every synthetic case, and `match=` reads equal
the hmax window.

**4. `active_bounds`: right test, pad enough? Yes.** `msk > 0` is the same test
`simulated_mask` uses (boundary and outflow faces included). MOTF is only scored on simulated
pixels, which lie inside the box by construction; HWM windows need 50 m. On v1_monmouth the
nearest on-map mark is 346 m from the map edge and no in-region mark is off the map. 5 km is
generous; its cost is memory, and finding A2.

**5. `motf_metrics`: no double count, sign error or off-map sample.** Floor is correct for
negative offsets; `on_map` gates `footprint` and the p26 base; hits / misses / false alarms are
disjoint. A pixel inside the map box but outside the rotated footprint has NaN dep and fails
`dep_at > 0`. Excluding off-map pixels is the right rule; with the fixed grid it removes
nothing (off-map = 0 on all three domains), so it is now a tripwire: a nonzero
`motf_km2_off_map` means the bed raster does not cover the active faces.

**6. Coverage.** Through the fixed code: `evaluate` (HWM, MOTF, p26, `fa_decomp`),
`paired_hwm_bootstrap.py`, `stockdon_envelope.py`, `v4_first_results.py`,
`plots.load_cached_floodmap`, the gallery (it reads the north-up tif `evaluate` writes).
`build_site_v2.py`, `power_exposure.py`, `fiat_building_depth.py`, `site_animation_frames.py`
refuse a rotated input. Not through it: B1 (three MOTF gathers, old rule) and B2 (two
rotation-blind grids). No remaining `rio.reproject(crs)` default-grid or `reproject_match`
call on a floodmap or bed; `animate.py:255` and `build_cn_nj.py` reproject north-up data.

**7. Port-gate re-baseline: yes, the fix alone.** Rebuilt both grids from the same floodmap:

| case | CSI | POD | FAR | scored off-map |
|---|---|---|---|---|
| A old grid + old clip | 0.6804256557 | 0.7914435122 | 0.1709186258 | 5.449 km² |
| B old grid + on-map rule | 0.6865477876 | 0.7969775537 | 0.1679302787 | 0 |
| C new grid + old clip | 0.6802981492 | 0.7880604671 | 0.1673643947 | 0 |
| D new grid + on-map rule | 0.6802981492 | 0.7880604671 | 0.1673643947 | 0 |

A is the old pin, D the new pin, both to 10 digits, and D equals the repo's `motf_metrics`.
HWM: old grid 38 / −0.36144070903878456 / 0.5689095708261023, new grid 40 / −0.3788849445581436 /
0.5775881148736571, both pins exactly. The 38 shared marks have residual difference 0.0; the two
added are 6111 (−0.845 m) and 6112 (−0.576 m), both quality 1, both off the old map, ~300 m
inside the bed raster's west edge.

## Not checked
- nj3r and nj2w were not re-scored by me; their figures above come from the campaign's rows.
- The A3 doc figures on the first-overview maps they were originally measured on.
