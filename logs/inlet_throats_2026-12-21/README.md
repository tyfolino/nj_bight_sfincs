# Is Shark River the only inlet the 2012 rule bed paves shut? (2026-12-21)

Follow-up to `logs/shark_river_2026-12-21/`. There, the Shark River throat in the nj3r 2012 rule bed was paved
by NCMP 2010 topobathy lidar. R2 painted it because NHD's SeaOcean 445 polygon reaches into the throat, and
audit-F2 (`bedrules.compose_products`: `ov[~water | lidar] = nan`) then blocked the eHydro survey.

## Answer

**Yes. Shark River is the only throat that is choked.** I checked 17 inlets, river mouths and canal ends. Every
throat except Shark River and Hereford has a cross-section close to the 2.0 bed's, or larger. Only at
Shark River does the tide behind the inlet collapse: 0.28 m in nj3r 2012 vs 1.53 m in nj2w, observed 1.54. The
other back-bay gauges differ between the runs by at most 0.26 m, in both directions: Sea Bright +0.18, Sea Isle
+0.26, Tuckerton −0.18. None of those sits behind a reduced throat. The ocean tide off every inlet is the same in
the two runs (1.49–1.57 m).

**The F2 mechanism is small domain-wide.** In the 2012 bed, F2 throws away eHydro under topobathy lidar on only
**0.75 km²** (2026 bed: 2.54 km²):

