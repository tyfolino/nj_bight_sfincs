# Every registered domain

Moved out of CLAUDE.md §2 and STATUS on 2026-12-22, rows unchanged. The code's truth is `nj_sfincs/domain.py` (geography) and
`nj_sfincs/premier.py` (fingerprints); this is the history behind them. The two live rows are repeated in CLAUDE.md §2.

🔴 **v1.5 to v4 (`v1_5_raritan`, `v2_barnegat`, `v3`, every `v4*`) left the code on 2026-12-28 (user).** `NJ_DOMAIN` refuses them;
to re-score one, check out `5c86c59`. Their gauges, walls and river cuts stay in `domain.py` as building blocks of nj2 / nj3r / nj30.

| `NJ_DOMAIN` | what | status |
|---|---|---|
| `v1_monmouth` | Sandy Hook → Sea Girt, 547,408 faces | **FROZEN** — port-verification fixture only |
| `v1_5_raritan` | boundary relocated to the Narrows + Arthur Kill | **FROZEN 2026-08-14** — `faces=696230 boundary_edges=1652 sha=2a23667dd16e449c`, three arms run + scored (see STATUS) |
| `v3` | full NJ ocean coast, Cape May → the Narrows, NACCS boundary | **DONE 2026-09-24** — `faces=3412470 boundary_edges=4108 sha=1596ce1ecc71b374` (mask repaired 09-22); reference = `naccs-premier` (FINDINGS §50) |
| `v4` | v3 + Delaware Bay and river to where Sandy +3 m ends (Washington Crossing; forced at the mouth) + the Raritan to Manville + the Arthur Kill shore **and Newark Bay**; **far banks (DE/PA/Staten Island) COMPUTED, not walled**; Track C coarse shelf | **FROZEN 2026-09-28, PARKED 2026-09-30** — `faces=4881654 boundary_edges=4388 sha=23ea65f8b81ee1bd` (after the freeze, on the same mesh: 4 Elizabeth-crossing faces walled, then 193 forced-line-end + Henlopen-Atlantic outflow faces, then 5 Darby Creek faces; FINDINGS part 4); the forced boundary is the DRAWN line `data/v4_design/waterlevel_line_v4.csv` (7 arms, NACCS 241 points), the ring `data/v4_design/region_v4_vertices.csv` (194 named vertices; edit by hand, check with `scripts/audit_region_v4.py --ring <csv>`); first runs = the design gate, waves-off Sandy at +0/+2/+3 m (`naccs-nowaves+rain-off+slr-*`, read with `scripts/overflow_check.py … --compare`) — STATUS |
| `v4_hot` / `v4_hot_plus` | v4's mesh, river arms cut at today's head of tide (A) / A with the Cohansey + Neshaminy +3 m reaches kept (A+, user's pick 10-05; Maurice cut on the Union Lake dam crest) | STAGED 10-02 / RE-STAGED 10-05 — mask-only variants via `scripts/setup_boundary_depth.py`, `sha=446d671cd97037ee` / `e5e9d8668fe29292` |
| `v4_hot_plus_walls` | A+ + 11 leak walls + the Cape Henlopen gap closed + 4 inflows moved into their channels — run B's domain, the pre-re-freeze record | STAGED 10-05, `sha=77b5eda1fcd51cf6`; run B 10-05 |
| `v4_refreeze` | `v4_hot_plus_walls` + the Lewes edge, Keansburg + Overpeck weirs, ERA5-bilinear template meteo; the Phase 4 record | STAGED 10-06, `sha=378014e154b4ff41`; side runs retired 11-01 |
| `v4_refreeze_swz` | `v4_refreeze` with face `z` = the flow bed's mean ground — MODEL 1.0.0 (tag `v1.0.0`), superseded by 1.1.0 | STAGED 10-28, `sha=90cc7468614a5814`; premier `p4-premier` (job 63181564); runs + bed table RETIRED off scratch 11-28 (OneDrive; `experiments/ARCHIVED.md`) |
| `v4_refreeze_swz_v11` | `v4_refreeze_swz` with face `z` = the v1.1c flow bed's mean ground — **MODEL 1.1.0** | STAGED 11-06, `sha=4bc97aae885f0aa4`; premier `p4-premier+weir-elizabeth-rahway` (job 63617802; 819 weir u/v); template, tables + runs RETIRED off scratch 12-01 (records `logs/scratch_survey_2026-12-01/retired_tables/`; the premier's map is NOT on OneDrive) |
| `nj2` | **MODEL 2.0 mesh**: 1.1.0's domain + the Upper Bay, Kill van Kull, Hudson to 40.860 and East River to Hell Gate COMPUTED (two short forced cuts replace the Narrows / KvK arms); bed domains `nj2_bed2012` / `nj2_bed2026` after the freeze | **FROZEN 2026-11-15** — `faces=5181372 boundary_edges=4367 sha=5759f6fa6cca6826` (GATE 1 registered; base support 3; engine weir u/v 850 for 1.1.0's weir, 3582 the dike set); pass 2 (2012 bed) → GATE 2 → J3 next — `logs/nj2_freeze_2026-11-14/README.md` |
| `nj2w` / `nj2w_bed2012` | nj2 + the J3 leak walls (Astoria Park, Millville-east: 11 outflow faces closed); `nj2w_bed2012` = face z from the 2012 bed | STAGED 2026-11-17 — `sha=668a7f853d6801e1` / `0f87265091209585`, same counts as nj2; **the 2.0 premier `p4-premier+struct-cohansey-checkvalve+weir-dikes-levees` + its rain-off twin run here (engine weir u/v 3578 on the 2012 bed)**; `nj2w_bed2026` (2026 bed, `sha=f63e8ff0a984c598`) registered 11-18 — `logs/nj2_freeze_2026-11-14/README.md` |
| `nj3r` | **MODEL 3.0, rule-built** (user 12-19, Goal 1): area / forced line / cell sizes / SnapWave area by rule (`data/nj3r_design/`, `logs/grid_rules_2026-12-20_rulebed/`), beds R1–R9 by ONE script (`scripts/build_bed_rules.py`, `nj_sfincs/bedrules.py`, both dates); supersedes the hand-recipe `nj3` | **FROZEN 2026-12-20** — `faces=7265990 boundary_edges=4416 sha=4f914000cb49a7e3` (re-frozen after the R5 fix) (mesh only, `freeze_mesh.py --mesh-only`; subgrid tables per bed date from `scripts/build_subgrid_compose.py`, S3 next; mesh build ~8 min with `nj_sfincs/quadtree_fast.py`) — `logs/nj3r_freeze_2026-12-20/README.md` |
| `nj30` | **MODEL 3.0's MESH**: nj3r's rules re-run on the rebuilt beds (sloping rivers, creek cells, 100 m waterfront buffer) + the forced line's shore end 3 km down the beach from Cape Henlopen | **FROZEN 2026-12-28 (user)** — `faces=7591091 boundary_edges=4416 sha=24fc07325316bd57`; `logs/nj30_freeze_2026-12-28/README.md` |
| `nj30_bed2012` | nj30 with face z from its 2012 bed — **use this one**; NACCS levels interpolated along the line (561 points), Fairmount Dam | `sha=2459049fb7d07f06`; Sandy waves off = 66005496 (`nj30c` 65983878 was the same run before registration) |
| `nj30_bed2026` | nj30 with face z from its December 2026 bed, Long Slip filled (`logs/bed2026_finish_2026-12-28/README.md`); structures with the Pond Creek berm; 2025 land-cover soil | `sha=bfaf7e64c26def02`; Sandy waves off = 66023593 |
| `nj3` | **MODEL 3.0 mesh**: nj2w's ring / lines / walls + the A12 river band at LEVEL 4 (12.5 m) + a frame padded one level-0 cell (`frame_pad_cells`); bed domains `nj3_bed2012` / `nj3_bed2026` after the freeze | **BUILDING since 2026-12-17** — no mesh yet (probe 65440725: 5,322,004 faces); freeze waits for the ONE merge script — `logs/nj3_probe_2026-12-17/README.md` |

