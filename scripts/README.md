# scripts/ — index

One row per script, grouped by what you would be looking for. `tests/test_repo_hygiene.py`
keeps this list and the directory in step: add a row when you add a script, delete the row
when you retire one (convention: "retired <date>, in git history" wherever it was cited).

The directory stays FLAT on purpose: 50 scripts find the repo root with `parents[1]`, tests
load scripts by path, and `hpc/sfincs_run.slurm` calls two of them at run time. A subfolder
would silently point those at the wrong place.

**Status:**
- **live** — part of the current workflow.
- **provenance** — built data that is on disk; re-run only to rebuild that data.
- **frozen** — serves a frozen or archived domain (v1_monmouth, v1_5_raritan, v2_barnegat).

The builders of the 1.x / 2.x beds and other finished one-offs were retired 2026-12-28: list and how to get one back in
`reports/cleanup/retired_scripts_2026-12-28.txt`.

Every script reads `NJ_DOMAIN` unless its row names a domain. Run from the repo root with
`PYTHONPATH=$PWD`, and on a compute node for anything heavier than a quick read.

## Run, stage, operate

| script | what it does | status |
|---|---|---|
| `campaign_check.py` | ⭐ The morning check-in, READ-ONLY: queue + start estimates, every pending job's EXPECT_MD5 checked now (the md5 file the job's stored env / spooled script names, else inferred; the line says which), and every running job's (a preemption requeue re-runs it; 🔴 if its spooled script still refuses on a restart), finished jobs (non-COMPLETED / `halk` flagged), maintenance overlap, home quota; `--guarded` = JSON of files whose edit would make a job refuse at its next start (feeds `.claude/hooks/guard.py`) | live |
| `accept_domain.py` | One read-only command: is this domain fit to run? | live |
| `freeze_mesh.py` | Build the static mesh once and freeze it (via `hpc/freeze_mesh.slurm`) | live |
| `probe_mesh_size.py` | Cell counts per size before paying for the subgrid | live |
| `rebuild_subgrid.py` | Rebuild only the subgrid on a frozen mesh; `--overlay` for burn rasters (CLAUDE.md §5; `--overlay <key>:min` = lower-only, `min(bed, overlay)`, never raises — order kept, later wins), `--manning-overlay` paints a Manning-n raster over the NLCD reclass the same way | live |
| `rebuild_subgrid_parallel.py` | `rebuild_subgrid.py` with the blocks in a process pool (`--workers N`) and a per-block checkpoint (rerun with `--force` resumes; `--fresh` discards) — bit-identical output (logs/subgrid_parallel_2026-11-04/README.md) | live |
| `fix_meteo_grid_origin.py` | Rewrite a template's / staged dir's `netamuv`/`netamp`/`netampr` x, y to the engine's corner convention (centre − signed step/2; data untouched, idempotent); `--check` read-only, `--era5-bilinear` re-samples wind + pressure from native ERA5 (2026-10-06, `nj_sfincs/meteo_grid.py`) | live |
| `build_wind_naccs_blend.py` | NACCS ADCIRC save-point wind + pressure (Delaunay on u, v, p; long / land triangles dropped) blended into ERA5 bilinear over a 15 km taper, on a 500 m UTM grid covering every active + SnapWave face; writes `sfincs_netamuv.nc` / `sfincs_netamp.nc` with the engine corner convention + marker to `data/wind_v4/naccs_blend/` (`--extra-dir` adds CHS save points; 2026-10-06, `nj_sfincs/meteo_blend.py`, `logs/wind_naccs_blend_2026-10-06/`) | live |
| `setup_boundary_depth.py` | Stage a mask-variant domain (boundary depth, trimmed ring) from its frozen mesh | live |
| `set_template_cn.py` | Rewrite a sealed template's curve-number retention (`scs` in `sfincs.nc`) from another CN dataset, after reproducing the stored `scs` bit for bit with `--check-from`; dry run unless `--apply` (first use: `nj2w_bed2026` → `cn_2025_v4`, 2026-11-18) | live |
| `setup_face_z.py` | Stage a face-z-variant domain: mesh `z` = a subgrid bed's mean ground, so SnapWave sees that bed (FINDINGS §63) | live |
| `sync_obs_points.py` | Rewrite `sfincs.obs` from the registry without a rebuild | live |
| `sfincs_restart.py` | Resume / stitch a preempted solve (called by `hpc/sfincs_run.slurm`) | live |
| `record_engine.py` | Stamp a run dir with the engine that solved it (called by `hpc/sfincs_run.slurm`) | live |
| `engine_gate.py` | Cut a finished run to a short window, run it on a binary, compare fields | live |
| `retire_arm.py` | Retire a solved arm: keep its record, delete its bulk, manifest first | live |
| `dedupe_experiment_inputs.py` | Hard-link identical inputs within a domain | live |
| `dedupe_home.py` | Hard-link identical large files across the four data roots | live |
| `desktop_pull_backup.sh` | Run on the desktop: rsync the irreplaceable outputs off Amarel; `--units` archives named run units (verified against `--manifest` md5 lists made on Amarel) before a scratch delete; defaults to the OneDrive folder and switches to OneDrive mode on `/mnt/*` (no links, no deltas, long-path `.gdb` as tar, frees local space after) | live |
| `ring_to_geojson.py` | Region GeoJSON from the named-vertex ring CSV | live |
| `export_share_floodmap.py` | Share-ready max-depth GeoTIFF for a collaborator (`--ground <no-buildings subgrid dir>`: depth from bare ground, native 3.125 m, north-up on the absolute 3.125 m lattice) | live |
| `fiat_building_depth.py` | Depth AT each building for Delft-FIAT: footprint pixels = median wet street level within 50 m − bare ground; filled tif + per-building CSV / GeoPackage (`logs/fiat_geotiffs_2026-11-13/`) | live |
| `build_gallery.py` | Run-gallery figures (`nj_sfincs/gallery.py`) for finished arms, one subprocess per arm, serially — for arms validated before the `run_experiments.py` hook (which draws them after every validate; `--no-gallery` skips it) or to re-draw (`--only <keys>`); ~17 G peak per v4 arm, compute node | live |
| `build_site_v2.py` | The NEW public flood-map site (2026-12-01, replaces `publish_gallery.py`'s once the user approves): one dark map, ONE menu of four maps (Sandy on 2012 / today's ground, sea +2 / +4 ft), a card per map (NJ km² with its wetland / built-up share from NLCD 2012, power sites with water on them), About page; config table `SCENARIOS`; `depth` / `tiles` on a compute node, `landcover` / `site` / `check` anywhere (`check` = tiles, budget, leak grep for paths / job ids / site names / coordinates, legend); builds into `/scratch/tpj8/site_v2_preview` | live |
| `site_wind_frames.py` | Hourly 10 m wind for the v2 site's animated wind layer (leaflet-velocity 2.1.4): the 2012-bed premier's `sfincs_netamuv.nc` (NACCS blended into ERA5; true centres via `nj_sfincs.meteo_grid`, corner convention), bilinear onto a 0.04° lon/lat grid, one grib2json two-record JSON per hour 28–31 Oct (73, 0.1 m/s) + `manifest.json` (no paths) in `/scratch/tpj8/site_v2_work/wind/`; `--check` draws quiver maps into `logs/site_v2_2026-12-01/anim_check/`; light | live |
| `site_animation_frames.py` | Hourly frames of Sandy's flood (2012 bed) for the v2 site's play / slider: the static map's rule per hour (depth above the PIXEL ground on normally-dry land, ≥ 0.15 m, the site's classes and colours) on the `depth_cm.tif` peak pixels, each located once in the quadtree mesh, `zs[t, face] − ground`; aggregated to 60 m and warped to one EPSG:3857 PNG per hour (`L.imageOverlay`) + `manifest.json` in `/scratch/tpj8/site_v2_work/anim/`; sanity = cells wet in any frame / at the peak; compute node | live |
| `publish_gallery.py` | Collect every domain's arm galleries + `metrics.csv` into the static GitHub Pages site (default `~/sandy_flood_site` = GitHub `tyfolino/sandy-flood-model`, its own repo, never committed here): per-domain sortable arm table with flag badges, a page per arm, a two-arm compare page; PNGs only | live |

