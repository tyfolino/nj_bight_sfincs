# Full-storm (72 h) check of the candidate 3.0 SnapWave setup (2026-12-14)

Job 65264405 (`sw_full72`, hal0338, started ~16:15, ~5 h). The 18 h cuts end before the biggest spike events
(Delaware mouth h49–50; Narrows h47 in the rain-off twin), so `full72.slurm` re-runs BOTH 2.1.0 2012-bed premiers
(rain-on + rain-off twin) over the full window with the apex hole closed + flux form (miche-2,
`snapwave_nj_fluxform=1`), side by side at 32 threads each (taskset halves). Baseline = each production run itself.
Gate dirs `/scratch/tpj8/engine_gate/snapwave_full72_2026-12-14/{premier,rainoff}`; no restart files (a requeue
re-runs from scratch).

Reads in `out/`: `<run>_log_calls.txt`, `<run>_vs_base.txt`, `<run>_regions.txt` (`t72_regions.py`: hourly hm0 /
steep spikes / |fw| for Sandy Hook east, the Narrows, the Hook bay side, the Delaware mouth, Liston Pt, everywhere;
totals overall and h41–50), `<run>_dead_edges.txt`.

## Result (read 12-17)

Both solves exit 0 on hal0338 (not halk), never resumed (no restart files). Mask closure: wet dead edges 486 → 114
(apex box 377 → 5), 19,093 faces get waves.

**Spikes (`*_regions.txt`):** hm0 > 10 m face-hours 8,430 → 186 (rain-on), 991 → 280 (rain-off); peak hm0 19.8 →
12.9 m; the Sandy Hook-east cluster, the Narrows (17.6 / 23.5 m) and the Hook bay-side h 0 burst are gone; max |fw|
per hour falls from 10⁴–10⁵ to ≤ 1.8 k (domain p99.9 ~120–180). NOT gone: steep face-hours overall 172 k → 143 k
(rain-on), 179 k → 216 k (rain-off), all of the rise in h 42–47 in OPEN DELAWARE BAY (−75.5…−74.9, 38.9…39.4;
4–15 m deep): hm0 ~3–3.6 m at tp 2–3 s, hm0/depth 0.4 — a wind sea with too short a PERIOD (REPORT §4–5), not the
pump; force there median 8–18, max ≤ 1.8 k. ~Half the calls still cap.

**Scores (premier; `approx_gauges.py`, `approx_hwm.py` — scored premier error + this run's Δ; each reproduces the 4
scored null copies: gauges RMSE to 3 decimals, HWM per-mark p90 ≤ 4 mm):**
- Gauges (44 peak keys): RMSE 0.191 → **0.193**; nulls 0.190–0.196. Inside the noise. Station peaks
  (`premier_his_vs_nullband.txt`): open coast + NY inside the null band; Delaware moves beyond it by 0–0.16 m.
- HWMs (163, p26 median-50 m): RMSE 0.317 → **0.312**, bias −0.048 → −0.045; nulls 0.316–0.320. Better: 6398 Breezy
  −0.744 → −0.329, 6397 −0.176 → −0.034, 6260 SI shore −0.127 → +0.028, 6140 Highlands +0.377 → +0.222, 6075 Delaware
  shore +0.187 → −0.012. Worse ~0.06: 6561, 6564 (Delaware River), 6124 (south coast).
- **Start-up flood** (`premier_start_transient.txt`): faces whose storm peak is set in h 0–6: 1,010 (1,009 at
  Highlands, up to 2.6 m) → **1** (0.07 m). The force-ramp patch is not needed for this.
- **Rain-off twin (`twin_consistency.txt`):** the 2.1.0 rain-off production run's Battery peak is 4.39 m (scored
  +0.95 m) from the h 47 Narrows spike; with the fix 3.39 m = the rain-on run's 3.39. Cape May: production rain-on
  1.84 m is the odd one out (fix 1.57, prod rain-off 1.60, fix rain-off 1.64), so its +0.04 m score was a spike-made
  bump, not something the fix broke.

**Read:** mask + flux form removes every spike that moves water and leaves the scores at or slightly better than
2.1.0. Open item: the short-period Delaware Bay wind sea at the peak (a period problem the fix does not touch).
