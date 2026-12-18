# Barrier side of the DEM-level bed sweep (S3a, S3b, S4 barriers): 2026-12-18

Read-only sweep. Nothing outside this folder was edited, and no weir file, overlay or registration was built. All
compute ran in holder 65468778 (≤ 16 cores, peak < 40 GB), one process at a time.

## In plain words

**The direction nobody had searched, barriers the beds hold too LOW, turned up no bed error that changes a Sandy
answer.** Everything it found is one of three things:

1. **A structure choice already made.** The biggest single effect is the **Pews railroad stop-log closure**, which is
   drawn OPEN in every set (user 12-14, "no longer operable"). With it shut, **1.65 km² (2012 bed) / 1.96 km² (2026
   bed)** of normally-dry Keansburg / East Keansburg would stay dry at Sandy's level. This is a static estimate. It is
   not a defect; it is the price of that decision, now measured. The 2010 K2 Carr Ave gap in the 2012 set adds
   0.45 km² (also decided).
2. **Levees and dikes the NLD documents but no weir set holds.** 77 NLD systems are on the mesh. 13 carry a weir (8 of
   them on ≥ 90 % of their crossings), and the rest pass water at their ground, which is the known sub-cell effect.
   - **Storm sets:** the 11-04 decision stands (Sandy overtopped most of them, and MOTF shows them wet behind).
     Measured anyway: drawn as weirs, the lines alone would keep 3.4 km² (2012) dry at Sandy, spread over 15
     systems (Keansburg, Chester and Gibbstown aside). The largest is Fishing Creek (Cape May), but its crest is only 5 cm above Sandy.
   - **Inundation set** (MHHW + 0.6 m, gates open): the decision was never made for this case. Here the dikes hold.
     **16 systems** (Durham, the New Castle DE dikes, Red Lion, Buckhorn Rd, Sheppard Davis, Tinicum PA …) would keep
     **4.8 km²** dry. This is **auto-fix**: weir lines at the NLD crest Z (`fix_rows.csv`).
3. **The mesh, not the bed, lowers the ocean dune.** Along the ocean frontage, the face graph lets water across
   **0.7–0.9 m below the lowest pixel crest** of each 500 m stretch (median). On 52 / 56 of 399 stretches, Sandy's
   still-water beach level sits between the two. The static consequence is tiny (≤ 0.017 km² per stretch), because
   the back bay floods the same land. The overwash VOLUME was not measured. This is a step-4 question on the nj3 mesh,
   not a bed fix.

**The pixel beds hold the mapped barriers well.** At pixel level the 2012 bed misses an NLD crest by > 0.5 m on 22 % of
route length, against 12 % on the 2026 bed. The misses are Delaware dikes smeared in CUDEM. They matter only for which
crest a dike weir takes: the NLD Z, not the 2012 lidar. The registry lines sit at or above their NLD crest everywhere.
The only one below both the NLD and the lidar is Keansburg, at a crest of 5.6–5.9 m, 2 m above Sandy.

**Spurious ridges on land (S3b) are rare.** Held pockets cover:
- 4.8 km² (2012, Sandy), 6.4 km² (2026, Sandy) and 10.4 km² (2026, MHHW + 0.6) of normally-dry ground below the nearby
  water and cut off from it;
- 19 / 34 / 39 bottleneck ridges with ≥ 0.05 km² behind each.

At almost every ridge, all the source tiers agree (CUDEM, NJ 10 ft, 3DEP, the modern lidar), so the ridge is real
ground: a road or rail fill, a bulkhead, a dune. Where water truly passes, it passes through a **culvert**. The cases:
- **Gibbstown / Greenwich Twp** (MOTF 100 % wet behind): these are exactly the registry's candidate
  `gloucester_culverts_v11` (7 NJDOT culverts, user eye check 11-09). **Auto-fix:** promote that drn to both sets.
  It frees 0.38 km² at Sandy and 1.2–2.4 km² at MHHW + 0.6.
