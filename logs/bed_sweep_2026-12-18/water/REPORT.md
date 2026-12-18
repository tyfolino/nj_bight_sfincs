# Water side of the DEM-level bed sweep (S1, S2, S5, S4 for those): 2026-12-18

Read-only. Nothing outside this folder was edited, built or registered. No overlay exists yet: the fixes below are
rows for the step-3 merge script (`fix_rows.csv`, fix-table schema) plus a per-site list (`candidates.csv`).

## In plain words

- **The beds are mostly clean where it matters.** I traced, on every 6.25 m patch of both beds, the lowest water level
  at which it joins the open boundary. Wherever the bed holds a crest across a mapped creek or river, water behind it
  has to rise to that crest before it can get in. That gives **2,098 candidates on the 2012 bed and 1,804 on the 2026
  bed**, but only **423 / 395** hold back any normally-dry ground below Sandy's peak (≥ 0.005 km²), and only **48 / 44**
  hold back more than 0.05 km². The largest is 1.8 km².
- **What can be fixed by rule now (auto-fix): 64 sites on the 2012 bed, 63 on the 2026 bed.** Most are bridge decks the
  lidar holds as a dam (41 / 35, C3), then road crossings where a second DEM or NBI shows the opening (15 / 24), then
  plain ridges a second DEM sees through (8 / 4). Among the decks are 4 / 1 sites an earlier pass already decided to
  open that this bed still holds closed (carried as their own row). Together the auto-fixes hold back 2.3 / 1.9 km² of
  dry ground below Sandy's peak.
- **Most of the rest is real and stays (auto-leave):** dams and impoundment dikes with a lake behind them (144 / 122;
  C2: the pool is right), and road crossings with no opening in any source (173 / 167, almost all low consequence).
