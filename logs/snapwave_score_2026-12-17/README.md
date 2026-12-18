# Formal scoring of the 3.0 SnapWave candidate + a full-storm warm-start test (2026-12-17)

User 12-17, after the light read (`logs/snapwave_full72_2026-12-14/README.md` "Result"): **score formally before
locking**, and **test warm start over the full storm** (Deltares SFINCS #469 lists "warm start, convergence criteria"
as next steps; upstream Galibier keeps `ee` across calls; `logs/snapwave_spikes_2026-12-01/PHYSICS.md`). The 18 h
warm cut (`logs/snapwave_tests_2026-12-14/`) had one bad hour (h 2) but is one draw of a noisy waves-on run.

`score.slurm` (ONE job, 64 CPUs, 200 G):
- **A** make + solve `premier_warm` = the 2.1.0 2012-bed premier + apex-hole closure + flux form + warm start
  (miche-2 engine, `snapwave_nj_fluxform=1 snapwave_nj_warmstart=1`), 48 threads, in
  `/scratch/tpj8/engine_gate/snapwave_full72_2026-12-14/premier_warm`.
- **B** meanwhile (16 CPUs) score the 12-14 mask + flux 72 h premier (`…/snapwave_full72_2026-12-14/premier`):
  `pair_read.py` (= `scripts/paired_hwm_bootstrap.py`: p26 median-50 m, B 200 000, seed 20261007) vs 2.1.0, and the
  p26 keys incl. gauges + MOTF via `score_p26_gate.py` (= `logs/scoring_protocol_2026-11-30/score_p26.py` with the
  self-check skipped when there is no published row). The flood map is downscaled INTO the gate dir (ours, not
  `experiments/`).
- **C** the warm run's light reads (as `logs/snapwave_full72_2026-12-14/`, plus vs mask + flux and the start-up
  census `start_transient.py`), then the same scoring, paired vs 2.1.0 AND vs mask + flux.

Comparators already on disk: the 2.1.0 row and the 4 null copies' rows in `experiments/nj2w_bed2012_final/metrics.csv`,
their pair CSVs (`logs/snapwave_niter400_read_2026-12-14/pair_null*_marks.csv`,
`logs/paper_read_2026-12-01/pair_null2501_vs_v210_marks.csv`), `logs/scoring_protocol_2026-11-30/p26_bed2012_premier.json`.

**12-17 fix:** the job's scoring steps failed at once (`pair_read.py` stats `floodmap_hmax_lev3.tif` BEFORE anything
builds it; `score_p26_gate.py` refuses a missing cache) — nothing written. `score_run.sh` builds the floodmap first.
Mask + flux is scored with it INSIDE this job's allocation (`srun --overlap`, CPUs 48–63; `score_maskflux_srun.out`);
the warm run's scoring here will fail the same harmless way and is redone by `sw_scoreall` 65427540
(`logs/snapwave_gammax_2026-12-17/score_all.slurm`, afterany 65419406 + 65427070).

Reads in `out/`. Results below; **decision (user 12-18): 3.0 = mask + flux, COLD start, gammax 2** (FINDINGS §64).

## Result: mask + flux, formally scored (12-17 14:52, srun inside sw_score on hal0257)

p26 protocol, against the 2.1.0 premier and one rhoa null copy (null2501, from `logs/snapwave_niter400_read_2026-12-14/p26_rows.txt`):

| | mask+flux | v210 | null2501 |
|---|---|---|---|
| HWM RMSE (median, 50 m, n 163) | 0.312 | 0.317 | 0.316 |
| HWM bias | −0.046 | −0.048 | −0.044 |
| gauge RMSE (n 47) | 0.217 | 0.214 | 0.218 |
| MOTF CSI | 0.716 | 0.719 | 0.717 |

Paired HWM vs v210: ΔRMSE −0.005 m, 95% CI [−0.018, +0.003], P(better) 0.83. Gains come from NY bays
(ΔRMSE −0.027 [−0.076, −0.003], mostly brooklyn_breezy +0.14–0.19 m, the Narrows spike gone); the one
Delaware Bay shore mark drops 0.20 m. Every score sits inside the null spread → the fix costs no skill.

## Result: warm start + the gammax pair, scored (12-17 21:56, `sw_scoreall` 65427540 on hal0399)

All three solves exit cleanly on hal nodes (hal0257 / hal0266), never resumed. p26 protocol; paired ΔRMSE = run − mask+flux
(median, 50 m, n 163, B 200 000):

| | mask+flux | warm | gammax 1.0 | gammax 0.6 |
|---|---|---|---|---|
| HWM RMSE | 0.312 | 0.313 | 0.373 | 0.410 |
| HWM bias | −0.046 | −0.044 | −0.078 | −0.105 |
| gauge RMSE | 0.217 | 0.224 | 0.222 | 0.215 |
| MOTF CSI | 0.716 | 0.715 | 0.713 | 0.713 |
| SnapWave calls capped (of 73) | 34 | 41 | 38 | 34 |
| paired ΔRMSE vs mask+flux | — | +0.0013 [+0.0002, +0.0032] | +0.061 [+0.008, +0.139] | +0.098 [+0.027, +0.186] |
| open-coast ΔRMSE (n 23) | — | +0.000 | +0.221 | +0.317 |

Warm start = no gain (start-up census: 1 face, Highlands tile 0). Lower gammax lowers setup everywhere (every basin's bias
more negative). Read 12-18 (`../gammax_review_2026-12-18/REPORT.md`, FINDINGS §64 (c)–(f)): the ceiling binds at every
value; the gammax-1.0 loss is four marks (6121 runup-flagged, 62 %; three coastal lakes), +0.005 without them; the Sea
Bright "match" at 1.0 is the ceiling times the face depth. gammax 2 = a stated numerical safeguard.