## Score and read results

| script | what it does | status |
|---|---|---|
| `paired_hwm_bootstrap.py` | Paired HWM comparison of two arms; `--bbox` zone and `--by-basin` groups; `--floodmap-root` reads the native floodmaps `logs/floodmap_fix_2026-11-12/rescore.sh` wrote, each under its RUN's domain so a cross-domain arm `../<domain>/<arm>` works (nothing written into a run dir) | live |
| `overflow_check.py` | Where the peak water reaches the model edge; `--compare` for the SLR ladder | live |
| `power_exposure.py` | First-pass flood read of power plants and substations (`data/power_infra`) against the Sandy bare-ground and MHHW + 2 / + 4 ft maps: wet / dry / NOT COMPUTED per footprint, by the run's own active faces; outputs in `logs/power_exposure_2026-11-02/`, Model 1.0.0, preliminary | live |
| `source_proximity.py` | Which marks and gauges sit close enough to a river inflow to read it | live |
| `tide_range_flags.py` | WARNS (never gates) on every gauge whose modelled pre-storm tidal range is under `--min-ratio` (0.7) of the observed one, from a domain's `metrics.csv` row, with `--vs <domain>/<arm>` rows beside it; a choked inlet shows here first (Shark River 0.18 on the first 3.0 bed). `logs/shark_rule_review_2026-12-21/REPORT.md` | live |
| `tide_assets.py` | Power sites touched / at least half wet at a tidal high water from a PER-FACE level (a `nj_sfincs/tide_surface.py` de-noised surface, `--raw` its raw twin, or a `logs/mhhw_v2_2026-11-12/mhhw_maps.py` `*_tide_stats.nc`) at the products' own pixels; reproduces `logs/slr_assets_2026-11-13/slr_assets.py` pixel for pixel without drawing the map; `SitePixels.score(level)` takes any per-face level (ladder-ready). `logs/denoised_mhhw_2026-11-23/` | live |
| `lake_outlet_blocked.py` | Which marks sit in a basin whose outlet the model holds shut above the local sea peak (`lake_outlet_blocked`; light, no floodmap); `--marks` prints the headline with and without | live |
| `compare_usgs_transects.py` | Model beach runup level vs USGS Sandy transects (TWL, dune crest, sandline washover) — the read where IG shows | live (restored 2026-10-01) |
| `stockdon_envelope.py` | Stockdon (2006) runup envelope on a still-water run (diagnostic) | live |
| `verify_port.py` | The port gate: the scorer reproduces the archive bit for bit (v1_monmouth) | frozen |

