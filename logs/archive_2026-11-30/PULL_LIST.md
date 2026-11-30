# What the paper needs that lives only on scratch, and the desktop pull for it (2026-11-30)

Scratch (`/scratch/tpj8`) is not backed up and purges files unread for 90 days; it is over its 1 T soft quota. The
user's cold archive is OneDrive (5 TB), filled by a DESKTOP pull (rclone is blocked by the Rutgers tenant). A second,
older copy of the inputs tier lives on the desktop HDD (`~/amarel_backup`, last refreshed 2026-11-24 12:19).
Sizes are apparent bytes from `data/manifests/*.tsv` (hashed 11-30); "apparent" counts hard-linked files (subgrid tifs, tables shared with the template) in every dir that holds them.

## 1. Inventory

| item | where | size | OneDrive? | HDD? | needed by the paper |
|---|---|---|---|---|---|
| `data/frozen_mesh_nj2` (the 2.0 mesh) | scratch | 37.0 G | **no** | yes, 11-24, VERIFIED (16/16 md5 match today) | yes: every run |
| `data/nj2_design` (boundary line, ring, NACCS CHS zips, structures, wavemaker) | home | 1.4 G | no | yes (inputs tier) | yes |
| sealed template `nj2w_bed2012/_template_sealed` | scratch | 35.8 G (8.4 G without `subgrid/*.tif`; shares inodes with the 2026 one) | **no** | **no** (every pull filter excludes templates) | yes: every arm is staged from it |
| sealed template `nj2w_bed2026/_template_sealed` | scratch | 35.8 G apparent, ~2.4 G own | **no** | **no** | yes |
| final2 bed table 2012 `_subgrid_nj2_2012_final2` | scratch | 36.9 G (sfincs_subgrid.nc 1.7 G + sfincs.nc 2.4 G + tifs) | **no** | **no** | yes until final3 replaces it; then its recipe record |
| final2 bed table 2026 `_subgrid_nj2_2026_final2` | scratch | 28.6 G | **no** | **no** | same |
| every file the two final2 recipes read (1,495 files, VRT members incl.) | 21.9 G scratch + 11.8 G home (`~/sfincs_data` CUDEM 1/9″ tiles, `data/elevation*`, roughness) | 33.6 G | **no** | scratch part yes as of 11-24, **except** `bed_fixes_2026-11-29` and `reach_screen_2026-11-27` (made after) | yes: the bed's provenance |
| `data/bed_fixes_2026-11-29` (final2 overlays) | scratch | 1 M | **no** | **no** | yes |
| `data/reach_screen_2026-11-27` (Cooper overlay) | scratch | 169 M | **no** | **no** | yes |
| `data/hackensack_bed_2026-11-23` (Hackensack / Raritan overlays) | scratch | 24 M | no | probably (11-23 files; symlinked into scratch 11-29 — confirm on the HDD) | yes |
| `data/elevation_modern_2026`, `modern_2026/derived` (2026 bed land, CN 2025, Manning 2025) | scratch | 16.2 G + 0.6 G used | no | yes 11-24 (raw 106 G only with `--with-raw`: no) | yes (2026 bed) |
| `data/NACCS`, `elevation_v3`, `elevation_v4/*`, `infiltration_v4`, `buildings`, `elevation_v1_5` | scratch | 3.0 / 10.1 / 16.9 / 0.5 / 1.7 / 0.4 G | no | yes 11-24 | used parts are in the 33.6 G above |
| `data/irene_2011`, `data/dec2022` | scratch | 1.5 / 0.9 G | no | **no** (made / changed after the 11-24 pull) | only if Irene / Dec 2022 go in the paper |
| 2.0.1 Sandy run, 2012 bed, premier (+seabright) | scratch | 52.7 G apparent (map 11.0; 18.1 G in the pull) | **no** | no | **yes: the headline numbers** |
| 2.0.1, 2012 bed, rain-off twin | scratch | 52.0 G apparent | **yes, 11-24 VERIFIED** (33/33 md5 match today) | no | yes |
| 2.0.1, 2012 bed, waves-off (`p4-nowaves+…+weir-seabright`, the N0 re-run) | scratch | 44.3 G apparent (map 2.7; 7.3 G in the pull) | **no** | no | yes (waves worth) |
| 2.0.1, 2026 bed, premier (64523107) | scratch | 44.4 G apparent (map 11.1; 18.0 G in the pull) | **no** | no | yes (2026-bed result) |
| base bed tables `_subgrid_nj2_2012`, `_subgrid_nj2_2026` (the 2.0.1 runs' tables) | scratch | 35.2 / 27.3 G | no (their `sfincs_subgrid.nc` travels inside each run copy) | no | tables yes (inside the runs); tifs rebuildable |
| intermediate 2026 tables `_final_c`, `_final_cooper` | scratch | 27.3 G each (mostly hard links) | no | no | no (superseded by final2; keep the provenance.txt) |
| Irene runs (2012 bed, waves on / off) | scratch | 22.8 / 12.4 G | listed for the 11-29 pull; **no VERIFIED record on Amarel** (no pull log copied back) | no | only if Irene is in the paper |
| Dec 2022 runs (2026 bed, NACCS-blend / ERA5 wind) | scratch | 22.3 G each | **no** | no | only if used |
| production engine source `src-swomp-2` | scratch | 173 M | no | no | **safe anyway**: the public fork `tyfolino/SFINCS` has `nj/v2.3.3-swomp-2` at `54764fb` (checked 11-30), and the patches are in git |
| engine binary + 49 shared libs (`~/nj_sandy_sfincs`) | home | 0.16 G | no | no | yes (to reproduce bit-for-bit) |
| `archive_manifests/` (the md5 lists that verify every OneDrive unit) | scratch | 1.5 M | no | no | yes: copied to `logs/archive_2026-11-30/archive_manifests_snapshot_2026-11-30/` (home) today |
| `logs/` (14 G; the evidence trail) | home (GPFS, snapshots) | 14 G | no | no | the cited text (2,312 files, 27 MB) is now staged in git |

Dangling, for the coordinator: `data/frozen_mesh_v3` and `data/frozen_mesh_v1_5_raritan_z10` point at scratch dirs
that no longer exist (the v3 / v1.5 domains are gone from `experiments/` too). Not needed by the paper; the symlinks
can be removed or the registry entries marked archived.

## 2. The pull (prepared, NOT run): `desktop_pull_2026-11-30.sh`

Exact file lists + Amarel md5s in `pull/` (built by `make_pull_lists.py` from the manifests; one name per inode,
other hard-link names in `<group>.links.txt`). Lands in OneDrive `amarel_archive/paper_2026-11-30/root/<absolute
Amarel path>`, then `md5sum -c` per group → VERIFIED / FAILED, then an incremental refresh of the HDD inputs mirror.

| group | files | GB | of which scratch | content |
|---|---:|---:|---:|---|
| A1_frozen_mesh_nj2 | 102 | 37.16 | 36.99 | mesh + `data/nj2_design` + region |
| A2_templates_core | 26 | 8.43 | 8.43 | both sealed templates without `subgrid/*.tif` |
| A3_bedtables_core | 12 | 8.19 | 8.19 | both final2 tables without tifs (`sfincs_subgrid.nc`, `sfincs.nc`, provenance, diff) |
| A4_bed_inputs | 1,495 | 33.63 | 21.86 | every file the final2 recipes read |
| A5_runs_v201_core | 114 | 43.35 | 43.35 | 3 runs as run (map, his, log, engine.txt, floodmap, every input) minus `roughness.nc` (the engine ignores it with a subgrid file), `snapwave.upw`, tifs |
| A6_forcing_validation_engine | 464 | 0.50 | 0.05 | forcing sources, validation files, engine binary + libs + source |
| **tier A total** | **2,213** | **131.3** | **118.9** | |
| B1_subgrid_tifs (optional, `WITH_TIFS=1`) | 44 | 144.4 | 144.4 | downscaling rasters of templates, final2 tables, runs; rebuildable in ~15 min each from provenance.txt |

What the user runs (desktop, WSL, on the Rutgers network):

```bash
scp tpj8@amarel.rutgers.edu:nj_bight_sfincs/logs/archive_2026-11-30/desktop_pull_2026-11-30.sh .
bash desktop_pull_2026-11-30.sh                 # tier A, ~131 G to OneDrive, then the HDD inputs refresh
# optional later: WITH_TIFS=1 ONLY=B1 bash desktop_pull_2026-11-30.sh
```

After VERIFIED + OneDrive "Up to date": add a section to `experiments/ARCHIVED.md` (coordinator). Nothing on scratch
is to be deleted because of this pull alone.

**For the final3 beds and the paper runs:** rebuild the manifests (`data/manifests/run_manifests_2026-11-30.sh`, one
more `recipe` line per new bed, the new run dirs in step 4), re-run `make_pull_lists.py` (edit its GROUPS), and pull
again; unchanged files are skipped by rsync and by the hash cache.
