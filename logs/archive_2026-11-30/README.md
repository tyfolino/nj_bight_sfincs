# Archive + citability pass (agent D, 2026-11-30; paper audit A1 A3/A4, A3 F4/F6, A6 F7)

Goal: make the work archivable and citable without changing any model input. Nothing was moved, deleted, committed,
submitted or pushed; no network writes. The only network use was a read of the public fork's branch / tag list.

| file | what |
|---|---|
| `../../data/manifests/` | md5 + sha256 manifests of both final2 bed recipes (VRT members incl.), `frozen_mesh_nj2`, the two sealed templates, the 2.0.1 Sandy runs + forcing/validation sources, the production engine (binary, libs, source, patches); builder `build_manifest.py`, driver `run_manifests_2026-11-30.sh`, `README.md` |
| `stage_cited.py` → `staged_candidates.tsv`, `skipped.tsv`, `to_stage.txt`, `held_256k_1mb.tsv` | the `logs/` text files the docs cite, and what was `git add -f`'d / skipped / held |
| `PULL_LIST.md` | what lives only on scratch, its size, whether OneDrive / the HDD has it |
| `make_pull_lists.py` → `pull/` | exact per-group file lists + md5 lists for the desktop pull |
| `desktop_pull_2026-11-30.sh` | the desktop pull (prepared, not run) |
| `LICENSE_OPTIONS.md` | engine fork = GPL-3.0-only; options for this repo's code / docs / data; third-party data terms |
| `ENGINE_RELEASE.md`, `engine_release_notes.md` | tag / release / Zenodo commands for `nj/v2.3.3-swomp-2` (prepared, not run); the two unfiled upstream issues |
| `HARDCODED_PATHS.md` | `/scratch/tpj8` / `/home/tpj8` paths in tracked code, per file, with one fix pattern |
| `predecessor_sweeps/` | the archive's HWM estimator / radius sweep CSVs (A6 F7), copied with md5 |
| `archive_manifests_snapshot_2026-11-30/` | copy of `/scratch/tpj8/nj_bight_sfincs/archive_manifests/` (66 md5 lists that verify the OneDrive units), so a scratch purge cannot take them |
| `run_manifests.log` | the hashing job's log (holder 64596621, 8 cores, nice 19; 6 min) |
| `../../CITATION.cff` | draft (authors from the 11-16 poster; no DOI, no licence yet) |

## 2026-12-01: desktop pull, as run (desktop report)

The desktop disk filled up on 11-30. The inputs mirror (`~/amarel_backup`) moved to OneDrive (`amarel_backup/`, byte-checked;
symlinks listed in `SYMLINKS.tsv`, hard links expanded, one breakline `.gdb` kept as `.tar`). The pull was re-run 12-01:
A1 A2 A3 A5 VERIFIED, A4 and A6 FAILED on 9 files:
- `data/data_catalog.yml`, `env/sfincs-linux-64.lock.txt`: the copies are current, the list was stale (edited 11-30 after
  hashing; neither edit changes a model input). Lists refreshed in `pull/` and in `data/manifests/*.tsv`.
- 7 glibc libraries: the pull read `/usr/lib64` on the LOGIN node (an older build); the list holds the COMPUTE-node build
  the engine runs on (`glibc-2.34-168.el9_6.25`). Compute-node copies are staged in `engine_glibc_compute/` (with
  `PROVENANCE.txt`), and `desktop_fixup_2026-12-01.sh` puts them at `root/usr/lib64/` and re-checks all 9 files. It reads
  nothing that is cloud-only. `make_pull_lists.py` now warns about node-local files.
- `desktop_pull_2026-11-30.sh` now matches what ran (HDD = OneDrive, OneDrive rsync flags). `scripts/desktop_pull_backup.sh`
  switches itself to OneDrive mode on `/mnt/*`, so the desktop's sed patch is no longer needed.
- Not pulled: B1 (subgrid tifs, 144 G, rebuildable).
- ✅ Fixup run 2026-12-01 15:21: 9/9 OK (`fixup_2026-12-01.log`, `pull_result_2026-12-01_fixup.txt`). **Tier A, A1–A6, all VERIFIED.**
