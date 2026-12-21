# Shark River reads low in the first Model 3.0 run — why (2026-12-21)

**Question (user):** `experiments/nj3r_bed2012/p4-nowaves+river-iv+struct-registry2012` (waves off, 2012 rule bed)
reads much lower at Shark River than its 2.0 twin (`nj2w_bed2012_final/p4-nowaves+river-iv+struct-cohansey-checkvalve
+weir-dikes-levees+weir-seabright`): peak error vs the published crest −0.94 m (2.0: −0.56), vs the pre-failure record
−1.06 m (2.0: −0.32). Is the inlet too shallow, are the NJ 71 (Main St) / NJ 35 decks damming it, is it a weir, or the
mesh?

## Answer

**The inlet is too shallow, but not at the bridges.** The jettied throat **seaward of the Ocean Avenue bridge**
(the ~190 m between the bridge and the jetty tips) sits at **−0.1 to −1.2 m NAVD88** in the nj3r 2012 bed. The
eHydro survey and the 2.0 bed put it at −6 to −10.8 m. That one reach takes away ~99 % of the inlet's cross-section
below mean sea level. The NJ 71 bridge, the gauge reach and everything upriver match 2.0 or are deeper. There is no
weir or drain within 14 km, and both meshes have the same 25 m cells across the inlet.

**Why the rule bed did it:** this is the old 2010-lidar trap coming back (the comment above `ehydro_nj` in
`data/data_catalog.yml` describes the same thing on the same spot). The chain has three links:
1. NHD's *Atlantic Ocean* polygon (FType 445, the "sea" mask R2 uses for the shoreface) reaches **into the throat**,
   right up to the Ocean Ave bridge.
2. So R2 counts the throat as "open-ocean shoreface" and paints the **USACE NCMP 2010 topobathy lidar** there. In a
   deep, turbid inlet that lidar returns roughly the water surface: −0.25 to +0.4 m.
3. The audit-F2 fix (12-20) in `bedrules.compose_products` (`ov[~water | lidar] = nan`) stops every sounding tier
   from acting where R2 painted. So the 2015 eHydro survey, which *is* in R3's product there (−6 to −10.8 m), is
   thrown away. The F2 audit even listed "Belmar / Avon 0.31 km² overridden by eHydro + ENC" as one of the defects
   it fixed. That is this inlet. It also flagged the risk: *"If eHydro in inlets should still win over lidar, say
   so in the rule and exempt only eHydro."*

The **2026 bed is fine** (throat −5.9 to −10.5 m): no modern topobathy lidar covers the throat, so R2 paints
nothing there and the 2026 eHydro survey goes in.

## Evidence

### Channel bed along the inlet (`channel_profile.py`, `profile.csv`, `fig_profile.png`)
Deepest bed in a ±60 m transect, m NAVD88. s = distance from the ocean end of the trace. A0 = cross-section area
below 0 m NAVD88 (≈ MSL), a conveyance proxy.

| station | s (m) | nj3r 2012 | nj2w 2012 | nj3r 2026 | eHydro 2015 | eHydro 2026 | A0 nj3r 2012 | A0 nj2w 2012 |
|---|---|---|---|---|---|---|---|---|
| outer channel (between jetties) | 200 | −7.64 | −7.63 | −5.63 | −7.64 | −5.63 | 704 m² | 683 m² |
| throat | 330 | **−0.91** | −6.84 | −6.48 | −7.04 | −6.79 | **3** | 393 |
| throat, controlling sill | 400 | **−0.13** | −6.98 | −5.92 | −6.82 | −6.11 | **1** | 419 |
| throat, just seaward of Ocean Ave | 470 | **−1.15** | −10.53 | −10.48 | −10.53 | −10.48 | **4** | 417 |
| Ocean Ave bridge | 500 | −9.97 | −10.00 | −10.53 | −9.97 | −10.53 | 453 | 393 |
| below Main St | 1600 | −5.82 | −5.82 | −4.71 | −5.85 | — | 594 | 591 |
| Main St (NJ 71) bridge | 1740 | −5.52 | −5.36 | −5.72 | −5.67 | — | 356 | 142 |
| USGS gauge reach | 1920 | −4.91 | −4.86 | −4.50 | −4.91 | — | 237 | 285 |
| upriver | 2300 | −4.29 | −3.89 | −4.30 | −3.91 | — | 182 | 164 |

Over the whole throat (s 310–500 m) the nj3r 2012 bed has a median of −0.92 m and its sill is at −0.04 m. eHydro
2015 has a median of −7.5 m there. The winning source in the nj3r 2012 subgrid (`src_subgrid_lev3`) is **20 =
r2_lidar**, and `r2_lidar_src` = 3 = `usace_ncmp_2010`. Everywhere else the winner is 30 (eHydro), 33 or 40.
`fig_maps.png` shows the plug as a light band across the inlet mouth.

**The bridges are not the problem.** The R7 OSM deck list (`r7/decks.parquet`) has only Ocean Avenue and Main Street
here. NJ 35 and the NJ Transit bridge are not in it, but the profile has no sill above −3.8 m anywhere from Ocean Ave
to 0.7 km past the gauge, which covers where they cross. Under Main St the nj3r bed is actually **better** than 2.0:
A0 356 vs 142 m², because R4 continuity (source 40) removed the partial sill that 2.0 had there.

### Mesh and subgrid links (`mesh_check.py`, `mesh_sections.csv`)
Both meshes are **level 4, 25 m faces** at every section, so the mesh is not the cause. The links whose face-centre
pair crosses each section give:

| section | uv_zmin min, nj3r / nj2w | flow area at zs 0 m, nj3r / nj2w | at +1 m | at +2.5 m (≈ Sandy peak) |
|---|---|---|---|---|
| throat s=360 | −1.65 / −6.33 | **7 / 367 m²** | 144 / 473 | 403 / 714 |
| throat s=400 | −1.65 / −6.34 | **5 / 386** | 105 / 468 | 340 / 658 |
| throat s=470 | −2.32 / −10.48 | **5 / 413** | 38 / 475 | **206 / 603** |
| Ocean Ave s=500 | −10.11 / −10.31 | 353 / 427 | 426 / 489 | 563 / 595 |
| Main St s=1740 | −5.74 / −5.72 | 598 / 199 | 798 / 374 | 1098 / 636 |

Flow area = Σ(link width × subgrid `uv_havg` at that level). Even at the storm peak the controlling throat section
carries only about a third of 2.0's flow area. At tide levels it carries about 1 %.

### Water levels (`timeseries.py`, `timeseries_table.csv`, `fig_timeseries.png`)
Hourly map zs. The gauge is map-sourced in `domain.py` because its his point sits on a dry bank.

| point | nj3r 2012: range 10-28 00 → 10-29 04 / peak | nj2w 2012: range / peak |
|---|---|---|
| ocean, 250 m off the jetty tips | 1.56 m / 2.69 m (10-30 00:00) | 1.57 m / 2.69 m (10-30 00:00) |
| inside, gauge reach | **0.47 m / 2.38 m (10-30 02:00)** | 1.62 m / 2.71 m (10-30 00:00) |
| inside, Shark River basin | 0.47 m / 2.41 m | 1.63 m / 2.73 m |
| observed, USGS 01407770 | 1.82 m (record ends 10-29 04:00) / published crest 3.34 m | |

The scorer's own numbers (`metrics.csv`) tell the same story. Tidal range at the gauge is **0.28 m** in nj3r 2012,
1.59 m in 2.0 and 1.54 m observed. Tide phase lag is **120 min** (2.0: ~10 min). The ocean side is identical in
both runs, so the forcing is the same. This is the textbook choked-inlet signature: the tide is cut to a quarter,
the peak is 0.3 m lower and 2 h late, and the water drains slowly afterwards.

### Structures (`weir_drn_check.py`)
In both runs, no weir polyline (52 in each) crosses a 4 × 3 km box around the inlet and basin. The nearest is
`seabright_seawall_south_monmouth_beach`, 14 km away. The nearest `sfincs.drn` point is 115 km away (Delaware side).

## The eHydro surveys (step 1)
- The 2012 rule bed takes **NJ_10_SRI_20150902_CS_4383_15** (condition survey, 2015-09-02, 1,038 days after D;
  `products/2012/r3_ehydro_surveys.csv`). The index holds **38 Shark River Inlet surveys, 2015-09-02 → 2026-07-29**,
  with **none before Sandy**, so "nearest after D" is the right pick. The same survey is 2.0's hand tier
  `data/elevation/ehydro_nj.tif`, and the two gridding chains agree to a few cm in the channel.
- The 2026 rule bed takes **NJ_10_SRI_20260729_BD_5714_30** (before-dredge survey, 2026-07-29). It covers only the
  outer channel up to the Ocean Ave bridge (0.61 km² gridded). Upriver of it the 2026 bed is within ~1 m of the 2015
  survey.
- Datum and sign: New York district (CENAN), soundings are **negative elevations in ft below MLLW**
  (`sign = 1`, `vd = MLLW`; the 2026 file has 100 % negative values). The house reader converts them to m NAVD88.
  The 2026 survey is 1–2 m shallower than 2015 in the outer channel (−5.6 vs −7.6 m at s 200): shoaling before a
  dredge, as the BD label says.

## Suggested fix, by rule (one line)
**In R3, let eHydro (only eHydro, not BlueTopo / ENC) replace R2's topobathy-lidar pixels inside the USACE federal
channel polygons (National Channel Framework). Everywhere else F2 holds.** This is the exemption the F2 audit offered.
- Cost: one new public layer (NCF). That it covers this throat is **unverified** (Shark River Inlet is a federal
  project, so it should).
- Cheaper fallback with no new data: exempt eHydro from F2 everywhere. Cost: the 2015 survey's nearshore strip would
  also replace the pre-Sandy 2010 lidar on the Belmar / Avon beach face (the audit measured 0.31 km² there, median
  0.85 m lower).
- Either way, re-run the 2012 composer for pass 1 → R4 → R5 → subgrid. The 2026 bed is unaffected.
- It would help to add a printout to the bed checks: **"area below MSL per inlet throat, R2-won pixels in federal
  channels"**. This failure passes every current guard.

## Loose ends (not investigated)
- 2.0's own −0.56 m at the published crest is a different question. With waves off, the ocean point peaks at
  2.69 m and 2.0 passes that straight through. The observed 3.34 m crest is higher than our offshore water, so
  that gap is probably wave setup or the boundary, not the inlet.
- (Inference) R4 continuity did not lower the sill, probably because the NHD flowline stops at the sea-polygon edge
  and never enters the throat. `r4_continuity` has no value there.

## Files
`sample_lib.py` (affine sampler with a `rasterio.sample` self-check, for the ROTATED subgrid rasters) · `maps.py` →
`fig_maps.png` (+ `maps.npz`, 9 MB, deleted: re-run, 12 s) · `channel_profile.py` → `profile.csv`, `fig_profile.png` · `mesh_check.py` →
`mesh_sections.csv` · `timeseries.py` → `timeseries.csv`, `timeseries_table.csv`, `fig_timeseries.png` ·
`weir_drn_check.py`. Run from the repo root with the §4 env. Each script takes seconds to about 40 s on a compute node.
