# Gauge jitter on nj3r (2026-12-21)

**Question (user 12-21):** five gauges are noisy in every 3.0 run (10-min 2nd-difference std of
`point_zs`, run 1: South Amboy 0.35, Christina-Wilmington 0.17, Burlington 0.11, Great Kills 0.11,
Battery 0.07 m; median of 55 is 0.011). Are they all near rivers, with something odd at the
resolution jump?

## 1. The 55 obs faces (`obs_faces.py`, run 1, read-only)

- South Amboy, Battery and Great Kills sit on faces that are mostly LAND with a strip of channel.
  Their mean ground (`z_zmax − z_volmax/area`) is at or above the mean water level, so these are
  the known cut-bank faces (STATUS "Noisy water on cut banks"). South Amboy and the Battery border
  a deep channel (neighbour `z_zmin` −7.0 / −6.1 m against −0.9 m).
- Burlington does NOT fit: a 50 m face 14 m deep, neighbours all deep and all the same level.
  Newbold upstream and Philadelphia downstream are smooth.
- A level jump is no clean predictor: South Amboy, Christina-Wilmington and the Battery border a
  coarser face, but so do ~15 quiet gauges. Great Kills and Burlington have no jump.
- The noise is there from the first 6 h block, so a short cut shows it.

## 2. The face-by-face test (job 65687947, `jitter.slurm`)

A 6 h cut of run 1 (`engine_gate.py make`, same production engine), `dtmapout` 300 s (zs on every
face), `dthisout` 60 s, `storevel` 0. In `/scratch/tpj8/engine_gate/gauge_jitter_2026-12-21/run1_6h`.
- `gauge_period.py` → `gauge_period.txt`: the wobble's period and size at each gauge.
- `face_jitter.py` → `face_jitter.txt`, `out/`: the noisy-face rate by level, level jump, wet-area
  fraction (sliver), bed contrast, depth, distance to a source / weir / boundary; clusters; a map.

Result: (pending)