- **One genuine bed suspect: the Lake Takanassee outlet** (Long Branch). The 2026 bed's modern lidar holds a FLAT
  3.1 m over the outlet under Ocean Ave. The 2012 bed, CUDEM, NJ 10 ft and USACE 2010 all read 0–1 m there. It looks
  like a deck (C3). **EYE CHECK.**
- **Two more culvert questions near power sites: EYE CHECK.**
  - Sayreville: 0.32 km² at MHHW + 0.6; Sayreville Energy Center 2.1 km.
  - Gloucester City / Brooklawn: 0.11 / 0.23 km²; Gloucester Substation 1.3 km.

**S4 (DE / PA / Staten Island banks), swept by the same tests:**
- 8 NLD inundation auto-fix rows are on these banks: DE 4 (1.97 km²), PA 4 (Tinicum, 0.29 km²).
- In the storm sets, DE and PA hold 0.4 km² each (no change, 11-04).
- Pockets there are small and real ground: DE 0.2–0.9 km² over 1–10 ridges; PA = the Rohm & Haas weir doing its job
  and the Navy Yard edge.
- Staten Island:
  - Oakwood Creek W Bank levee (NLD 2.83 m): drawn at 0.74 m, but Sandy (3.57 m) topped it anyway.
  - New Dorp / Oakwood Beach berm: holds 0.31 km² at MHHW + 0.6, and it is real.
- Nothing there needs an eye check.

**Eye checks: 3** (below). **Blocks step 3: nothing.** Three inputs are needed:
- the user's yes / no on the NLD dikes in the inundation set, and optionally in the storm sets;
- the registry status change for the Gloucester culverts (hand-edited; not done here);
- the Takanassee answer, which is one possible lower-only row for the 2026 bed.

## Pre-registration (written 12-18 BEFORE any diagnostic was computed)

**Beds.** 2012 = `experiments/nj2w_bed2012_final/_subgrid_nj2_2012_final3` (pixel raster + its `sfincs_subgrid.nc`);
2026 = `experiments/nj2w_bed2026_final/_subgrid_nj2_2026_final2`. Pixel rasters are read through the affine only
(rotated frame, CLAUDE.md §5); no boundless window reads.

**Weir sets (dated, from the registry composer).** 2012 storm = `composed/C1_2012-10-29_shut_era_bed2012.weir`;
Dec 2026 storm = `C2_2026-12-31_shut_era_bed2026.weir`; Dec 2026 inundation = `C3_2026-12-31_open_era_bed2026.weir`.
Snapped to the nj2 mesh with the engine's float32 rule (`walls_elizabeth_rahway_2026-11-05/engine_snap_f32.py`,
logic copied, per bed: a point is kept only where crest > the link's `uv_zmin`).

**Graph (the ranking proxy).** The nj2 face graph (5,181,372 faces). nj3 = nj2 + the level-4 river band, so away from
the 57 band channels the graph is the 3.0 graph. Link sill = max(`uv_zmin`, `z_zmin` of both faces), raised to the weir
crest on kept weir links. Connection level C = minimax over paths from the forced boundary (`mask == 2`), the
`post_build_gate.connect` walk, with the bottleneck link of every face recorded.

**Levels.** Sandy = `zsmax` of the 2012 waves-off run `nj2w_bed2012_final/p4-nowaves+river-iv+…` on faces wet by
≥ 0.10 m and statically sea-connected (C ≤ zsmax); a dry face takes the nearest such face's level within 2 km
(none → not scored). Used for both beds (on the 2026 bed it is a proxy, PLAN). Inundation (2026 bed only) =
MHHW + 0.6 m (VDatum MHHW, `nj_sfincs/normal_surface.py`).
**Normally dry** = face mean ground (`z_zmax − z_volmax / area`) ≥ W (pool, else MHHW, else 0 m NAVD88).

