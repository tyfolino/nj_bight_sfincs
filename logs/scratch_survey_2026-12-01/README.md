# Scratch survey, 2026-12-01 (read-only; nothing deleted)

Quota at 15:00: **1.304 T** of 1 T soft / 2 T hard, **grace 5 days (ends ~12-06)**; on disk by walk 1,340 G.
Still to come from the paper runs: lane 2 (2 more waves-on arms), lane 3 (2026 premier + waves-off, rivers-off),
6 SLR rungs: **~130 G** (≈ 23 G per waves-on arm incl. a 4 G `snapwave.upw`, ≈ 5 G per SLR rung).
To end under the soft limit with the paper runs done: **free ~450 G**.

Files: `units_2026-12-01.txt` (per unit, `../scratch_survey_2026-11-29/units.py`), `inodes.py` → one walk of every
inode, `setfree.py` + `sets.txt` → `setfree_2026-12-01.txt`: what each tier frees, **jointly** (an inode counts only
when every link lies inside the tiers chosen so far; per-unit "freed" misses links shared between candidates).

| tier | what | frees (alone / added in order) | on OneDrive? | condition |
|---|---|---|---|---|
| T0 | `snapwave.upw` in the 9 finished 2.1.0 waves-on runs | 41.1 | n/a (runtime table, rebuilt on demand) | none |
| T1 | 2.0.0 waves-off 2012, `tide-0ft-msl2026-spring6d` 2026, the 2012 final2 table | 17.5 | yes (units 11-24; table = tier A3 minus tifs) | none |
| T2 | superseded bed tests: `bed-final2026cooper` ×3, `bed-final2026c`, `bed-final2026f2`, `bed-final2012f2` + tables `_final_c`, `_final_cooper` | 100.6 / +132.7 | no | reads are in `logs/`; `retire_arm.py` keeps his / inp / provenance; tables rebuildable from provenance |
| T3 | old-weir SLR / still set on the 2.0 2026 bed (8 arms) | 35.6 | no | after the paper SLR runs are read |
| T4 | the 2.0.1 Sandy runs (2012 premier, rain-off, waves-off; 2026 premier, waves-off) | 67.5 | 4 of 5 (2026 waves-off not) | after the poster (12-02), `paper_sandy`'s paired reads, and the site moved to 2.1.0 |
| T5 | Irene ×2 (2.0 2012 bed), Dec 2022 ×2 (2.0 2026 bed) | 78.0 | Irene: listed for the 11-29 pull, no VERIFIED line seen on Amarel; Dec 2022: no | the paper's holdout storms need re-runs on the final beds anyway |
| T6 | model 1.1.0 runs (v11 ×4) | 29.6 | `p4-premier+weir-elizabeth-rahway` yes (11-17); the other 3 listed for 11-29, unconfirmed | |
| T7 | 2.0 staging: `nj2/`, `nj2w/`, `nj2_bed2012` template + table, `nj2w_oldcut*`, `nj2w_bed20xx` templates + base tables | 9.4 / +68.1 | templates no | only frees after T1–T6; ends restaging 2.0.x without a rebuild |
| T8 | model 1.x staging (`v4_refreeze_swz`, `v4_refreeze_swz_v11` dirs) + `v1_monmouth` | 130.5 / +100.9 | runs mostly yes, templates no | ends restaging 1.x without a rebuild |
| T9 | `nj_bight_sfincs_data/modern_2026/raw` (public downloads, the 2026 bed's source tiles) | 105.7 | no (`--with-raw` never run) | re-downloadable; or pull `--with-raw` first |

Cumulative: T0–T2 191 G · T0–T4 294 G · T0–T6 402 G · T0–T7 470 G · T0–T9 677 G.
Not listed: `/sfincs-nj-agri` 172 G (the other project; same quota), `side_runs/` (another session; `pm_gate26` queued
on it), every final-bed dir, `floodmaps/`, `/floodmap_fix_2026-11-12`, small work dirs (~12 G together).
Checked: neither final bed's recipe reads a T2 table; the poster / `build_site_v2.py` / `paper_sandy` read the 2.0.1
runs (T4) and nothing in T0–T3.

## Done 2026-12-01 (user go: T0, T1; T2 only after a OneDrive pull; route T3–T7 after a pull)

- **T0** 9 × `snapwave.upw` deleted, 41.1 G (`T0_upw_deleted.txt`; only finished runs, `engine.txt` present, untouched > 60 min;
  the running `wave-niter400` arm's table left alone).
- **T1** `retire_arm.py --apply`: `nj2w_bed2012/p4-nowaves+struct-cohansey-checkvalve+weir-dikes-levees` (11.96 G),
  `nj2w_bed2026/tide-0ft-msl2026-spring6d+weir-normalweather` (4.85 G); records in `<domain>/_retired/<arm>/`.
  `nj2w_bed2012/_subgrid_nj2_2012_final2` deleted (2.2 G now; its tifs are shared with `bed-final2012f2`, freed with T2);
  record files in `retired_tables/_subgrid_nj2_2012_final2/`.
- **Pull prepared:** 24 units (`units_pull_2026-12-01.txt`: T2 ×8, T3 ×8, T4 2026 waves-off, Dec 2022 ×2, Irene ×2, 1.1.0 ×3),
  md5 lists on scratch `archive_manifests/` + a copy in `manifests/` (`manifest_2026-12-01.log`), ~228 G with maps
  (~165 G without Irene + 1.1.0, which the script skips if their folders already exist on OneDrive).
  Desktop: `desktop_pull_2026-12-01.sh`. Then retire per unit on VERIFIED, as each tier's condition clears.

## Done 2026-12-01 evening (desktop pull: **all 24 units VERIFIED**, `pull_result_2026-12-01.txt`, `pull_2026-12-01.log`)

- `retire_batch.sh --apply` (`retire_apply_2026-12-01_183236.log`; manifests `retire_manifest_*.log`), 13 runs, records in
  `<domain>/_retired/<arm>/`: **T2** cooper ×3, `bed-final2026c`, `bed-final2026f2`, `bed-final2012f2`; **T5** Dec 2022 ×2,
  Irene ×2; **T6** `v4_refreeze_swz_v11` rain-off / nowaves+weir / nowaves. `retire_arm.py` now KEEPs `storm.json`
  (it refused the four storm runs on it).
- **T2 tables** `_subgrid_nj2_2026_final_c`, `_final_cooper` removed (~28 G each, all nlink 1); records in `retired_tables/`.
- Quota 1.294 T → **1.068 T** at 18:40 (paper runs still writing; `mmlsquota` lags ~10 min).
- **Kept:** the 1.1.0 premier `v4_refreeze_swz_v11/p4-premier+weir-elizabeth-rahway` — no VERIFIED line for it in `logs/`
  (the "yes (11-17)" above is unconfirmed); re-pull with `--units` before it goes.
- **Still to go:** T3 (on OneDrive; after the paper SLR runs, job 64604378, are read), T4 (2026 waves-off on OneDrive, the
  other four from earlier pulls; after the poster 12-02, `paper_sandy`'s paired reads, the site on 2.1.0), T7 (after T4).

## Done 2026-12-01 20:18: T8, Model 1.x retired (user: "we're not going back to Model 1.x")

`retire_T8.sh --apply` (`retire_T8_apply_2026-12-01_201847.log`): `v4_refreeze_swz_v11` runs `p4-premier+weir-elizabeth-rahway`
(the 1.1.0 premier; its `sfincs_map.nc` / floodmap were NOT on OneDrive — user accepted; his / inp / provenance / gallery kept in
`_retired/`) and `BRACKET+inlet-setup+p4-nowaves`; then the bulk dirs of both 1.x domains (`_template_sealed`, `_subgrid_v1_1c`,
`_subgrid_modern2026b`, `floodmaps`), every file < 5 MB copied first to `retired_tables/v4_refreeze_swz*/`. Left on scratch:
each domain's `metrics.csv`, `report.html`, `_retired/`. **`v1_monmouth` KEPT** (port-verification fixture, ~3 G).
`scripts/retire_arm.py` now keeps dated `gallery_*` dirs and deletes `floodmap_hmax_lev3.*.tif` variants.
Quota 1.095 T → **1017 G, under the 1 T soft limit, grace cleared** (20:20). Still to retire as conditions clear: T3, T4, T7.

## 12-01 ~20:30: 2.1.0 paper arrays + Port Monmouth CANCELLED (user: 3.0.0 replaces them)

`scancel 64604376 64604378 64634425` (user). Partial run dirs (no `engine.txt`: lane 2's `p4-nowaves+…+tide-epoch0115+…`, any SLR
rung that had started) are not to be scored; retire them with the rest of the 2.1.0 set when 3.0.0 lands (no OneDrive pull: user).
Only `sw_t0t3` (64635812) kept. The upw sweeper stops on its own (no paper job left) or with the VS Code node.
