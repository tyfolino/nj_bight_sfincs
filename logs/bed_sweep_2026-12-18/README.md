# DEM-level bed sweep of both beds (Model 3.0.0 step 2, 2026-12-18)

The plan is `PLAN.md`: checks S1–S5, the ranking, and the compute. Two agents ran it on holder 65468778, which is now
cancelled. Nothing in the beds was changed.

- `water/REPORT.md`: ridges and decks across mapped water, lidar water surfaces, and the A12 channels. Its
  "Eye-check answers" section holds the user's 12-18 answers and the decisions.
- `barriers/REPORT.md`: barriers held too low or missing, spurious ridges, and the DE / PA / Staten Island banks.

Result: 64 / 63 auto-fixes (2012 / 2026 bed). Of 11 eye checks, 3 turn bed rows on (W2, W7, B1). The decisions are
DEC-A–E (user 12-18). The registry changes are rows 67 and 68. The fixes feed the step-3 merge script
(`logs/bed_merge_2026-12-18/BRIEF.md`) as `*/fix_rows.csv`.
