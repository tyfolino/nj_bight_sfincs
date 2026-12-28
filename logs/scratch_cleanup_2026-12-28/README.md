# Scratch clean-up (2026-12-28)
**Deleted (user 12-28: "Delete the whole old 2012b set, keep the small files"):** `experiments/nj3r_bed2012b` (Sandy run 2 waves off, the first waves-on pair rain on / rain off, the
tide-only run, their bed tables and template) and `experiments/nj3r/_subgrid_nj3r_2012b`. The bed was replaced by `nj3r_bed2012c`, then `nj30_bed2012`.
- **Kept:** `records/` (135 files, 105 MB, gitignored, in home): every file under 20 MB and all gauge series, copies checked by md5 (`records.md5`). Every deleted file with size and date: `manifest.txt`.
- **Gone for good:** the hourly maps, flood maps, restart files, including the only full 3.0 Sandy runs with waves on. Their results are in `logs/nj3r_bed2012b_2026-12-21/`, `logs/waves_diag_2026-12-22/`.
- **Freed: 80 GB, not the 110 GB quoted beforehand.** 46 GB of its bed tables are hard-linked from the wave tests in `/scratch/tpj8/engine_gate/` (`wave_test`, `wave_storm`, `steepness_cap`), which stay for the
  next wave attempt. Scripts that read the old runs (`keep.txt`, the campaign folders of 12-21 to 12-23) no longer run.
