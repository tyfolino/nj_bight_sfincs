# Parallel work, 2026-11-30: shared brief for every agent

Read this whole file, then `CLAUDE.md` (repo root) in full; it holds the traps. Then your own task in your prompt.

## Why we are doing this

Two tracks, run at once by several agents:

1. **AGU poster, due Wednesday 12-02.** It shows Model **2.0.1** (current runs), including the power-site (energy)
   results. Size **44 × 44 in, square** (AGU26). The supervisor wants **much less text**: figures dominate, a strip of
   big numbers, one-line takeaways. Work dir: `reports/agu_2026-12/`. Template: the Rutgers poster printed 11-16
   (`reports/poster_2026-11-13/`: `poster_final_2026-11-16.pptx`, `poster_text.md`, figure scripts `fig*.py`,
   `exposure_poster.py`). **No Delft-FIAT panel** (one line under next steps at most). The novelty sentence is the user's,
   UNHEDGED: never add "To our knowledge" or similar.
2. **Paper track: act on the pre-paper Fable audit.** `logs/paper_audit_fable_2026-11-30/SYNTHESIS.md` (read it) and the
   six `a*/REPORT.md` files. Paper 1 = model documentation + Sandy hindcast + some SLR runs (energy results not in it).
   User decisions 11-30 (in SYNTHESIS "Decisions"): D1 rebuild both final beds with the dune/seawall notch overlay AND
   the 2026 recipe's lower-only-inside-mapped-water rule applied to the 2012 bed; D2 the +0.115 m epoch term runs as a
   sensitivity pair, stated rule stays "NACCS as published"; D3 SLR "today" = one uniform STAP-2026 level (~0.23 m above
   the 1983–2001 datum; derive it exactly from STAP 2025 and write the arithmetic down); D4 adopt + freeze the simple
   scoring protocol of `a4_validation/REPORT.md` §C as fixed id lists.
   **Simplicity is a criterion the user set:** every method must be statable as a short rule + a small exceptions table.

## Poster numbers already in hand (Model 2.0.1, both runs uninterrupted, production engine)

| | value | source |
|---|---|---|
| Sandy HWMs, 2012 bed | RMSE 0.318 m, bias −0.043, n 163 (median, 50 m, native); 0.237 without the 5 lake marks; median \|err\| 0.105; 94.5 % within ±0.5 m | `experiments/nj2w_bed2012/metrics.csv` row `p4-premier+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright`; `a4_validation/REPORT.md` |
| gauges | RMSE 0.222, bias −0.075, n 47 | `a4_validation/REPORT.md` |
| FEMA MOTF (all land > 0 m, current keys) | CSI 0.794 / POD 0.858 / FAR 0.085; rain-off twin CSI 0.810 | metrics.csv |
| power sites, Sandy, 2012 ground | 62 of 186 NJ sites covered flood (≥ 0.15 m on normally-dry land) | `reports/poster_2026-11-13/exposure/v201_2012bed_assets.csv` |
| same storm, today's ground (2026 bed 2.0.1) | 52 of 186 | `…/exposure/v201_2026bed_assets.csv` |
| 1.2 m SLR, no storm, still water | 28 of **182** (older counter; to be re-counted on the 186 basis) | `logs/slr_2_0_2026-11-22/results/nj2bed2026_plus4ft_still_summary.txt` |
| speed | 11,182 s ≈ 3.1 h on 64 cores, 4,300,646 active cells | the premier's `sfincs.log` |

Runs: 2012 bed `experiments/nj2w_bed2012/p4-premier+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright`
(+ `p4-premier+rain-off+…`, `p4-nowaves+…`); 2026 bed `experiments/nj2w_bed2026/p4-premier+struct-cohansey-checkvalve+weir-dikes-levees+weir-nwbulkhead+weir-seabright`.

## Who owns which files (do not edit files you do not own; ask the coordinator via your final report)

