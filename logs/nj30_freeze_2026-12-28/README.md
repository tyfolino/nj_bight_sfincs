# The Model 3.0 mesh is frozen: `nj30`, 2026-12-28
**User 12-28: "Freeze it."** Registered: `nj30` (mesh), `nj30_bed2012` and, later that day, `nj30_bed2026` (`logs/bed2026_finish_2026-12-28/`).

| | fingerprint |
|---|---|
| `nj30` | `faces=7591091 boundary_edges=4416 sha=24fc07325316bd57` |
| `nj30_bed2012` | same counts, `sha=2459049fb7d07f06` |
| `nj30_bed2026` | same counts, `sha=bfaf7e64c26def02` |

**`nj30c` (65983878) was solved on `2f497edad49b9b1b`**, and the first score job (66003506) rightly refused it. Mask and tables are identical; face `z` differs on 351 cells, all among
the 599 changed flags: they were switched on after `setup_face_z`, so they kept the 25 m value (up to 4.0 m off; `z_diff.txt`). The engine loads face `z` only without subgrid tables or
with the non-hydrostatic solver (`sfincs_domain.f90:1606`, `:1718`), so a waves-off run cannot see it. **A waves-on run does use it.**

## What is in it
The 12-24 rebuild (`logs/rebuild_nj30_2026-12-22/`) + the three repairs of 12-27:
1. **Shore end 3 km down the beach from Cape Henlopen.** Now in the domain's own `waterlevel_line` and `region` (`data/nj30_design/`), and on the mesh as 599 mask flags (`mask_cape_3km.csv`; `prep.py`, `prep.txt`).
2. **Forced levels interpolated along the ocean line**, 561 points: catalog product `naccs_sandy_nj30`, set on the arm.
3. **Fairmount Dam** (coefficient 1.2) as line 69 of the structure registry, both beds, gates shut and open. The composed 2012 storm file is byte-identical to the one `nj30c` ran.

**Sandy is solved again on the registered arm** (`solve_score.slurm`), then scored. The plan was to take over `nj30c`'s output, but `same_inputs.py` found, besides face `z`, a second difference that a
rain-on run does read: 174 of the newly switched-on beach cells had no soak-in values in `nj30c` (`cn_diff.txt`). Both sit on 3 km of Delaware beach; a clean baseline costs one 4.7 h solve. Every other input is identical (`same_inputs.txt` print in `score_66005368.out`).

## Checks
- Test suite: 830 OK, 9 skipped. All 6,812,933 active cells inside the declared area; no forced cell outside a declared arm.
- `accept_domain.py` ends with two red lines. **Known, left as they are:**
  - *one forced cell on beach ground* (face 539661, -75.0842, 38.7755, 200 m, mean +1.56 m, lowest -3.42 m), at the new shore end. It was in the tested run: top speed within 300 m 2.2 m/s (`red.txt`). Removing it would be an untested mask.
  - *inflows on dry ground* (49, and 2 on inactive cells): the check expects tidal inflows; 3.0's enter upriver by rule. `nj3r` gives the same 49 and 2 (`accept_nj3r.txt`). Staging moves the 2 by 8 and 15 m.
- 🔴 A new build from the rules is not known to give the 599 flags cell for cell: compare it with the frozen mask.

## Before a waves-on run
`nj30c`'s 498 new cells had wave flag 0. The declared wave area did not include them (99 of 599 got waves); redrawn 12-28, now 599 of 599 (`logs/wave_engines_2026-12-28/README.md`).

## Results (66005496, 5 h 42 min with scoring, no restart; `scores.txt`, `paired_vs_run3.txt`, `paired_vs_2x.txt`)
| waves off, rain on | nj30 | run 3 (nj3r) | 2.x twin |
|---|---|---|---|
| mark RMSE, m (median, 50 m, n 163) | 0.465 | 0.475 | 0.473 |
| mark bias, m (same) | -0.216 | -0.197 | -0.187 |
| MOTF CSI / POD / FAR | 0.749 / 0.833 / 0.119 | 0.753 / 0.835 / 0.116 | 0.779 / 0.827 / 0.070 |
| gauge peak error, mean, m | -0.197 | -0.163 | -0.154 |

- Paired mark RMSE: vs run 3 -0.009 m [-0.044, +0.010]; vs 2.x -0.007 m [-0.057, +0.038]. No separable difference. The NY bays' marks read about 5 cm lower than in run 3.
- The extent is read officially on RAIN-OFF runs (user 12-21); this row compares only with other rain-on, waves-off rows.
- Against `nj30c`: peak level within 3 mm at p99.9; 39 cells differ by more than 5 cm.
