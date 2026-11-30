# Changelog

Model versions (CLAUDE.md §6): 1.0.0 = the frozen swz premier; 1.x = fixes that keep the mesh and name a
fingerprint; 2.0 = a new mesh. The model card is [docs/MODEL.md](docs/MODEL.md).

## 2.1.0 — final beds FROZEN 2026-11-30 (run set submitted; tag when read)

Version label 2.1.0 (user 2026-11-30: new beds + river forcing + structures on the same mesh = a minor version). Decision D1 (user 2026-11-30, `logs/paper_audit_fable_2026-11-30/SYNTHESIS.md`): rebuild BOTH
beds by one method so they differ only by survey dates; register each as its own domain (new face `z`, new sha); run the
paper set once on it. Build: `logs/final_beds_2026-11-30/`, job 64603171 (hal0406): built table = prediction on every face / link, river gates pass, fingerprints as registered.

| | 2012 bed | present-day (2026) bed |
|---|---|---|
| domain | `nj2w_bed2012_final`, `faces=5181372 boundary_edges=4367 sha=71c9af048f8e2e02` | `nj2w_bed2026_final`, same counts, `sha=9f29b7aa86148b43` |
| bed table | `_subgrid_nj2_2012_final3` | `_subgrid_nj2_2026_final2` (unchanged: neither 2012 addition applies) |
| engine weir u/v | read from the run set (2.0.1: 3,994) | read from the run set (2.0.1: 4,057) |

**Bed (vs 2.0.1):**
- The six final2 channel paints on BOTH beds, lower-only, painted last: `hackensack_h03725_v1` (NOS H03725 1915 via
  BlueTopo), `hackensack_drgare1971_v2` (1971 dredged depth, −4.38 m), `hackensack_route3_enc_v1` (Route 3 floor −6.0 m),
  `raritan_upper_channel_v2` (dredged areas 1956 / 1962 / 1988 + the Sayreville bend corridor and slot), `cooper_drgare1980_v1`
  (−2.75 m), `bigtimber_clements_slot_v1` (`logs/bed_fixes_2026-11-29/`). Waves-off pair on the 2012 bed: HWM ΔRMSE
  −0.0000 [−0.0008, +0.0008] (median, 50 m, n 163); 2026-bed spring tide: Hackensack Σ|ratio − NOAA| 1.294 → 0.755.
- 2012 bed: the dune / seawall NOTCH overlay (raise-only, 22 stretches, 8.6 ha; `logs/seawall_fix_2026-11-22/`; HWM
  ΔRMSE −0.0009 [−0.0043, +0.0021] when tested as an arm).
- 2012 bed: the water rule, option A (user 11-30): inside NHD-mapped water only (lakes excluded), outside the bed's own
  date-matched surveys, a lower 2015–2024 lidar value replaces the DEM's flat water surface, lower-only, painted first.
  87.8 km² lowered (mean −0.80 m; 63.5 km² Delaware). Area where the 2012 bed connects > 0.5 m higher than the 2026
  bed: 655 → 547 km² (the rest is dates). Option B (also below-MHHW marsh, ~290 km²) rejected: it imports post-Sandy marsh.
- New face `z` on both beds (2.0.1's SnapWave bed was the base bed's).

**Forcing (user 11-30):** Sandy river inflow from USGS 15-min values (54 of 61 gauges; 7 small creeks daily means at local
noon) instead of daily means stamped at 00:00, which led the flow by ~16 h and carried 387 vs 320 Mm³ over 10-28 → 10-31
(`logs/paper_runs_2026-11-30/rivers/`); premier arms named `…+river-iv+…`. **Not model changes:** the scoring protocol frozen as id
lists (D4, `data/validation_nj2/protocol_2026-11-30/`); the +0.115 m epoch term as a sensitivity pair only (D2); SLR
"today" = one uniform STAP-2026 level (D3).

## 2.0.1 — 2026-11-27 (adopted; not tagged)

