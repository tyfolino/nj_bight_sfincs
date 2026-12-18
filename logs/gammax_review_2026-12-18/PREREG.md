# Diagnostics chosen BEFORE opening the per-mark tables or the map files (2026-12-18)

Known at this point: only the aggregates in the task brief and the two READMEs (open-coast n 23, dRMSE +0.22 / +0.32,
median d -0.04 m, mean d -0.20 m), the Sea Bright face lists, and the engine code reading in
`logs/snapwave_spikes_2026-12-01/CODE.md`.

**Q3 (which marks carry the loss).** Per open-coast mark: L_i = err_gx10^2 - err_gx2^2 (err = model - observed,
median estimator, 50 m radius, as in the pair CSVs). Rank by L_i. A mark is "wave-exposed" if EITHER its distance to
the open-ocean shoreline is <= 150 m, OR its own metadata says so (STN environment "Coastal" with a debris / wrack
line, or a description naming beach, dune, boardwalk, seawall, oceanfront). Reading, not a gate:
- >= 2/3 of the positive loss on wave-exposed marks -> the skill case for gammax 2 is weak (a phase-averaged model
  with no runup should sit BELOW such marks; matching them needs too much setup).
- <= 1/3 -> the skill case is strong (sheltered still-water marks genuinely want the extra setup).
- between -> mixed; say so.
Second read, same marks: the sign of the gammax-2 residual. If gammax 2 is already at or above the wave-exposed
marks (residual >= 0), it is over-supplying setup; if it is still below, less so.

**Q1 (why the clip binds).** At the peak hour (10-30 00:00) in the gammax-2 run, faces with hm0 / snapwavedepth >=
2.8 (at the clip) vs wave faces not at the clip. Compare: SnapWave depth, face size, bed slope (face-to-neighbour
dz/ds), distance to the nearest dry wave face, tp. Prediction from the code (written before the census): the clip
binds where the Baldock decay length cg*T/1.65 (~25-35 m at h 1-2 m, T 13 s) is LONGER than the distance over which
the depth halves, i.e. on steep or under-resolved shore faces with long-period swell, in converged calls as much as
capped ones. If instead clip faces are mostly in capped calls only / away from shore / short period, the cause is
non-convergence, not the sink.
Check for convergence: fraction of faces at the clip in hours whose SnapWave call converged vs capped.

**Setup size.** Open-coast zsmax difference (gammax 2 minus 1.0, minus 0.6) on faces wet in all runs, by distance
to the ocean shoreline, against the empirical shoreline setup (Stockdon 2006 setup term, Guza & Thornton 1981
0.17 Hs0) for the model's own offshore hm0/tp. If gammax 2's setup is <= the empirical value, "too-tall waves" are
compensating an unresolved inner surf zone rather than over-supplying setup.
