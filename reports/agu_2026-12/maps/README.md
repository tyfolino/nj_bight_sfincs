# AGU 2026 poster: the map figures (P2, 2026-11-30)

Model **2.0.1** (`CHANGELOG.md` 2.0.1, `docs/MODEL.md` §1). Every figure is drawn at its poster slot size (P3's layout:
`fig_power` 18.8 × 12.8 in, `fig_slr` 8.9 × 12.8 in, `fig_model` 12.8 × 10.6 in), so font sizes are printed sizes
(≥ 28 pt). PNG 300 dpi + PDF beside the scripts in `reports/agu_2026-12/`.

Runs read (read-only, both uninterrupted, production engine):

| | run dir | job |
|---|---|---|
| Sandy, 2012 ground | `experiments/nj2w_bed2012/p4-premier+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright` | 64341533 |
| Sandy, today's (2026) ground | `experiments/nj2w_bed2026/p4-premier+struct-cohansey-checkvalve+weir-dikes-levees+weir-nwbulkhead+weir-seabright` | 64523107 |
| still water + 0.61 / 1.22 m | `experiments/nj2w_bed2026/still-{2,4}ft+weir-normalweather` (staged connected start, no solve) | 64262485 (stage) |

## Files

| file | made by | what |
|---|---|---|
| `../fig_model.{png,pdf}` | `../fig_model.py` (plot only) | what is modelled |
| `../fig_power.{png,pdf}` | `../fig_power.py` (plot only) | power sites Sandy floods, 2012 vs today's ground |
| `../fig_slr.{png,pdf}` | `../fig_slr.py` (plot only) | site counts: Sandy vs a higher sea with no storm |
| `model_mesh.npz`, `model_{inflows,gauges,weirs}.csv` | `prep_model.py` (~3 s, 0.6 G) | fig_model inputs |
| `power_changes.{csv,txt}` | `power_changes.py` (CSV reads) | the 12 sites that change between the two grounds; the 182 → 186 list |
| `slr_plus{2,4}ft_still_assets.csv`, `slr_recount.txt` | `slr_recount.py` (holder 64596621, 4 cores, 81 s, 2.3 G) | SLR re-count on the 186 basis |
| `nj2w_bed{2012,2026}__<arm>__wet15.tif` | `run_wet15.py` (holder 64596621, ~5 min, 7.9 G peak each) | fig_power's flood layer (2 MB each) |
| `agu_style.py` | | shared look (SciencePlots, Okabe-Ito roles of the Rutgers poster; FS = 28 pt) |
| `compute_chain.sh`, `logs/` | | the holder chain (slr_recount → wet15 2012 → wet15 2026) and its logs (`/usr/bin/time -v`) |

Re-plot (any node, seconds; fish: `set -x PROJ_DATA /home/tpj8/nj_sandy_sfincs/micromamba/envs/sfincs/share/proj`):
`python reports/agu_2026-12/fig_{model,power,slr}.py` with the sfincs env on PATH and `PYTHONPATH` = the repo.

## fig_model: what the model computes

(a) the whole domain, (b) New York Harbor. Colour = the finest quadtree cell size present in each 100 m (a) / 25 m (b)
bin of a north-up UTM grid (a face larger than a bin paints every bin of its square; the mesh's 0.8° rotation is ignored:
a picture of the mesh, not the mesh).

