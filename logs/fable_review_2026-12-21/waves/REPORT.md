# Independent review: the Model 3.0 waves-on premier + rain-off twin setup (2026-12-21)

Scope: the two arms staged on `nj3r_bed2012b` (job 65680919, still solving). Read-only: staged inputs, logs, the
engine source, and scratch COPIES of the four small `sfincs_his.nc` files (first 15.5 h). No `sfincs_map.nc` read.

**Bottom line: nothing found that invalidates the two runs.** The staged inps implement the 12-18 lock, the twin
differs only in rain, the premier differs from run 2 only in waves, and the wave boundary and wavemaker are sound.
Four things will bias tomorrow's COMPARISONS if not stated (B1–B4), plus small housekeeping items (C).

## A. Invalidates the run
None.

## B. Biases a comparison

**B1. The wave area is much larger than 2.x's, so "3.0 premier vs 2.1.0" is not only mesh + bed.**
- Engine logs: 5,824,715 active SnapWave nodes (3.0) vs 3,386,040 (2.1.0 premier).
- 2.x's footprint polygons (`v3_area` + Delaware Bay below Liston Point) applied to the nj3r faces: 1,635,327 of
  5,613,524 wave-active flow faces lie OUTSIDE it; 290,227 of them are water (z < 0), about 520 km² (my sum of face
  areas). Largest tiles: C&D / upper Delaware Bay, the Delaware River to Trenton, the Upper Bay + Hudson, Newark
  Bay / Hackensack / Passaic, the Raritan.
- It shows in the run already (hour 15.5, his files): hm0 at Reedy Point 0.24, Delaware City 0.45, Marcus Hook 0.29,
  Philadelphia 0.20, Hoboken 0.17, Bergen Point 0.10 m; the 2.1.0 premier has 0.00 at all six.
- This is the user's 12-19 rule ("all ocean-connected water + 1 km"), not an error. But the 12-18 lock (flux form,
  cold, gammax 2) was scored only on 2.x's footprint, and CLAUDE.md §5 says waves-on runs carry 0.1–0.3 m of noise
  at the Narrows and Delaware Bay gauges.
- Action: in tomorrow's table, say "wave area 5.82 M vs 3.39 M nodes" beside the 2.1.0 column; read `hm0_spikes.txt`
  for the new reaches (rivers, Upper Bay) before any gauge delta there; split the premier-vs-run-2 wave effect into
  "inside / outside the 2.x wave area".

**B2. Five gauge points are noisy in EVERY 3.0 run, waves off included — a gauge read there is partly noise.**
- Std of the 10-min second difference of `point_zs` [m], 3.0 run 2 (waves off, first 40 h) vs the 2.1.0 premier (72 h):
  South Amboy 0.358 vs 0.028, Great Kills 0.141 vs 0.078, Burlington 0.136 vs 0.035, Christina-Wilmington 0.125 vs
  0.062, Battery 0.056 vs 0.025. Median over 55 stations: 0.010 vs 0.028 (3.0 is quieter elsewhere).
- South Amboy samples 30 min apart in run 2: 0.56, 0.90, −0.06, 0.11 m. The premier and its twin differ by up to
  0.68 m there within 15 h (before much rain): chaotic noise, not rain or waves.
- The obs faces differ from 2.x's: `point_zb` at the Battery −0.86 m (3.0) vs −4.39 m (2.x); this looks like the known
  "noisy cut-bank face" class (STATUS "Noisy water on cut banks"), now under a gauge. Not caused by the waves setup.
- Effect: peak-error keys read the top of a noisy series; paired gauge deltas between any two 3.0 arms at these
  five are noise.
- Action: flag the five in the gauge table; report gauge RMSE with and without them; consider reading them from
  `point_zsm` (smooth in the premier) or nudging the obs points to open water (the Absecon precedent) before the
  next runs. Not verified: whether the noise persists through the surge peak (run 2 was at 40 h when read).

