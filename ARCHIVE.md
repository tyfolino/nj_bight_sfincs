# The archives — `nj_coast_sfincs` and `~/nj_sandy_sfincs`

🔴 **`~/nj_coast_sfincs` was DELETED from Amarel on 2026-12-21 (user).** Its code, docs and 26 campaign logs are
on GitHub (`tyfolino/nj_coast_sfincs`, archived, read-only, commit `21e28f2`); every shared input file (1,356
hard-linked inodes, checked before and after) lives on in this repo's `data/`; its papers moved to `refs/`
(gitignored). Its runs are on the user's OneDrive (2026-11-12). `~/nj_sandy_sfincs/data` (orphan June inputs)
went the same day. Paths below that start with `~/nj_coast_sfincs` are history: read them on GitHub.

This repo is the only live one. Its two predecessors:

- **`nj_coast_sfincs`** (GitHub only): the predecessor project (code, docs, 26 campaign logs).
- **`~/nj_sandy_sfincs`**: the first repo, demoted 2026-08-05 to the TOOLCHAIN's home (`micromamba/`, the
  `hydromt_sfincs` checkout, the engine builds and `.sif` images). It stays on disk because a conda env cannot
  move (its prefix is baked into scripts and data paths); as a repo it is retired, and its own code was removed from disk 2026-12-22 (all on GitHub, `2a75f19`).

**On GitHub** both are *archived* (read-only; checked 2026-12-21); checked 2026-11-03: no unpushed commits
in either, and the two hpc scripts edited in `nj_coast_sfincs`'s working tree are identical to this repo's copies.

## `~/nj_coast_sfincs`

Everything before this repo lives in **`~/nj_coast_sfincs`**, pinned at

```
commit 21e28f2197bdab39ec009ca5c660832e7d34e188
```

(working tree clean at the time of the freeze, 2026-08-13).

## The rule

> **The archive is referenced for DATA and DOCS only. Never for code.**

Since 2026-11-07 this repo OWNS its copy of the archive's read-only bulk (elevation,
roughness, waves, ERA5, precip, wind, discharge, validation, wavemakers, the v1 frozen mesh,
the v2 region): 12 of the 13 `data/` symlinks into `~/nj_coast_sfincs` were replaced by real
directories whose files are HARD LINKS to the archive's (`cp -a --link`: same inodes, so no
quota, and the archive's `dr-xr-xr-x` / `r--r--r--` modes carry over; the inner `raw/`
symlinks into `~/sfincs_data` kept). Deleting the archive no longer breaks this repo. The
check (manifest with inodes, every VRT's sources read before / after, tests, port gate,
fingerprint audits: all identical) is `logs/consolidation_2026-11-07/`. `data/` also
symlinks, since 2026-10-05, into `/scratch/tpj8/nj_bight_sfincs_data/` for the v3 / v4
builds.
The 13th, `data/v2_barnegat_runs`, was REMOVED the same day: nothing read it.
🔴 **Since 2026-11-12 the archive's `experiments/` (the v1_monmouth + v2_barnegat runs, incl. v2's
2026-08-20 `metrics.csv`) and `data/frozen_mesh_v2_barnegat` are GONE from Amarel.** Their only copy
is the user's OneDrive (`desktop_pull_backup.sh --only archive`, md5-verified against
`/scratch/tpj8/nj_bight_sfincs/archive_manifests/nj_coast_trim.md5`, 642 files;
`logs/home_trim_2026-11-07/README.md` C2). The port gate's v1_monmouth run has its own copy in this
repo's `experiments/`. The 12 hard-linked dirs above (~2.7 G) were not touched and this repo still
reads them.
Nothing in `nj_sfincs/`, `scripts/`, `tests/` or `hpc/` may import from, exec, or add the
archive to `sys.path` — `tests/test_repo_hygiene.py` asserts this. The same rule
`CLAUDE.md` already applies to the toolchain repo, for the same reason: two copies of a
module is how you end up running the one you did not edit.

## What was NOT brought across

