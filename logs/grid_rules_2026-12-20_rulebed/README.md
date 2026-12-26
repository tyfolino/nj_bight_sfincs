# Goal 1: the rule-built Model 3.0 grid (2026-12-19)

Goal (user 12-19): a 3.0 grid whose construction fits ONE methods paragraph + short tables, built from rules on
public data, with no hand edits. Design, decisions, draft paragraph and tables: `SYNTHESIS.md`. Its last section,
the blocks after "Step 1 review" are the latest state.

| dir | what | state |
|---|---|---|
| `mesh/`, `bed/`, `forcing/`, `rain_check/` | Fable design reviews (mesh, bed, forcing boundaries, edge-rule rain check) | done; decisions in SYNTHESIS |
| `step1/` | computed area (flood fill + bed divide + catchments below the 65 rule gauges), forced line, inflows, Table S1, SnapWave area, wave band | done 12-19 late: 15,745 km2 (`step1/README.md`) |
| `step1d/` | cell-size rules (Table S3, 6,179 rows), emulator, mesh probes 65565860 and 65573107 (6.49 M active, 5.82 M SnapWave cells) | done; final probe after step 2 (`step1d/README.md`) |
| `review_step1/` | independent Fable review (`REPORT.md`) + deltas-only re-check (`RECHECK.md`) | fixed 12-19 late |
| `gauges_rule/`, `nyc_divide_rule/` | development of the gauge-selection rule and the bed-divide rule (agents) | adopted (user 12-19) |
| `nj3r_build/` | first build of the registered `nj3r` domain: frame + mask + rule SnapWave staircase, interim beds | job 65583716 running (`nj3r_build/README.md`) |

Inputs with download records: `data/grid_rules_nj3/README.md`.