Same mesh, domains, fingerprints, beds, forcing and engine as 2.0.0 (`nj2w_bed2012` `0f87265091209585`, `nj2w_bed2026`
`f63e8ff0a984c598`; `_subgrid_nj2_2012` / `_subgrid_nj2_2026`; `hpc/production_engine.txt`). Structures only, plus the
calm-run configuration. `nj_sfincs/premier.py` `PREMIER_ARMS` names the 2.0.1 arms; `MODEL_VERSION` still read "2.0.0"
on 11-30 (set it in the freeze pass).

**Structures:**
- **Sea Bright – Monmouth Beach seawall as a weir line, both beds** (user 2026-11-27; `logs/seabright_fable_2026-11-23/`):
  two polylines, 40.309–40.395 N, crest = the 2012 bed's transect crest with the 2010-tier notches capped to the intact
  neighbours, the Edgewater club frontage left open. On 25 m faces the 5–8 m wall never sets a subgrid sill, so the ocean
  crossed it at ~3.3 m where the bed raster says ~4.4 m. Overwash into the Shrewsbury ×0.22; south-Shrewsbury marks
  +0.24…+0.29 → +0.08…+0.13 m; HWM ΔRMSE −0.0007 [−0.0058, +0.0022] on the 98 marks outside the NY-bay noise band
  (median, 50 m); waves-off pair moves no remote peak (≤ 1 mm); domain CSI 0.7950 → 0.7944.
- **North Wildwood beachfront bulkhead, 2026 bed only** (user 2026-11-24; `logs/nw_bulkhead_2026-11-24/`): one polyline,
  2nd → 16th Ave, 1,164 m, 18 vertices, crest 3.66 m NAVD88 (city code ch. 178); built after 2012, so the 2012 bed keeps
  its file.
- Weir files: 2012 bed `sfincs_overpeck_open_elizabeth_rahway_dikes_levees_cohansey_seabright_nj2.weir` (md5 `bd4cec78…`,
  52 polylines, engine u/v **3,994**, was 3,578); 2026 bed `…_cohansey_nwbulkhead_seabright_nj2_bed2026.weir` (`65925c6e…`,
  53 polylines, **4,057**, was 3,579).

**Calm (tide / SLR) runs, not the Sandy hindcast:** NY-cut boundary **B** (NOAA harmonics at the Hudson / Hell Gate
cuts, long-period terms kept; user 11-24); river base flow = the Oct–Nov median (322 m³/s over 61 sources, Delaware at
Trenton 200; registered 11-28, `river-baseflow`); the normal-weather weir file → `sfincs_modern_normalweather_dikes_levees_cohansey_nwbulkhead_seabright_nj2.weir`
(`5e535d1a…`, 61 polylines, engine u/v 4,108 on the 2026 bed; 11-28). Every `*+weir-normalweather` arm name now means
this file: the SLR / tide runs on disk used the old one and must be re-run.

**Runs (production engine, 64 threads, all uninterrupted):** 2012 bed premier
`p4-premier+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright`, job 64341533 (hal0307, 11,182 s); rain-off twin
64270363; waves-off twin 64562158. 2026 bed premier `p4-premier+struct-cohansey-checkvalve+weir-dikes-levees+weir-nwbulkhead+weir-seabright`,
job 64523107 (hal0433, 9,361 s). SnapWave capped 21 / 73 calls (2012), 22 / 73 (2026). The 2.0.0 runs (64003605 /
64003606) were retired to OneDrive on 11-29.

**Scores (median, 50 m; native 3.125 m floodmap; n 163):** 2012 bed HWM RMSE 0.318 / bias −0.043 (2.0.0: 0.322 /
−0.032), 94.5 % within ±0.5 m, median |error| 0.105; without the 5 lake-blocked marks 0.237 (n 158); MOTF CSI 0.794
(POD 0.858, FAR 0.085), rain-off twin 0.810 (HWM 0.334 / −0.102); waves off 0.470 / −0.186; 47 gauges RMSE 0.222, bias
−0.075. 2026 bed 0.362 / −0.061 vs 2.0.0's 0.366 / −0.019, ΔRMSE −0.0037 [−0.0108, +0.0026]; its Raritan Bay drop
(−0.185 m, 21 of 21 marks) is waves-on noise (all 55 stations part 46 h before the walls can act;
`logs/v2_0_1_2026bed_2026-11-27/README.md`); CSI 0.796.

