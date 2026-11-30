# Scoring protocol p26: frozen 2026-11-30

User decision D4 (2026-11-30): adopt and freeze the simple scoring protocol of
`logs/paper_audit_fable_2026-11-30/a4_validation/REPORT.md` §C as fixed id lists before the final runs are
scored. Every list below was written by `logs/scoring_protocol_2026-11-30/freeze_protocol.py` from a RULE.
No list was built from a model-minus-observed residual. The code is `nj_sfincs/validate/protocol.py`
(keys `p26_*`) and `nj_sfincs/validate/snapwave_log.py` (keys `snapwave_conv_*`).
Tests: `tests/test_scoring_protocol.py`.

The p26 keys sit BESIDE the existing keys and do not replace them. No existing key changed name or
meaning, so old `metrics.csv` rows stay readable and comparable. The p26 keys are computed for a Sandy
row on any domain that scores `data/validation_nj2/sandy_hwms_nj2.geojson`.

## The protocol in one paragraph (a4 §C)

Sandy is scored against three kinds of observation. No observation is removed because of how the model
does on it. (1) **High-water marks:** every USGS STN Sandy mark inside the model ring that USGS rates
Excellent or Good (n = 163). The modelled peak at a mark is the median over flooded pixels in a
~100 m × 100 m window on the native 3.125 m flood map. A mark the model leaves dry is scored at the lowest
ground in the window. **One** flagged subset is reported beside the total: the marks on water bodies that
the bed keeps closed to the sea at the modelled peak. (2) **Gauges:** every gauge whose record, or USGS's
published crest, contains the Sandy crest (n = 47). Distance to the forced boundary is tabulated, not used
to exclude. (3) **Flood extent:** FEMA MOTF on normally-dry NJ land where FEMA's grid has data, as a
consistency check.

## Files

| file | rows | rule | derived from |
|---|---|---|---|
| `hwm_marks.csv` | 163 | USGS STN Sandy mark (event 24, NAVD88; the nj2 mark file) inside `data/region_nj2.geojson` (`validate.metrics._clip_to_region`) with `quality` 1 or 2 (USGS Excellent / Good) | `sandy_hwms_nj2.geojson` (276 marks → 251 in the ring → 163 at q ≤ 2) |
| `lake_flag.csv` | 5 (2012 bed) + 3 (2026 bed) | `lake_outlet_blocked`: F < P ≤ C (`validate/lake_flag.py`) | each bed's reference 2.0.1 premier (below) |
| `lake_flag_rule_values.csv` | 2 × 163 | F, P, C and the flag for every scored mark on both beds | same |
| `gauges.csv` | 47 | the gauge has an observed record and (a) the record has no `record_ends`, or (b) USGS published its crest, or (c) the record ends but `survives_crest` (the crest is in it) | `Domain.obs_gauges` of `nj2w_bed2012` (the 2026-bed domain carries the same facts) |
| `gauges_not_scored.csv` | 8 | the rest: 5 model-only points (no observed record), 3 records that end before the crest with no published crest (Sandy Hook, Brandywine Shoal, New Castle) | same |
| `motf_mask.json` | n/a | the land the MOTF score uses, the files (with md5) and the boxes NOT applied | `Domain` MOTF fields + `nj_sfincs/normal_surface.py` |

### High-water marks (`hwm_marks.csv`)

- Columns: id, position, observed elevation (m NAVD88), quality, state, `basin` / `region` (labels only),
  `basin_rule` (the `Domain.hwm_rules` box it falls in), `dist_forced_boundary_m` (to the nearest
  `mask == 2` face centre of the 2012 premier), `v2_status`, and `note_kind` (the file's note,
  information only: **the "noted" marks are not a p26 score**; a4 §C).
- **Per-mark reading (unchanged from `hwm_metrics`):** estimator `median`; window = ±16 pixels around the
  mark's pixel = a 33 × 33-pixel square (103 m × 103 m at 3.125 m). The code calls this "radius 50 m". It
  is a square, not a circle, and §C describes it as a 100 m square. Wet pixel = peak depth ≥ 0.15 m **and**
  ground ≤ observed + 0.5 m (`GROUND_CAP`, kept; see the questions). Dry mark = lowest ground in the window.