**Ranking diagnostic (consequence of a fix).** Apply the fix to the link sills (S3a: raise the links an NLD / source
line crosses to the source crest; S3b: lower the bottleneck links to the ground either side), recompute C, and report
(i) the normally-dry area whose C moves by > 0.10 m, and (ii) the normally-dry area that switches wet / dry at the
level that would use the path (C_old ≤ L < C_new, or the reverse). Ranked by (ii), then (i). Flag a candidate within
500 m of a power site (`data/power_infra/`), a scored HWM (`data/validation_nj2/sandy_hwms_nj2.geojson`) or a gauge.

**S3a tests (a real barrier held LOWER than its source, or a gap).**
- (a) NLD routes (layer 15) and floodwalls (layer 12), fetched 2026-11-04, crest Z (US ft → m NAVD88; Z ≤ 0.5 ft =
  unknown). Every link a line crosses (engine rule): model crest = that link's sill (with weirs). Deficit
  D = NLD crest − model crest. **Flag** a line where D > 0.30 m on ≥ 3 crossings AND the level there (Sandy, and for
  the 2026 bed also MHHW + 0.6) exceeds the model crest by ≥ 0.05 m (water actually uses the gap).
  Separately, per 5 m sample: pixel crest P = max over a ±12 m transect at 3 m; **pixel flag** where NLD − P > 0.50 m
  over ≥ 15 m (the lidar does not hold the crest: a floodwall, or a CUDEM smear).
- (b) Gap / flank: inside each NLD leveed area (layer 16, shrunk 20 m), normally-dry faces whose C < (NLD crest p10 of
  its routes) − 0.10 m and C < the level. The bottleneck link that sets their C is located; > 50 m from every route of
  the system = **flank / gap**, else **low point on the line**.
- (c) Registry lines in the dated sets: crest written vs the NLD crest (NLD-based lines) and vs the bed's own pixel
  crest; a line whose crest is > 0.30 m below both over ≥ 3 crossings is flagged (a 2012 line crested from post-2012
  lidar that is higher than the 2012 bed is reported, not flagged).
- (d) Ocean / bay frontage (dune, seawall): per 500 m stretch of the 11-22 beach-top line, strip minimax sill (graph,
  ocean faces → faces 150–350 m landward) vs the strip's pixel crest (p10 of the 5 m transect crests). **Flag** where
  pixel − graph > 0.30 m AND the beach-face Sandy peak lies between them. Fix form = weir line at the pixel crest (the
  Sea Bright form); consequence by raising the strip's crossing links.

**S3b test (a ridge no barrier source supports, across a low-ground path).** Held pockets: normally-dry faces with
mean ground < L − 0.10 m and C > L + 0.05 m. Grouped by the bottleneck link that sets C. A bottleneck with
≥ 0.05 km² held behind it is a candidate. Each is classed: on a weir link (the structure is doing its job → leave);
within 30 m of an NLD route / embankment / floodwall (supported → leave unless (a)/(b) says lower); otherwise the pixel
profile across the link (ridge height above both sides, width at L) and the tier stack at the ridge top say what
holds it (building burn, tier seam, deck, road / rail fill, natural ground). On the 2012 bed the MOTF wet fraction
inside the pocket is the independent signal (≥ 50 % wet = the ridge probably did not hold in Sandy).

**Decisions.** auto-fix = an independent source documents the fix (NLD Z, registry, design document, lidar of the
right era); auto-leave = consequence (ii) < 0.05 km² and no asset / mark within 500 m, or the source supports the bed;
EYE CHECK = the consequence is real and the sources disagree (at most 7). A cm-level effect gets one line.
**S4** = all of the above reported separately for the DE, PA and Staten Island banks (Census county polygons).

**Thresholds** (0.30 m line deficit, 0.50 m pixel deficit, 0.10 m C move, 0.05 km², 500 m, 50 m, 30 m) are locator
settings, not parameters.

## Results

Self-checks:
- The engine u/v counts of the three dated sets on the two beds equal the 12-14 counts exactly: C1 3999, C2 4296,
  C3 4286 (`out/s1_graph.log`).
