# alpha (CFL factor) test on nj3r (2026-12-21)

**Why:** run 1 averaged a 0.64 s time step (4.6 h on 64 threads, waves off). SFINCS uses one step
for the whole mesh; it is set by ~21,000 small cells in deep water (12.5 m cells ~13 m deep: CFL
limit < 1 s; worst −75.081, 39.463). `alpha` scales that limit: 0.5 → 0.7 is ~1.4× fewer steps,
an inp-only change. User 12-21: "start with item 2" (speed-up ideas, item 2 = alpha).

**Design (job 65688946, `alpha.slurm`, after run 2 65679548 ends OK):** three 18 h cuts of run 2
(`nj3r_bed2012b`, `p4-nowaves+river-iv+struct-registry2012`, production engine) restarted from its
10-29 12:00 restart file (hard-linked into `/scratch/tpj8/engine_gate/alpha_2026-12-21/rst/`
before run 2's finish step removes it) through the peak to 10-30 06:00: alpha 0.5 (baseline,
restarted the same way), 0.7, 0.6; same node, 16 threads; zs map every 600 s, gauges every 60 s.
Soil state is reset by the restart in all three alike (CLAUDE.md §5), so the pairs are fair.

**Read:** `compare_a0.7.txt`, `compare_a0.6.txt` (wall time and average dt; gauge Δpeak / RMS;
zsmax Δ on every face; gauge jitter), `jitter_a*.txt` (noisy-face counts, `face_jitter.py`).
Scale for "same answer": waves-off runs are well-conditioned (mm), restart noise ≤ 0.2 mm p90.

**Result (DONE 12-21 21:35, hal0320), against alpha 0.5 (8,028 s, average dt 0.616 s, 0.839 % of wet faces noisy):**

| alpha | wall | dt | gauge peak change, median / max | noisy wet faces | faces with peak level > 10 cm off |
|---|---|---|---|---|---|
| 0.6 | 6,734 s (1.19x faster) | 0.740 s | 0.2 mm / 5.6 cm (Cape May) | 0.899 % | 51,521 of 6.17 M |
| 0.7 | 5,803 s (1.38x faster) | 0.863 s | 0.7 mm / 9.2 cm | **6.201 %** | 58,067 |

**DECISION (user 12-22): `alpha` stays 0.5.** 0.7 makes 7x more noisy faces; 0.6 buys 19 % for local changes of up to 5.6 cm at a gauge.

Disk: the cuts were deleted 2026-12-22 (user); inp, log and gauge series kept in `logs/housekeeping_2026-12-22/deleted/`.
