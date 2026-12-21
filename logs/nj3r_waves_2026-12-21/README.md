# Model 3.0 waves-on Sandy premier + its rain-off twin (2026-12-21)

**DECISION (user 12-21): waves-on premier + rain-off twin now, on miche-2** (picker: "Now, on miche-2"), after
"MOTF is read against RAIN-OFF runs" (user 12-21; the rain-on FAR 0.116 vs 0.070 was not an extent verdict,
`logs/fa_nj3r_2026-12-21/`).

## What

Two arms on `nj3r_bed2012b` (rule mesh + the C-T 2012 bed, `21824ed1f864d087`), registered in
`nj_sfincs/experiments.py` next to run 2's:

| arm | = |
|---|---|
| `p4-premier+river-iv+struct-registry2012` | run 2 (`p4-nowaves+river-iv+struct-registry2012`) with SnapWave on |
| `p4-premier+rain-off+river-iv+struct-registry2012` | the premier with rain off (netampr + infiltration keys stripped), rivers on |

Wave settings = the 2.1.0 premier's (`nj2w_bed2012_final/p4-premier+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright`):
CORA point forcing (`data/waves_v4/cora_waves_v4.nc`), wind growth, IG + wavemaker, 5° bins over 360°, `dtwave`
3600, niter 200, fw 0.01, α 1, γ 0.78 — plus the **12-18 3.0 setup (FINDINGS §64)**:

