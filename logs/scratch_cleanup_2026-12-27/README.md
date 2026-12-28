# Scratch clean-up (2026-12-27, user-approved by picker: "Run 1 and creek tests")
Deleted for good, scratch 1.014 T -> 954 G (soft limit 1 T, clock stopped):
- `experiments/nj3r_bed2012` (Sandy run 1, waves off, 12-20) and its bed tables `experiments/nj3r/_subgrid_nj3r_2012`. Bed with the old chart rule (Shark River blocked);
  replaced by `nj3r_bed2012b`, then `nj3r_bed2012c`. The domain stays registered as a record; it has no files.
- `engine_gate/creek_mesh_2026-12-23` and `engine_gate/river_test_2026-12-22`. Results: `logs/creek_mesh_2026-12-23/`, the river test's README.

`kept/` (gitignored, 56 MB) = every file under 20 MB (gauge series, logs, inputs, metrics, provenance), checked equal to the originals before the delete.
Scripts that read these folders cannot be rerun: the creek and river readers, `logs/rebuild_nj30_2026-12-22/` steps that compare with river_test, run 1's rescoring.
Slip: `chmod -R u+w` ran before the `rm`, and hard links share modes. The files reached are all nj3r-family run files, normally 644 / 600; none found read-only-by-design. `rm -rf` alone is enough.
KEPT: `wave_test_2026-12-22` (restart file for the next wave attempt), `mesh_buffer_2026-12-22`, Sandy run 2 (`nj3r_bed2012b`).