## Waves

| script | what it does | status |
|---|---|---|
| `snapwave_cost.py` | Per-call SnapWave cost from `sfincs.log`, overflowed `******` calls imputed | live |
| `snapwave_parameters.py` | Every SnapWave parameter: ours, the engine default, the meaning (writes `docs/snapwave_parameters.md`) | live |
| `wave_boundary_ring.py` | Dead-ring census on a SnapWave boundary + setup transects | live |
| `check_snapwave_domain.py` | Preflight a stepped SnapWave boundary on the frozen mesh | live |
| `make_snapwave_reproducer.py` | Plane-beach toy model (the §43 bug reproducer; wavemaker cases) | live |
| `build_wavemaker_line.py` | The wavemaker line: the "5 m at high tide" contour, smoothed | live |
| `build_cora_waves.py` | CORA SWAN wave boundary for the SnapWave support points | provenance |

## Check and audit (read-only)

| script | what it does | status |
|---|---|---|
| `bed_inlet_checks.py` | Two bed QA checks, warn-never-gate (12-21, after the Shark River plug): (1) THROAT — smallest section below 0 m / +2.5 m along each axis of `data/nj3r_design/qa/inlet_axes.csv` in a subgrid bed (affine-sampled) vs the deeper of eHydro and CUDEM, ratio flagged < 0.5; (2) UNPAVE — R2 topobathy lidar that won in mapped water > 1 m above a CUDEM bed below −1 m (north-up products; `--gap` = the C-T rule, `inf` = pre-C-T), clustered with area, median lidar, flatness (std), CUDEM / eHydro / bed medians; `--date --bed [--csv]`, ~30 s | live |
| `check_naccs_vs_sensors.py` | NACCS forcing product vs interior storm-tide sensors (forcing diagnostic) | live |
| `check_gauge_paths.py` | Plan S4: each nj3r inflow gauge's NHDPlus HR main path to tidal water, profiled on `--bed` (12.5 m, min ±1 cell across): sills > 0.3 m above their pool (running max from downstream) + NID dams within 100 m; writes `gauge_paths.csv`, `gauge_path_sills.csv`, a per-sample parquet. Reads nj3r inputs, no `NJ_DOMAIN` | live |
| `noisy_faces.py` | Per-bed, per-water-level list of noisy bank faces from a tide run's own `sfincs_map.nc` (deep + > 0.10 m over the q20 of submerged neighbours; classed noisy / quiet by the 6 h snapshot residual); writes `<bed>_<run>_noisy.{npz,npy,json}` (the `.npy` = `mhhw_maps.py --noisy` format), `--union` across levels; replaces the 11-02 `fT` list (logs/bank_face_sweep_2026-11-15/ROOT_CAUSE.md). Any domain (reads the run dir) | live |
| `plot_waterlevel_boundary.py` | Map the built water-level boundary by arm (v1.5 layout) | frozen |

## Build model inputs

