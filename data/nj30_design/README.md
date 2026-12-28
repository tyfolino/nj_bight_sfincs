# nj30 design inputs (Model 3.0's frozen mesh, 2026-12-28)
`nj_sfincs/domain.py` NJ30. Rule outputs of `logs/rebuild_nj30_2026-12-22/`; what is not here is nj3r's (`../nj3r_design/`: wave band, inflow discharge).

| file | what |
|---|---|
| `region_nj30.geojson`, `refinement_nj30.geojson`, `fill_level_nj30.tif`, `inflows_nj30.csv`, `table_s1_nj30.csv` | the rules re-run on the rebuilt beds (as `../nj3r_design/README.md`) |
| `waterlevel_line_nj30.csv` | nj3r's forced sea line with its shore end 3 km down the beach from Cape Henlopen (user 12-27) |
| `region_nj30_cape.geojson` | `region_nj30.geojson` + the strip of sea and beach that move switches on; the domain's `region` |
| `snapwave_area_nj30.geojson` | where waves run: ocean-connected water + 1 km, the rule re-run 12-28 on the moved line (`logs/wave_engines_2026-12-28/wave_area.py`; +7.6 km2 at Cape Henlopen) |
| `wavemaker/` | the wavemaker line on the 2012 bed, nj3r's rule and arguments (gitignored; rebuild line in `logs/wave_engines_2026-12-28/README.md`) |
| `mask_cape_3km.csv` | the 599 mask flags that move changed on the built mesh (flag built / frozen) |
| `structures/sfincs_registry_2012-10-29_{shut,open}_nj30.{weir,drn}` | nj3r's sets + Fairmount Dam, from the registry composer (gitignored) |

Forced levels: `data/gtsm/naccs_sandy_nj30.nc`. Made by `logs/nj30_freeze_2026-12-28/prep.py`.
