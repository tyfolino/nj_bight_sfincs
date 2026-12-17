# Level-4 (12.5 m) quadtree support for Model 3.0.0 (2026-12-14)

What breaks when the mesh gets a 5th quadtree level (the A12 river band, `logs/refine_rivers_2026-12-01/`), and the
plan to fix it: **`PLAN.md`** (agent inventory + 10-step plan + open questions; "Progress" at its end).

Done 12-14: steps 1–3 (level discovery + `nr_levels` cross-check in both merged-bed builders, stronger spot check,
5-level tests in `tests/test_merged_dep.py`). Next: step 4 (`core.subgrid_dep` fallback). NHDPlus HR copied to
`data/nhdplus_hr/` (its own README).
