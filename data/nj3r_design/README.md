# nj3r design inputs (rule-built Model 3.0 grid, 2026-12-19)

Every geographic input of the `nj3r` domain (`nj_sfincs/domain.py` NJ3R). These were copied here on 2026-12-19
from the Step 1 outputs in `logs/grid_rules_2026-12-19/` (gitignored), which still hold the scripts that made
them. There are no hand edits: each file comes from one script, run on public data.

| file | what | made by |
|---|---|---|
| `region_nj3r.geojson` | the computed area (one polygon, 55 holes = basins above inflow gauges), 15,745 km² | `step1/build_c_domain.py` (`out_c/active_c.geojson`) |
| `wave_band_nj3r.geojson` | sea side of the forced line where GMRT ≥ −35 m; the frame covers it, SnapWave's band + staircase come from it | `step1/wave_band_nj3.py` |
| `snapwave_area_nj3r.geojson` | SnapWave footprint on the computed area: ocean-connected water (bed < 0) + 1 km | `step1/step1c_tables.py` |
| `waterlevel_line_nj3r.csv` | the forced sea line: nj2's 99 vertices + NACCS sp_11325, deposited | `step1/forced_line_nj3.py` |
| `inflows_nj3r.csv` | the 65 inflow gauges by rule + their inflow points | `step1/gauges_rule_nj3.py` → `step1c_tables.py` |
| `table_s1_nj3r.csv` | Table S1 (where the model ends on water) | `step1/step1c_tables.py` |
| `refinement_nj3r.geojson` | the 6,179 refinement polygons (Table S3), 45 MB | `step1d/build_refinement_rules.py` |
| `wavemaker/nj3r_wavemaker_2012b_5m_mhw_snapbeach.geojson` | the wavemaker line on the 2012b bed (12-21): 2.x's rule, "5 m below MHW" on the σ 400 m bed, snapped seaward of the beach, open coast south of Sandy Hook; 8 pieces, 157.2 km (+ its `.report.csv`) | `scripts/build_wavemaker_line.py` (nj2's arguments; `logs/nj3r_waves_2026-12-21/README.md`) |
| `structures/sfincs_registry_2012-10-29_{shut,open}_nj3r.{weir,drn}` | the registry's 2012-10-29 structures, gates SHUT (storm runs) / OPEN (calm tide runs) = compositions C1 / C4 (gitignored; md5s in `logs/nj3r_tide_2026-12-21/README.md`) | `logs/structures_registry_2026-12-01/` composer |
| `baseflow/baseflow_normalweather_bigrivers_nj3r.csv` | constant normal-weather flow per source for calm runs (Oct 12 – Nov 13 median, 1990–2025, kept ≥ 5 m³/s: 5 rivers, 269.9 m³/s) (gitignored) | `logs/nj3r_tide_2026-12-21/make_baseflow_nj3r.py` |
| `fill_level_nj3r.tif` | the edge-rule level: NACCS Sandy peak (nearest wet save point, NAVD88) + 3 m, 100 m | `step1/fill_level_nj3.py` |

**Refreshed 2026-12-20 on the rule-built bed (Step 2):** the Step 1 chain re-run in
`logs/grid_rules_2026-12-20_rulebed/` with the flood fill on the per-cell minimum of the two rule beds
(`bed_rules_nj3r/bed25/bed25_min_lower.tif`, `scripts/build_bed_rules.py`). Changed: `region_nj3r.geojson`
(15,764 km², was 15,745), `snapwave_area_nj3r.geojson` (8,153 km², was 8,066), `refinement_nj3r.geojson` (6,291
polygons, was 6,179), `fill_level_nj3r.tif` (same NACCS field on the larger grid). Unchanged: inflows, Table S1,
wave band, forced line.

Checksums are in `MD5SUMS`. The river discharge built from `inflows_nj3r.csv` is in
`data/discharge_nj3r/usgs_sandy_discharge_nj3r.nc` (catalog `usgs_sandy_discharge_nj3r`).
