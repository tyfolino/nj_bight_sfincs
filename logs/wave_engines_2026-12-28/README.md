# Wave engines over Sandy's peak on the final mesh, and the trimmed wave area (2026-12-28)
**User 12-28: "Both in one job"**: our 2.3.3 wave engine against the newer one, plus our engine with the wave area ended at the Delaware Bay mouth. Follows `logs/wave_storm_2026-12-23/` (no setting cured the false
waves) and `logs/engine_upstream_2026-12-21/` (the newer engine spiked more on nj2w, but without our flux fix).

Frozen `nj30`, 2012 bed, rain on, waves on. One 36 h spin-up on our engine writes one restart file; all six cuts start from it and run hours 36-66 (10-29 12:00 to 10-30 18:00): the upper Delaware peaks at hours 55-59, Reedy Point, Delaware City and Frederica near 64 (waves off).
| cut | engine | change |
|---|---|---|
| `ours` | v2.3.3 + our fixes (miche-2, the 3.0 wave engine so far) | none |
| `ours_null` | same | `rhoa` 1.2501: how much is noise |
| `ours_trim` | same | no waves in Delaware Bay and River (north-west of the straight line Cape May Point - Cape Henlopen) |
| `new` | upstream `2c4301b` (still the newest, checked 12-28) + our seeds + our parallel sweep | upstream's energy step (`snapwave_nj_fluxform = 0`) |
| `newflux` | same binary | our flux fix on (`= 1`) |
| `newflux_null` | same | + `rhoa` 1.2501 |
Same input file otherwise, `gammax` 2 and `niter` 200 included. Settings we never write take each engine's own default (long-wave breaking `gammaig` 0.2 ours, 0.7 newer; more in the 12-21 README §2), so `new` against
`ours` is engine + defaults, not the solver alone.

## Prepared
- **Flux fix on the newer engine:** `apply_flux.py` -> `nj-fluxform-1_on_2c4301b-seeds-swomp.patch`, build `up-2c4301b6-seeds-swomp-flux-1-gf11` (sha256 f97f56fd...). Toy (`toys.sh`, `out/toys.txt`): fix off = the parent build
  byte for byte, with and without wind; fix on = the same on 1 and 6 threads.
- **Wavemaker line rebuilt on nj30** (`data/nj30_design/wavemaker/`, same rule and arguments as nj3r): 7 pieces, 158.9 km (nj3r 8, 157.2). The old gap at 4439-4440 km north closed, so the two northern pieces are one.
- **Wave flags** (`stage.py`, `out/stage_mask.log`): the frozen mesh carries none; staging sets them from the wave area. 🔴 That area (`snapwave_area_nj30.geojson`) predates the 3 km shift at Cape Henlopen: 500 of the 599
  cells switched on there got no waves. Set by hand here; the area file was redrawn after the submit (next section). Gaps left: 34 cells (Rockaway Inlet, C&D canal, Arthur Kill), as on nj3r.
- The arm is NOT registered: staged in `/scratch/tpj8/engine_gate/wave_engines_2026-12-28/stage/`, because the running Sandy job guards `experiments.py`.

- **Reader checked** on the 12-22 / 12-23 cuts (`out/reader_selftest.txt`): it gives their known 1,686 and 7,142 cells above 11 m at hour 48, and 0.289 m for the waves-off run. Gauges whose record stops before the window are scored on
  the published crest where there is one; all 47 score.

## The wave area, redrawn (12-28, user: "redraw the wave area file at Cape Henlopen while we wait")
`wave_area.py` (`out/wave_area.txt`) re-runs the 3.0 rule (ocean-connected water of the computed area + 1 km) with the moved line and the new strip. Control: the old line and area give the old file to 0 m2.
Area 8,096 -> 8,103 km2, all at the cape. `flags_check.py` (`out/flags_check.txt`), the model's own flag step on the frozen mesh: 599 of 599 cape cells have waves, no hole left there, the 34 known gaps unchanged.
Against the hand-patched mesh of this test it differs in 259 cells, all dry ground near the cape (255 more, 4 fewer): the running cuts stand. Test suite: 830 OK, 10 skipped.
Wavemaker rebuild: `NJ_DOMAIN=nj30_bed2012 python scripts/build_wavemaker_line.py --dep experiments/nj30/_subgrid_nj30_2012/subgrid/dep_subgrid_lev0.tif --mesh experiments/nj30_bed2012/_template_sealed/sfincs.nc
--window 495000 4285000 605000 4492000 --contour-stride 2 --float32-weights --snap-seaward-of-beach --out data/nj30_design/wavemaker/nj30_wavemaker_2012_5m_mhw_snapbeach.geojson`.

## How it will be read (written before submitting)
"Delaware" = the bay, its mouth and the sea off Cape Henlopen (lon < -74.6, lat 38.6-39.6). In the older cuts every false wave of `ours` lay inside the capes' line, but a quarter of the worst cut's lay outside it, so the trim may not catch all.
1. **Clean** = no cell above 11 m in the Delaware in any hourly map of hours 38-66, and none elsewhere landward of the forced line; for `ours` and `newflux` also in the null twin. A clean cut with a dirty twin is luck, not a cure.
2. **Gauges:** peak error RMSE at the 47 protocol gauges by water body, against the waves-off run. Wanted: NJ coast + bays and NY harbor better than waves off, Delaware no worse. Differences smaller than cut-to-null do not count.
3. **Marks:** peak cell level within 100 m (not the published score): RMSE, and the four Monmouth marks 6121-6124 by name. Report only.
4. **Choice.** Among clean cuts the lowest all-gauge RMSE wins; inside the noise, the newer engine (the user's 12-18 line: 3.0 on upstream's latest with our fixes). If no full-area cut is clean, `ours_trim` is the fallback IF it is clean and Cape May,
   Lewes, Ship John, Bivalve and the coast are no worse than `ours_null`'s noise against waves off. If nothing is clean, say so; nothing is adopted.
5. Cost: seconds in the wave solver.
Limits: one storm window, resumed waves-on cuts (compare them with each other), the soil restarts dry at hour 36 in all six, one null per engine.

## Runs
- **Trial** (`out/smoke.txt`; one hour from the waves-off Sandy's hour-30 restart file, 32 threads each): `ours_trim` and `newflux` both finish and read the restart file; 5813 levee links as predicted; peak memory 33 and 58 GB.
  Two wave calls: 107 s with the trimmed area on our engine, 288 s with the full area on the newer one (area and engine both differ, so not a speed comparison).
- **Job 66011113**, submitted 12-28 12:02, limit 30 h. It has no mid-cut restart: a preemption repeats the cut it was in; finished cuts are kept.
