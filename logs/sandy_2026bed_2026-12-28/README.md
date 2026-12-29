# Sandy on the December 2026 bed (Model 3.0, `nj30_bed2026`), waves off, rain on
User 12-28: "start the 2026 Sandy run once the scores look okay". The 2012 scores were okay (`../nj30_freeze_2026-12-28/README.md`, Results).
- **Pair:** `nj30_bed2012/p4-nowaves+river-iv+struct-registry2012` (66005496). Same mesh, levels, wind, rain, rivers and gauges, checked file by file (`stage.sh`).
- **Differs:** the ground (`_subgrid_nj30_2026`), the 2026-12-31 structures with gates shut (6293 levee links predicted), and the soil values.
- **Soil:** the template still held the 2012 curve numbers. Now NLCD 2025 (`cn_2025_v4`), as `nj2w_bed2026`: 285,232 of 6,812,933 active cells changed (`cn.log`). 🔴 Re-run `scripts/set_template_cn.py` after any re-stage of the template.
- **Not scored against marks or MOTF:** Sandy did not happen on this ground, and the ground rasters (~43 GB) are not built. `compare.py` gives the peak level change by cell and gauge.

## Results (66023593, 12-28 15:47–19:15, hal0381, 3 h 29)
Clean: output WHOLE, no restart, 6293 levee links = predicted. Readings: `solve_66023593.out` (gauges), `where.py` → `where.txt` (places).
- **Gauges:** median peak change +0.002 m over 55; largest −0.095 (Absecon Creek), −0.063 (Barnegat Light), +0.052 (Hackensack HUD-002).
- **Storm water** (peak > mean ground + 0.10 m, joined to the forced line): 5,498 → 5,481 km²; on ground ≥ 1 m 529 → 512 km² (47 km² only in 2012, 39 km² only in 2026). From cell means, not ground rasters: a rough area, not a flood map.
- **The 374,398 cells that moved > 25 cm** are mostly not storm water: 321,588 are rain film or ponds in both runs; the ground itself moved > 10 cm in 300,831.
- **Down > 10 cm (92.7 km²):** the Delaware marshes at 38.78–38.92 N (Broadkill / Prime Hook), 0.1–0.55 m lower; and Mullica marshes at 39.56 N, 0.12 m. The marsh ground is the same in both beds, so a flow path changed. Likely the beach breaches closed since 2012; NOT traced.
- **Up > 10 cm (15.4 km²):** the Hackensack Meadowlands +0.12 m (40.76–40.78 N), Sandy Hook, inland streams.
- **Dry now:** filled sites on the Arthur Kill, Newark Bay and in Kearny / Jersey City, ground up 2–3 m in the bed. Not checked against imagery.