**B3. The 2.1.0 published row is the wrong like-for-like for the WAVE SETUP.** It ran on the production engine
(no flux form, no mask closure; `engine.txt` `…swomp-2-gf11@dd78d82a`), and its HWM RMSE carries the Narrows spike
(the setup README says so). The same-setup comparator is the 12-17 mask + flux run on nj2w (p26: HWM 0.312 / gauges
0.217 / CSI 0.716, `logs/snapwave_score_2026-12-17/README.md`); its gate dir is gone, so it exists as numbers only
and cannot be paired. Action: print that p26 row beside the re-scored 2.1.0 row, and label the paired
premier-vs-2.1.0 result "mesh + bed + wave area + engine fix".

**B4. No noise floor exists yet on 3.0.** A waves-on Δ of a few cm in the bays is inside the noise (CLAUDE.md §5);
2.x had four rhoa null copies, 3.0 has none, and B2 adds its own noise. Action: read premier-vs-run-2 by basin
with the open coast first; treat bay deltas under ~0.1 m as unresolved until a null copy exists.

(Already known and stated in STATUS: the two domains score different land areas, ~7,900 vs ~4,400 km², and the 2.1.0
rain-off row is pre-fix and cannot be re-scored.)

## Answers to the six questions

**1. Do the staged inps implement the lock? Yes.**
- Premier inp vs the 2.1.0 premier's (sorted diff): only `+snapwave_nj_fluxform = 1`, `+snapwave_gammax = 2`,
  `−inifile` (the Overpeck pool; the dam is open in 3.0, first-runs README "Gaps"), `−manningfile` (ignored with a
  subgrid). Everything else is identical: `dtwave 3600`, `snapwave_niter 200`, `fw 0.01`, `gamma 0.78`,
  `dtheta 5`, `sector 360`, wind + IG on.
- Keys as the engine reads them: `sfincs_snapwave.f90:662` (`snapwave_gammax`, default 2.0), `:687`
  (`snapwave_nj_warmstart`, default 0), `:689` (`snapwave_nj_fluxform`).