- Normally-dry active area: 6,603 km² (2012 bed) and 6,521 km² (2026 bed).
- Sandy wet and sea-connected: 3.65 M faces.

### S3a (a) NLD routes: crest held lower than the NLD (`out/nld_crossings_<set>.csv`, `nld_systems_<set>.csv`)

- 4,394 links cross an NLD route. 2,748 / 2,723 / 2,599 of them (2012 storm / 2026 storm / 2026 inundation) sit
  > 0.30 m below the NLD crest with water above them.
- That is the sub-cell effect on every line without a weir. Lines with weirs read at the NLD:
  - Elizabeth RB / LB South, Rahway SB, Henby, Rohm & Haas: model = NLD within 0.01 m;
  - Supawna Meadow, Pine Mount Bacons Neck: the same.
- Consequence = the line alone at the NLD crest, re-walked over the whole graph. The normally-dry area that switches
  at the level:

| set | systems ≥ 0.05 km² | km² | largest |
|---|---|---|---|
| 2012 storm (Sandy) | 18 (NJ 12, PA 5, DE 1) | 5.6 incl. Keansburg 2.1 | Keansburg 2.10 (= the stop logs + K2, decided); Fishing Creek 0.76 (crest 1.77 vs Sandy 1.72); Buckhorn Rd 0.52; Buttonwood DE 0.41; Sheppard Davis 0.41 |
| 2026 storm (Sandy proxy) | 14 | 5.0 incl. Keansburg 2.0 | same order |
| 2026 inundation (MHHW + 0.6) | 18 (NJ 9, DE 4, PA 5) | 5.8 | Durham 0.91; Army Creek DE 0.67; Broad Dyke DE 0.53; Keansburg 0.48 (the Waackaack gate is open by rule); Red Lion DE 0.48; Buckhorn 0.47; Chester 0.39 (artefact, B034) |

(b) **Gaps and flanks** (leveed-area leaks): the bottleneck sits on the line (< 50 m) for most systems. The exceptions:
- **Gibbstown:** the bottleneck is 2.2 km off the route, at the US 130 / I-295 culvert valleys. That is the S3b item
  below, and with it the line alone frees only 0.03 km².
- **Keansburg** (110–137 m off the route, sill 2.03–2.07 m): the inside ridge behind the open Pews stop logs.
  `s6_pews_test.py` confirms the stop logs.
- **Silver Lake, Mill Creek, Buttonwood, Army Creek, Red Lion:** 0.6–2.8 km off the route. These are flanks with no
  weir consequence.

### S3a (c) Registry lines (`out/registry_<set>.csv`, `registry_runs_<set>.csv`)

- 83 / 115 / 121 "low runs" (weir < pixel − 0.30 over ≥ 15 m). They are buildings caught by the ±12 m transect: Sea
  Bright, PVSC, North Wildwood, Port Monmouth.
- The one exception is Keansburg's line, 0.5–1.0 m under the NLD and the lidar at a crest of 5.6–5.9 m: no
  consequence.
- The dike-set lines sit 0.2–1.8 m above the pixel crest under them, because they are region outlines with ridge
  crests read within 60 m.
- The NLD-traced lines (agri NLD, Henby, Rohm & Haas, Cohansey) equal the NLD within 0.05 m.

### S3a pixel: the lidar vs the NLD crest (`out/nld_pixel_<bed>.csv`)

| bed | misses > 0.5 m over ≥ 15 m | share of route length |
|---|---|---|
| 2012 | 524 runs | 22 % |
| 2026 | 310 runs | 12 % |

- On the 2012 bed, the coastal misses are the Delaware dikes in CUDEM: Durham, Sheppard Davis, Jones Island Rd,
  Hancocks Bridge, Sayres Neck, Tinicum Darby Ck, each 0.6–0.9 m low. The rest are inland NLD lines off the mesh's
  water (Bethlehem, Allentown, Valley Forge …).
