# STATUS — live campaign state

**Edit this file in place; keep it under ~150 lines.** It holds what is happening NOW: what is running, what is next,
what is open. When an item closes, its durable fact goes to [FINDINGS.md](FINDINGS.md) (or CLAUDE.md §5 if it is a trap)
and the item is deleted here. Git has the history: `git show 4bd109d:docs/STATUS.md` is the last long version (before the
12-22 trim), `git show d70dd1e:docs/STATUS.md` the campaign log up to 2026-09-29 (FINDINGS cites it as "STATUS <date>").

Last updated: **2026-12-22 evening** — the one rebuild of 3.0 is written; river and wave tests running.

▶ **PICK UP (12-22 evening).** 1. River test 65743696 (~19:00): read `logs/river_test_2026-12-22/read_test.txt` against the pick rule in its README; the user picks the river rule. 2. Submit the rebuild with it (`logs/rebuild_nj30_2026-12-22/README.md`: write the md5 file, `R5MODE`, `--mail-type=END,FAIL` and the user's address on the command line only; ~2 h estimate; never run end to end). 3. Wave test 65733947 (~23:30): read `logs/wave_test_2026-12-22/out/read_cuts.txt`; the user picks the setting (order agreed 12-22: `miche` → one engine attempt → end the wave area at the Delaware Bay mouth). 4. Scratch is ~21 G over the 1 T soft limit, writes fail after ~12-28; the rebuild adds ~25 G: ask the user what to delete (`engine_gate/breaking_fix_2026-12-18`, 14 G, never read; the river / wave test runs once read).
**Decided 12-22 (user):** the gauges are the freeze test, Sandy's peak judged with waves ON (ISSUES "When 3.0 is frozen"); no 38 h tide run in the rebuild; New Castle's gauge point moves. Both jobs' md5 guards only warn on a requeue, but 65743696 re-reads its scripts as it goes: no edits to the files in its `expected.md5` until it ends.

▶ **PLAN approved (user 12-22), issue by issue in [ISSUES_3.0.md](ISSUES_3.0.md): four jobs.** (1) wave test 65733947, RUNNING since 12-22 15:31; (2) river / lake / bridge test **65743696**, RUNNING since 12-22 15:18 (`logs/river_test_2026-12-22/README.md`, read `read_test.txt`; the pick rule is written there); (3) ONE rebuild, **WRITTEN and dry-checked, not submitted** (`logs/rebuild_nj30_2026-12-22/README.md` has the submit lines): beds 2012 + 2026 → rules → mesh → tables → 6 h slosh check → `accept.txt`, as the new domain `nj30` (registered, `building`), in its own folders. It needs `R5MODE` = the river test's winner; (4) Fable review, then Sandy waves OFF first: its pre-storm day is the tide check at the gauges (no separate tide run, user 12-22), freeze (user), then Sandy waves on / rain-off. Ask the user after (1), after (2) and before the freeze.

**State of 3.0 (12-22): the 2012 bed is rebuilt with the fixed chart rule (`nj3r_bed2012c`, `65ebb17060d3cf19`) and run 3 brings most of the Hackensack surge back. The re-freeze waits for the rebuild.**
- ✅ **Run 3 (65712104, waves off; `logs/nj3r_bed2012c_2026-12-21/`):** mark 6061 obs 2.50, 2.x 2.48, run 2 2.14 → **2.38 m**; Newark Bay bias −0.128 → −0.043 (n 8). Overall unchanged: RMSE 0.475 (run 2 0.475, 2.x 0.473; median, 50 m, n 163), paired vs run 2 −0.0005 [−0.0031, +0.0021], vs 2.x +0.002 [−0.026, +0.033]. Engine weir u/v 5368 = predicted. Pre-storm tide range below 0.7 of observed at 5 gauges (Sluice Creek 0.59, Murderkill 0.60, Christina Newport 0.63, Waretown 0.65, Greenwich 0.67; 2.x had Greenwich 1.11). The 2026 tables are rebuilt too (`_subgrid_nj3r_2026`); no 2026 domain yet.
- 🔴 **Waves-on 3.0 (65680919, OLD 2012b bed) scores worse than 2.1.0 — READ 12-22 (`logs/waves_diag_2026-12-22/README.md`).** Marks RMSE 0.377 vs 0.317 (median, 50 m, n 163), paired +0.061 [+0.002, +0.143]; gauge peak error RMSE 0.337 vs 0.152. Gauges: nearly all ONE wave spike at hour 48 in the Delaware Bay mouth (Cape May 1.25 → 3.23 → −0.60 m in 80 min); the twin without it reads 0.185; 2.1.0 has the spike too. Marks: NOT the spike (5 %) but lost overtopping at 4 Monmouth marks (78 %, mark 6121 alone 62 %; paired without it +0.023 [−0.006, +0.058]); the other 138 marks are slightly better than 2.1.0's. Suspect for both, inferred: SnapWave at its iteration cap (43 of 73 calls, 25 in 2.1.0). ▶ **Wave test RUNNING: job 65733947 (user 12-22, ~8 h; `logs/wave_test_2026-12-22/README.md`, read `out/read_cuts.txt`)** — hours 36–54, as is / null / `snapwave_niter` 400 / `snapwave_nj_miche` 1, before the 2012c premier. niter 400 was no cure on the 2.1.0 mesh (12-14 read). Rain-off MOTF: CSI 0.816 / FAR 0.025 (2.1.0's published row, before the scorer fix: 0.815 / 0.036).
- ▶ **Mesh-fix test READ (65733522, 12-22; `logs/mesh_buffer_2026-12-22/README.md` "Result"):** 25 m patches at developed waterfronts carried 100 m further cut the noisy water 0.90 → 0.12 % (200 m no better). **ADOPTED (user 12-22): 100 m, only where the bed is −20…+1 m** (now the default in `build_refinement_rules.py`): ~+4 % faces (estimate) instead of +8.6 %, time step kept; not meshed or run yet. Next: ONE new mesh with it + the smoothed coastal band + whatever the Fable review (`logs/fable_review_2026-12-22/`) turns up, the same 6 h cut on it, then freeze.
- ✅ **Time step: `alpha` stays 0.5 (user 12-22; `logs/alpha_2026-12-21/README.md`).**
- ✅ **Upstream engine read (`logs/engine_upstream_2026-12-21/README.md` §7):** the ported parallel wave sweep is bit-identical to the serial build on nj3r, 1 h cut 4,760 → 359 s. On nj2w even the serial build does not repeat to the last digit (zs ≤ 2.4e-7 m; cause open). 🔴 Upstream still makes wave spikes: peak-cut hm0 max / face-hours above 10 m = 81.6 m / 6,983 with `gammax` 2, against 13.7 m / 2,248 for our engine, so the 3.0 engine is not settled.
- **DECISIONS still standing (user 12-21):** MOTF is read on RAIN-OFF runs; 3.0 only (no fresh 2.0 rain-off twin); waves on miche-2; Shark throat rule C-T. **WATCH:** a waves-on bay Δ < 0.1 m is unresolved; the 3.0 wave area is 5.8 M nodes vs 3.4 M; `scripts/tide_assets.py` + `mhhw_maps.py` are still rotation-blind (switch to `core.north_up_grid` before any nj3r product); no 3.0 null copy.
- **Later:** `waves.slurm`'s two `-o` lines; `nj3r_bed2026` domain; S4 printout; S5 records; Hereford (known gap); report the upstream Neumann start-of-sweep race (user's call).
- **Chart rule (R3), live in both beds since 12-22 (`logs/chart_rule_2026-12-21/README.md`; cause `logs/nybays_3v2_2026-12-21/README.md`):** where the DEM stands more than 0.25 m above a chart depth area's shallow limit, the bed = the mean of the nearest soundings (≤ 1 km, same area), else the capped middle of the range. Rivers vs withheld surveys RMSE 1.32 → 1.04 m. Left-overs settled (`logs/bed_leftovers_2026-12-21/README.md`); the Cohansey waits for the tide-only run. Marks 6154 / 6155 in the NY bays gap are a scoring artefact and the known Keansburg pocket.