- **The one class I cannot settle from data: roads over tidal creeks with no bridge in OSM or NBI (culvert roads).**
  The bed holds the embankment shut. A real culvert or tide gate passes some water. About 40 of them are moderate or high
  consequence (Cape May County's Route 47 and Garden State Parkway crossings, DE Bay roads, the Meadowlands). Four of the
  8 eye checks are chosen to settle this class. Until then the default is to keep the embankment.
- **S2, the water-surface sills, do not cut off dry land anywhere** (0 of the 112 / 96 flat crests on mapped water matter for Sandy). Water
  surfaces matter as missing **channel depth** instead (next point).
- **S5, the 57 A12 channels: no new dams, but no channel either.** 171 of the 255 km are above the tide, and on
  95 % (2012) / 97 % (2026) of that the bed IS the lidar water surface. No survey or carve exists there. At 12.5 m cells
  the channel now reaches the mesh, so the missing depth shows up. The USGS measures it at all 51 source gauges: median
  **0.30 m** (range 0.07–1.48; S Br Rancocas 0.72, N Br Rancocas 1.48). Proposed: ONE rule row, lower-only by the
  gauge's measured depth across the NHD width, source to head of tide (the `riverbeds_v4` method). That is a
  decimetre-level in-bank stage effect, not a flooding path. Of the A12 thalweg ridges, 35 / 30 coincide with a
  plateau spill and are decided with it. The remaining 711 / 560 are bypassed at pixel scale: in-channel only, nil.
- **S4 (DE / PA / Staten Island banks, never swept before):** swept with the same code. Of the candidates that matter,
  99 / 96 are in DE, 19 / 23 in PA and 2 / 2 on Staten Island. The auto-fixes there are 18 / 28 in DE, 3 / 6 in PA and
  none on Staten Island.
- **Power sites / scored marks within 500 m:** 41 of the candidates that matter. None is a high-consequence fix. The
  largest is the Deal Lake outlet (W6, HWM 6123). The rest are low and kept: pond / dam outlets by the Bridgeport
  substation, Christiana and Marcus Hook, and a culvert road by Eddystone.

## What blocks step 3

1. **The 8 eye checks** (W1–W8, below). Each answer sets one row; the merge script can be written with the rows as
   switches.
2. **The culvert-road class rule** (W3, W4, W5, W8 calibrate it). The options are: (a) keep the embankment (today's
   default); (b) a 3–6 m lower-only slot at the downstream level where the stream crosses with no bridge; (c) a
   drainage structure (`.drn`, the dated registry) where a culvert or tide gate is known. (b) is simple and by rule.
   (c) is right but needs sizes that no source here has.
3. **User OK on `a12_gauge_depth_v1`**: an assumed-uniform reach depth from gauge measurements, flagged.

Nothing else blocks. The fixes are pixel-level and do not depend on the nj3 mesh.

## Eye checks (8; Google Earth, turn on historical imagery, clock icon)

| # | where (bed) | link | question | if YES | if NO |
|---|---|---|---|---|---|
| W1 | South Cape May Meadows, Cape May Point NJ (2012); crest 1.45 m, no mapped structure; the 2015–24 lidar reads 0.55 m; **1.84 km²** behind, the largest site | [GE](https://earth.google.com/web/@38.94768,-74.96399,30a,600d,35y,0h,0t,0r) | In 2010–2012 imagery, does open water pass through here (under the trail or a footbridge)? | lower-only to 0.55 m in the 2012 bed (the 2026 bed's footbridge is already an auto-fix, 26P1925) | keep the 2012 crest. If it is a gated water-control structure, a registry row for the barrier side |
| W2 | DE Bay marsh, Kent County DE (2026); crest 1.07 m across a mapped creek, no mapped structure; 0.46 km² + 1.19 km² tidal | [GE](https://earth.google.com/web/@39.12299,-75.41834,30a,600d,35y,0h,0t,0r) | Is the creek open here (no dike, road or gate across it)? | lower-only to 0.78 m (2026; 2012 follows if it shares the crest) | keep; dike / gate → registry |
| W3 | North Hook Road, Salem County NJ (2012 crest 1.34; the 2026 bed's 1.17 crest is auto-left, 26P1989); 0.45 km² + 1.97 km² tidal | [GE](https://earth.google.com/web/@39.65359,-75.49134,30a,600d,35y,0h,0t,0r) | Does the road cross the creek on a bridge or an open culvert (rather than a tide gate or solid fill)? | 6 m slot to 0.00 m (2012; re-open 26P1989 the same way); counts toward the culvert class | tide gate → registry check valve, bed kept; solid → keep |
| W4 | Route 47 (N Delsea Drive), Cape May County NJ (both beds, crest 2.0 m); 0.34–0.35 km², not overtopped at Sandy's peak (1.77 m) | [GE](https://earth.google.com/web/@39.15449,-74.84106,30a,600d,35y,0h,0t,0r) | Bridge or open culvert where Route 47 crosses this creek? | slot to the downstream level (0.73 / −0.37 m); stands for the culvert-road class (overflow list) | keep; tide gate → registry |
| W5 | Berrys Creek Road, Meadowlands NJ (both beds, crest 1.9 m); 0.33–0.34 km² | [GE](https://earth.google.com/web/@40.82157,-74.07774,30a,600d,35y,0h,0t,0r) | Does Berrys Creek Road cross the creek on a bridge or an open culvert? | slot to 0.17–0.27 m | keep |
| W6 | Deal Lake outlet (flume), Asbury Park / Loch Arbour NJ (2012; crest 3.37 m at the beach, HWM 6123 within 500 m); 0.29 km² | [GE](https://earth.google.com/web/@40.23055,-73.99674,30a,600d,35y,0h,0t,0r) | Is the flume under Ocean Ave / the boardwalk an open box culvert (no tide gates)? | 6 m slot at 0.42 m (lake ↔ sea below Sandy's peak) | gated → registry check valve (barrier side), bed kept |
| W7 | DE Bay marsh, Kent County DE (2012; crest 1.15 m on a mapped creek, no mapped structure; the 2026 bed is open here); 0.28 km² + 2.17 km² tidal | [GE](https://earth.google.com/web/@39.15890,-75.43037,30a,600d,35y,0h,0t,0r) | In 2010–2012 imagery, is the creek continuous through this point? | lower-only to −1.54 m (2012) | keep (a pre-Sandy closure the 2026 bed no longer has) |
| W8 | Garden State Parkway over a creek, Cape May County NJ (2026; crest 2.15 m); 0.25 km², not overtopped | [GE](https://earth.google.com/web/@39.21997,-74.68240,30a,600d,35y,0h,0t,0r) | Bridge or culvert where the Parkway crosses here? | bridge → C3 deck, lower to 1.78 m; open culvert → class slot | keep |

**Overflow** (EYE CHECK by rule but beyond the 8; kept by default, confidence low): 21 rows on the 2012 bed and 20 on
the 2026 bed. They are culvert roads (GSP, Bay Road DE, Route 47, DE Route 9, the Meadowlands) plus 3 ridges.
`candidates.csv` marks them `[eye-check overflow: rule default = keep]`. The culvert-class decision covers most of them.

## Results by check

| | 2012 bed | 2026 bed |
|---|---|---|
| plateaus (every filled set) | 4.68 M | 5.12 M |
| candidates (spill on mapped water, consequence screen) | 2,098 | 1,804 |
| … of which matter (≥ low) | 423 | 395 |
| high (≥ 0.25 km²) / moderate / low | 6 / 42 / 375 | 6 / 38 / 351 |
| S1 (+S4): auto-fix / eye / auto-leave among those that matter | 55 / 6 / 346 | 55 / 4 / 323 |
| S5 (A12) among those that matter | 9 / 0 / 7 | 8 / 0 / 5 |
| S2 water-surface sills that matter | 0 of 112 | 0 of 96 |
| structure class of those that matter: deck / culvert road / dam-pool / registry / none | 42 / 192 / 144 / 0 / 45 | 37 / 194 / 122 / 0 / 42 |

S5 in detail: `out/s5_channels.csv` (per channel), `out/s5_events.csv` (thalweg ridges and flat runs),
`out/s5b_channels.csv` (what holds the bed), `out/a12_depth_rule.csv` (the depth rule per channel). Flat runs ≥ 50 m
are rare: 0.7 km (2012) and 1.3 km (2026). The creeks are narrower than the 30 m above which 3DEP hydro-flattens, so the
DEM holds an interpolated water surface, not a flat sheet. The flat test therefore says little here, and the tier test
(bed = the lidar DEM) carries the S2 finding.

## Changes after the first read of the numbers (stated, not hidden)

- **Overtopped by ≥ 0.5 m → nil.** If Sandy's peak stood 0.5 m or more above the crest, the static cut does not hold
  at the peak. (The rule written beforehand only lowered such sites one class.)
- **A lake pool within 60 m → DAM even with a road on top.** Mill-pond roads and impoundment dikes (Bombay Hook,
  Little Creek, Deal Lake's neighbours) were landing in "culvert road".
- **The OPEN test is along the mapped line, not "the lowest point within 6 m".** The point test reached past narrow
  roads onto the channel beyond, and called 133 culverts open. Where no mapped line lies within 30 m, OPEN is not used.
- **A high-consequence 2012-bed fix whose only evidence is a post-2012 DEM became an eye check (W1).**

## Method (scripts in this folder, run order)

| script | what | where / cost |
|---|---|---|
| `w1_flood.py --bed 2012/2026` | strips of the rotated 3.125 m merged bed → 2 × 2 min-pool (6.25 m, raster frame); nj2 faces painted on it (alignment error 0.0 cells); normal surface (MHHW / lake pool / NHD water mask) warped onto the rotated grid (self-check vs direct sampling: 0.0 m); NHDPlus HR + OSM waterways rasterised; numba priority flood from the 279,472 forced cells (288 M active cells); plateau stats; Sandy peak H from the 2.1.0 waves-off run → `out/plateaus_<bed>.parquet`, `cache/filldepth25_<bed>.tif` | holder, 3.3 min, 40 GB each |
| `s5_channels.py` | thalweg / flatness profiles of the 57 A12 channels (inflow paths, 3.125 m stations) | login node, < 1 GB |
| `s5b_tiers.py` | the same sections on CUDEM, NJ 10 ft, 2015–24 lidar and 3DEP: is the bed a lidar surface? | holder, light |
| `s2_gauge_depths.py` | USGS channel measurements at the 51 A12 gauges (api.waterdata.usgs.gov) → `out/a12_gauge_depths.csv` | network |
| `w3_classify.py` | evidence per candidate: OSM lines (Geofabrik NJ / DE / PA pulled 12-18 → `cache/osm_lines.gpkg`; NY bridges from the 11-04 set), NBI 2025, registry weirs / drains (2.1.0 run), lake pools, earlier decisions, power sites, HWM / gauges | holder, 5 min |
| `w3b_open.py` | the along-line OPEN test on the bed and on each independent DEM | holder, 1.5 min |
| `w4_decide.py` | consequence classes, structure classes, the decision rules (docstring), the 8 eye checks → `candidates.csv`, `out/decided.parquet` | seconds |
| `w5_fixrows.py` | `fix_rows.csv` (fix-table schema) + `out/a12_depth_rule.csv` | seconds |

`candidates.csv` has the PLAN schema first: `id, bed, check, rule, lon, lat, what, independent_source, proposed_fix,
consequence_km2 (= A_rank), level_m (= H, Sandy peak), near_sandy_water, near_asset, decision, confidence, evidence`.
After those come `consequence_class, overtopped, stype, crest_m, side_level_m, fix_level_m, fix_width_m, A_m06_km2`
(the 2026 bed's MHHW + 0.6 m proxy), `A_tidal_km2, state, eye_id, google_earth`.

## Limits

- **Nested blockages are hidden.** A crest inside a plateau that is already held behind a higher crest is part of that
  plateau. Fixing the outer crest can expose an inner one. Re-run `w1` on the merged bed after step 3; it takes 3 min.
- **Only crests ON mapped water are mine.** A ridge across an unmapped low path is the barrier agent's (S3b).
- **H is the 2012-bed run's peak.** The 2026 bed reuses it as a proxy, and also reports MHHW + 0.6 m (`A_m06_km2`).
- **Static connection only.** Friction and timing are not modelled. "Overtopped" sites can still delay water.
- **BlueTopo read nothing** in the evidence step (CRS / nodata of its VRT); eHydro was sampled where it covers. Neither
  decided a site.
- **Staten Island roads were not pulled** (no Geofabrik NY). There, a culvert road would read "NONE". The 2 NY candidates
  per bed that matter are auto-leave (one moderate NONE per bed, 12P1135 / 26P2402, worth a look once NY roads are in).
- **6.25 m min-pool:** a ridge narrower than ~9 m can vanish. Such a ridge does not block a ≥ 12.5 m mesh link either.

## Pre-registered ranking diagnostic (written 2026-12-18, BEFORE any of it was computed)

**Frame.** Each bed's merged 3.125 m raster (rotated frame, read strip by strip through its own affine, no boundless
reads) is min-pooled 2 × 2 to a 6.25 m grid (a min keeps every channel ≥ 1 pixel wide open; a ridge ≥ 3 pixels / 9.4 m
wide survives). Cells are kept where an nj2 face is active (mask 1–3); the forced water-level faces (mask 2) are the
seeds. A 4-connected priority flood gives every cell its **connection level F** = the lowest water level at which it
joins the forced boundary (max(ground, minimax path)). Every set of cells that the flood FILLS to one level is a
**plateau**, with exactly one **spill cell** (the crest the water must top to get in). A ridge across a channel shows
up as a plateau behind it whose spill sits on the ridge.

**Candidate (S1 / S2 / S5 / S4).** A plateau whose spill lies on MAPPED water (≤ 12.5 m from an NHDPlus HR flowline or
an OSM waterway, or inside the NHD water mask `water_mask_v4`) AND which holds mapped water behind it.

**Consequence (the ranking number), per candidate:**
- `A_conn` = area of NORMALLY-DRY ground (CLAUDE.md §6: not in the NHD water mask / a lake pool, ground ≥ MHHW; no
  MHHW → ground ≥ 0) inside the plateau whose connection level would fall by > 0.10 m if the crest were opened to the
  downstream level (= plateau cells with level − ground > 0.10 m). This is the plan's definition.
- `A_rank` = the part of `A_conn` whose ground lies below the level of the water that would use the path, `H`.
  2012 bed: `H` = the Sandy peak (2.1.0 waves-off run `p4-nowaves+river-iv+…`, max `zsmax`) of the wet faces within
  50 m of the spill on its downstream side. 2026 bed: the same Sandy peak (a proxy), and also reported at
  MHHW + 0.6 m.
- `A_tidal` = cells inside the plateau below MHHW (normally wet) whose connection level is > 0.10 m above their ground
  (tide-reach loss; used for S2 water-surface sills, which sit below MHHW and so cut little dry land).
- `overtopped` = H ≥ level + 0.10 (the crest is under Sandy's water: the static cut does not hold at the peak; the
  effect is conveyance / timing only).

**Ranking:** by `A_rank` (km²), then `A_tidal`. Classes: **high ≥ 0.25 km²; moderate 0.05–0.25; low 0.005–0.05;
nil < 0.005 (one line, auto-leave)**. A candidate within 500 m of a power site (`data/power_infra/`) or of a scored HWM /
gauge is flagged.

**S2 and S5 (water surfaces along channels).** On every NHDPlus HR flowline sample (`samples.parquet`, 12.5 m) and on
the 57 A12 inflow channels, the cross-section across the mapped width (3.125 m) is FLAT when its range is ≤ 0.05 m over
≥ 3 pixels, and a FLAT RUN is ≥ 50 m of consecutive flat sections whose level changes by ≤ 0.05 m. A flat run is a lidar
water surface standing in for the bed (C1). Its consequence is reported as the missing channel depth (Bieger 2015
bankfull depth `d_bf` as the bound) and, where the run is also a sill, by the plateau numbers above. An ADVERSE STEP on an
A12 channel's thalweg (the cross-section minimum, along the flow) is a rise ≥ 0.30 m over ≤ 60 m against the flow
(S1 there).

**Decisions:** auto-fix = an independent source (survey / chart / NBI / OSM bridge+waterway / a second lidar or DEM seeing
under) documents a lower bed; auto-leave = nil consequence, or the sources support the bed (dam, registry structure,
real embankment with no opening); EYE CHECK = the consequence is ≥ low and the sources disagree. At most 8.

## Eye checks answered from sources (12-18, awaiting the user's OK)

- **W1 is Pond Creek Marsh (Higbee Beach WMA), not South Cape May Meadows** (the label was the nearest named area).
  NJDEP: "historic site manipulation cut off Pond Creek Marsh from tidal influence" → in 2012 it was NOT open:
  **keep the 2012 crest.** The 2024–26 restoration (NJDEP / WSP) builds a 6,861 ft berm with four 48-in water-control
  structures with check valves and one 72-in with flap gates, which drain stormwater and block tidal backflow, plus a
  3,561 ft Pond Creek mainstem excavation (Nov 2024). In the 2026 bed this is a **dated, gated registry structure**
  (gates SHUT in storm sets), not a bed edit. The 2026 bed already reads the channel at 0.55–0.89 m (26P1925), so the
  storm set needs the gates to close it. Sources: deptest.nj.gov/njfw/?p=1066, wsp.com "Higbee Beach tidal wetland
  restoration".
- **W6 Deal Lake flume:** the lake has been cut off from the ocean since the early 1900s. Its outlet is an 8 × 5 ft pipe
  under the 8th Ave jetty, with sluice gates that the Deal Lake Commission works to drain the lake. Sandy clogged it with
  sand, and the ocean came in OVER Ocean Ave, not through the pipe (Asbury Park Sun; NJDEP 2015 release). It is not an
  open box culvert, so **keep the bed** (agrees with barriers B044). A small gated drain is optional for tide runs only.
- **B3 is NOT one of the `gloucester_culverts_v11` culverts.** Those are ~20 km SW, at Logan / Bridgeport, which the
  drn file's coordinates show. B3 still needs its own check.

## Eye-check answers (user, 12-18)

| # | user saw | row |
|---|---|---|
| W1 | (sources, above) | 2012: keep. 2026: Pond Creek water-control structures → registry, gated (pending OK) |
| W2 | a footbridge over the creek (aerial) | **lower-only to 0.78 m**, 2026 bed (2012 follows if it shares the crest) |
| W3 | pipes rising from a platform on the road edge and turning down into the creek (street view): pumped or siphon drainage over a dike | **keep** |
| W4 | water level very different on the two sides of the crossing: works as a dam | **keep** |
| W5 | the road does not cross water at the pin | **keep** (the mapped water line is wrong here, or is a buried pipe) |
| W6 | (sources, above) | **keep** |
| W7 | creek continuous, no crossing | **lower-only to −1.54 m**, 2012 bed (check: was this 2010–12 imagery?) |
| W8 | culvert | culvert-road class (DEC-A) |
| B1 | lake continuous under Ocean Ave; the channel to the ocean is closed today | **lower-only under Ocean Ave inside the lake**, 2026 bed only; the beach closure stays. Consequence nil |
| B2 | cannot tell (no street view) | **keep** (default; inundation set only, 0.32 km²) |
| B3 | the Black Horse Pike / Newton Lake spillway (user's 11-09 eye check #11, `logs/crests_2026-11-09/EYE_CHECK_2026-11-09.md`: REAL dam, crest ≈ 2.0 m vs Sandy 2.1 m) | **keep** |

Culvert-road class, calibration: of the 4 culvert roads checked, 1 is an open culvert (W8). W3 is pumped / gated, W4 a dam, W5
not a crossing. That supports (a) keep the embankment as the class default, with (c) registry drains where a culvert is
documented.
