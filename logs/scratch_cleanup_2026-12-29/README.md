# Scratch clean-up (2026-12-29)
**Deleted (user 12-29: "Yes to both"):** `wave_test_2026-12-22`, `wave_storm_2026-12-23`, `steepness_cap_2026-12-23` in `/scratch/tpj8/engine_gate/`.
- **What went:** 34.5 GB of test output, plus 45.7 GB of `nj3r_bed2012b` inputs (bed tables, ground rasters, wind). Those were the last copies: the 12-28 clean-up left them
  "for the next wave attempt", which finished on 12-28/29 (`logs/wave_engines_2026-12-28/`). `nj3r_bed2012b` can now only be had by rebuilding it.
- **Kept:** the findings (`logs/wave_test_2026-12-22/`, `logs/wave_storm_2026-12-23/`, `logs/steepness_cap_2026-12-23/`) and the small 2012b files (`logs/scratch_cleanup_2026-12-28/records/`).
- Every deleted file with size, date and link count: `manifest.txt` (not in git).
- **Also deleted, after 66051577 was scored:** `/scratch/tpj8/engine_gate/wave_engines_2026-12-28` (`manifest_wave_engines.txt`; findings in `logs/wave_engines_2026-12-28/`) and the two runs' `snapwave.upw`. Scratch afterwards: 974.5 G.