| class (2012 bed) | km² | eHydro − lidar, median (p10) | where |
|---|---|---|---|
| inlet throat | 0.012 | **−6.2 m** (−9.6) | Shark River only |
| navigation channel at or off an inlet | 0.119 | −1.6 m (−13.9) | Sandy Hook Channel at the Hook tip (0.024; a strip on the tip's edge, the channel section is unchanged), Barnegat outer channel (0.034, −0.8 m), Rockaway Inlet NY (0.058), Coney Island (0.003) |
| beach face / nearshore | 0.617 | −0.2 m (−0.9) | the Sea Bright–Manasquan beach-fill survey `CENAN_NJ_22_SBM`, a **2021** survey (3,074 days after D) |

In the 2026 bed, F2 blocks no eHydro at any throat. The SBM strip makes up 2.34 of its 2.54 km², with a median
change of +0.02 m.

**A second instance of "topobathy lidar paves a channel", which no eHydro fix reaches: Hereford Inlet.** Over a 120 m
stretch at offsets +20 to +140 m of the s = 700 transect, the deep channel sits at **+0.3 to +0.7 m** in nj3r 2012
(nj2w: −6 to −8 m). It comes from post-Sandy topobathy lidar, `usace_capemay_ac_2020` / `usace_ncmp_2022` (R2 ids
26 / 29), filling in where NCMP 2010 has no data. The 2026 bed has the same pavement. That section's area is about
1/3 of 2.0's. Hereford is not a federal channel, so it has no eHydro. ENC says only "≥ 0 MLLW", and the 2012
BlueTopo covers ~nothing there. **The tide behind it is unaffected:** Stone Harbor reads 1.22 / 1.22 m, observed
1.21, and the peak error is −0.31 / −0.30. Hereford has other channels. (Inference) A post-D lidar in a migrating
inlet may also be right for 2026 and wrong for 2012.

## The fixes, at the throats (`abfix.py`, 2012 bed)

| | Shark River A0 min (now 1.6 m²; nj2w 355) | A25 min (now 161; nj2w 520) | everything else |
|---|---|---|---|
| **B**: eHydro exempt from F2 everywhere | **369 m²** | 572 | Barnegat +4 %, Sandy Hook +2 %. Also repaints the 0.62 km² SBM beach strip (median 0.2 m deeper, from a 2021 survey) |
| **A**: only inside federal channel polygons, using ENC DRGARE as the stand-in | **192 m²** (half fixed) | 502 | DRGARE covers only 51 % of Shark's blocked pixels and none of the others |
| **A′**: only where the survey is a navigation-channel survey (all except SBM) | 369 m² | 572 | the same as B at every throat, and leaves the beach strip alone |

**The USACE National Channel Framework (NCF) ChannelArea polygons are NOT in the repo for the NJ coast.** The only
cached copies are the Cohansey (`logs/cohansey_sources_2026-10-22/usace_ncf/`) and the Raritan / Kills
(`logs/raritan_2026-10-05/C_kills_bed/raw/ncf_layer2.geojson`). The 10-05 sweep's full NCF download
(`/scratch/tpj8/audit_v4_hot_plus_2026-10-05_channels`) is gone. So whether NCF covers the Shark throat is
**unverified**. Caveat for A: the eHydro index keys surveys by NCF `channelareaidfk`, and the beach survey carries
one too (`CENAN_NJ_22_SBM`). If NCF holds a polygon for it, A would also repaint the beach face. A′ (filter by
channel area / survey type) avoids needing NCF at all.

## Table (`throats.csv`, `gauge_metrics.txt`, `ocean_range.csv`)
A0 = each bed's own minimum, over the throat transects, of the flow area below 0 m NAVD88 (m²). The winner is the
nj3r 2012 subgrid source, depth-weighted, at its own choke. Tide in: the scorer's `tide_mod_range` / `tide_obs_range`.
Out: map zs 500 m seaward (200 m at Shark and Manasquan), 10-28 00:00 – 10-29 04:00, and the same in both runs.

| inlet | A0 nj3r 2012 | nj3r 2026 | nj2w 2012 | winner (nj3r 2012) | tide in: obs / nj3r / nj2w (gauge) | out |
|---|---|---|---|---|---|---|
| Sandy Hook Channel (Hook tip) | 14,081 | 15,260 | 14,066 | R1 57 %, eHydro 29 % | — | — |
| Shrewsbury R. @ Highlands | 1,029 | 1,023 | 829 | R3 dem_lower 83 % | 1.28 / 1.45 / 1.27 (Sea Bright) | — |
| **Shark River** | **1.6** | 375 | 355 | **R2 lidar** (85 % of the 2.0-wet width at 2.0's section) | 1.54 / **0.28** / 1.53 | 1.56 |
| Manasquan | 401 | 377 | 294 | R4 67 % | 1.41 / 1.45 / 1.42 (Pt Pleasant) | 1.55 |
| Point Pleasant Canal | 259 | 259 | 221 | eHydro 51 %, dem_lower 48 % | 0.20 / 0.19 / 0.18 | — |
| Barnegat | 2,332 | 2,597 | 2,356 | eHydro 73 %, R2 14 % | 1.00 / 0.74 / 0.74 (Barnegat Light) | 1.51 |
| Little Egg | 5,395 | 5,349 | 5,341 | eHydro 65 %, R1 34 % | 0.93 / 0.95 / 1.13 (Tuckerton) | 1.50 |
| Brigantine | 176 | 170 | 176 | R1 100 % | — | 1.49 |
| Absecon | 4,100 | 4,252 | 3,919 | R1 94 % | 1.34 / 1.28 / 1.23 (Absecon Ch.) | 1.49 |
| Great Egg Harbor | 3,129 | 3,175 | 2,539 | eHydro 95 % | 1.23 / 1.22 / 1.25 (SSS Great Egg) | 1.52 |
| Corson | 373 | 318 | 290 | ENC 59 %, R1 41 % | 1.21 / 1.16 / 0.90 (Sea Isle) | 1.54 |
| Townsends | 127 | 182 | 42 | R1 91 %, R2 9 % | — / 1.20 / 1.23 (Avalon) | 1.54 |
| Hereford | **643** | **624** | 1,789 | R1 76 %, **R2 23 %** | 1.21 / 1.22 / 1.22 (Stone Harbor) | 1.55 |
| Cold Spring (Cape May) | 646 | 558 | 604 | eHydro 49 %, R1 46 % | 1.19 / 1.39 / 1.41 (Cape May Hbr) | 1.55 |
| Cape May Canal W | 313 | 333 | 255 | dem_lower 41 %, eHydro 33 % | 1.58 / 1.51 / 1.54 (NOAA Cape May) | 1.69 / 1.74 |
| Cape May Canal E | 363 | 367 | 352 | dem_lower 47 %, eHydro 29 % | — | — |
| C&D Canal E | 2,378 | 2,377 | 2,367 | dem_lower 94 % | 1.48 / 1.65 / 1.65 (Reedy Pt) | — |

Peak errors (nj3r / nj2w): Shark River is the big mover, pub −0.94 / −0.56 and prefail −1.06 / −0.32. The next
largest at an inlet gauge are Sea Bright pub +0.11 / −0.05 and SSS Great Bay −0.29 / −0.40. Every other inlet
gauge moves by ≤ 0.07 m. Townsends' 42 m² nj2w minimum is at the inner end of the axis (s 1,760 of 2,050), in the
bay behind the throat, so it is not the inlet's throat. Brigantine is a small inlet in all three beds.

## Also screened
- `enc_paving.py`: topobathy-in-water pixels ≥ 2 m above the ENC band's shallowest depth (DRVAL1). 1.57 km² in
  2012 and 1.47 km² in 2026. Most of it is dry sand inside an outdated SeaOcean polygon (lidar ~+2 m, ENC −0.6 to
  −0.8 = MLLW). A few ebb-shoal and channel patches at Little Egg, Corson and south of Hereford have no eHydro. Their
  throats are not reduced (table).
- `screen_bt.py`: BlueTopo, which F2 also blocks. 2012: 0.05 km² under topobathy (none at a throat). 2026: 0.145 km²
  ≥ 2 m deeper than the lidar.

## Files
`inlets.py` (the 17 throat axes, hand-drawn on `fig_inlet_maps_*.png`) · `screen_f2.py` → `f2_pixels_<date>.npz`
(rebuildable, ~20 s) · `screen_bt.py` · `clusters.py` → `f2_clusters_<date>.csv` · `b_classes.py` →
`b_classes.csv` · `enc_paving.py` · `inlet_maps.py` · `throats.py` → `throats.csv`, `throat_profiles.npz`,
`fig_throats.png` · `abfix.py` → `abfix.csv` · `ocean_range.py` → `ocean_range.csv` · `gauge_metrics.txt`. Run from
this dir with the §4 env plus
`PYTHONPATH=<repo>:<repo>/logs/shark_river_2026-12-21 PROJ_DATA=/home/tpj8/nj_sandy_sfincs/micromamba/envs/sfincs/share/proj`.
The subgrid rasters are rotated (~39°) and are sampled through the affine (`sample_lib`, with a self-check). The
products are north-up.

## Follow-up: rules C and D, measured on both beds (`cd_fix.py`)
The user rejected A, A′ and B. These two were measured instead. Nothing was rebuilt: each rule is applied to the
F2-shielded pixels (`f2_pixels_<date>.npz`) and to the 17 throat transects. Outputs: `cd_pixels.csv` (domain-wide
change, by class, tier and era), `cd_throats.csv`, `cd_suspicious.csv` (pixels deepened by more than 2 m outside any
known channel), `cd_fix.log`.

**C: "deeper of the two on mapped water".** Where R2 painted topobathy lidar in mapped water, the pixel takes
min(lidar, survey). The survey is taken in R3's own order: eHydro, else the lower of BlueTopo and ENC. A survey can
then only deepen a pixel. **C_noENC** is the same without the ENC tier.

**D: "the sea stops at the inlet mouth".** R2's topobathy zone (NHD SeaOcean 445) is cut at the mouth. The cut-off
pixels fall to the ordinary tiers with no F2 shield: eHydro if present, else min(CUDEM, BlueTopo, ENC). Candidate
mouth lines:
- **(i) NHD's own features: no cut.** NHD already closes the sea at the Ocean Ave bridge: the 445 edge is 10 m from
  the bridge, and no other FType touches it. That *is* today's rule. NHD Coastline lines (FType 566) are by
  definition the 445 edge. (I stopped a read of the zipped NHD gdb's line layers after ~25 min: a bbox read through
  `/vsizip` is too slow.)
- **(ii) OSM jetty tips: not testable locally.** The only OSM breakwater extract (`modern_2026/downloads/structures/
  osm_overpass`) covers lat ≥ 40.45, which is none of the 17 inlets except Sandy Hook / Shrewsbury. It needs an
  Overpass download. It would also need a pairing rule for which two jetties face each other. Hereford, Corson,
  Townsends, Little Egg and Brigantine have no jetty pair, so they would never be cut.
- **(iii) Shoreline:** CUSP is not local. The USGS lidar-shoreline points that are local (2017 and 2020) are
  post-Sandy, and closing an inlet with them needs a rule for bridging gaps. Not tested.
- **(iv) D_open r, tested:** the 445 polygon is opened by a disk of radius r (shrink by r, grow by r). Every arm of
  the sea narrower than 2r is cut. That is one parameter, public data, and no per-inlet picks. At Shark the cut
  falls 149 / 154 / 165 m seaward of the Ocean Ave bridge for r = 50 / 100 / 150 m, which is ~25–40 m inside the
  jetty tips (~190 m).

### Throats: area below 0 m (and below +2.5 m), m²
Only Shark, Barnegat, Manasquan, Hereford, and the throats that move by more than 5 %, are listed. The rest
change by less than 1 %.

| throat | bed | now | C | C_noENC | D_open50 | D_open100 | D_open150 | nj2w 2012 |
|---|---|---|---|---|---|---|---|---|
| Shark River | 2012 | **1.6** (161) | 406 (607) | 369 | 306 (607) | **408** (607) | 414 (607) | 355 (520) |
| Shark River | 2026 | 375 (652) | 376 | 376 | 375 | 376 | 376 | — |
| Barnegat | 2012 | 2,332 | 2,463 (+5.6 %) | 2,454 | 2,332 | 2,332 | 2,340 | 2,356 |
| Barnegat | 2026 | 2,597 | 2,668 | 2,668 | 2,597 | 2,597 | 2,597 | — |
| Manasquan | both | 401 / 377 | = | = | = | = | = | 294 |
| Hereford | 2012 | 643 | **741 (+15 %)** | 643 | 643 | 643 | 643 | 1,789 |
| Hereford | 2026 | 624 | **832 (+33 %)** | 632 | 624 | 624 | 624 | — |
| Sandy Hook Ch. | 2012 / 2026 | 14,081 / 15,260 | +5.5 % / +5.4 % | +2 % / +5.4 % | = | = | = | 14,066 |
| Townsends | 2012 | 127 | 136 (+7 %) | 127 | 130 | 136 (+7 %) | 136 | 42 |

### Domain-wide change (topobathy-lidar pixels in mapped water)
dz = new − now, in m.

| rule | bed | km² changed | inlet / channel | beach face / nearshore | dz median (p10, p90) | deeper > 2 m | supplied by |
|---|---|---|---|---|---|---|---|
| C | 2012 | 7.34 | 1.10 | 6.24 | −0.86 (−2.72, −0.14) | 1.61 km² | ENC 6.76, eHydro 0.53 (SBM beach fill 0.41), BlueTopo 0.05; **post-Sandy surveys 0.51** |
| C | 2026 | 9.31 | 1.13 | 8.18 | −0.63 (−2.53, −0.05) | 1.56 | ENC 6.06, BlueTopo 2.04, eHydro 1.21 (SBM 1.11) |
| C_noENC | 2012 | 0.58 | 0.12 (median −2.1) | 0.46 (median −0.5) | −0.64 (−2.88, −0.12) | 0.09 | eHydro 0.53 (**SBM 0.41**), BlueTopo 0.05; **post-Sandy 0.51 of 0.58 = 87 %** |
| C_noENC | 2026 | 3.33 | 0.25 | 3.08 | −0.31 (−1.32, −0.02) | 0.15 | BlueTopo 2.12, eHydro 1.21 (SBM 1.11) |
| D_open50 | 2012 | 0.058 | 0.019 (median −5.4) | 0.039 | −1.10 (−6.24, +0.36) | 0.021 | CUDEM 0.035, eHydro 0.012, ENC 0.011; post-Sandy 0.012 (the 2015 Shark survey) |
| D_open100 | 2012 | 0.139 | 0.026 (median −5.1) | 0.113 | −0.79 (−4.74, +0.68) | 0.037 | CUDEM 0.100, ENC 0.023, eHydro 0.015; post-Sandy 0.015 |
| D_open150 | 2012 | 0.234 | 0.033 | 0.201 | −0.64 (−4.09, +0.75) | 0.056 | CUDEM 0.180, ENC 0.035, eHydro 0.018 |
| D_open100 | 2026 | 0.111 | 0.007 | 0.104 | −0.42 (−3.62, +0.26) | 0.025 | CUDEM 0.073, ENC 0.015, BlueTopo 0.014 |

There is no "other" class (bays, rivers): R2 accepts topobathy lidar in water only inside SeaOcean 445. D also
**raises** a little (0.01–0.05 km²): in the cut-off coastline corners CUDEM is higher than the lidar.

**Suspicious: deeper by more than 2 m outside any known channel** (`cd_suspicious.csv`):
- **C:** 1.32 km² (2012) and 1.37 km² (2026), 98 % of it from ENC. It sits on the Little Egg ebb shoals (−74.314,
  39.469; 0.22 km²) and the south end of Long Beach Island (−74.22, 39.59). There, ENC's band says ≥ ~MLLW while the
  lidar shows a shoal or a beach. It is a chart band floor against a moving shoal, not a channel.
- **C_noENC:** 0.024 / 0.12 km², BlueTopo and eHydro, scattered.
- **D_open:** 0.006–0.04 km², CUDEM / ENC at coastline corners near Corson, Townsends, Sea Bright, and on the DE side.

### Verdict
- **C, as written (with ENC):**
  - Fixes Shark: 406 m².
  - Repaints 7.3 km² of beach face and shoal, deepening 1.6 km² of it by more than 2 m, almost all from ENC band
    floors. That is the largest accuracy cost of any option.
  - Easy to describe ("a survey can only deepen lidar on mapped water"), but the ENC tier makes it a different bed.
- **C_noENC:**
  - Fixes Shark: 369 m².
  - On the 2012 bed it is B minus the raises. 87 % of what it changes is post-Sandy surveys, mostly the 2021
    Sea Bright–Manasquan beach fill (0.41 km², −0.5 m median). That is exactly the era problem the user dislikes.
- **D_open100: the cleanest measured.**
  - Fixes Shark: 408 m² vs 355 in 2.0.
  - Changes 0.14 km² domain-wide (2012) and 0.11 km² (2026), and no other throat moves by more than 7 %.
  - One sentence and one public layer: "the open-coast zone is the NHD SeaOcean polygon opened by a 100 m disk".
    Arms of the sea narrower than 200 m are not open coast.
  - Its accuracy cost is small: ~0.1 km² of coastline corners go back to CUDEM, with some raises.
  - r = 50 leaves Shark at 306 m², because the last ~40 m inside the tips stays lidar. r = 150 adds only coastline
    corners.
  - **Caveat:** r is a chosen number, and the 200 m width cutoff is tuned to jettied inlets. It does not reach
    Hereford, whose pavement has a different cause (post-D lidar, no survey).
- **D via NHD features:** no cut; NHD already ends the sea at the bridge.
- **D via OSM jetty tips:** needs a download and a pairing rule, so it is hand-pick-adjacent.
- **D via shoreline:** needs a gap rule and uses post-Sandy data.
