# Sandy, waves off, on the rebuilt 3.0 mesh (`nj30`, 2012 bed), 2026-12-26

**User 12-26: free scratch, independent review, one Sandy run without waves, then the user decides the freeze.** The mesh is closed to changes.

## Result (65935726, hal0373, 3 h 34 min, one uninterrupted segment, full 72 h, levee links 5787 as predicted)

- **No good gauge broke; Sandy's peak is unchanged from run 3.** Peak-error RMSE over 47 gauges 0.277 m (run 3 0.276, 2.x 0.276).
  By water: Delaware 0.235 (run 3 0.224, 2.x 0.209), NJ coast + bays 0.322 (0.327, 0.340), NY harbor 0.220 (0.216, 0.191).
  Only Christina at Newport moved by > 0.05 m (error -0.17 -> -0.25).
- **Tide: mean range error 0.108 -> 0.087 (2.x 0.115), n 37.** Creeks gain: Greenwich 0.65 -> 0.96 of observed, Frederica 0.45 -> 0.88, Newport 0.51 -> 0.75.
  Worse: Sluice Creek 0.69 -> 1.40 (now too LARGE), upper Delaware Newbold 0.92 -> 0.85 and Burlington 0.90 -> 0.86 (2.x 1.03 both).
- **Marks, cell levels, NOT the published score:** RMSE 0.348 m (run 3 0.346), n 163. Moved > 0.10 m: 6061 up to 2.49 (obs 2.50); 6064, 6097, 6107, 6246, 6380
  up 0.10-0.21; 6561 down 0.29 to 1.92 (obs 2.19; 2.x 1.93).
- **Time step 0.620 s (run 3 0.638).**
- **Review items seen in this run (`spots.txt`):** the Cape Henlopen hole is there all storm (lowest cells -3.4 to -4.5 m; run 3 -3.1 to -4.1), and 1.5-3 km away the level is normal.
  The tide passes the site of Fairmount Dam freely (same level above and below it) until the river flood arrives, in both runs.
- **Not covered:** the published mark score, flood extent, the 2026 bed, waves.

## Set-up

- **Run:** `/scratch/tpj8/sandy_nj30_2026-12-26/p4-nowaves+river-iv+struct-registry2012`, outside `experiments/`, so nothing is registered or frozen.
  Mesh, 2012 tables and per-cell inputs = the rebuild's `t2012` (hard links); `sfincs.inp` = run 3's, byte for byte; boundary, wind, pressure, rain,
  levees, drains = run 3's own files; river file identical. Only New Castle's gauge point differs (moved 160 m, planned).
- **Job:** `sandy.slurm`, production engine, 64 cores. Run 3 took ~3 h. Expected levee links: 5787.
- **Reader:** `read_sandy.py`, tested on run 3 and 2.x before the submit: gauge peak RMSE 0.224 / 0.327 / 0.216 m (Delaware / NJ coast + bays / NY harbor)
  = the published numbers for run 3; tide score 0.108.
- **What to look at:** is the run stable; did any good gauge break, in the peak or the tide; where the peak level moved.
- **NOT covered yet:** the published mark score (pixel ground) and the flood extent. They need the ground rasters (~40 GB) and a registered domain.
  The mark table here is cell levels, for run-against-run only.
- `scratch_sizes.py`, `scratch_groups.py` (+ `.txt`): what deleting each scratch folder really frees.
