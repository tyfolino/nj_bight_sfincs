# Packed log folders
Finished campaign folders that were never in git, packed 2026-12-28 (user: "pack the logs"). Nothing was thrown away: every file was read back out of its archive and matched before the folder was removed.
A doc that cites `logs/<folder>/…` and the folder is not there: look it up here, then from the repo root:

    tar -xzf logs/packed/logs_<month>.tar.gz logs/<folder>

`logs_<month>.md5` lists every file with its checksum. The archives and lists are on home only, not in git. Made by `pack.py` with `folders_2026-12-28.txt`.

| folder | archive month | files | what (first line of its README) |
|---|---|---:|---|
| `dune_lever_2026-09-23` | 2026-09 | 5 |  |
| `engine_gate_2026-09-11` | 2026-09 | 21 |  |
| `engine_gate_2026-09-17` | 2026-09 | 27 |  |
| `great_kills_2026-09-21` | 2026-09 | 22 |  |
| `inland_water_v4_2026-09-29` | 2026-09 | 3 |  |
| `mask_repair_2026-09-22` | 2026-09 | 33 |  |
| `phase4_2026-09-13` | 2026-09 | 10 |  |
| `phase4b_2026-09-17` | 2026-09 | 1 |  |
| `phase8_2026-09-17` | 2026-09 | 13 |  |
| `snapwave_diag_scratch_2026-09-10` | 2026-09 | 6 |  |
| `upstream_2026-09-14` | 2026-09 | 2 |  |
| `v4_design_2026-09-24` | 2026-09 | 9 |  |
| `v4_design_2026-09-25` | 2026-09 | 3 |  |
| `v4_design_2026-09-26` | 2026-09 | 165 |  |
| `v4_design_2026-09-28` | 2026-09 | 451 |  |
| `v4_freeze_2026-09-28` | 2026-09 | 4 |  |
| `v4_gate_2026-09-28` | 2026-09 | 3 |  |
| `v4_gate_2026-09-29` | 2026-09 | 11 |  |
| `wave_boundary_v4_2026-09-29` | 2026-09 | 13 |  |
| `wavemaker_reads_2026-09-20` | 2026-09 | 24 |  |
| `wind_x110_reads_2026-09-22` | 2026-09 | 10 |  |
| `atlantic_city_check_2026-10-20` | 2026-10 | 16 | Atlantic City peak +0.5 m — desk check (2026-10-20) |
| `breach_2026-10-17` | 2026-10 | 8 |  |
| `capped_calls_2026-10-27` | 2026-10 | 8 | Capped SnapWave calls and the Delaware pulse — 2026-10-27 |
| `creek_beds_2026-10-20` | 2026-10 | 25 |  |
| `data_move_2026-10-05` | 2026-10 | 5 |  |
| `det_test_2026-10-09` | 2026-10 | 10 |  |
| `dry_mark_2026-10-20` | 2026-10 | 2 |  |
| `fa_rain_2026-10-20` | 2026-10 | 6 |  |
| `fiat_export_2026-10-29` | 2026-10 | 6 |  |
| `fiat_export_2026-10-30` | 2026-10 | 11 |  |
| `gauge_nudge_2026-10-20` | 2026-10 | 2 |  |
| `great_kills_offset_2026-10-23` | 2026-10 | 77 | Great Kills SSS datum offset: documentary check (2026-10-23) |
| `ig_cap_2026-10-17` | 2026-10 | 25 |  |
| `ig_det_2026-10-15` | 2026-10 | 55 |  |
| `infiltration_2026-10-11` | 2026-10 | 1 |  |
| `lake_flag_trace_2026-10-17` | 2026-10 | 6 |  |
| `lake_start_2026-10-20` | 2026-10 | 2 |  |
| `lakes_facez_2026-10-29` | 2026-10 | 3 |  |
| `lakes_min_2026-10-17` | 2026-10 | 4 |  |
| `modern_bed_2026-10-28` | 2026-10 | 37 | A modern (2026) bed + structures for v4 — data collection, 2026-10-28 |
| `morning_2026-10-06` | 2026-10 | 27 |  |
| `motf_gap_2026-10-11` | 2026-10 | 39 | MOTF extent: the rectangular holes over the Salem County marshes (2026-10-11) |
| `naccs_chs_2026-10-06` | 2026-10 | 3 |  |
| `nobuildings_2026-10-19` | 2026-10 | 4 |  |
| `noinfil_2026-10-08` | 2026-10 | 11 |  |
| `normal_surface_2026-10-19` | 2026-10 | 11 |  |
| `notebook_qc_2026-10-11` | 2026-10 | 8 | Status-notebook QC — 2026-10-11 |
| `one_pager_2026-10-20` | 2026-10 | 10 |  |
| `overtopping_2026-10-17` | 2026-10 | 33 | Deal Lake wave overtopping, as an arm's extra inflow (2026-10-17) |
| `pack_test_2026-10-07` | 2026-10 | 14 |  |
| `premier_2026-10-11` | 2026-10 | 68 |  |
| `pressure_2026-10-07` | 2026-10 | 9 | NACCS-blend vs ERA5-bilinear pressure (2026-10-07) |
| `raritan_2026-10-06` | 2026-10 | 58 |  |
| `rcc_talk_2026-10-30` | 2026-10 | 551 |  |
| `rebaseline_2026-10-15` | 2026-10 | 9 |  |
| `rebaseline_2026-10-19` | 2026-10 | 134 | Phase 4 re-baseline — pre-registration (written 2026-10-19, before any p4 arm has run) |
| `relabel_2026-10-29` | 2026-10 | 1 |  |
| `restage_2026-10-17` | 2026-10 | 5 |  |
| `river_memo_2026-10-02` | 2026-10 | 52 | River-cut policies B and D for v4: what they would cost (2026-10-02) |
| `scratch_survey_2026-10-28` | 2026-10 | 5 | Scratch survey, 2026-10-28 (READ-ONLY: nothing was deleted, moved or opened) |
| `showcase_2026-10-19` | 2026-10 | 74 |  |
| `site_update_2026-10-27` | 2026-10 | 1 | Site update for the Phase 4 premier — DRAFT (2026-10-27, not applied) |
| `snapwave_bed_2026-10-28` | 2026-10 | 33 |  |
| `snapwave_parallel_2026-10-28` | 2026-10 | 30 | Parallel SnapWave, bit-identical: design + first prototype (2026-10-28) |
| `snapwave_wavefront_2026-10-29` | 2026-10 | 9 | Parallel SnapWave step 2: the wavefront sweep (nj-swomp-2), 2026-10-29 |
| `soil_moisture_2026-10-11` | 2026-10 | 13 | Antecedent soil state for Sandy (model start 2012-10-28 00 UTC), 2026-10-11 |
| `stn_marks_2026-10-20` | 2026-10 | 85 | STN records for ten Sandy high-water marks (2026-10-20) |
| `swz_band_2026-10-29` | 2026-10 | 11 | swz_band_2026-10-29 — the swz premier's noise band + lake arms |
| `swz_bare_2026-10-30` | 2026-10 | 6 |  |
| `union_lake_2026-10-05` | 2026-10 | 18 |  |
| `upstream_repro_2026-10-26` | 2026-10 | 6 | Upstream reproducibility issue: evidence on Deltares/SFINCS main (2026-10-26) |
| `usgs_gap_2026-10-23` | 2026-10 | 205 | The USGS storm-day hole, 2012-10-29 04:00 → 10-30 04:00 UTC (FINDINGS §60 f) |
| `v4_hot_2026-10-03` | 2026-10 | 18 |  |
| `wave_cost_2026-10-01` | 2026-10 | 21 |  |
| `wave_cost_2026-10-02` | 2026-10 | 33 |  |
| `wave_cost_2026-10-03` | 2026-10 | 10 |  |
| `wave_setup_2026-10-03` | 2026-10 | 4 |  |
| `wavemaker_v4_2026-10-17` | 2026-10 | 69 | The v4_refreeze wavemaker line (2026-10-17) |
| `waves_swing_2026-10-07` | 2026-10 | 13 | The hourly-wave "bay swing" — what it is (2026-10-07, from existing his output) |
| `weekly_2026-10-06` | 2026-10 | 1 |  |
| `wind_naccs_blend_2026-10-06` | 2026-10 | 22 | NACCS → ERA5 blended wind + pressure for v4 (2026-10-06) |
| `wm_repeat_2026-10-19` | 2026-10 | 31 | v4 wavemaker repeat test, 6 h cut (2026-10-19) |
| `wmseed_2026-10-17` | 2026-10 | 14 |  |
| `wreck_pond_band_2026-10-20` | 2026-10 | 18 | Wreck Pond: the "band" across the east end, and what holds HWM 6129 (2026-10-20) |
| `ak_jumps_2026-11-12` | 2026-11 | 15 | Arthur Kill hour-to-hour jumps in Model 1.1.0, 2026-11-12 (read-only diagnosis) |
| `bank_face_sweep_2026-11-15` | 2026-11 | 83 | Bank faces that read a too-high tide: domain-wide size + effect on the power-site counts (2026-11-15) |
| `barnegat_tide_2026-11-04` | 2026-11 | 87 | Why does Barnegat Bay's tide read too large? (2026-11-04) |
| `baseflow_check_2026-11-29` | 2026-11 | 44 | Is the base-flow stage lift real? (2026-11-29, read-only check) |
| `bed2026_cn_2026-11-18` | 2026-11 | 3 |  |
| `bed_audit_2026-11-05` | 2026-11 | 257 |  |
| `bed_envelope_2026-11-07` | 2026-11 | 12 | Source-envelope detector: prototype (2026-11-07) |
| `chart_check_2026-11-07` | 2026-11 | 27 | NOAA chart vs our beds at the five 11-07 eye-check sites |
| `consolidation_2026-11-03` | 2026-11 | 1 | Phase 1 step 2: the data move, what must still resolve afterwards |
| `consolidation_2026-11-07` | 2026-11 | 14 | Phase 1 consolidation, second half (2026-11-07, empty queue) |
| `cora_check_2026-11-24` | 2026-11 | 16 | CORA water level: coverage, candidate storms, trust test (2026-11-24) |
| `crests_2026-11-09` | 2026-11 | 138 | The 25 MOTF blockage crests, located (2026-11-09) |
| `csi_dip_2026-11-18` | 2026-11 | 18 | Why Model 2.0's FEMA MOTF score is lower than 1.1.0's (2026-11-18) |
| `csi_dip_design_2026-11-22` | 2026-11 | 73 | Harbour CSI dip: what would separate "the computed harbour delivers less surge" from other causes (2026-11-22) |
| `dec2022_run_2026-11-28` | 2026-11 | 29 | Dec 2022 nor'easter on Model 2.0.1, 2026 bed (2026-11-28) |
| `denoised_mhhw_2026-11-23` | 2026-11 | 118 | De-noised tidal high water (MHHW) + power-site scorer (2026-11-23) |
| `fable_audit_2026-11-23` | 2026-11 | 11 | Independent audit of the 2026-11-23 work (Fable, 11-23 evening) |
| `fiat_geotiffs_2026-11-13` | 2026-11 | 34 | FIAT flood-depth GeoTIFFs from bare ground, and depth at each building (2026-11-13) |
| `final_bed2026_2026-11-27` | 2026-11 | 82 | Final 2026 bed candidates: one calm spring-tide job, two arms (2026-11-27) |
| `final_bed_sandy_2026-11-28` | 2026-11 | 28 | Sandy on the final 2026 bed (2026-11-28; BED_QUALITY step 4) |
| `final_validation_2026-11-28` | 2026-11 | 55 | Final 2026-bed tide validation (2026-11-28) |
| `gallery_2_0_2026-11-18` | 2026-11 | 2 |  |
| `hackensack_sills_2026-11-27` | 2026-11 | 71 | Why the upper Hackensack drains too slowly: sills, marsh storage, or both? (2026-11-27) |
| `home_trim_2026-11-07` | 2026-11 | 1 | Home trim survey (2026-11-07, read-only: nothing was deleted, moved, linked or submitted) |
| `housekeeping_2026-11-16` | 2026-11 | 3 | Housekeeping drafts (2026-11-16) |
| `housekeeping_2026-11-17` | 2026-11 | 3 | Housekeeping 2026-11-17 |
| `housekeeping_2026-11-18` | 2026-11 | 3 | Scratch housekeeping (2026-11-18 → 11-22) |
| `hudson_design_2026-11-02` | 2026-11 | 62 | Hudson + Upper Bay extension: design memo (Model 2.0), 2026-11-02 |
| `irene_run_2026-11-24` | 2026-11 | 55 | Hurricane Irene (Aug 2011) on Model 2.0.0, 2012 bed: code + run, prepared (2026-11-24) |
| `modern_audit_triage_2026-11-07` | 2026-11 | 55 | Verdicts: modern b (2026) bed, top relevance FIX sites (2026-11-07) |
| `modern_bed_2026-11-01` | 2026-11 | 23 | Modern bed: calm runs, 2026-11-01 |
| `modern_bed_checks_2026-11-04` | 2026-11 | 9 | Does the modern (2026) bed have every check the 2012 bed has? Gap audit + plan (2026-11-04) |
| `moonachie_2026-11-09` | 2026-11 | 127 | Moonachie, Little Ferry, Carlstadt, Secaucus: how Sandy got in, and does Model 1.1.0 miss it? (2026-11-09) |
| `motf_classify_2026-11-07` | 2026-11 | 44 | Statewide MOTF miss / false-alarm classification, Model 1.0.0 (2026-11-07) |
| `naccs_storms_2026-11-22` | 2026-11 | 17 | More NACCS storms on Model 2.0: what we have, what Irene needs, run plan (2026-11-22) |
| `newport_datum_2026-11-05` | 2026-11 | 2 | Christina USGS gauges: the 2012 data are NGVD29, read as NAVD88 (2026-11-05) |
| `nj2_waveson_prep_2026-11-16` | 2026-11 | 62 | Model 2.0's first waves-on Sandy run: prep (2026-11-16) |
| `noaa_cuts_2026-11-23` | 2026-11 | 143 | NOAA tide at Model 2.0's two New York forced cuts + a short A/B, 2026-11-23 |
| `normalweather_weir_2026-11-27` | 2026-11 | 8 | Normal-weather weir file + NW bulkhead + Sea Bright seawall (2026-11-27) |
| `notches_2026bed_2026-11-24` | 2026-11 | 63 | Coastal "notches" on the 2026 bed: triage (2026-11-24) |
| `ops_data_2026-11-23` | 2026-11 | 5 | Operational data list for the postdoc (2026-11-23) |
| `passaic_tide_2026-11-27` | 2026-11 | 5 | Passaic tide, calm run, 2026 bed (2026-11-27) - diagnosis only |
| `poster_audit_2026-11-15` | 2026-11 | 5 | Poster claims audit, 2026-11-15 |
| `poster_diagnostics_2026-11-13` | 2026-11 | 10 | Poster diagnostics, 2026-11-13: gauge peaks and "waves matter" |
| `relevance_flowaround_2026-11-12` | 2026-11 | 4 | A flow-around term for the bed-fix relevance score (design note, 2026-11-12) |
| `river_drain_2026-11-02` | 2026-11 | 232 | Rivers that "don't drain" (Phase 2B, 2026-11-02) |
| `run_records_2026-11-03` | 2026-11 | 526 |  |
| `runs_2_0_followup_2026-11-18` | 2026-11 | 55 | Model 2.0 follow-up: re-score, Hell Gate forcing test, 2026-bed run, ONE job (prepared 2026-11-18) |
| `scoring_2026-11-07` | 2026-11 | 9 | Scoring 2026-11-07 (job 63666636, `score.slurm`) |
| `scratch_cleanup_2026-11-06` | 2026-11 | 5 | Scratch cleanup, 2026-11-06 (user-approved) |
| `scratch_cleanup_2026-11-23` | 2026-11 | 4 | Scratch cleanup, 2026-11-23 (user go) |
| `scratch_survey_2026-11-04` | 2026-11 | 3 | Scratch survey (2026-11-04, read-only) |
| `scratch_survey_2026-11-12` | 2026-11 | 26 | Scratch survey (2026-11-12, read-only) |
| `scratch_survey_2026-11-24` | 2026-11 | 10 | Scratch + OneDrive, 2026-11-24 |
| `scratch_survey_2026-11-29` | 2026-11 | 7 | Scratch survey, 2026-11-29 (read-only) |
| `shrewsbury_waves_2026-11-18` | 2026-11 | 28 | South Shrewsbury: are waves putting too much water in, and by which path? (2026-11-18) |
| `site_fixes_2026-11-24` | 2026-11 | 9 | Gauge scoring fixes for the public gallery (2026-11-24) |
| `site_v1_1_2026-11-09` | 2026-11 | 1 |  |
| `slr_spatial_2026-11-24` | 2026-11 | 16 | How much does sea-level rise differ between Delaware Bay, the Jersey coast and NY Harbor? (2026-11-24) |
| `spinup_test_2026-11-23` | 2026-11 | 57 | Spin-up lead test (2026-11-23) |
| `still_maps_2026-11-02` | 2026-11 | 9 |  |
| `subgrid_parallel_2026-11-04` | 2026-11 | 39 | Parallel subgrid rebuild ("swomp-ify" the subgrid), 2026-11-04 |
| `support_point_offsets_2026-11-24` | 2026-11 | 6 | Per-support-point boundary offsets (2026-11-24) |
| `swz_read_2026-11-01` | 2026-11 | 108 | Paired reads on the swz premier, 2026-11-01 (job 63385437, no failed steps) |
| `tidal_reach_2026-11-09` | 2026-11 | 31 | Tidal reach, model vs independent sources, both beds (BED_QUALITY step 1B), 2026-11-09 |
| `tide_repair_2026-11-02` | 2026-11 | 11 | Tidal twin repair, 2026-11-02 |
| `underpass_sweep_2026-11-05` | 2026-11 | 26 | Overland-underpass sweep (2026-11-05) |
| `v1_1_build_2026-11-04` | 2026-11 | 7 | v1.1 combined flow bed, built ahead of the reads (2026-11-04) |
| `v1_1_premier_2026-11-06` | 2026-11 | 38 | Model v1.1 premier: build prep (2026-11-06) |
| `v1_1_read_2026-11-06` | 2026-11 | 16 | Model v1.1 read + tag kit (2026-11-06) |
| `v2_0_1_2026bed_2026-11-27` | 2026-11 | 16 | Model 2.0.1 on the 2026 bed (2026-11-27 → 28) |
| `v2_prefreeze_2026-11-03` | 2026-11 | 24 | Model 2.0 pre-freeze checks: Hudson + Upper Bay (2026-11-03) |
| `v2_validation_2026-11-03` | 2026-11 | 18 | Model 2.0 validation data: high-water marks and MOTF on the Hudson + Upper Bay extension (2026-11-03) |
| `paper_tables_2026-12-01` | 2026-12 | 82 | Paper tables on Model 2.1.0 (2026-12-01) |
| `snapwave_niter400_read_2026-12-14` | 2026-12 | 32 | Read of the `wave-niter400` arm (2026-12-14) |
