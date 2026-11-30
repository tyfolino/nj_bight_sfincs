# Scoring protocol frozen (decision D4, user 2026-11-30)

Agent E. The audit's simple protocol (`../paper_audit_fable_2026-11-30/a4_validation/REPORT.md` §C) frozen as id
lists in `data/validation_nj2/protocol_2026-11-30/` (README there = the rules) and implemented additively in
`nj_sfincs/validate/protocol.py` + `metrics.py` (keys `p26_hwm_*`, `p26_gauge_*`, `p26_motf_*`; existing keys
unchanged) and `snapwave_log.py` (`snapwave_conv_*` on every row). Tests: `tests/test_scoring_protocol.py`.

`freeze_protocol.py` builds the lists; `score_p26.py` / `table.py` score the three 2.0.1 runs without touching their
metrics.csv → `p26_table.csv`, `p26_*.json` (self-check: every HWM / lake / MOTF key reproduces; storm-tide sensor
keys differ on the two 11-24 rows only, from the 11-28 sensor-averaging change). 2.0.1 2012 premier: HWM RMSE 0.318
[0.198, 0.476] basin-block CI, bias −0.043, median |err| 0.105 (median, 50 m, n 163); gauges 0.225 / −0.083 (n 47);
MOTF normally-dry CSI 0.715 / POD 0.790 / FAR 0.117; SnapWave 21/73 calls capped, lowest 89.0 % (h 48).
Open (user): GROUND_CAP keep / drop (changes 1 mark, < 0.0001 m); lake lists for the final beds (inherited; re-freeze
only if `p26_hwm_lake_live_agrees` is False); bathtub MOTF row (specified, not built).