## Running (12-22 evening): 65743696 river test, 65733947 wave test (see PICK UP)

- **Tide-only run DONE 12-22** (2012b bed; 65685012 + resume 65732920; WHOLE; `logs/nj3r_tide_2026-12-21/README.md` "Result"): 13 of 14 NOAA stations within 0.93–1.01 of the predicted range. New Castle's gauge point moves for `nj30` (`logs/gauge_points_2026-12-22/`). 🔴 Never resubmit `tide.slurm`: it wipes the run.
- **Smoothed 25 m coastal band ADOPTED (user 12-22)** for the next nj3r mesh (`logs/surf_zone_2026-12-22/README.md`; `build_refinement_rules.py --surf smooth`, now the default): not meshed or run yet.
- **Fable review of the grid rows and bed rules READ (12-22, `logs/fable_review_2026-12-22/REPORT.md`):** both new grid rows are sound. Dammed lakes (610, 10.3 km²; Union Lake pool +8.1 m, model bed −0.2) are treated as tidal; rule changed (user 12-22): tidal only if the lidar pool is ≤ MHHW + 0.25 m; not built yet. 🔴 Order for the rebuild: beds → `bed25` + Step 1 arrays (still 12-20, before the chart rule) → refinement file → mesh → tables → 6 h cut.
- **Disk: scratch 1.021 T on 12-22 16:18, 1 T soft limit, 6 days of grace** (see PICK UP 4).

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
- **Tide range too small in four creeks (12-22, `logs/creek_sills_2026-12-22/README.md`):** Christina Newport, Greenwich, Murderkill Frederica, Sluice Creek (Waretown mild, not traced). No sill: kilometres of ASSUMED bed 0.9–1.2 m below MLLW. Sandy's peaks there are fine (within 0.17 m, better than 2.x); calm high tides are not. A Fable review found it is the whole class (225 km² of tidal water under-ranged), not four creeks. **In test (65743696):** 2.x's rule for every tidal river (slope from the last measured depth to a floor at the head of tide, shaped section), floor 1.2 m vs by width (1.2 / 1.5 / 1.7 / 2.6 m). Sluice
  Creek's bed was assumed (pool at −0.24 m; observed lows reach −0.43).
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

- **Present-day bed (Dec 2026):** missing works and exposure notes in `logs/bed2026_audit_2026-12-01/REPORT.md` (PVSC floodwall, Long
  Slip fill, Energy Strong). Decks, walls and survey records: `logs/modern_decks_2026-11-04/`, `logs/walls_inventory_2026-11-04/`,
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

- **Home** 100 G soft / 110 G hard (80.5 G on 12-22). **Scratch** 1 T soft / 2 T hard, NOT backed up, files unread for 90 days are
  deleted; the durable copy is the desktop pull (`scripts/desktop_pull_backup.sh`), re-run whenever an arm is scored.
- **Camden** (`cmain`, halc*) sees its OWN `/scratch`: stage inputs via home.
- **Maintenance:** every hal / halk node, next **2027-01-12 08:00 → 01-13 23:59**.
- Last cleanup: **2026-12-22** (`logs/housekeeping_2026-12-22/`).

Finished campaigns each have a `logs/<dir>/README.md`.
