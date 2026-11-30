# Pre-paper audit (Fable, 2026-11-30): the whole model, start to finish

User 11-30: before adopting the final beds (`logs/bed_fixes_2026-11-29/`, job 64562158 read 11-30), have independent
Fable reviewers audit the workflow and model from its start (April/May 2026, `~/nj_sandy_sfincs` →
`~/nj_coast_sfincs` → this repo) as a critical journal reviewer would: bed construction, data sources, defensibility of
methods, robustness, and what a hostile reviewer will point out. These are the versions that go into the paper
(`reports/paper_plan_2026-11-24.md`).

**Paper scope (user 11-30):** the first paper mainly DOCUMENTS THE MODEL, with the Sandy hindcast and some SLR
simulations. Nithila's FIAT (damage) work and the power-asset exposure probably do NOT go in, so the paper plan's
asset-centred items (F8 ladder, F9 flood days at assets, S6) are out of scope for this audit except where they share
machinery with the SLR runs.

Six reviewers, one area each, run in parallel, independent of each other and of the main session's conclusions:

| dir | area |
|---|---|
| `a1_beds/` | both beds (2012 "circa-2012", 2026 estimated), tiers, sources, burns, paints, fixes, final2 |
| `a2_forcing/` | domain, mesh, boundaries (NACCS, NY cuts), meteo, rain, rivers, waves, structures, initial state |
| `a3_engine/` | patched engine, numerics, reproducibility, restart, noise, hydromt behaviours, re-runnability |
| `a4_validation/` | HWMs, MOTF, gauges, tides, statistics, calibration-vs-validation, holdouts |
| `a5_application/` | the SLR simulations: STAP scenarios, boundary offsets, still-water vs dynamic, MHHW / normal surface, de-noise, flood-depth definition |
| `a6_lineage/` | the record since April/May: voids, retractions, decisions after seeing scores, doc consistency |

Each writes `<dir>/REPORT.md` (findings ranked by consequence for the paper) and its check scripts beside it.
Nothing tracked is edited. Compute: shared holder job **64596621** (`paper_audit`, 32 cores / 300 G, 12 h; sleeps,
`scancel 64596621` frees it), used via `srun --jobid=64596621 --overlap -n 1 -c <k> …`.

**Added criterion (user 11-30): SIMPLICITY.** "I don't know that I am capable of describing 10 different elevation
sources in a paper and how we kinda arbitrarily picked between them depending on the area, so we need to have simple,
defensible rules to our elevation tiering and other aspects of our methodologies." Each reviewer also inventories its
area's rules (general principle vs area-specific exception) and proposes the simplest defensible rule set a paper can
state in a paragraph + a table, saying which exceptions must survive and what dropping the rest would cost.
