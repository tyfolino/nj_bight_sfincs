# STATUS — live campaign state

**Edit this file in place; keep it under ~150 lines.** It holds what is happening NOW: what is running, what is next,
what is open. When an item closes, its durable fact goes to [FINDINGS.md](FINDINGS.md) (or CLAUDE.md §5 if it is a trap)
and the item is deleted here. Git has the history: `git show 4bd109d:docs/STATUS.md` is the last long version (before the
12-22 trim), `git show d70dd1e:docs/STATUS.md` the campaign log up to 2026-09-29 (FINDINGS cites it as "STATUS <date>").

Last updated: **2026-12-29** — Model 3.0's mesh is FROZEN; Sandy (2012 bed) is scored; Sandy on the 2026 bed is done and read; the wave engine is chosen; the full waves-on Sandy is scored; the repo is trimmed.

▶ **PICK UP (12-28 evening)**
1. ✅ **Wave comparison read (66011113, `logs/wave_engines_2026-12-28/README.md`): the newer engine + our flux fix is CHOSEN** (`up-2c4301b6-seeds-swomp-flux-1-gf11`, full wave area): no false waves in either of its runs; gauges as good as ours, marks lean better (0.260 against 0.321 m, cell level within 100 m, n 163; paired CI includes 0).
2. ✅ **Sandy on the 2026 bed is read** (66023593, `logs/sandy_2026bed_2026-12-28/README.md`): gauges as on the 2012 bed (median +0.002 m over 55, largest −0.095). Lower: Delaware marshes near Prime Hook, 0.1–0.55 m (cause not traced); +0.12 m in the Hackensack Meadowlands.
3. ✅ **Full Sandy with waves ON is read** (66051577, `logs/sandy_waves_nj30_2026-12-29/README.md`, Results): no false waves. Marks 0.285 / −0.013 m (RMSE / bias, median, 50 m, n 163) against 0.465 waves off (real) and 0.317 for 2.1.0 (not shown; the lead is 4 Monmouth marks). Gauges 0.242 m (n 47) against 0.289 waves off and 0.214 for 2.1.0, whose Delaware gauges are lifted by false waves. Rain-off extent CSI 0.820. High at Atlantic City, Point Pleasant Canal, Sea Bright; low on the upper Delaware (ISSUES A3) and in New York harbor. One random wave draw.
4. ✅ Scratch is under its limit (974.5 G on 12-29): December's wave tests, the wave comparison's output and the two `snapwave.upw` are deleted (`logs/scratch_cleanup_2026-12-29/`).

**Model 3.0 now**
- 🔴 **FROZEN 12-28 (user): `nj30`, `nj30_bed2012`, `nj30_bed2026`** (`logs/nj30_freeze_2026-12-28/README.md`). DECISION (user 12-26): no more mesh changes; leftovers (narrow size steps, creek tides, cosmetic patches) go to a later version. Reopen only for a wrong flow path or an unstable run.
- ✅ **Sandy, 2012 bed, waves off, rain on (66005496): marks RMSE 0.465 m** (run 3 0.475, 2.x 0.473; median, 50 m, n 163), bias −0.216; paired vs run 3 −0.009 [−0.044, +0.010], vs 2.x −0.007 [−0.057, +0.038]: no separable difference. MOTF CSI 0.749 / FAR 0.119 (2.x 0.779 / 0.070); extent is read officially on RAIN-OFF runs. Gauge peaks are 3 cm lower than run 3 on average and the NY bays' marks about 5 cm, since the forced levels are interpolated along the line (`logs/sandy_nj30c_2026-12-27/README.md`).
- **Boundary at Cape Henlopen** moved 3 km down the beach and Fairmount Dam in (12-27; ISSUES C7, C8 closed). Known in `accept_domain.py`: one forced cell on beach ground, 49 inflows on dry ground.
- **2026 bed:** registered; soil values = NLCD 2025, written into the template 12-28 (🔴 `scripts/set_template_cn.py` again after any re-stage). Ground rasters (~43 G) not built.
- ✅ **Repo trimmed 12-28 (user):** ~690 finished scripts and tables out of git (`reports/cleanup/retired_scripts_2026-12-28.txt`), 160 old log folders packed (`logs/packed/README.md`), v1.5–v4 out of the code (`git show 5c86c59:<path>` has them); nj2 / nj3 / nj30 proven identical before and after.

