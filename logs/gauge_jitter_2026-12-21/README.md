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

## 3. Result (job 65687947, 14:42; `face_jitter.txt`, `gauge_period.txt`, `out/noisy_faces_map.png`)

- 🔴 Hours 0–3 are the river spin-up (flat 0 m start filling): 10.2 % of always-wet faces noisy; hours 3–6: 1.24 %.
  `face_jitter.txt`'s tables pool both halves — read the split below (inline, 12-21).
- **Hours 3–6 — the user's guess holds: the noise sits on RESOLUTION JUMPS, worst where the jump runs along a steep bank.**
  Noisy (J > 0.05 m) rate: on a face with a coarser/finer neighbour 8.2 % vs 0.83 % without (10×); bed contrast to the
  deepest neighbour ≥ 3 m 14.9 % vs 0.9 % (< 1 m); jump AND contrast ≥ 3 m 25.5 % (11,398 faces). Wet-area fraction
  (the "sliver") barely matters on its own (5 % vs 3 %, pooled). Sources, weirs, the forced boundary: no excess.
- Late hot spots (J > 0.3 m, 3,396 faces): Passaic / Hackensack / Newark (−74.2, 40.7–40.8), the Delaware at
  Philadelphia–Burlington (−75.2…−74.9, 39.8–40.0), the Kills / Raritan (−74.1, 40.6), the Hudson (−74.0, 40.7),
  the Christina (−75.6, 39.7): the tidal rivers inside the river refinement band.
- Gauges (60 s): the wobble is a SLOSH, not a grid-scale flicker (dt ~0.9 s): South Amboy 10 min period (0.12 m
  rms high-pass), Great Kills 19 min (0.05; a quarter-wave in a ~1.5 km, ~3 m harbour is ~18 min — estimate),
  Christina-Wilmington 23 min, Burlington 2–5 min. Reading: the jump along a bank makes short spurious waves and
  small basins ring at their own periods. Mechanism NOT proven (no fix tested).
- Fix candidates (none run): keep the jump off the bank (buffer the river band by a few coarse cells, or make
  the band edge follow flat ground) — a mesh change, so a re-freeze; or read the five gauges from a smoothed
  series. Peak water was unaffected by the same class in 1.0.0 (STATUS "Noisy water on cut banks").

## 4. Threads (speed idea item 1, free from this job)

Same first 6 h: this cut on 16 threads (hal0347) 1,554 s; run 2 on 64 threads (hal0320, solve 10:34:41 → 06:00
restart file 11:15:55) 2,474 s. 64 threads were SLOWER. One pair, different nodes and beds (C-T changes ~nothing
there) — a same-node 8/16/32/64 test would settle it.

## 5. Which rule makes the noisy jumps (`attribute_rules.py` → `attribute_rules.txt`, hours 3–6, wet jumps only)

| rule that made the fine side (Table S3) | wet jump faces | noisy % | share of noisy jumps % |
|---|---|---|---|
| developed land, 25 m, bed −1..+5 m | 64,405 | 15.9 (26.1 where the mean-ground step ≥ 3 m) | **88.0** |
| narrow channel, 25 m | 31,975 | 2.6 | 7.0 |
| gauged channel, 12.5 m | 6,626 | 6.8 | 3.9 |
| surf, 25 m within 6 km (edge in open water) | 28,522 | 0.35 | 0.9 |

The developed-land rule's bed gate stops the 25 m patch at the waterline, so the 25 / 50 m jump lands on the
bulkhead / bank next to deep water (Philadelphia, Newark, Hudson waterfront, Wilmington, the Kills).
Engine knobs do NOT reach this: `wiggle_suppression` (on in production) limits a jump of > 0.1 m in ONE step;
upstream's new `wiggle_detect = 0` damps 2·dt modes in sliver cells. The slosh is minutes long, mm per step.

**Candidate fix (not built):** extend each developed-land patch into adjacent WATER by a buffer (bed < +5 m, no
lower gate), so the jump sits off the bank. Estimate from this mesh (always-wet 50 m faces within reach × 3):
100 m → +162,600 faces (+2.2 %), median depth there 2.3 m, 25 m CFL floor 0.71 s (now 0.54 s: no slow-down);
200 m → +281,500 (+3.9 %), floor 0.59 s. Unverified: that the new edge is quiet (it may land on a dredged-channel
slope). Test = rebuild the mesh (`quadtree_fast`, ~8 min) + subgrid tables + a 6 h cut + `face_jitter`.
A change here is a RE-FREEZE of 3.0 (every 3.0 run so far would be repeated).

**DECISION (user 12-21): test BOTH buffers, 100 m and 200 m (two test meshes, one job: mesh + tables + 6 h cut +
`face_jitter` each); the re-freeze is decided after the test.** Next session: wire the buffer into
`step1d/build_refinement_rules.py` as a parameter (developed patch ∪ its buffer, gated bed < +5 m), build the two
meshes outside `data/` (no registration), compose tables for the 2012b bed, cut run 2's inputs onto them.