**Also on 2.0.1, not version changes:** holdout runs Irene (2012 bed, on 2.0.0's structures) and 23 Dec 2022 (2026 bed);
scorer fixes S2 / S3 (storm-tide sensors scored as 30-min means; the creek-not-resolved gauge flag) — re-score, no model
change.

## 2.0.0, 2012 bed — 2026-11-18

New mesh (`nj2`, frozen 2026-11-15) + the J3 leak walls: domain `nj2w_bed2012` / `0f87265091209585` (`faces=5181372
boundary_edges=4367`). Arm `p4-premier+struct-cohansey-checkvalve+weir-dikes-levees`, job 64003605 (hal0432,
uninterrupted, 2 h 23 solve); rain-off twin `p4-premier+rain-off+struct-cohansey-checkvalve+weir-dikes-levees`, job
64003606. Engine = `hpc/production_engine.txt` (as 1.1.0). The 2026-bed option (`nj2w_bed2026`) is registered
separately and not yet run. Design + freeze: `logs/nj2_freeze_2026-11-14/README.md`; run prep:
`logs/nj2_waveson_prep_2026-11-16/README.md`.

**Domain:** the Upper Bay, Kill van Kull, the Hudson to 40.860 N and the East River to Hell Gate COMPUTED; two short
forced cuts (Hudson, Hell Gate) replace the Narrows / KvK arms; NACCS at 244 support points (`naccs_sandy_nj2`); NY
narrow channels at 25 m; SnapWave off over the Upper Bay / Hudson / East River. J3 walls: Astoria Park (5 faces) and
Millville-east (6 faces) outflow → closed (leaks only at +2 / +3 m SLR).

**Bed (`_subgrid_nj2_2012`):** v1.1c's tiers + `ehydro_hud_2012_v2` (Hudson, PAINT) + the v1.2a five + Brooklyn creek
(Newtown, Gowanus; upper Gowanus = GCK 2020 section, ASSUMED) and pile-pier carves (29 units). NJ buildings only.

**Structures:** 1.1.0's weirs + the Delaware-bayshore dikes-and-levees set (26 polylines; Chester redrawn off the
creek, Port Penn r1054 gate open) + the Cohansey Bacons Neck tide gate as a check valve (`sfincs.drn`). Engine weir
u/v 3578 on this bed. Waves-off paired (J3, +0): HWM ΔRMSE −0.0003 m [−0.0007, +0.0001], CSI 0.787 → 0.785.
Wavemaker redrawn on the 2012 bed (7934 engine u/v; ~200 links move vs 1.1.0's line).

**Scores (median, 50 m; native 3.125 m floodmap; 2.0 mark file `data/validation_nj2/sandy_hwms_nj2.geojson`):** HWM
RMSE 0.322 / bias −0.032 m (n 163; ±0.5 m 94 %). Paired vs 1.1.0 on the 1.x mark file (n 119): ΔRMSE −0.002
[−0.007, +0.005] (2.0 0.346 / −0.052 vs 1.1.0 0.348 / −0.067); rain-off twins −0.007 [−0.012, −0.003]. MOTF CSI
0.795 (POD 0.859, FAR 0.085; excluded boxes 2,534 km²) vs 1.1.0's 0.803 (11-15 boxes); rain-off twin 0.811 (POD
0.834, FAR 0.033) vs 0.822 (11-15 boxes). Like for like (common footprint 4,837 km²): CSI 0.797 vs 0.803 rain-on,
0.813 vs 0.822 rain-off; FAR flat, the loss is POD: net +9.7 km² new misses rain-on, ~60 % Hackensack Meadowlands +
Newark Bay (bed and structures unchanged there; peak −0.15 m in the Meadowlands; likely the computed harbour vs
1.1.0's forced Narrows / KvK, untested), ~16 % within 1 km of the new dikes (`logs/csi_dip_2026-11-18/README.md`).

## 1.1.0 — 2026-11-09

Same mesh as 1.0.0; new fingerprint `v4_refreeze_swz_v11` / `4bc97aae885f0aa4`. Arm
`p4-premier+weir-elizabeth-rahway`, job 63617802 (32 threads, uninterrupted), engine
`bin:v2.3.3-winddir-igk-igseed-wmseed-swomp-2-gf11@dd78d82a` (= `hpc/production_engine.txt`).

**Bed (flow, `_subgrid_v1_1c`; the wave bed follows it):**
- River beds v4c → **v4e**: lower Mullica + Tuckahoe, Toms, Cedar Creek, Westecunk, Raccoon, Mantua from charts /
  surveys; the Christina plug removed.
- **Bridge decks removed from the bed** (`deck_fix_v4b`), plus **8 verified + 18 federal-channel NBI crossings**
  opened (`nbi_open_v4`).
- **eHydro channel fill** (`ehydro_fill_v4`, 9 survey tiles, lower-only).
- **Alloway and Silver Lakes** held at their pools (they were CUDEM ~0 m fills tied to the tide).
- **Manning:** developed land 0.04 in NJ (the double count with burned buildings removed); surveyed channels 0.02.
- Little Egg channel overlay kept.

**Structures:** Overpeck tidal dam weir removed (open). Elizabeth River South (Right + Left Bank) and Rahway South
Branch levees added at the NLD crest, with the Bayway wall, 3 tie-ins and 11 ground guards (819 engine u/v points).
The levee arm and the Overpeck-only arm tie on the marks; the levees were chosen as mapped flood-control structures
(user 2026-11-09). No observation lies inside the leveed areas, so the Bayway substation staying dry is untested.

**Validation inputs:** the 1.x mark file (+13 Newark Bay / Hackensack / Overpeck marks, 206); the Christina
USGS gauges re-datumed NGVD29 → NAVD88. Scores before 2026-11-05 carry the old gauge numbers: re-baseline.

**Scores (median estimator, 50 m; native 3.125 m floodmap, re-scored 2026-11-12/13, job 63894123):** HWM 1.x file
RMSE 0.348 / bias −0.067 m (n 119); paired vs 1.0.0 ΔRMSE −0.072 [−0.166, −0.007] (1.x file, n 119), −0.075
[−0.174, −0.007] (v4 file, n 110); MOTF CSI 0.802 (POD 0.868, FAR 0.086; excluded boxes 2,412.7 km²); rain-off twin
CSI 0.821 (POD 0.845, FAR 0.034). As first published on the 6.25 m overview floodmap: HWM 0.355 / −0.072; ΔRMSE −0.069
[−0.158, −0.007] / −0.072 [−0.165, −0.006]; CSI 0.795 (POD 0.859). Upper Delaware gauges read 0.05–0.07 m lower than
1.0.0. 40 "fair" gauge peaks (MODEL.md §6): RMSE 0.226 m, bias −0.103 m, 85 % within ±0.25 m.

**Not a version change, 2026-11-12:** every floodmap had been downscaled on the bed's first overview (6.25 m), not its
native 3.125 m (`logs/floodmap_fix_2026-11-12/README.md`). The model is unchanged; HWM and MOTF scores of both
versions moved, gauge scores did not.

## 1.0.0 — 2026-11-01

`p4-premier` on `v4_refreeze_swz` / `90cc7468614a5814`, job 63181564. HWM RMSE 0.435 / bias −0.125 m (median, 50 m,
n 110, native 3.125 m floodmap); MOTF CSI 0.791 (as published on the 6.25 m overview: 0.439 / −0.128, CSI 0.784). See the `v1.0.0` tag's `docs/MODEL.md`.