- The running premier's log: `SnapWave nj-miche-2: miche= 0 hk_uncapped= 0 relax= 1.000 warmstart= 0
  force_applied= 0 fluxform= 1`. No warm-start key in either inp. gammax is not echoed by the engine; 2 is also its
  default, so there is no way for it to be wrong.
- The lock's "apex-hole mask closure" is replaced by the rule area (see 3).

**2. Twin = premier minus rain only; premier = run 2 plus waves only. Yes.**
- Premier vs twin inp: only `netamprfile`, `infiltration_file`, `infiltration_type`. Every other staged file is
  byte-identical (`cmp`): `sfincs.nc`, subgrid, weir, drn, obs, crs, water level, discharge, wind, pressure,
  `snapwave.b*`, `sfincs.wvm`.
- Premier vs run 2 inp: only the SnapWave keys, `dtwave`, `wvmfile`, `storefw`, `storewavdir`. `sfincs.nc`:
  every variable equal except `snapwave_mask` (z, mask, scs equal). Rain, CN, forcing, structures byte-identical.
- One caveat (cosmetic): run 2 solves on the production binary, the premier on miche-2. The miche patches touch
  only `sfincs_snapwave.f90` and three `snapwave/*.f90` files, so a waves-off solve should not differ.

**3. SnapWave mask: sane.**
- Staged mask: 5,822,961 active + 1,936 boundary. All 4,680 forced water-level faces have waves. Flow-active faces
  without waves: 872,013, of which only 57 lie below −1 m (52 in one Newark-area tile, none below −5 m).
- Holes (a flow-active face below −0.5 m without waves, touching the wave area): 4 by my test (the setup's looser
  test says 25). 2.x had 486. The Sandy Hook – Rockaway entrance is closed by the rule itself.
- The 226 deeper dead-edge faces sit where the model itself ends (Rockaway Inlet, Hudson cut, C&D canal). No wave
  energy enters from outside there, which is right for cuts facing Jamaica Bay, the upper Hudson and the canal.
  They do not need a patch; they are the places to look first in `hm0_spikes.txt` (2.x's Narrows spike sat at such
  an edge).
- Band (sea outside the flow domain): 211,373 faces, all below 0 m. Its unforced edges are the Long Island and
  Delaware beaches (1,307 faces, median −1.7 m). About 12 of the 71 "too shallow" unforced edge cells are in ~10 m
  of water on the south edge off Delaware; far from any mark.
- 139,160 wave-active faces stand above +10 m (the 1 km buffer): dry, cost only.

**4. Wave boundary: sound.**
- All 62 support points sit exactly on boundary cells, in 12–39 m of water (median 30 m), from 40.58 N off Long
  Island down the east edge and along the south edge to 38.72 N off Delaware. Every boundary cell is within 6.5 km
  of a support point (median 1.6 km). 62 rather than 69: the sampler drops duplicate snaps.
- Three points checked against `cora_waves_v4.nc` at their nodes: equal to 0.0005 m and 0.0° over all 97 hours, so
  time zero = tref (10-28 00:00), hourly to 11-01.
- Peak Hs 4.2–10.6 m at hours 44–51 (10-29 20:00 to 10-30 03:00 UTC), Tp 13–15.5 s, from 132–194°. Largest
  peak Hs / (depth + 2 m) is 0.39: no point asks for a breaking wave. 2.x's boundary peaked at 4.1–10.0 m.
- Rotation check (this frame is turned 39°; 2.x's 0.9°): at hour 15.5 the premier's open-coast waves match
  2.1.0's — Sea Bright beach 1.59 m from 98° vs 1.65 m from 95°; Atlantic City 2.23 / 135° vs 2.18 / 134°;
  Cape May 2.02 / 146° vs 2.04 / 148°. Wind reaches SnapWave as east / north components (`sfincs_snapwave.f90:436–444`).

**5. Wavemaker: the 2.x rule, correctly applied.**
- Same 8 pieces, all digitised south → north like nj2's; median distance to nj2's 2012 line 1–26 m per piece
  (max 257 m on piece 6). Every face under the line is 25 m (level 4), flow- and wave-active, bed −5.8 to −1.9 m
  (median −4.4 to −4.9), 93–460 m seaward of the nearest +0.6 m face. Built on the run's own subgrid (hard link).
- u/v count: a lattice-crossing estimate gives 7,971 vs the engine's 7,990 (+0.24 %); the same estimate on nj2
  gives 7,917 vs 7,934 (+0.21 %). Consistent; there is no exact engine-rule prediction for wavemakers.
- One thing new on this frame: the engine picks a code branch by the line's angle to the grid
  (`sfincs_wavemaker.f90:110–111`, rotation subtracted). 81 % of the line now takes the third-quadrant branch (where
  our `nj-igk-fix-1` lines are); on nj2 7 % did. Evidence it behaves: landward of the line at Sea Bright the 10-min
  zs variability is 0.344 (3.0) vs 0.354 (2.1.0) over the same 15 h, and 0.004 with waves off. One station only.
  Action: when the map is in, compare IG-band zs variance along the whole wavemaker with 2.1.0's.

**6. Fairness: B1–B4 above.** Also: both solves run on hal0331 (icelake), started fresh; a resume would make
either a different run (the job flags it).

## C. Cosmetic
- `waves.slurm` has two `#SBATCH -o` lines; the second wins, so the job's stdout is
  `logs/nj3r_bed2012b_2026-12-21/run2_65680919.out`, not `logs/nj3r_waves_2026-12-21/waves_65680919.out`. A watcher
  on the latter sees nothing. Fix the script after the job ends (it is md5-guarded) and note the path in the README.
- Run 2 (job 65679548) was still solving at 12:53 (40 h of 72); the waves job's pair step assumes it is finished
  and validated. It will be, by hours, but the README's "run 2" reference had no `engine.txt` yet.
- Wave-node counts differ slightly by source: staged mask 5,824,897; engine 5,824,715; smoke map 5,824,634.
- The flow Build-Revision line does not name miche-2; only the SnapWave log line and the binary path do.
- `tests/test_wave_engine_keys.py`: 3 tests pass.

## Not checked
The full-storm behaviour (spikes, capped iterations, peak-hour waves in the new river reaches), the scorer, and
whether the engine's wavemaker cell picks in the third-quadrant branch are right beyond the Sea Bright evidence.