- **SnapWave area by rule** (`snapwave_domain = "rule"`: `Domain.snapwave_band` + the ocean-connected footprint
  `snapwave_area_nj3r.geojson`, stepped edge from `steps_from_band`). No hand mask patch: the 2.x apex-hole
  closure (`logs/snapwave_tests_2026-12-14/close_apex_hole.py`) is NOT applied; the rule area is the closure.
  Staged: 5,824,897 SnapWave-active cells (step 1d's probe said ~5.43 M), band 211,373, boundary 1,936 cells at
  −12.0 … −60.7 m (71 edge cells shallower than −12 m left unforced), 872,013 SFINCS faces outside the wave
  footprint (inland catchments), **62 CORA support points** (69 asked; the stepped-line sampler returns 62 on
  this edge), source nodes 0.17–2.8 km away, peak Hs 7.5–10.6 m.
- **Flux form** `snapwave_nj_fluxform = 1`, **cold start** (no `snapwave_nj_warmstart` key),
  **`snapwave_gammax = 2` written explicitly** — the engine's own default is also 2.0
  (`src-miche/source/src/sfincs_snapwave.f90:662`), so this is the tested setup, made visible in the inp.
  The keys come from two new `WaveConfig` fields (`snapwave_nj_fluxform`, `snapwave_gammax`, `repr=False`,
  written by `model.engine_wave_keys` only when set: every older arm's inp is unchanged;
  `tests/test_wave_engine_keys.py`).
- **Wavemaker = the 2.x rule rebuilt on the 2012b bed:** `scripts/build_wavemaker_line.py --dep
  experiments/nj3r/_subgrid_nj3r_2012b/subgrid/dep_subgrid_lev0.tif --mesh experiments/nj3r_bed2012b/_template_sealed/sfincs.nc
  --window 495000 4285000 605000 4492000 --contour-stride 2 --float32-weights --snap-seaward-of-beach` (nj2's
  arguments) → `data/nj3r_design/wavemaker/nj3r_wavemaker_2012b_5m_mhw_snapbeach.geojson`: 8 pieces, 157.2 km
  (nj2's 2012 line: 8 pieces, 157.6 km), 0 refinement-boundary flags, the same seven gaps; log `out/wavemaker_2012b.log`.

Engine: **`…/v2.3.3-winddir-igk-igseed-wmseed-swomp-2-miche-2-gf11/bin/sfincs`** (explicit `SFINCS_BIN`; the job
refuses any other). NOT `hpc/production_engine.txt` (that build ignores the two nj keys).

## Pre-flight (12-21, holder 65679970)

- Staged both (`stage.py`, 3 min, 13 G): inps differ from run 2's ONLY by the wave keys; the twin lacks
  `netamprfile` and the infiltration keys; weir byte-identical to run 2's.
- **Smoke** (3 h window, `scripts/engine_gate.py make … --hours 3`, gate dir
  `/scratch/tpj8/engine_gate/nj3r_waves_smoke_2026-12-21/premier`, miche-2, 32 threads, hal0355): exit 0 after
  1,298 s; the log shows `nj-miche-2 … warmstart= 0 … fluxform= 1`, the wavefront sweep, 8 wavemaker polylines /
  **7,990 wavemaker u/v** (nj2: 7,937), 5,368 weir u/v; 4 SnapWave calls 82–125 s (44 % of the time); RSS 48 G.
  At hour 3: hm0 ≤ 3.5 m, hm0ig ≤ 1.1 m; zs NaN on dry faces only (max 72.8 m = the upland river, as 12-20).
  `out/smoke_read.txt`.
- **Dead SnapWave edges** (`dead_edges.py` on the smoke map): SnapWave-active 5,824,634 (5,822,698 interior +
  1,936 boundary); **25 holes in the flow domain** (a wave face next to flow-active water without waves; nj2:
  486, 114 after the hand apex closure) — the rule area closes the Sandy Hook–Rockaway entrance by itself. 226 wet
  edge faces deeper than 5 m all sit at forced water-level cuts, outside the flow domain: Rockaway Inlet (124,
  −6.2 m), the Hudson cut (88), the C&D canal (14). Not patched.
- **Pace estimate:** run 1 (waves off, 64 threads) took 4.6 h; at 32 threads + 73 SnapWave calls (storm calls
  cap at niter 200) ≈ 10–13 h each, side by side. Time limit 22 h.

## Order

`waves.slurm` (ONE job, 64 c / 200 G, requeue): stage (skipped when staged) → both solves side by side, 32 threads
each on the two CPU halves, through `hpc/sfincs_run.slurm` (restart + stitch; ⚠️ a RESUMED waves-on run is a
different run — the job flags it) → validate both (serial) → re-score the 2.1.0 premier's row on the fixed scorer
(`logs/nj3r_rescore_2026-12-21/rescore_row.py`) → paired HWM: premier vs 2.1.0, premier vs run 2 (the wave
effect), rain-off vs premier → tide-range flags → `hm0_spikes.py` → dead SnapWave edges → key table.

**Submitted 12-21 11:2x: job 65680919** (hal0331), both solves started fresh at 32 threads each.

Submit (fish):
```
md5sum (cat logs/nj3r_waves_2026-12-21/md5_files.txt) > logs/nj3r_waves_2026-12-21/expected.md5
env EXPECT_MD5=logs/nj3r_waves_2026-12-21/expected.md5 SFINCS_BIN=$HOME/nj_sandy_sfincs/sfincs-native/v2.3.3-winddir-igk-igseed-wmseed-swomp-2-miche-2-gf11/bin/sfincs sbatch --export=ALL logs/nj3r_waves_2026-12-21/waves.slurm
```

## What to read

- **Extent verdict = the rain-off pair's MOTF** (CSI / POD / FAR). ⚠️ 2.0's comparator is the PUBLISHED 2.1.0
  rain-off row (CSI 0.815, POD 0.841, FAR 0.036): its run dir was retired 12-20 (map gone,
  `experiments/nj2w_bed2012_final/_retired/MANIFEST.md`), so it cannot be re-scored or paired; it predates the
  north-up fix (on the waves-off twin that fix moved CSI 0.7787 → 0.7790) and was solved on the production engine,
  where its HWM RMSE 0.568 carries the Narrows hm0 23.5 m spike (h 47, FINDINGS §64 / STATUS 12-01).
- HWMs: `out/paired_premier_vs_p21.txt` (vs 2.1.0, by basin) and `out/paired_premier_vs_nowaves.txt` (the wave
  effect on 3.0). A waves-on Δ of a few cm in the bays is inside the noise (CLAUDE.md §5).
- Before any NY-bay read: `out/hm0_spikes.txt`.
- `out/dead_edges_premier.txt`: wet SnapWave edges with no wave boundary (on nj2 the apex hole was 377 of 486; the
  rule area should leave few — REPORT, the rule is not hand-patched).

## Result

(pending)