- `basin` corrects the first-match boxes where they misname a place (11-18 audit B8, a4 §10): 6122 Deal
  Lake and 6124 Asbury Park (box `south_coast`) and 6129 / 6130 Wreck Pond (boxes `shark_river` /
  `barnegat_bay`) → `monmouth_coastal_lakes`; 6253 / 6260 / 6261 Coney Island / Sea Gate (box
  `lower_bay_si_shore`) → `brooklyn_breezy`; 6176 Waretown (box `great_bay_mullica`) → `barnegat_bay`.
  These labels set only the bootstrap blocks and any per-region table. They never decide which marks are
  scored. `region` = the `scripts/paired_hwm_bootstrap.py` groups + "NY harbour (new in 2.0)" (the 41-mark
  spatial quasi-holdout of a4 §2: `upper_bay_ny`, `east_river`, `hudson_nj`, `upper_bay_islands`).
  `Domain.hwm_rules` itself (FB's file) is unchanged.

### Lake-outlet flag (`lake_flag.csv`)

- Rule (`validate/lake_flag.py`, fixed 2026-10-15): F = lowest `z_zmin` in the mark's window; C = the
  lowest water level at which the forced boundary reaches the window through the subgrid sills (BED);
  P = median `zsmax` over sea faces within 1 km beyond the nearest sea face (RUN). Flag = F < P ≤ C.
  F and C come from the bed. P is the run's own sea-side peak. The rule never reads the observation.
- **Frozen per bed, from each bed's reference premier:**
  - **2012 bed:** 6121, 6122, 6124, 6129, 6130.
    Reference: `nj2w_bed2012/p4-premier+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright`.
  - **2026 bed:** 6121, 6122, 6124.
    Reference: `nj2w_bed2026/p4-premier+struct-cohansey-checkvalve+weir-dikes-levees+weir-nwbulkhead+weir-seabright`.

  Both lists reproduce the published rows' `hwm_lake_outlet_blocked_ids`.
- **Which list a domain uses:** chosen by the bed in the domain's name (`protocol.bed_of`): any `…bed2012…`
  domain uses the 2012 list (including FB's `nj2w_bed2012_final`), and any `…bed2026…` domain uses the 2026
  list. A domain whose name names no bed (`nj2`, `nj2w`) uses the rule as computed on that run, and the row
  says `p26_hwm_lake_list = live-rule`. Every row also carries the live rule (`p26_hwm_lake_live_ids`,
  `p26_hwm_lake_live_agrees`) as a warning, never a gate.
- ⚠️ 6129 / 6130 (Wreck Pond) are flagged by 6–7 mm (C − P). That is inside the waves-on run-to-run noise,
  so the live rule can flip on them between runs. That is why the list is frozen.

### Gauges (`gauges.csv`)

- `comparison`: how the gauge is scored, ONE key each.
  - `whole_record` (29): `peak_err_<g>_m`.
  - `published_crest` (15): `peak_err_pub_<g>_m`, the model's full-window peak minus USGS OFR 2013-1043's
    crest, because the served record has the 2012-10-29 hole.
  - `record_to_end_holds_crest` (3: Cape May Harbor, the Cape May storm-tide sensor, South Amboy):
    `peak_err_prefail_<g>_m`. The record ends after its crest.
- Kept because they are instrument / datum facts with independent evidence, applied to the observed series
  when it is read:
  - Great Kills −0.34 m (`obs_offset_m`).
  - the Christina gauges re-datumed NGVD29 → NAVD88.
  - the 30-min centred mean for storm-tide sensors.
- Kept IN (a4 §7): the two `creek_unresolved` gauges (Sluice Creek, Murderkill Frederica) and the five
  "reads the forcing" gauges, including Atlantic City. The "fair 40" and the creek list are not p26 scores.
- `dist_forced_boundary_m`: distance to the nearest `mask == 2` face centre of the 2012 premier. It is a
  column, never a filter.
- Timing: `p26_gauge_n_lag_within60` counts whole-record gauges only (29), at |lag| ≤ 60 min.

### MOTF (`motf_mask.json`)

- Scored land is every MOTF cell (15 m lattice, `data/validation_v4/sandy_motf_extent_v4.tif`) that
  passes all four screens:
  - the cell centre lies on a simulated face (`validate.simulated_mask`, the run's `msk`);
  - `sandy_motf_valid_nj_v4.tif == 1`: NJ land where FEMA's grid has data, with the Salem sheet holes
    (`Domain.motf_gap_boxes_xy`) written 0;
  - the scoring bed's pixel ground is finite;
  - the cell is **normally dry**: `normal_surface.normally_dry(x, y, ground)`, the project's one land rule
    (CLAUDE.md §6). Normally wet = NHD mapped water, a non-tidal lake pool, or ground below MHHW (VDatum,
    NTDE 1983–2001), or below 0 m NAVD88 where MHHW is undefined.
- Model wet = peak depth ≥ 0.15 m. MOTF wet = 1, at any depth. Both are as in `motf_metrics`.
- **NOT applied:** the four Newark Bay / Arthur Kill boxes (`Domain.motf_exclude_boxes_ll`, worth +0.001
  CSI, found from false alarms; a4 §C). They are listed in the json.
- Beside the headline, the same screens on the old land definition (ground > 0 m) are reported:
  `p26_motf_csi_allland` and the companion keys. Comparing them shows the land rule's effect alone.
- The scored run is the premier. Its rain-off twin is a sensitivity row, not the reference (a4 §C).
- ⚠️ a4's 1.1.0 number (CSI 0.72) used "ground ≥ MHHW" alone. p26 also treats NHD mapped water and lake
  pools as normally wet. That is the map rule, and the difference is small (both are water).

### Bathtub baseline: specified, NOT implemented

Not cheap at 15 m domain-wide (needs a face lookup for 211 M MOTF cells), so it is only specified here:

- Every face gets a level L = the peak (over time) of the nearest forced boundary point
  (`sfincs_netbndbzsbzifile.nc`).
- A face is reached when its sea-connection level (`lake_flag.connection_level`, the same sill graph)
  is below L.
- A MOTF cell is bathtub-wet when its face is reached and its pixel ground ≤ L − 0.15 m.
- It is scored with exactly the p26 MOTF screens.

A cheap upper bound already exists (a4 a5: flat level, no connectivity, on the union of wet pixels). It is
not a baseline.

## Keys (all `p26_*` unless noted)

- **HWM:**
  - `p26_hwm_{n, rmse_m, bias_m, mae_m, medae_m, within0.25, within0.5, n_dry}`.
  - `p26_hwm_{rmse,bias}_ci95_{lo,hi}_m`: basin-block bootstrap with the `basin` column as blocks,
    B = 4000, seed 20261130.
  - `p26_hwm_excl_lake_*`: the same, without the frozen lake list.
  - `p26_hwm_lake_{list, ids, live_ids, live_agrees}`.
  - `p26_hwm_n_frozen`, `p26_hwm_n_missing`, `p26_hwm_missing_ids`.
  - `p26_hwm_nocap_{rmse_m, bias_m, medae_m, n_changed}`: the cap question.
- **Gauges:**
  - `p26_gauge_{n, rmse_m, bias_m, mae_m, medae_m, within0.25, within0.5}`.
  - `p26_gauge_{n_frozen, n_missing, missing}`.
  - `p26_gauge_{n_timed, n_lag_within60, lag_median_abs_min}`.
- **MOTF:**
  - `p26_motf_{csi, pod, far, hit_km2, miss_km2, fa_km2, km2_scored, km2_normally_wet}`.
  - `p26_motf_{csi,pod,far}_allland`.
- **SnapWave (every row):** `snapwave_conv_{calls, capped, min_pct_ok, min_pct_ok_t_h,
  max_consecutive_capped, cap_iter_logged, capped_t_h, log}`.
  - `cap_iter_logged` is the iteration the log prints at the cap, which is `snapwave_niter / 4`.
  - `snapwave_conv_calls = 0` on a waves-off run.
- `p26_protocol` = "p26 2026-11-30". Within-shares use a strict `<`, as `hwm_within0.5_scored` does.

## Open questions for the user (not decided by §C)

1. **`GROUND_CAP`.** A pixel is admitted only if its ground ≤ observed + 0.5 m, so the observation helps
   pick the pixels. a4 §9 says "either drop it or state it". §C's paragraph is silent. It is kept, and
   `p26_hwm_nocap_*` shows the alternative.
2. **Lake lists for the final beds (2.0.2).** The final beds inherit their epoch's list. If a final bed's
   live rule disagrees (`p26_hwm_lake_live_agrees = False`), decide whether to re-freeze from the final
   premier or keep the 2.0.1 list.
3. **Bathtub row.** It is specified above. Implement it if the paper keeps the MOTF score.