| element | value | source |
|---|---|---|
| active cells | 4,300,646 (of 5,181,372 faces) | `sfincs.nc` `mask > 0`; = MODEL.md / the brief |
| by cell size | 25 m 1,764,970 · 50 m 2,234,014 · 100 m 250,041 · 200 m 51,621 | `level` 4..1, base dx 200 m (`logs/prep_model.log`) |
| storm tide forced | the drawn sea line `data/nj2_design/waterlevel_line_nj2.csv` (= v4's, Cape Henlopen → Rockaway) + the two NY cuts `cut_hudson_nj2.csv` (40.86 N) and `cut_hell_gate_nj2.csv`; the 4,450 `mask 2` faces drawn as dots | `data/nj2_design/`, `sfincs.nc` |
| forced before 2.0 (grey, b) | the 70 forced faces of Model 1.1.0 in the zoom that 2.0 no longer forces (the Narrows and Kill van Kull arms; > 1 km from any nj2 forced face) | `reports/poster_2026-11-13/fig1_data.npz` (1.1.0) |
| river inflows | 61 | `sfincs_netsrcdisfile.nc` |
| levees, dikes, dams | the 52 polylines of the 2012-bed weir file (`bd4cec78`, 3,994 engine u/v) | `sfincs.weir` |
| water-level gauges | 50 of the 55 obs points: those with an observed, published or pre-failure crest in the premier's metric row (`peak_err` 29, `peak_err_pub` 15, `peak_err_prefail`); not drawn: `sss_gowanus`, `sss_hoboken`, `sss_hackensack_hud002` (no record) and the two `bc_*` boundary monitors | `experiments/nj2w_bed2012/metrics.csv` |

Not drawn: the region ring (a build input; the coloured mesh already shows the domain; `SHOW_RING = True` brings it
back), HWMs (P1's validation figure shows them), the 4,282 outflow faces.

## fig_power: power sites Sandy floods, 2012 ground vs today's ground

(a) Sandy on the 2012 ground, (b) the same storm on today's (2026) ground, (c) Newark Bay / Hudson waterfront zoom of
(b). Rings = the 12 sites whose state differs between (a) and (b). Larger dots = power plants.

**Counts (New Jersey, `exposure_poster.py` rule: a site floods when any normally-dry pixel of its footprint is
≥ 0.15 m under water at the storm's peak, on the run's own 3.125 m bed; "on_water" counts as dry):**

| | floods | stays dry | of | not computed (model edge) |
|---|---|---|---|---|
| (a) 2012 ground | **62** (34 plants, 28 substations) | 124 (122 + 2 on water) | **186** | 67 |
| (b) today's ground | **52** (25 plants, 27 substations) | 134 (132 + 2) | **186** | 67 |

Source: `reports/poster_2026-11-13/exposure/v201_{2012,2026}bed_assets.csv` (the brief's numbers; recomputed here
by `power_changes.py`). The 186 are the same sites on both grounds (asserted).

**Changes 2012 → today (`power_changes.txt`): 12 sites, 11 wet → dry, 1 dry → wet; 51 wet on both.**
Half are fringe: 1–15 wet pixels (≤ ~150 m²) at 0.15–0.29 m — Delilah Road Landfill (1 px), Paradise Solar (1),
unnamed Gloucester plant p226 (8), Lower Cape May HS (8), Solvay Solar (15), and the one new wet site, IGS Solar EWR6
(Middlesex, 3 px, 0.20 m). The substantive ones: DG Camden Holtec (859 px, 0.87 m → dry; its ground is +11.4 m higher on
the 2026 bed: the site was filled / built after 2012), CCMUA and Salvation Army Solar (Camden; ground +0.8 / +2.3 m),
KDC Solar (Cumberland, 94 px), Millville Sewer Authority (Cumberland; level −0.56 m) and New Milford substation
(Bergen, 22 px, 0.51 m). What differs between the two runs is not the ground alone: buildings (NJDEP 2012 vs USA
Structures 2025 + Microsoft), land cover (NLCD 2025), channels (newest eHydro), the North Wildwood bulkhead (2026 bed
only) and the face z all change with it (MODEL.md §1, §3). Same storm, same 2012 sea level.

**Why 186 and not 1.1.0's 182:** four Hudson-waterfront sites (Hudson County) are computed in 2.0 because the Hudson,
Upper Bay and East River are now inside the model; in 1.1.0 they were 0.8–2.1 km from the mesh (NOT COMPUTED). No site
left the computed set.

| asset | site | 1.1.0 → 2.0.1 distance to the mesh | Sandy 2012 ground | today's ground |
|---|---|---|---|---|
| s2023 | South Waterfront Substation (230 kV) | 2.09 → 0.01 km | wet (max 2.6 m) | wet (2.1 m) |
| s2139 | Hoboken Substation (230 kV) | 0.76 → 0.01 km | wet (2.3 m) | wet (2.4 m) |
| s3261 | Newport Substation (230 kV) | 1.47 → 0.01 km | wet (2.1 m) | wet (1.7 m) |
| p161 | Jersey City DWP (1 MW) | 0.86 → 0.05 km | dry | dry |

So 2.0.1 adds three flooded Hudson-waterfront substations. On the 2012 ground, 1.1.0 had 60 wet of 182, 2.0.1 has 62
of 186; on today's ground both have 52 (2.0.1's three new wet sites are balanced by other changes between the 1.1.0
and 2.0.1 runs; not itemised here).

**Water layer** (blue): `run_wet15.py` runs the 11-13 poster's `fig3_wet_layer.build` unchanged: peak depth ≥ 0.15 m
above the pixel ground on the run's native 3.125 m floodmap (`floodmap_hmax_lev3.tif` in the run dir, cache-fresh),
sampled at the FEMA MOTF 15 m cell centres, land = bed > 0 m, inside the run's own active faces; shown at 120 m on the
state maps (a block is blue when wet cells cover ≥ 25 % of it) and 30 m in the zoom. 2012 ground: 1,933 km² wet on
model land (1.1.0: 1,923). ⚠️ This layer uses bed > 0 m as "land", not the normally-dry rule of the site counts
(CLAUDE.md §6): marsh and intertidal ground above 0 m NAVD88 can show blue. It is the layer the user chose for the
Rutgers poster (v8, "do whatever we did for Fig 1b"); the dots and counts use the normally-dry rule.
Dashed line = edge of the model (active faces, 300 m bins).

## SLR site count on the 186 basis (task 3) and fig_slr

**Rule:** identical to the Sandy counts. `slr_recount.py` calls `exposure_poster.py`'s reader unchanged (per-footprint
3.125 m lattice, the bed's base band through its rotated affine, face active, `normal_surface.normally_wet` = not land,
wet = any land pixel ≥ 0.15 m, `power_exposure.asset_state`), with the still-water level in place of the storm's zsmax:
per face, the arm's staged sea-connected start (`sfincs_ini_sealevel.bin`) where it equals VDatum MHHW + offset
(`calm.mhhw_at`, = `mhhw_maps.py still_levels`). The still arms' bed is the SAME raster as the 2026-ground Sandy run's
(`dep_subgrid_merged.tif`, inode shared with `_subgrid_nj2_2026`) and the same active mask.