`data/frozen_mesh_v2_barnegat` (2.7 G; deleted from the archive 2026-11-12, OneDrive copy) · `sfincs-env.tar.gz` (930 M) · `notebooks/` ·
`reports/` · `.git` (293 M for 11 commits, almost all of it committed notebook outputs).
`data/frozen_mesh_v1_monmouth` IS brought across (hard links), for port verification only, and is dropped
when `v1_monmouth` is retired.

## Ported later

Scripts whose output is in Model 1.0.0's recipe, brought across with a note in their docstring:
`scripts/build_ehydro_south.py` (2026-11-03; `ehydro_south`, the Barnegat Bay channel carve). The other
builders the data catalog cites as "(archive; not ported)" build v1–v3 products 1.0.0 does not use
(the GTSM / NOAA tide corrections, the Barnegat bay-Manning test) and stay there.

## Index of the archived campaign logs

`~/nj_coast_sfincs/docs/campaigns/` holds 26 dated markdown files. **Read them as
history, not as fact** — they are reverse-chronological logs and several carry conclusions
that were later retracted, with the retraction sitting above the claim it retracts. What is
believed true *now* is in `docs/FINDINGS.md` here.

| file | what it investigated |
|---|---|
| `2026-06_bay_waves_plan.md` | how to get wave energy into the Sandy Hook Bay lee |
| `2026-06_bridge_dam.md` | the Rumson–Sea Bright bridge baked into the DEM as a dam |
| `2026-06_coned_upgrade.md` | ConEd wind/pressure forcing upgrade |
| `2026-06_hm0_spike_rootcause.md` | the SnapWave Hm0 spike |
| `2026-06_manning_nj.md` | NLCD → Manning reclass for NJ |
| `2026-06_snapwave_root_cause.md` | the first SnapWave blow-up (~1e13) |
| `2026-07_bay_tidal_amplification.md` | Raritan / Sandy Hook Bay tidal amplification |
| `2026-07_cora_evaluation.md` | CORA as a wave boundary vs ERA5 and NDBC 44025 |
| `2026-07_domain_expansion_v2.md` | building `v2_barnegat` |
| `2026-07_domain_rebuild.md` | the region fix + the sealed mesh |
| `2026-07_ehydro_carve_and_district_sign.md` | eHydro carves; the USACE district sign flip |
| `2026-07_hwm_estimator_artifact.md` | the `max`-over-window HWM estimator artefact |
| `2026-07_infragravity_closed.md` | infragravity waves — closed, null |
| `2026-07_inlet_waterlevel_clamp.md` | the ocean level imposed 2.6 km inside Barnegat Inlet |
| `2026-07_shrewsbury_reinvestigation.md` | the Shrewsbury mass leak (the biggest single file) |
| `2026-07_shrewsbury_underfill.md` | the behind-barrier estuary under-filling |
| `2026-07_snapwave_decoupling.md` | decoupling the SnapWave domain to −30 m |
| `2026-07_tidal_phase_lag.md` | the +18 min phase lag and its fixes |
| `2026-08_bay_volume_deficit.md` | Barnegat Bay: volume vs tilt decomposition |
| `2026-08_boundary_source_search.md` | GTSM / CoDEC / NACCS as water-level boundaries |
| `2026-08_bracket_manahawkin.md` | the deliberately inadmissible southern bracket |
| `2026-08_published_boundary_practice.md` | where published SFINCS studies draw the boundary |
| `2026-08_sandy_hook_gap.md` | the Sandy Hook gauge record gap |
| `2026-08_tide_anchor.md` | `tide-shift` vs `tide-anchor` vs `tide-gtsm` |
| `2026-08_usgs_bbleh_coawst.md` | the USGS BB-LEH COAWST model as a reference |
| `2026-08_wind_forcing.md` | ERA5 wind over the bay: land vs marine roughness |
| `README.md` | the campaign-log index |
| `_memory_archive/`, `retired_scripts/` | superseded memory files; retired one-off scripts |

Also in the archive and worth knowing about: `docs/naming.md` (the arm-naming convention
and the frozen v1 scoreboard — the scoreboard is **not** carried forward, it is n=19 under
the `max` estimator and comparable to nothing current) and `docs/roadmap.md`.
