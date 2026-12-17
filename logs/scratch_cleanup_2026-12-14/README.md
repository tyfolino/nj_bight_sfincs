# Scratch cleanup 2026-12-14 (user-approved)

Scratch hit its 1 TiB soft quota with grace EXPIRED (writes refused; the SnapWave test job 65251696 died on it).

Removed:
- 3 x snapwave.upw in engine_gate/snapwave_t0t3_2026-12-01/{prod,flux,off} (rebuildable runtime tables, 13.7 GiB)
- /scratch/tpj8/pvsc_ortho2025 (re-downloadable, 3.9 GiB)
- engine_gate/snapwave_t0t3_2026-12-01/off (T0: bit-identical to prod; T0_compare.txt kept in logs, 2.4 GiB)
- nj2w_bed2012_final/p4-nowaves+...+tide-epoch0115+... (cancelled 2.1.0 lane-2 partial, 8.2 GiB)
- nj2w_bed2026_final: the six partial 2.1.0 SLR rungs (river-baseflow5+tide-{0ft,2ft,4ft,stap2026,stap2050,stap2100ssp245}-noaacuts+weir-normalweather; restart files, no engine.txt) + the never-run 2026 premier dir (~48 GiB)

Kept / to decide: 1.x frozen_mesh_v4 (38.7 GiB) + floodmap_fix_2026-11-12 (9 GiB) -> OneDrive desktop pull then delete; sfincs-nj-agri (172 GiB) is the agri project's.

## 2026-12-17: the two 1.x units archived and deleted

User 12-17: the desktop pull (`scripts/desktop_pull_backup.sh --units`) printed **VERIFIED** for both units against
this dir's md5 lists — `frozen_mesh_v4` (17 files) and `floodmap_fix_2026-11-12` (4 files) — into OneDrive
`amarel_archive/`. Deleted from scratch: `/scratch/tpj8/nj_bight_sfincs_data/frozen_mesh_v4` (39 G) and
`/scratch/tpj8/floodmap_fix_2026-11-12` (9.1 G), plus the repo link `data/frozen_mesh_v4 ->
/scratch/tpj8/nj_bight_sfincs_data/frozen_mesh_v4` (gitignored). Only the retired v4 / 1.x domains (`mesh_key="v4"`)
read that mesh; to rebuild a 1.x run, copy the unit back from OneDrive to that path and re-create the link.
