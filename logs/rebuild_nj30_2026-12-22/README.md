# The one rebuild of Model 3.0: `nj30` (2026-12-22)

One job builds both beds, re-runs the area and cell-size rules on them, builds the mesh and both table sets, and checks a 6 h run.
**It freezes and registers nothing.** Status: written and dry-checked, NOT submitted. It waits for the river test (which river rule).

## What goes in
Sloping rivers (`R5MODE`, no default), lakes at their own level, bridge decks lowered to the final channel, 100 m waterfront buffer,
smoothed 25 m coastal band, New Castle's gauge point. The wave area is not a switch here: it is set when a run is staged, not in the
mesh, so it can change later without a rebuild.

## Submit (after the river choice)
```bash
md5sum logs/rebuild_nj30_2026-12-22/{rebuild.slurm,steps.sh,chain.sh,build_beds.py,design.py,accept.py} scripts/{build_bed_rules,build_subgrid_compose,freeze_mesh,setup_face_z,engine_gate}.py nj_sfincs/{bedrules,subgrid_compose,model,domain,infiltration}.py logs/mesh_buffer_2026-12-22/{stage,faces,compare}.py logs/grid_rules_2026-12-20_rulebed/step1/*.py logs/grid_rules_2026-12-20_rulebed/step1d/build_refinement_rules.py logs/grid_rules_2026-12-20_rulebed/step1d/rivers/rivers_rule.py logs/grid_rules_2026-12-20_rulebed/nj3r_build/frame_mask_nj3r.py hpc/production_engine.txt > logs/rebuild_nj30_2026-12-22/expected.md5
EXPECT_MD5=logs/rebuild_nj30_2026-12-22/expected.md5 sbatch --export=ALL,R5MODE=slope logs/rebuild_nj30_2026-12-22/rebuild.slurm
```
24 cores, 200 G, 5 h limit. A requeue continues at the first unfinished step.

## Where things land (nothing of `nj3r` is written)
| what | where |
|---|---|
| bed products, 25 m gate beds | `/scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj30/` (unchanged products are links to `bed_rules_nj3r/`) |
| area, wave area, cell sizes, fill level | `data/nj30_design/` |
| rule scripts' copies and reports | `step1/`, `step1d/` here |
| mesh, tables, the 6 h run | `/scratch/tpj8/rebuild_nj30_2026-12-22/` |

Tables only, no GeoTIFFs (they are most of a table set's 45 G, and scratch is over its soft limit). Make them after the review.

## Stops by itself if
the river inflows move > 100 m or change gauge, the forced line or wave band differ from nj3r's (`design.py`), or another river rule's build is there.

## Accept (`accept.txt`; limits set before the build)
Two mesh builds identical · invariants PASS · noisy water <= 0.2 % in hours 3-6 (nj3r 0.92 %) · levee links = the engine's own rule.
"Look", not fail: > ~7.7 M cells, a shorter time step (the buffer alone gave 0.71 s against 0.83 s), gauges off the mesh.
Area changes with no bed change near them are listed in `design.txt`. **Not covered:** levee links on the 2026 bed (no 2026 structure
file on this mesh yet), tide, storm.

## Then
Fable review -> Sandy, waves off (its pre-storm day is the tide check) -> user decides the freeze -> waves on / rain off.

## Found while writing it
The frozen nj3r area was computed from a CACHED minimum bed of an earlier build (`minbed_merged_25m.npy`, 12-20 11:54; the final bed is
12-20 21:28, then the 12-21 chart fix changed the products but not `bed25`). Re-run on today's `bed25`: computed area 15,763.8 -> 15,791.4 km2
(+30 / -2.4, every change > 0.25 km2 has changed bed near it), the same 65 inflows, the same wave band. `chain.sh` starts from an empty folder.

## Dry checks (12-22, 4 cores)
| piece | result |
|---|---|
| bed products + gate bed, 2026, slope rule, Union Lake box | ran; no file under `bed_rules_nj3r/` touched |
| the whole rule chain on nj3r's gate bed | ran, 13 min; inflows, wave band and fill level = nj3r's |
| design step | ran; first version refused on a comment line, fixed |
| audited mesh script, 30 km box | ran |
| freeze script | started and built for 100 s with nj3r's gate bed; NOT run to the end under nj30 |
| tables, 4 km box, 2026 products | ran, 102 s |
| staging under `NJ_DOMAIN=nj30` | rebuilds run 3's per-face inputs exactly |
| gauge move | one line changes, the linked original does not |
| `accept.py` on this morning's 100 m mesh | 0.120 % noisy (nj3r 0.919) |
| the levee counter on that mesh | NOT finished after 13 min on 4 shared cores; on nj3r it gave the engine's 5368. In the job it runs beside the solve, 1 h cap |
| the full job, end to end | NOT run |
