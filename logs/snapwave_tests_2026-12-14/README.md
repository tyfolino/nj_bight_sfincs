# SnapWave fix tests: 7 x 18 h cuts (2026-12-14)

Job 65253154 (hal0336; the first try 65251696 died on the scratch quota, `logs/scratch_cleanup_2026-12-14/`).
`tests.slurm` cuts the 2.1.0 2012-bed RAIN-OFF premier to 18 h (`engine_gate.py make`) and runs, in order: mask
(apex hole closed by `close_apex_hole.py`, production engine), maskflux (+ `snapwave_nj_fluxform=1`, miche-2
engine), maskflux_warm, maskflux_force, tpini4, ig0 (3 h), crit 1e-9. Baselines = the 12-01 T3 dirs (prod / flux).
Gate dirs: `/scratch/tpj8/engine_gate/snapwave_tests_2026-12-14/`. Reads per run in `out/`.

First results (12-14):
- **mask** (production engine): Sandy Hook-east spikes 15–20 m → 1.8–2.9 m except h13 (8 m); steep face-hours
  30,721 → 16,021; capped calls remain. Necessary, not sufficient.
- **maskflux**: steep face-hours 30,721 → 895, hm0 > 10 m 45 → 0, max hm0 anywhere 20 → 6.7 m; ~half the calls
  still hit the 50-iteration cap; wall 58 min vs 41 (+42 %). → the candidate 3.0 setup, checked over the full storm
  in `logs/snapwave_full72_2026-12-14/`.
- The other five (read 12-17). 18 h rain-off cuts; vs production: steep face-hours 30,721, hm0 > 10 m 45, max hm0
  20 m, max |fw| 89 k. Tests 5–7 change ONE knob on the production setup (no mask closure).

  | cut | steep face-h | hm0 > 10 m | max hm0 | max \|fw\| | capped calls | wall | read |
  |---|---|---|---|---|---|---|---|
  | mask | 16,021 | 75 | 20.1 | 12.5 k | 8 / 19 | 54 min | half the spikes |
  | **maskflux** | **895** | **0** | **6.7** | **751** | 9 / 19 | 58 min | best |
  | maskflux_warm | 16,801 | 0 | 8.6 | 751 | 9 / 19 | 42 min | one bad hour (h 2: 15.6 k faces); no gain |
  | maskflux_force | 9,618 | 1,670 | 14.1 | 113 | 6 / 19 | 43 min | force ×7 lower, but an h 4 hm0 burst (8.8 k faces); not needed (see full72) |
  | tpini4 | 68,875 | 40 | 19.3 | 48 k | 5 / 19 | 38 min | worse ×2.2 — Tpini alone is not a fix |
  | ig0 (3 h) | h 0 still 15.3 m | | | 13 k | 1 / 4 | 8 min | the h 0 spike is NOT the lagged IG sink (theory 10 out) |
  | crit 1e-9 | 367,945 | 48,096 | 18.4 | 2.0 k | **19 / 19** | 69 min | far worse: the freeze holds the solve together (theory 3 out as a fix) |

  Spike counts are hour-to-hour events in a waves-on run (one 18 h cut = one draw): warm / force's single bad hours
  may be chance, but neither beats maskflux. `ig0_vs_prod.txt` crashed (3 h vs 18 h shapes); the regions file has h 0–3.
  → 3.0 candidate = mask + flux form, confirmed over the full storm in `logs/snapwave_full72_2026-12-14/README.md`.
