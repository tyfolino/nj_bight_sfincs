# A tighter SnapWave depth cap: `snapwave_gammax` 0.6 and 1.0 (2026-12-17)

Why: `logs/wave_sensors_2026-12-17/README.md` — at Sea Bright the model carries hm0 2.4–2.9 m at the seawall where
USGS measured Hs ~1.16 m (SIR 2016-5085), set by the `snapwave_gammax` 2.0 clip (Hrms ≤ 2 h, hm0 ≤ 2.83 h); ~1 % of
wave faces at the peak have hm0 > depth. User 12-17: test 0.6 (the old upstream default; hm0 ≤ ~0.85 h) and 1.0
(hm0 ≤ ~1.41 h). Input-only (no engine change).

`gammax.slurm` (ONE job): two 72 h 2012-bed premiers = 2.1.0 + apex-hole closure + flux form (miche-2) +
`snapwave_gammax` 0.6 / 1.0, side by side (32 threads each), in `/scratch/tpj8/engine_gate/snapwave_full72_2026-12-14/
premier_gx06` / `premier_gx10`. Per run: log_calls, compare + regions vs 2.1.0, station peaks vs the K = 4 nulls,
start-up census, `shore_census.py` (hm0/depth census + the Sea Bright faces), paired HWM vs 2.1.0 (`pair_read.py`),
p26 keys incl. gauges + MOTF (`score_p26_gate.py`). Pairs vs mask + flux are read AFTER `sw_score` (65419406) has
written that run's floodmap (no concurrent writers into one dir).

**12-17:** job **65427070** started 13:56 (hal0266) a minute BEFORE `gammax.slurm`'s scoring block was changed to
`score_run.sh` — it runs the SPOOLED original, whose scoring fails harmlessly (the floodmap bug,
`logs/snapwave_score_2026-12-17/README.md`); the on-disk script is the fixed version. Scoring of gx06, gx10 and the
warm run: **`score_all.slurm` = job 65427540** (afterany 65419406 + 65427070; md5 `score_all.md5`).

Reads in `out/`. **Result (12-18):** gammax 1.0 → HWM RMSE 0.373 (paired vs gammax 2 +0.061 [+0.008, +0.139]),
0.6 → 0.410 (+0.098 [+0.027, +0.186]); the loss is the open coast (ΔRMSE +0.22 / +0.32), gauges and CSI ~flat. Sea Bright
faces ≤ 34 m: hm0 1.15–1.42 m at 1.0 (matches USGS Hs ~1.16 m), 0.56–0.72 m at 0.6. **Kept gammax 2 (user 12-18)**;
table in `../snapwave_score_2026-12-17/README.md`, FINDINGS §64.
