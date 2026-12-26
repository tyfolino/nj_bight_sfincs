# The one rebuild of Model 3.0: `nj30` (2026-12-22)

One job builds both beds, re-runs the area and cell-size rules on them, builds the mesh and both table sets, and checks a 6 h run.
**It freezes and registers nothing.** Status: **DONE 12-24 (third try, 65818123, 1 h 11 min on hal0405): every check in `accept.txt` passes.**

## Result
| check | nj30 | limit / nj3r |
|---|---|---|
| fingerprint, two separate builds | `faces=7591091 boundary_edges=4416 sha=611bceaa94738d01`, identical | |
| computed cells | 6,812,435 | 6,485,537 |
| noisy water, hours 3-6 | 0.150 % | <= 0.2 / 0.919 |
| Burlington, South Amboy, Great Kills J10 [m] | 0.003, 0.011, 0.017 | 0.411, 0.019, 0.188 |
| average time step | 0.863 s | 0.832 |
| levee links, 2012 bed | 5787 = predicted | 5368 |
| gauges off the mesh | 0 | |

- The job printed NOT ACCEPTED: `accept.py` read the word "invariants" in an earlier log message. The mesh script's own verdict is PASS. Fixed and rerun; no limit was changed.
- `boundary_edges` is the outer edge of the grid rectangle, so it equals nj3r's although the ocean arm has 3,666 forced cells (nj3r 3,516).
- Levels after 6 h vs nj3r (`level_outliers.py`): 1.02 km2 differs by > 0.5 m, 0.04 km2 by > 2 m, in small inland patches; not traced one by one. Christina at Newport is a little noisier (J10 0.008 -> 0.031 m).
- NOT covered: tide, storm, levee links on the 2026 bed (no 2026 structure file on this mesh yet).

**DECISION (user 12-24): the ocean arm's maximum is 3,850 forced cells, for `nj30` only** (`NJ30_OCEAN_MAX_CELLS` in `domain.py`; was 3,650, `nj3r` keeps it). The only guarded file changed since the second try.

**Second try, 65803525 (`slope`): FAILED after 47 min at our own mesh check** (`failed_65803525/`)**.** Steps 1-3 finished and are kept (done markers); the 2012 products equal the river test's slope bed (0 px).
The mesh has 7,591,091 cells; the ocean arm has 3,666 forced cells, outside the declared 3,100-3,650 (nj3r 3,516; the buffer and creek test meshes also 3,516). `boundary_check.py`: same line,
smaller cells: 25 m forced cells 49 -> 347, 50 m 3,467 -> 3,319; no cell further than 40 m from an old one; 353 of 371 new ones at 40.2-40.3 N. New since those meshes: the smoothed 25 m coastal band
(not isolated in a mesh of its own). All other arms are inside their ranges.

**First try, 65800120: FAILED after 14 min** (`failed_65800120/`). The 2012 and 2026 bed builds start together and both made the same shared links;
the second crashed on a link the first had just made. The 2012 products finished. Fixed in `build_beds.py` `root()`; `race_test.py`: 50 rounds of 8 processes, 0 crashes.

## What goes in
Sloping rivers (`R5MODE`, no default), lakes at their own level, bridge decks lowered to the final channel, 100 m waterfront buffer,
smoothed 25 m coastal band, New Castle's gauge point,
**25 m cells within 50 m of named channels whose median width over 1 km is < 100 m** (12-23, `logs/creek_mesh_2026-12-23/`). The wave area is not a switch here: it is set when a run is staged, not in the
mesh, so it can change later without a rebuild.

**DECISION (user 12-23): sloping rivers (`R5MODE=slope`) and the creek-cell rule, both in.**

## Submit
```bash
md5sum logs/rebuild_nj30_2026-12-22/{rebuild.slurm,steps.sh,chain.sh,build_beds.py,design.py,accept.py} scripts/{build_bed_rules,build_subgrid_compose,freeze_mesh,setup_face_z,engine_gate}.py nj_sfincs/{bedrules,subgrid_compose,model,domain,infiltration}.py logs/mesh_buffer_2026-12-22/{stage,faces,compare}.py logs/grid_rules_2026-12-20_rulebed/step1/*.py logs/grid_rules_2026-12-20_rulebed/step1d/build_refinement_rules.py logs/grid_rules_2026-12-20_rulebed/step1d/rivers/rivers_rule.py scripts/build_refinement_v4.py logs/walls_elizabeth_rahway_2026-11-05/engine_snap_f32.py logs/grid_rules_2026-12-20_rulebed/nj3r_build/frame_mask_nj3r.py hpc/production_engine.txt > logs/rebuild_nj30_2026-12-22/expected.md5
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
| creek rule in `rivers_rule.py` (12-23) | same band as the tested creek mesh (differs on 0.06 of 243.7 km2: the 25 m samples start elsewhere on 5 channels); the 12.5 m band is identical |
| gauge move | one line changes, the linked original does not |
| `accept.py` on this morning's 100 m mesh | 0.120 % noisy (nj3r 0.919) |
| the levee counter on that mesh | NOT finished after 13 min on 4 shared cores; on nj3r it gave the engine's 5368. In the job it runs beside the solve, 1 h cap |
| the full job, end to end | ran 12-24, 65818123 |
