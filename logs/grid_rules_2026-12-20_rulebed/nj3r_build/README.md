# nj3r scratch frame + mask build (2026-12-19, user OK "Go ahead" on the one-screen plan)

The first build of the registered `nj3r` domain (`nj_sfincs/domain.py` NJ3R, inputs in `data/nj3r_design/`).
It covers what `build_static` does up to the mask: frame (region ∪ wave band), face z, the real
`model.apply_mask_and_boundary` (edge rule + 500 m inflow walls + arm whitelist + invariants), and the SnapWave mask
for `snapwave_domain = "rule"`. Two interim beds: gate = `/scratch/.../minbed_25m.tif` (lower of the two beds),
face z = that bed, then GMRT v4. Step 2 replaces both.

- `frame_mask_nj3r.py`: the build (`SMOKE=1` = a 30 km box at Barnegat Inlet, ~1 min; output `out_smoke/`).
- `frame_mask_nj3r.slurm` + `expected.md5`: job **65583716** (hal0385, started 21:53 12-19, ~2.5 h expected).
- `out/frame_mask_nj3r.{txt,npz,png}`: the report: faces by level and mask code, closed vs open edges, per-arm
  forced counts against nj2's brackets (expected to move on the new mesh), inflow placement, the staircase per strip
  with its edge depths.

Code added for it (staged, tests in `tests/test_nj3r_rules.py`, `test_snapwave_domain.py`, `test_domain_nj3.py`):
`Domain.frame_regions` + `model.frame_region_file`; `Domain.edge_closed_below_tif` + `model.close_edges_below_level`;
`Domain.snapwave_band` / `snapwave_strip_m` + `snapwave_domain.steps_from_band` (+ `SnapWaveSteps.n_bottom`);
`download_usgs_sandy_discharge.py` reads nj3r's gauges from `inflows_nj3r.csv` (65 gauges, 27–31 Oct, all complete).

Smoke result (box only): edge rule closed 171 outflow faces below the fill level, 154 stay open; inflow walls 9;
staircase 1 step at −24.8..−29.3 m. Invariant failures in the box are expected (arms / dry-land boxes outside it).

RESULT (65583716, hal0385, COMPLETED 2 h 18 min; `out/frame_mask_nj3r.txt`, `.png`):
- Frame 7,277,054 faces (rotation 320.833°); computed 6,494,655 (active 6,480,021 / forced 4,679 / outflow 9,955);
  computed by size: 200 m 147,738 · 100 m 205,268 · 50 m 2,120,871 · 25 m 3,841,778 · 12.5 m 179,000.
  0 computed faces without a bed (GMRT under the gate); 47 detached islands dropped (3,962 cells).
- Edge rule: 701 outflow faces below the fill level closed, 9,955 stay open (bed p5 8.8 m, p50 27 m); 136 open faces
  lie just off the fill-level raster's extent (S / W / N edges), all on ground >= 12.8 m, so open either way.
  Inflow walls: 387 faces around 31 of 65 sources. Arm whitelist demoted 50.
- Inflows: 63 of 65 on a computed face; the other 2 within 41 m of one (staging moves a source <= 300 m).
- Forced arms: delaware_mouth 633, ocean 3,517, lower_bay_entrance 346, cd_canal 4, hudson 27, hell_gate 8 — all
  inside nj2's brackets. rockaway_inlet 144 vs [55, 85] → the ONE invariant failure: 117 of the 144 are 25 m faces
  (nj2: 50 m), same line. Re-bracketed 12-20 to [115, 175] (+-20 %, nj2's margin) in `domain.py`; re-measure on the
  Step 2 bed. Dry-land boxes and no-water-level zones passed.
- SnapWave rule staircase: 12 strips, edge bed p50 -15.7 (Cape May strip) / -26 to -35 / -19.8 m (Long Island
  strip); 0 computed faces seaward of the edge. ⚠️ FOUND: the Hudson Shelf Valley (33–61 m) cuts a notch into the
  >= -35 m band, which left 1,274 faces inside the staircase as a dry island in the wave field ~20 km off Long
  Branch, and gaps in 4 strips' edges. FIXED 12-20: `snapwave_domain.sea_inside_staircase` — the band places the
  edge; waves run on all open sea inside it (connected to the band; detached inland water stays out). Re-made on
  this grid without a rebuild (`recheck_snapwave_nj3r.py`, `out/recheck_snapwave_nj3r.txt`): valley box 1,274 → 51
  wave-less faces, every strip's edge whole (103–104 faces), forced 1,936 at -12.1 .. -60.7 m, 65 edge faces too
  shallow to force (35 on the Long Island top row). `frame_mask_nj3r.py` section 5 updated to match.

RE-RUN 12-20 00:40: job **65590509**, same script on the fixed code (Rockaway bracket, `sea_inside_staircase`); the first run's output is kept in `out_12-19_65583716/`. RESULT: (read `out/frame_mask_nj3r.txt`)