| agent | owns (may edit / create) |
|---|---|
| P1 poster-scores | `reports/agu_2026-12/scores/`, `reports/agu_2026-12/fig_validation*` |
| P2 poster-maps | `reports/agu_2026-12/maps/`, `reports/agu_2026-12/fig_model*`, `fig_power*`, `fig_slr*` |
| P3 poster-layout | `reports/agu_2026-12/poster_*.pptx/.pdf/.png`, `reports/agu_2026-12/poster_text.md`, `build_poster.py` |
| E scoring-freeze | `nj_sfincs/validate/*`, `data/validation_nj2/protocol_2026-11-30/`, new tests `tests/test_scoring_protocol.py`, `logs/scoring_protocol_2026-11-30/` |
| FB beds-rebuild | `nj_sfincs/domain.py`, `nj_sfincs/premier.py`, `data/data_catalog.yml`, new tests `tests/test_final_beds.py`, `logs/final_beds_2026-11-30/`, new overlay files under `data/bed_fixes_2026-11-30/` |
| FR runs-prep | `nj_sfincs/experiments.py`, `nj_sfincs/run.py` + `hpc/sfincs_run.slurm` (engine.txt fields only), `nj_sfincs/calm.py` / `nj_sfincs/sea_level.py` only if needed, new tests `tests/test_paper_runs.py`, `logs/paper_runs_2026-11-30/`, new forcing files under `data/nj2_design/` |
| G docs | `docs/MODEL.md`, `CHANGELOG.md`, `docs/BED_QUALITY.md`, `docs/FINDINGS.md` (only to correct a statement the audit showed wrong), `reports/paper_plan_*.md` (new dated file), `logs/docs_2026-11-30/` |
| H paper-tables | `logs/paper_tables_2026-11-30/` |
| D archive | `data/manifests/`, `CITATION.cff` (draft), `logs/archive_2026-11-30/`; `git add -f` of existing small text files |

`docs/STATUS.md`, `CLAUDE.md` and memory belong to the coordinator. `scripts/` and `scripts/README.md`: prefer keeping
new scripts in your own logs / reports dir; if a script must go in `scripts/`, add its index line to the END of
`scripts/README.md`, re-reading the file immediately before the edit (others may append too).

Domain names for the final beds (FB registers them, FR uses them): **`nj2w_bed2012_final`** and **`nj2w_bed2026_final`**.
Provisional model version for them: **2.0.2** (the coordinator confirms with the user).

## Rules

- **Never `git commit`** (the user commits). `git add` of files you created or own is fine; never `git add -A`.
- **Never `sbatch`, `scancel`, `scontrol update`.** Heavy compute goes through a holder job with
  `srun --jobid=<id> --overlap -n 1 -c <k> --mem=<m> <cmd>` (always `-n 1`):
  - **64600327** `agu_poster` (32 cores / 250 G): P1, P2, P3. Pending at 12:15; until `squeue -j 64600327` shows
    RUNNING, use 64596621 with ≤ 4 cores / ≤ 60 G.
  - **64596621** `paper_audit` (32 cores / 300 G, expires ~21:00): E, H, D, G, FB, FR checks.
  - Memory budgets per agent (sum fits the node): P1 ≤ 150 G, P2 ≤ 60 G, P3 ≤ 8 G; H ≤ 100 G, E ≤ 100 G, D ≤ 8 G,
    FB / FR / G ≤ 30 G each. Run heavy steps one at a time. A v3/nj2 paired HWM score peaks ~90 G.
  - The vscode node you run on has 8 cores / 128 G shared by everyone: only light reads there.
- FB and FR **prepare** job scripts (with `EXPECT_MD5`, from `hpc/job_template.slurm`) but **do not submit**: return the
  exact submit command. The coordinator submits after the scoring code (E) is final, because a job's md5 guard covers
  `nj_sfincs/*`.
- Read-only on every existing `experiments/` run dir and on `~/nj_coast_sfincs`, `~/nj_sandy_sfincs`. Do not delete
  anything anywhere; list what could be retired in your report instead.
- Scratch is over its 1 T soft quota (2 T hard). Keep outputs small; report any new footprint > 5 G before creating it
  unless your brief says otherwise.
- Engine: `SFINCS_BIN=$(cat hpc/production_engine.txt)` — but only FB/FR touch runs.
- Environment: `export PATH=$HOME/nj_sandy_sfincs/micromamba/envs/sfincs/bin:$PATH; export PYTHONPATH=/cache/home/tpj8/nj_bight_sfincs; cd /cache/home/tpj8/nj_bight_sfincs`; set `NJ_DOMAIN` explicitly.
- Tests: run the tests for what you changed; do not run the whole suite repeatedly while others are editing (the
  coordinator runs it once at the end). `ruff format` / `ruff check` the files you edit only.
- Rotated rasters (CLAUDE.md §5): sample through the affine. "Flood depth" = above pixel ground on normally-dry land
  only (CLAUDE.md §6).
- Never quote an HWM number without estimator + radius + n. Use they/them for people.
- Your Write tool may refuse report files; if so, put the report in your final message and the coordinator saves it.
  Scripts and data outputs can be written with Bash heredocs if Write refuses them too.
- Final message: what you did, what you verified (with numbers), what is left / needs a decision, and the paths.