| script | what it does | status |
|---|---|---|
| `build_naccs_boundary.py` | NACCS / CHS water-level boundary forcing for Sandy | live |
| `build_merged_subgrid_dep.py` | One merged subgrid DEM covering every active face (the scoring bed) | live |
| `build_motf_valid_mask.py` | Where the MOTF sheet can adjudicate, on the MOTF grid | live |
| `build_cn_nj.py` | Curve Number raster for infiltration; `--ksat` = the SSURGO ksat raster for `cnb` | live |
| `bed_rules_landcover.py` | nj3r rule beds R8 / R9 products per bed date: building +10 m height raster (NJDEP 2012 / USA Structures 2025, 3 m), Manning n and curve number from Annual NLCD C1V2 (2012 / 2025) × SSURGO (30 m) | live |
| `build_bed_rules.py` | nj3r rule beds (Step 2): stages masks / base25 / datums / products (R2 lidar, R3 eHydro + BlueTopo + ENC + DEM lower-only, R6 lakes, pass 1, R4 continuity, R5 assumed sections, R7 crossings), the bed date D the only parameter; composer order in `nj_sfincs/bedrules.py` | live |
| `build_subgrid_compose.py` | nj3r subgrid tables (Step 2 / S3) from the rule-bed COMPOSER on each block's rotated lattice (`nj_sfincs/subgrid_compose.py` hooked into `subgrid_parallel`, no hydromt merge): `sfincs_subgrid.nc` + per-level dep / manning (R9 + n 0.02 under water-bed sources) / src (winning source id, uint8) tifs + the merged bed; `--box` = smoke build on the blocks meeting a box; checkpointed (logs/s3_subgrid_2026-12-20/README.md) | live |
| `eurotop_overtopping.py` | EurOtop (2018) mean wave-overtopping q over a front, from a finished run's own toe Hm0 / Tp / zs (segments CSV + crest columns), scenario table (crest ±0.5, Hm0 ±20 %, pre crest, setup-free SWL, vertical wall) + Stockdon R2% check; writes a one-point discharge NetCDF for `Experiment.extra_discharge` (2026-10-17, Deal Lake, `logs/overtopping_2026-10-17/`) | live |
| `build_refinement_v4.py` | v4 quadtree refinement polygons from a readable recipe; diffs names vs v3 | live |
| `build_refinement_nj3.py` | nj3 (3.0.0) refinement: nj2's frozen file (md5-pinned) + the A12 river band at level 4 (12.5 m), MultiPolygons exploded, 57 channel names checked, zmin/zmax ungated | live |
| `build_normal_surface_v4.py` | v4 usual-surface rasters for "depth" maps (`nj_sfincs/normal_surface.py`): VDatum MHHW (m NAVD88, mhhw − tss, along-water fill up the tidal reaches + ≤ 2 km land extension) and the pools of non-tidal NHD lakes (3DEP / NJ 10 ft lidar water surface), the mapped-water mask (NHD river areas + lakes, for `normally_wet`); CO-OPS station check, lake table, coverage → `data/normal_surface_v4/` (2026-10-19) | live |

## Acquire data

| script | what it does | status |
|---|---|---|
| `download_bed_sources_nj3r.py` | `list` / `fetch` every Step 2 bed source with md5 receipts (NED 1/9", 3DEP 1 m, eHydro, ENC, geoid grids, CUDEM extras, NBI, NID, NLD) into `bed_rules_nj3r/raw/` | live |
| `download_usgs_sandy_discharge.py` | River discharge at USGS gauges; the per-domain source lists and area scaling | live |
| `download_usgs_sandy_tidal.py` | USGS tidal water levels for validation | live |
| `download_noaa_sandy_wl.py` | NOAA CO-OPS water levels (forcing anchors + validation) | live |
| `download_sandy_hwms.py` | USGS high-water marks | provenance |
| `download_sandy_motf_extent.py` | FEMA MOTF Sandy surge extent as a raster | provenance |
| `download_sandy_storm_tide_sensors.py` | USGS storm-tide sensor series | provenance |
| `download_aorc_sandy_precip.py` | AORC hourly precipitation | provenance |
| `download_3dep.py` | NJ statewide lidar DEM clip (and 3DEP) | provenance |
| `download_cudem.py` | CUDEM 1/9″ tiles + VRT | provenance |
| `download_gmrt.py` | GMRT offshore bathymetry | provenance |
| `download_nlcd.py` | Annual NLCD 2012 land cover on its own grid | provenance |
| `download_era5_cds.py` | ERA5 10 m wind + pressure | provenance |
| `download_ndbc_sandy_waves.py` | NDBC buoy 44025 waves | provenance |

## Figures

| script | what it does | status |
|---|---|---|
| `plot_mesh_resolution.py` | Side-by-side map of cell size in two meshes, Model 2.1 left and 3.0 right (`reports/figures/mesh_resolution_v21_v30.png`) | live |