- No bed fix: the barriers are narrower than a cell. Any weir drawn for them takes the NLD Z.

### S3a (d) Ocean frontage (`out/frontage_<bed>.csv`)

| bed | stretches | graph sill below the lowest pixel crest (median) | below the p10 pixel crest | flagged (Sandy beach level between) | static switch, all flagged | max per stretch |
|---|---|---|---|---|---|---|
| 2012 | 399 | 0.67 m | 1.28 m | 52 | 0.24 km² | 0.016 |
| 2026 | 399 | 0.90 m | 1.36 m | 56 | 0.25 km² | 0.017 |

This is the Sea Bright effect along the whole coast: a 25 m cell's `uv_zmin` pools the dune with the beach in front of
it. Statically it changes almost nothing, because the back bay floods the land behind at the same level. Overwash
volume, timing and the waves-on runs are not covered by a static test. **For step 4:** read the same table on the nj3
mesh once it is built, and decide there whether a dune-crest weir (the pixel crest, the Sea Bright form) is wanted.

### S3b Held pockets (`out/pockets_<set>.csv`; tiers at the ridge tops `out/ridge_tiers.csv`)

| set | held (normally dry, ground < L − 0.10, C > L + 0.05) | bottlenecks ≥ 0.05 km² | on a weir link | river levels > 5 m (rain, not surge) |
|---|---|---|---|---|
| 2012 storm | 4.8 km² | 19 (2.3 km²) | 1 (Rohm & Haas) | 5 |
| 2026 storm | 6.4 km² | 34 (3.4 km²) | 2 (+ PVSC) | 7 |
| 2026 inundation | 10.4 km² | 39 (8.1 km²) | 3 | 0 |

- At 67 of the 74 ridge tops sampled (3×3-pixel max), the bed agrees with the first independent tier (CUDEM, NJ 10 ft
  or 3DEP) within 0.5 m: real ground. At Gibbstown, for example, the ridge is the I-295 / US 130 fill, 9.5 m in every
  tier. The 7 exceptions:
  - **Lake Takanassee** (B041): the 2026 bed reads a flat 3.1 m against 0–1 m in all older sources. **Eye check.**
  - **Spring Lake** (B046): the 2012 bed's 2010 USACE tier holds a dune of 4.1–5.2 m against CUDEM's 3.0 m. That is
    rule B2, the pre-Sandy dune: leave it.
  - **Deal Lake** (×2, B044): the outlet is a gated flume in both beds: leave it.
  - **Linden** (−74.2093, 40.6057; 2026 inundation, 0.06 km²): the ridge is a 2026-bed building footprint (rule C4,
    intentional): leave it.
  - **Woodbury** (−75.1472, 39.8417; 0.055 km²) and **Pleasantville** (−74.3770, 39.4137; 0.055 km², a 6.6 m spike in
    both beds that no sampled tier shows, unexplained): each is held by a sill only 6–15 cm above its level, and the
    pixel crossing sill is 1.5 m at Pleasantville. Cm-level; leave both, one line each.
- Held pockets at MHHW + 0.6 are mostly genuinely protected ground: Hoboken, the Meadowlands, Staten Island, Navy
  Yard. They matter for the inundation maps only where a culvert or gate connects them. That is a registry question
  (drn), not a bed one.

## Eye checks (3)

