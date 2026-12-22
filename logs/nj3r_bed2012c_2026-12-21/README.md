# nj3r_bed2012c: both beds rebuilt with the fixed chart-depth rule, and Model 3.0 Sandy run 3 (2026-12-21)

## Why
Run 2 lost up to 0.37 m of Hackensack surge vs 2.x because rule R3 used the SHALLOW end of each charted depth range
(`logs/nybays_3v2_2026-12-21/README.md`). The rule is fixed in code and scored on the bed
(`logs/chart_rule_2026-12-21/README.md`); the left-over bed issues were settled first
(`logs/bed_leftovers_2026-12-21/README.md`).

**DECISION (user 2026-12-21 night): rebuild both beds with the fixed rule and repeat run 2 now**, not after the
tide-only run (65685012, on the old bed).

## What changes
- Products `2012` and `2026` rebuilt in place (`r3n,pass1,r4,r5,r7`); old-rule copies in `products/preCHART_<date>/` (deleted 12-22).
- `experiments/nj3r/_subgrid_nj3r_2012c` + domain `nj3r_bed2012c` (same mesh, mask, counts; new sha). `nj3r_bed2012b`
  stays as run 2's record. 2026 tables rebuilt under the same name, old ones in `_subgrid_nj3r_2026_preCHART`.
- `rebuild.slurm` writes the new sha into `premier.py` itself (placeholder = zeros, which every run refuses).
- NOT rebuilt: the mesh (frozen from the 25 m beds of the old rule), so run 3 vs run 2 is the bed alone.

## Jobs
- `rebuild.slurm` (65712103), then `run3.slurm` (65712104) (afterany; refuses without `ready_2012.done`): run 2's arm, paired vs run 2 and vs
  the 2.x twin. The run's md5 list leaves out `premier.py`, which the rebuild job edits.

## What to read
Peaks along the Hackensack (mark 6061: obs 2.50, 2.x 2.48, run 2 2.14 m), Newark Bay basin, overall paired RMSE,
the Cohansey and Delaware Bay (70 km² there is > 0.5 m deeper than 2.x).
