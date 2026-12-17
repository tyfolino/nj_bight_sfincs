# PVSC floodwall picker (2026-12-03)

Hand-tracing tool for the PVSC Newark Bay plant perimeter floodwall (Dec 2026 bed; facts and design crests in
`logs/bed2026_audit_2026-12-01/pvsc/README.md`). Artifact: https://claude.ai/artifact/JCfq1iNpHCn82rNrz5hp5W
(slug `8b4c7798-7fa2-41a8-abca-b75fd91a3381`, private).

- `build_pvsc_picker.py` writes `site/` (data, tiles); `site/index.html` is the page (hand-written, not templated).
- Backdrops: NJOGIS 2025 statewide 6-in ortho (20 public COGs, `NJ_Statewide_Ortho_Grid_2025_6in_AWS` index →
  `njogis-imagery.s3-us-west-2.amazonaws.com/2025/cog/<tile>.tif`, downloaded to `/scratch/tpj8/pvsc_ortho2025/`,
  4 GB, re-downloadable; tile list `tiles.txt` there), resampled to ~0.36 m; NJOGIS Natural 2020 WMS (pre-construction);
  model ground = `nj2w_bed2026_final/_subgrid_nj2_2026_final2/subgrid/dep_subgrid_merged.tif` (rotated frame, read via
  WarpedVRT) at ~2.2 m. Guides: `osm_reference_lines.csv` from the 12-01 research (Overpass was down on 12-03).
- Output = the page's CSV (`line,kind,crest_ft,crest_m,vertex,lon,lat`); save it here as `pvsc_lines_<date>.csv`, then into
  the structures registry (`logs/structures_registry_2026-12-01/`) as Dec 2026 weir lines; gates = `kind=gate` lines
  (shut for storms / open for inundation). Predict u/v per bed with `engine_snap_f32.py` before staging.

## Trace DONE 2026-12-14 (user)

- `pvsc_lines_2026-12-14_raw.csv` = the page's CSV as pasted (two pastes); `pvsc_lines_2026-12-14.csv` = FINAL (from
  `clean_lines.py`): 2 closed rings, 37 lines (26 wall + 11 gate), **3,857 m = 12,655 ft vs the design's 12,590 ft (+0.5 %)**.
  East ring (main plant, Doremus → river) 1,605 m / 11.6 ha; West ring (west of Doremus, south of Avenue P / Rutherford,
  incl. the dark basin block) 2,252 m / 26.9 ha. The 12-01 guess "West ring between Avenue P and Doremus along Nutley St"
  was wrong: the imagery trace wins.
- Crests (user: "whatever the design says"; the design has no stations): East river face 21 ft, East north + south
  sides 20, East Doremus side 19, West ring 19; gate top = its wall's crest (assumption). Model 2026 ground under the
  wall p50 1.3–3.8 m → crest 2.4–4.8 m above it; Sandy peak there ~3.6 m.
- 11 gates traced vs RFP 9 vehicular + 1 rail. `e_wall_03` (river face) samples the river at p10 (−2.7 m): it sits on
  the bank edge; check the engine u/v count per bed.
- Tools: `check_lines.py <csv>` (closure, lengths, ground, OSM guides), `plot_lines.py <csv> <png> [box]`, `fig_raw_zoom.png`.
- Next: into `logs/structures_registry_2026-12-01/` as Dec 2026 lines (storm file: gates shut; inundation file: gate
  lines omitted), then `engine_snap_f32.py` per bed.
- 2026-12-14: `/scratch/tpj8/pvsc_ortho2025/` (4 GB, incl. `tiles.txt`) DELETED to free scratch; re-download from the
  `NJ_Statewide_Ortho_Grid_2025_6in_AWS` index if the picker is ever rebuilt (`site/` already holds the built tiles).