**Tests behind the mesh:** creek mesh (`logs/creek_mesh_2026-12-23/README.md`; `nuviscfac` 1 is OUT, it breaks the Battery's tide), wave storm test (`logs/wave_storm_2026-12-23/README.md`: damping does not cure the Delaware spike; the long-wave source built inside the call cures the drop off Monmouth but raises long waves coast-wide), the rebuild (`logs/rebuild_nj30_2026-12-22/README.md`), Fable review 12-26 (`logs/fable_review_2026-12-26/REPORT.md`: no blocker).

▶ **PLAN (user 12-22), issue by issue in [ISSUES_3.0.md](ISSUES_3.0.md):** tests → ONE rebuild as the new domain `nj30` (registered, `building`; beds 2012 + 2026 → rules → mesh → tables → 6 h slosh check → `accept.txt`) → Fable review → Sandy waves OFF (its pre-storm day is the tide check at the gauges) → freeze (user) → Sandy waves on / rain-off. The gauges are the freeze test, Sandy's peak judged with waves ON. Write ONE tide score before that run (audit).
✅ **Independent audit before the rebuild (12-23, `logs/fable_review_2026-12-23/REPORT.md`; main numbers reproduced, `logs/murderkill_2026-12-23/`):** nothing broken in the rebuild job. It found that the engine multiplies viscosity by `nuviscfac` = 100 (default) wherever the cell size changes, which damps the narrow creeks (ISSUES B1, C6). Not covered: the chart rule, MOTF scoring, the Shark rule.

**Before the freeze (12-21 … 12-23, on `nj3r`):**
- ✅ **Run 3 (65712104, waves off; `logs/nj3r_bed2012c_2026-12-21/`):** mark 6061 obs 2.50, 2.x 2.48, run 2 2.14 → **2.38 m**; Newark Bay bias −0.128 → −0.043 (n 8). Overall unchanged: RMSE 0.475 (run 2 0.475, 2.x 0.473; median, 50 m, n 163), paired vs run 2 −0.0005 [−0.0031, +0.0021], vs 2.x +0.002 [−0.026, +0.033]. Engine weir u/v 5368 = predicted. Pre-storm tide range below 0.7 of observed at 5 gauges (ISSUES B1).
- (Superseded 12-29 by item 3 above.) **Waves-on 3.0 (65680919, OLD 2012b bed) scored worse than 2.1.0 (`logs/waves_diag_2026-12-22/README.md`).** Marks RMSE 0.377 vs 0.317 (median, 50 m, n 163), paired +0.061 [+0.002, +0.143]; gauge peak error RMSE 0.337 vs 0.152. Gauges: nearly all one wave spike at hour 48 in the Delaware Bay mouth. Marks: lost overtopping at 4 Monmouth marks (78 %); the other 138 are slightly better than 2.1.0's. Rain-off MOTF: CSI 0.816 / FAR 0.025.
- ▶ **Wave work 12-23 (ISSUES A1, A2):** no setting tried so far cures the spike: `miche`, 400 iterations (65733947: a null input change removed it too), new breaking formulas (65476805, `logs/breaking_fix_2026-12-18/README.md`: targets missed, `gammax` 2 stays a stated safeguard), a steepness ceiling in the final cap (`logs/steepness_cap_2026-12-23/README.md`). The cause is seen: the solver CYCLES over a few cells of the Delaware channel (3 → 15 → 4.5 m, every 3 iterations) and stops wherever iteration 50 falls. The Monmouth marks are mostly NOT the dune (`logs/dune_marks_2026-12-23/README.md`) but a lower water peak at the shore; long waves there drop at hour 48 (1.39 → 0.31 m). Suspects, not proven over a storm: the long-wave source is built from the PREVIOUS hourly call, and the cycling inflates the scale that decides when cells are finished. Both were tested over the storm (65793320) with the test engine miche-4 (switches off = the premier's engine, byte for byte): the first is right, the damping does not help.
- ✅ **Mesh buffer (user 12-22): 25 m patches at developed waterfronts carried 100 m further, only where the bed is −20…+1 m** (`logs/mesh_buffer_2026-12-22/README.md`): noisy water 0.90 → 0.12 %, ~+4 % faces (estimate). It STAYS after the 12-23 check: `nuviscfac` 1 without it leaves 0.25 % (limit 0.2; `logs/creek_mesh_2026-12-23/README.md`). Meshed in `nj30`.
- ✅ **Time step: `alpha` stays 0.5 (user 12-22; `logs/alpha_2026-12-21/README.md`).**
- ✅ **Upstream engine read (`logs/engine_upstream_2026-12-21/README.md` §7):** the ported parallel wave sweep is bit-identical to the serial build on nj3r, 1 h cut 4,760 → 359 s. On nj2w even the serial build does not repeat to the last digit (zs ≤ 2.4e-7 m; cause open). 🔴 Upstream still makes wave spikes: peak-cut hm0 max / face-hours above 10 m = 81.6 m / 6,983 with `gammax` 2, against 13.7 m / 2,248 for our engine, so the 3.0 engine is not settled.
- **DECISIONS still standing (user 12-21):** MOTF is read on RAIN-OFF runs; 3.0 only (no fresh 2.0 rain-off twin); waves on miche-2; Shark throat rule C-T. **WATCH:** a waves-on bay Δ < 0.1 m is unresolved; the 3.0 wave area is 5.8 M nodes vs 3.4 M; `scripts/tide_assets.py` + `mhhw_maps.py` are still rotation-blind (switch to `core.north_up_grid` before any nj3r product); no 3.0 null copy.
- **Later:** `waves.slurm`'s two `-o` lines; S4 printout; S5 records; Hereford (known gap); report the upstream Neumann start-of-sweep race (user's call).
- **Chart rule (R3), live in both beds since 12-22 (`logs/chart_rule_2026-12-21/README.md`; cause `logs/nybays_3v2_2026-12-21/README.md`):** where the DEM stands more than 0.25 m above a chart depth area's shallow limit, the bed = the mean of the nearest soundings (≤ 1 km, same area), else the capped middle of the range. Rivers vs withheld surveys RMSE 1.32 → 1.04 m. Left-overs settled (`logs/bed_leftovers_2026-12-21/README.md`); the Cohansey waits for the tide-only run. Marks 6154 / 6155 in the NY bays gap are a scoring artefact and the known Keansburg pocket.

## Running (12-29 15:30): nothing. GPU flow + CPU waves: tested, slower than CPU with 16 cores (0.67x), one 10-15 cm patch not traced; stay on CPU (`logs/gpu_waves_2026-12-28/README.md`)

- **Tide-only run DONE 12-22** (2012b bed; 65685012 + resume 65732920; WHOLE; `logs/nj3r_tide_2026-12-21/README.md` "Result"): 13 of 14 NOAA stations within 0.93–1.01 of the predicted range. New Castle's gauge point moves for `nj30` (`logs/gauge_points_2026-12-22/`). 🔴 Never resubmit `tide.slurm`: it wipes the run.
- **Smoothed 25 m coastal band ADOPTED (user 12-22)** for the next nj3r mesh (`logs/surf_zone_2026-12-22/README.md`; `build_refinement_rules.py --surf smooth`, now the default): meshed in `nj30`, no storm run yet.
- **Fable review of the grid rows and bed rules READ (12-22, `logs/fable_review_2026-12-22/REPORT.md`):** both new grid rows are sound. Dammed lakes (610, 10.3 km²; Union Lake pool +8.1 m, model bed −0.2) are treated as tidal; rule changed (user 12-22): tidal only if the lidar pool is ≤ MHHW + 0.25 m; not built yet. 🔴 Order for the rebuild: beds → `bed25` + Step 1 arrays (still 12-20, before the chart rule) → refinement file → mesh → tables → 6 h cut.
- **Disk: scratch 974.5 G of 1 T soft (12-29, after the clean-up).** Over the soft limit writes fail after 7 days. What other folders would free: `python logs/sandy_nj30_2026-12-26/scratch_groups.py` (edit its list).

## Goal 1: the rule-built Model 3.0 grid (user 12-19) — everything else is parked until it exists

A grid that fits in one methods paragraph + short tables: rules on public data, no hand edits (dated, citable structures
are OK as rows). Aim = the premier NJ compound-flood model. Design `logs/grid_rules_2026-12-19/SYNTHESIS.md`, as frozen
`logs/grid_rules_2026-12-20_rulebed/`, `logs/nj3r_freeze_2026-12-20/README.md`.

**Decisions in force (user 12-19 unless dated):**
- Computed area = everything the sea can reach below NACCS Sandy + 3 m, + 500 m, plus every catchment draining into it, below
  the gauges. Rivers enter AT their gauges, no area scaling. Edge cells closed below the fill level, open above.
- Offshore line kept. SnapWave area = all ocean-connected water + 1 km, no wave lines. Built-up refinement in every state.
- 12.5 m cells on river channels narrower than 25 m; no 6.25 m (12-01).
- Every rule applies to BOTH beds; the bed date is the only parameter. ONE pre-Sandy bed and ONE "December 2026" bed (as built
  by Dec 2026, with an in / out table for partly built works), then simulations (12-01).
- 2012-bed land = pre-Sandy USGS 1/9″ lidar (12-14, `logs/presandy_land_2026-12-01/README.md`).
- Structures = the dated registry (`logs/structures_registry_2026-12-01/`): NLD levees in ALL sets; Overpeck dam open as a row;
  gates SHUT for storms, OPEN for inundation runs (12-01); Gloucester culverts adopted, Pond Creek has no geometry yet (12-18).
- Footprints: one dataset per bed, NJDEP 2012 / USA Structures 2025, no guards.
- Waves: flux form, cold start, `gammax` 2 as a stated numerical safeguard (12-18, FINDINGS §64). Engine: upstream's latest
  + our seeds, sweep and fixes (12-18).
- No Sandy-specific tuning; the Hell Gate offset is not adopted (11-22 / 11-24).
- Known gap in the C&D canal: still one support point (`logs/nj3r_tide_2026-12-21/README.md` §1, ~1 cm, inferred).

## Where the released models stand

- **2.0.1** = the poster / site / abstract numbers. **2.1.0** solved + read 12-01, a wash against it (RMSE 0.317 vs 0.318;
  median, 50 m, n 163; `logs/paper_read_2026-12-01/READ_sandy.md`). 1.x is retired. `docs/MODEL.md`, `CHANGELOG.md`; every
  domain and fingerprint: [DOMAINS.md](DOMAINS.md).
- **2.1.0's two wave spikes** (the Highlands start-up; hm0 23.5 m at the Narrows in the rain-off twin): before reading a
  waves-on Δ in the NY bays run `logs/paper_read_2026-12-01/hm0_spikes.py`.

## Paper 1 (parked behind goal 1)

- Scope = the model + Sandy + some SLR; FIAT and energy sites out (user 11-30). `reports/paper_plan_2026-11-30.md`. Validation
  storms Sandy + Irene + Nor'Ida (2012 bed), Dec 2022 (2026 bed) (11-24); Nor'Ida needs ~12 GB of NACCS blend wind.
- Frozen scoring protocol `data/validation_nj2/protocol_2026-11-30/`, keys `p26_*`. Epoch +0.115 m = a sensitivity pair only;
  SLR today = uniform 0.233 m. The 2.1.0 paper runs were cancelled 12-01; scripts carry over to 3.0
  (`logs/paper_runs_2026-11-30/README.md`). Audit `logs/paper_audit_fable_2026-11-30/SYNTHESIS.md`.

## Open questions that carry over to 3.0

- **Noisy water on cut banks:** faces holding a sliver of deep channel, in 1.0.0 too (`logs/ak_noise_2026-11-02/README.md`); on 3.0
  most of it sits on resolution jumps (the mesh-buffer test).
- **Delaware low-water deficit:** at the mouth it is the NACCS forcing (`logs/delaware_lowwater_2026-10-27/`); its growth upriver
  (−0.3 → −0.6…−1.0 m at the storm low, Ship John → Newbold) is open.
- **Tide range too small in the narrow creeks (ISSUES B1):** Newport, Greenwich, Murderkill Frederica, Sluice Creek; the class is 225 km² of tidal water. 2.x has the same weakness at Frederica. Two causes: assumed beds
  (the river test 65743696: slope and width tie, slope is simpler; Greenwich 0.63 → 0.99, but Sluice Creek → 1.35, too much) and the ×100 viscosity at cell-size changes. User 12-23: wary of changing the engine's
  physics, so the mesh is the preferred fix. 🔴 Watch: the slope bed makes South Amboy noisier (0.02 → 0.26 m, hours 3–6 jitter). It comes from the cell-size changes (gone with factor 1), so check it in the rebuild's 6 h run.
- **Cohansey:** its lower reach was several metres too shallow against crowd-sourced soundings
  (`logs/cohansey_sources_2026-10-22/README.md`); no soundings above 39.36 N.
- **Southern back-bay deficit (FINDINGS §57):** the Great Egg inlet sill is a candidate share. Close: a datum check of the seven
  southern USGS stations.
- **NY east bay ~0.2 m low (§50)**; `lower_bay_si_shore` moves the wrong way. Close: per-mark and Narrows Q(t).
- **Marks that do not test the model:** 6133 / 6155 / 6156 (the Keansburg pocket, §38); 6121 / 6122 stay ~2 m low, why the sea does
  not reach the Monmouth lakes is open (§63 (h)); 6044 sits 49 m from the Absecon Creek source (§40, not flagged by the scorer).
- **NY-bay waves-on crest = a seiche phase (§61 (g)):** how much of the wave gain survives a finer `dtwave` is unmeasured.
- **Tide:** no modelled-M2 test of the interior amplification (part 2). Flux cross-sections were never read (Narrows, Rockaway).
- **Wavemaker IG spectrum shift (upstream, untouched):** `dphi = 2π·1e-6/f` moves each component's frequency up by 1e-6/f Hz.
  Draft `docs/upstream/wavemaker_freq_offset_issue.md`; filing = user.
- **Code:** the interior initial-guess remap and per-point boundary direction (§43 / §44) were never built; `motf_metrics` does not
  mask footprints, so a no-buildings CSI is inflated; Wreck Pond mark 6129 is labelled `shark_river`; `metrics.csv` floats are not
  read back after a write; `plots.plot_hwm_residual_panels` peaks at 165 G for six arms.

## Later

- **Present-day bed (Dec 2026):** missing works and exposure notes in `logs/bed2026_audit_2026-12-01/REPORT.md` (PVSC floodwall: traced
  12-14, not yet on a 3.0 mesh; Long Slip's east half is still water in the 3.0 products, checked 12-23; Energy Strong). Decks, walls and survey records: `logs/modern_decks_2026-11-04/`, `logs/walls_inventory_2026-11-04/`,
  `logs/ehydro_datum_2026-11-05/` (our eHydro is right; BlueTopo leaves MLLW unconverted where VDatum has no grid).
- **MHHW + 2 / + 4 ft maps:** both versions sent 11-04, preliminary. They UNDER-flood the river shores and some back bays
  (Greenwich −0.34, Christina −0.45 m); re-run on 3.0. `logs/tide_maps_2026-11-03/README.md`.
- **Power assets / FIAT output:** today's assets on the modern bed (`logs/power_exposure_2026-11-02/README.md`); depth must be
  interpolated to each building's centroid (user 11-05).
- **Synthetic hurricanes on today's coast, like SLOSH (user 11-13):** test Holland and the spiderweb wind; no rain. Open: tracks,
  the ocean boundary, waves on only for the worst track per category (proposed).
- **Erosion coupling (user 12-17)** `logs/morpho_future_2026-12-17/`; **channel-deepening attribution (user 11-05)** needs the
  survey pairs in `logs/ehydro_inventory_2026-11-05/`.
- **Contributions to Deltares (user 11-04):** meteo corner offset, unseeded IG draw, wind direction, NetCDF `inifile`, the wavefront
  sweep, the parallel subgrid builder. After the upstream port.
- **Speed:** GPU works with waves off, 4.0× over 64 threads (`logs/gpu_setup_2026-12-21/`; a 0.31 m timing gap at Hackensack is
  unexplained). Four 16-thread runs side by side give 1.44× the throughput (`logs/threads_2026-12-21/`).
- NCEI: ask for the NJ CUDEM tiles' source metadata; IVERT check of the final beds.

## Disk and cluster

- **Home** 100 G soft / 110 G hard (81 G on 12-23). **Scratch** 1 T soft / 2 T hard, NOT backed up, files unread for 90 days are
  deleted; the durable copy is the desktop pull (`scripts/desktop_pull_backup.sh`), re-run whenever an arm is scored.
- **Camden** (`cmain`, halc*) sees its OWN `/scratch`: stage inputs via home.
- **Maintenance:** every hal / halk node, next **2027-01-12 08:00 → 01-13 23:59**.
- Last cleanup: **2026-12-23** (`logs/scratch_cleanup_2026-12-23/`).

Finished campaigns each have a `logs/<dir>/README.md`.
