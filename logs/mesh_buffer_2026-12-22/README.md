# Mesh buffer: do the 25 m patches stop sloshing if they reach into the water? (2026-12-22)

**Why.** nj3r (Model 3.0) has a minutes-long slosh at resolution jumps, 88 % of it where the 25 m developed-land patch stops
at the waterline (`logs/gauge_jitter_2026-12-21/README.md` §5). **DECISION (user 2026-12-21): test the patch extended by
100 m and by 200 m, two test meshes, one job; the re-freeze is decided after it.**

## What is built
- **Rule.** `logs/grid_rules_2026-12-20_rulebed/step1d/build_refinement_rules.py --dev-buffer-m B` (that copy made the
  frozen mesh: its output has the md5 of `data/nj3r_design/refinement_nj3r.geojson`; the 12-19 copy's differs). New 25 m row
  family `r3_built_low_buffer`: everything computed within B m of a developed patch with bed below +5 m, no lower gate.
  Default 0 = today's file, byte for byte except the layer name (= the file name).
- ⚠️ **It refines low LAND too, not only water.** The approved text is "patch ∪ its buffer, gated bed < +5 m", and most of
  what that adds is undeveloped ground. 50 m faces hit on the frozen mesh: 100 m → 178,910 (46,538 below 0 m), 200 m → 314,986
  (91,791 below 0 m), so about **+0.55 M faces (+7.5 %) and +0.98 M (+13 %)**, against the +2.2 % / +3.9 % estimated on
  12-21 for always-wet faces only. `compare.txt` splits the added faces; a water-only gate is the cheaper variant to try next.
- **Bed = the 2012c products** (fixed chart rule), not the "2012b" of the 12-21 note. **Reference = a 6 h cut of run 3**
  (`nj3r_bed2012c/p4-nowaves+river-iv+struct-registry2012`) on the frozen mesh, so the mesh is the only difference.
  The refinement gate still reads the 12-20 25 m bed, as the frozen mesh did.
- **Inputs on the new meshes** (`stage.py`). Rebuilt per face: face z, curve-number storage, infiltration. By coordinate, so
  linked: weirs, drains, gauges, cross-sections, boundary points, meteo, river sources (moved only if off the active mesh).
  Run 3 has no initial-state file. New: `scripts/build_subgrid_compose.py --tables-only` (no tifs: −40 GB, ~10 min less).

## Job 65733522 (submitted 12-22; `test.slurm` → `steps.sh`; 48 cores, 200 G, est. 1.5–2 h once it starts)
1. Cut of run 3. 2. Meshes 0 / 100 / 200 m side by side; the 0 m one must be the frozen mesh (`same_as_frozen_nj3r`), then
goes. 3. Tables, one after the other. 4. Stage.
5. The three 6 h solves at once, 16 threads each on their own cores of one node. 6. `face_jitter.py` (now takes an hour
window), `gauge_period.py`, `compare.py`. A requeue skips finished steps.
Before the job: `stage.py --verify` on the frozen mesh gives run 3's own face z, scs and infiltration files back exactly
(`verify.log`: 0 of 7,265,990 faces differ). Smoke (`smoke.sh`, `smoke.log`) = the whole chain on a 12 km box at South Amboy:
no tide (no forced edge in the box), so not a result, but the noise there went from 2.2 % of the water to 0.00 % with either buffer.

## What to read: `compare.txt`
- Noisy share (J > 0.05 m) in **hours 3–6**, area-weighted on the SAME water for all three; hours 0–3 (river spin-up) apart.
  `compare.py` on the 12-21 cut gives back that note's numbers (1.24 % of faces; 11,646 noisy of 132,858 jump faces).
- **"NEW edge"**: is the jump quiet at its new place, or did it move onto a channel slope?
- The five gauges. ⚠️ In the run-1 cut South Amboy and the Battery are already quiet in hours 3–6 (J10 0.018 / 0.015 m; 0.32 /
  0.09 over the whole cut), so there the 6 h test says little; Christina-Wilmington, Great Kills and Burlington are the telling ones.
- Cost: faces, average dt, wall time, and work = active faces × steps (no node noise). Weir u/v counts move with the mesh.
- `mesh_b?00.json`: `invariants` and forced faces per arm. A bracket failure is recorded, not fatal.

## Disk (`/scratch/tpj8/engine_gate/mesh_buffer_2026-12-22/`)
Estimate ~16 GB kept (each test mesh ~7.5 GB: grid 3.7, tables 2.7, map 0.8; reference map 0.7), ~25 GB peak.
Afterwards `rm -rf` the whole directory: nothing else reads it (`base/` holds hard links to run 3's inputs, deleting
them is safe). Keep the `refinement_b?00.geojson` you pick, or rebuild it in ~2 min. Nothing under `data/`, no domain registered.

## Result (job 65733522, COMPLETED 12-22 11:32; `compare.txt`, `where_cost.py`)
Calm tide, 6 h, waves off; hours 3–6. **100 m works and 200 m adds nothing.**
| | frozen mesh | 100 m | 200 m |
|---|---|---|---|
| noisy water (J > 0.05 m), same 4,243 km² | 0.90 % | **0.12 %** | 0.14 % |
| noisy resolution-jump faces, old edges / the buffer's new edges | 8.1 % / – | 1.5 / 1.0 % | 1.4 / 1.0 % |
| Burlington / Great Kills / Christina-Wilmington J10 | 0.41 / 0.19 / 0.07 m | 0.00 / 0.02 / 0.02 | 0.01 / 0.02 / 0.02 |
| faces / work | – | +8.6 % / +28 % | +15.5 % / +40 % |

The noise did not move to the new edge. Gowanus is slightly noisier (J10 0.016 → 0.025 m). Median level change 0.4 mm, p99 8 cm, mean −0.6 mm.
**Cost is avoidable:** 80 % of the new cells are ground above 0 m, and the shorter time step (0.83 → 0.71 s) comes from a few hundred new 25 m
cells in 20–35 m of water off the Hudson piers. Gate bed −20…+1 m: about +3 % faces, and none of the cells that set the new limit.

**DECISION (user 2026-12-22): 100 m buffer, bed −20…+1 m, in the next nj3r mesh.** Now the defaults of `build_refinement_rules.py`
(`--dev-buffer-m 100 --dev-buffer-z -20 1`; water deeper than 20 m and 50 m round it is cut out of the polygon, because hydromt splits a cell
when any of its bed range is in the gate). `check_trim.py`, an estimate from the tested mesh: about +4 % faces (was +8.6), no new cell deeper than 20 m
or under 1.65 s (tested: 165), ~1,400 of 162,730 underwater cells lost, all beside the deep water. **The trimmed form has not been meshed or run:**
repeat this 6 h cut on the final mesh before the freeze.