| no storm, today's ground, sea-connected still water | floods, of 186 | old count (product read) |
|---|---|---|
| MHHW + 0.61 m (+2 ft) | **15** (12 plants, 3 substations; none with ≥ half its land wet) | 15 of 182 |
| MHHW + 1.22 m (+4 ft) | **31** (19 plants, 12 substations; 7 with ≥ half wet) | 28 of 182 |

**28 → 31, explained** (`slr_recount.txt`):
- +2: the two Hudson-waterfront substations newly in the denominator, **Hoboken (s2139, 76 % of its land wet)** and
  **South Waterfront (s2023, 59 %)**. The old counter read them too (it listed them as "wet among the 71 at the model's
  edge"), but its denominator was 1.1.0's 182. They are also the two extra "≥ half wet" sites (5 → 7).
- +1: **North Ave Substation (s3006, Union)**: 1 wet pixel at 0.30 m here, 0 on the product read; the per-footprint
  lattice vs the de-rotated product's own 3.1246 m pixels (a fringe; wet-pixel counts are identical at 225 of 253 sites,
  and differ by a pixel or two elsewhere).
- **New Milford substation (s2290)** is NOT COMPUTED in the old count only because the de-rotated product's north edge
  (y 4,531,247) stops ~215 m south of it; read off the faces it is dry at both levels. With it, all 186 are computed.

Also on disk, by a CSV join only (not re-read; s2290 not computed there): the TIDAL runs' mean higher-high water on the
186: +0.61 m 11, +1.22 m 23; month max 16 / 30 (`logs/slr_2_0_2026-11-22/results/nj2bed2026_plus{2,4}ft_{mhh,max}_assets.csv`).

⚠️ **PRELIMINARY.** These still-water products are on the **older normal-weather weir file** (`b13f7f8e`,
`logs/slr_2_0_2026-11-22/README.md` §2: no Sea Bright seawall, no North Wildwood bulkhead; CHANGELOG 2.0.1 says every
`*+weir-normalweather` arm must be re-run on `5e535d1a`) and the **base 2026 bed** (before the 2.0.2 dune / seawall notch
overlay, paper-track decision D1). The offsets are above **VDatum MHHW (1983–2001 epoch)**, not above today's sea level:
per decision D3, today's level is ~0.23 m above that datum, so "+0.6 m" is ~0.38 m above today's high tide and "+1.2 m"
~1.0 m (derive the exact STAP-2026 figure before quoting either way). Still water = no waves, wind, rain or river flow;
connected to the sea through the sills and weirs.

**fig_slr**: bars (floods, of 186): Sandy 2012 ground 62, today's ground 52, +0.6 m 15, +1.2 m 31; map: the +0.6 m
sites (dark blue; all 15 are also wet at +1.2 m, asserted) and the 16 more at +1.2 m (light blue).

## Judgement calls for the user

1. **SLR labels.** The bars say "+0.6 m / +1.2 m" under "Higher sea, no storm". The datum is MHHW 1983–2001; the poster
   text should say "above the 1983–2001 high-tide line" or the offsets should be restated against today (D3).
2. **Water layer vs dot rule** on fig_power (bed > 0 m vs normally-dry): kept as the Rutgers poster had it.
3. **Gauge count**: fig_model draws 50 gauges (any crest in the metric row); P1 / the brief quote **47** scored. The
   legend carries no number, so nothing contradicts; reconcile if a count is printed.
4. **Fringe flips**: half of the 12 "changes" are 1–15 wet pixels; the ring treats them all alike.
5. Site positions are OSM-derived (`data/power_infra`) and the zoom shows substations at street scale (the 11-12
   question about printing exact substation positions still stands).