## Model 3.0 beds (nj3r mesh, 7,265,990 faces / 4,416 boundary edges)

| domain | bed | sha | runs |
|---|---|---|---|
| `nj3r_bed2012` | the first rule-built 2012 bed | `a4d603333886d454` | run 1 (waves off); files deleted 12-27 |
| `nj3r_bed2012b` | + rule C-T (the Shark River throat unpaved) | `21824ed1f864d087` | run 2, the waves-on pair, the tide-only run; output deleted 2026-12-28 (`logs/scratch_cleanup_2026-12-28/README.md`) |
| `nj3r_bed2012c` | + the fixed chart-depth rule | `65ebb17060d3cf19` | run 3 |

## Reference arms of the retired domains

`v1_5_raritan`, `v3`: `naccs-premier` (v3 on engine `v2.3.3-winddir-fix-1-gf11`). `v2_barnegat`: archived, 5 rescored rows in
`experiments/v2_barnegat/metrics.csv`. `v4_hot_plus`'s first sha was `207ae7f7f0b805ae` (runs deleted 10-11).

Shas that were only in `premier.py`: `v2_barnegat` `3b1356b9590c59ff` (1,143,357 faces / 2,164 edges; before its mask repair `9ccbab0bc7a9fc0d`); `v3`
before the 09-22 walls `5ad01a84978a87f8`; `v4` before the flank walls `231f92a24c972daf`, before Darby Creek `c5d8c8d7837b8461`;
`v4_refreeze_swz_wk0` `9c525ca93e9ede73`, `_wk165` `68286d6ef7c3dd66`, `_bare` `aa543d5b17e5ed2c`.