1. **Lake Takanassee outlet, Long Branch** (B041): [Google Earth](https://earth.google.com/web/@40.27580,-73.98330,10a,600d,35y,0h,0t,0r) (historical imagery 2012 → 2025).
   *Is there an open channel (bridge or box culvert) under Ocean Ave at the lake's ocean outlet today, as in 2012?*
   - **Yes:** the 2026 bed's flat 3.1 m is a deck or hydro-flattened surface. Add a lower-only paint to the 2012-bed
     channel ground inside the outlet (C3, 2026 bed only). The lake reconnects to the ocean: 0.06 km² behind at Sandy,
     plus the lake's exchange; 2 HWMs lie within 500 m.
   - **No** (filled, or a small pipe only): leave the bed. A pipe becomes a registry drn if the exchange matters.
2. **Sayreville embankment** (B042): [Google Earth](https://earth.google.com/web/@40.41980,-74.34660,10a,600d,35y,0h,0t,0r).
   *Does a creek or culvert pass under the 4 m embankment here, with tidal marsh on both sides?*
   - **Yes:** a culvert drn row (Gloucester form, NJDOT span) for both beds. 0.32 km² of ground at ~0.3 m behind it
     joins the tide at MHHW + 0.6. Sayreville Energy Center is 2.1 km away.
   - **No:** leave. The ground behind is genuinely cut off.
3. **Gloucester City / Brooklawn embankment** (B043): [Google Earth](https://earth.google.com/web/@39.90080,-75.09440,10a,600d,35y,0h,0t,0r).
   *Does a creek or culvert (e.g. Little Timber Creek) pass under the road fill here?*
   - **Yes:** a culvert drn row. It frees 0.11 km² (Sandy) / 0.23 km² (MHHW + 0.6) of ground at ~0.6 m. Gloucester
     Substation and Covanta Camden are 1.3 km away.
   - **No:** leave.

## Decisions for the user (not eye checks)

1. **NLD dikes in the 2026 inundation set** (B003–B018, `fix_rows.csv` row 1): weir lines on the 16 NLD routes at the
   NLD crest, closures shut. **Recommended yes.** It is the "barriers narrower than a cell are weirs" rule, and the
   11-04 "note only" decision was about Sandy.
2. **The same lines in the storm sets?** The 11-04 decision says no (Sandy overtopped them, Gibbstown flooded behind
   its levee). The physical-rule reading says yes: as built, gates shut. Measured: 3.4 km² at Sandy (2012, 15 systems), on Delaware
   farmland and marsh, with no mark or power site behind any of them. Default: keep 11-04.
3. **Gloucester culverts** (B039–B040, `fix_rows.csv` row 2): promote `gloucester_culverts_v11` from candidate to both
   sets. **Recommended yes** (your own 11-09 eye check).

## Caveats

- **The graph is nj2.** nj3 = nj2 + the level-4 river band, so the 57 band channels are not covered here. They are the
  water agent's S5. The consequence numbers are static: no duration, no volume, no rain.
- **The 2026 bed's Sandy level is the 2012 run's peak**, a proxy (PLAN). The 2026 inundation level is MHHW + 0.6 m on
  VDatum (`normal_surface_v4`), which is NaN on parts of the Hudson / East River. There the ground ≥ 0 rule applies.
- **The NLD covers federal and enrolled systems only.** Bulkheads (Atlantic City, the back bays) have no crest
  source; the 11-04 and 12-01 notes stand.

## Files

| file | what |
|---|---|
| `candidates.csv` | 50 rows, PLAN schema + `ge_link`, `question` |
| `fix_rows.csv` | the two auto-fix rows in the `bed_fix_table.csv` schema |
| `blib.py` | mesh, engine float32 weir snap (copied from `engine_snap_f32.py`), minimax with the bottleneck link, affine sampler |
| `s1_graph.py` → `out/faces.npz`, `bed_*.npz`, `conn_*.npz` | graph, weir sets, connection levels, levels |
| `s2_nld.py` → `out/nld_*` | S3a (a) (b) |
| `s3_pockets.py` → `out/pockets_*` | S3b |
| `s4_frontage.py` → `out/frontage_*` | S3a (d) |
| `s5_registry.py` → `out/registry_*` | S3a (c) |
| `s6_pews_test.py` → `out/s6_pews.log` (console) | stop-log attribution |
| `s7_tiers.py` → `out/ridge_tiers.csv` | tiers at the ridge tops |
| `s8_assemble.py` | builds `candidates.csv` |
