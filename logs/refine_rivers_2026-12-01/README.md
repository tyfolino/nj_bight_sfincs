# River / creek refinement rule for the next mesh, 2026-12-01 (DRAFT, nothing built)

Asked: can a river dataset decide WHERE to refine to 12.5 / 6.25 m, instead of picking sites by hand?
(User decision 12-01: local 12.5 / 6.25 m refinement is OK; a new mesh is a new major version.)
Nothing in `data/`, `nj_sfincs/`, `scripts/`, `experiments/` or `docs/` was touched; no mesh built, no job submitted.

## In plain words

- **Yes.** USGS NHDPlus HR (the national high-resolution river network, with drainage area on every reach) picks
  the channels by one rule. It selects **57 channels, 239 km, fed by 51 of the 61 river sources** (the other 10 enter
  rivers wider than 25 m: Delaware, Schuylkill, Raritan / Millstone / Middle Brook, Passaic, Brandywine, Maurice,
  Frankford, Assunpink, which the discharge file injects into the Delaware at its culverted mouth).
- **Vincentown: yes.** The South Branch Rancocas is 11 m wide at the source (NHD outline; lidar water edge 13–20 m,
  the regional curve 14 m) and today sits in **100 m cells**: 0.11 cells across. The rule puts 10.5 km of it, from the
  source down to where it widens, at 12.5 m (inset of `overview.png`).
- **Why nothing caught it before.** Today's 25 m `narrow_channels` rule is gated to bed below +3 m (the tidal reach).
  Every gauged creek enters the model above tide (bed +4 to +10 m), so the first kilometres below every source are
  at 100–200 m today (table below). The creeks that back up are **4–24 m wide**: 0.2–1 cells of 25 m, 0.04–0.2 of
  today's cells.
- **Cost of 12.5 m on these channels: +138 k faces (+2.7 %), no change to the time step, ~+3 % runtime** (3.11 → 3.2 h
  for the 72 h waves-on premier on 64 threads).
- **6.25 m is not worth it.** It adds another +111 k faces, but SFINCS uses one time step everywhere, and a 6.25 m
  cell over the ~2 m of flood water in a creek is the new slowest cell (0.55 s against today's 0.83 s): **×1.42
  runtime** for the whole model, for 130 km of creek narrower than 12.5 m.

## The rule (one sentence, for the paper)

> **Every channel that carries a modelled river inflow, from its source to open water, is meshed at 12.5 m within
> 25 m of its NHDPlus HR centreline wherever the channel is narrower than 25 m and its bed is no deeper than −4.5 m.**

Width = 2 × the distance from the centreline to the bank of the NHD StreamRiver / CanalDitch outline where the
channel is mapped as an area (v4's narrow-channel method), else the Bieger et al. (2015) bankfull width for the
reach's drainage area (TotDASqKm): Atlantic Plain 2.22·DA^0.363, Appalachian Highlands 3.12·DA^0.415 (m, km²),
split on a 12-vertex hand-drawn fall line (`s2_widths.FALL_LINE`). Paths through a lake, reservoir or estuary are
open water and never selected. Runs shorter than 100 m are dropped: these are bridge or island points, not channels.

**Exceptions table (short):** Hackensack + Pascack share one source point, and so do Raritan + Millstone + Middle Brook
(the discharge file merged them); Assunpink is injected into the Delaware. Everything else follows the rule.

## Why these thresholds

**What the subgrid already does, and what refinement adds.** SFINCS keeps a level–volume table per cell and a
level–conveyance table per cell link, built from 16 × 16 pixels. Storage is therefore right at any cell size, and
the lowest pixel along a link (`uv_zmin`) keeps a narrow channel *connected*. The subgrid cannot fix *conveyance
along a path the links do not follow*. Momentum is solved only on the x / y links between cell centres, with one
velocity per link:
- A creek 0.1 cell wide that meanders or runs diagonally through 100 m cells becomes a staircase of links. Each
  link's table averages channel and bank across the whole link box.
- So the in-bank flow sees too little channel and too much path length. The water has to rise until the floodplain
  carries the discharge.

That is the Vincentown symptom: in the 2.1.0 runs a 19–21 m³/s inflow climbs from 2.0 m NAVD88 at Lumberton to
6.9 m at Vincentown (`scripts/build_site_v2.py` note) and spills about 1 m onto the floodplain.

v4's rule already states the criterion: **cell size no larger than the channel width** (van Ormondt 2025, cited in
`build_refinement_v4.RECIPE` `narrow_channels`; the meander flux error grows ~ sinuosity^1.5 once cells are wider
than the channel). This note does not re-derive that.
- **12.5 m where w < 25 m** extends that criterion one level. Channels 12.5–25 m wide get at least one cell across;
  6–12.5 m channels get ½–1 cell, against 0.06–0.25 cell today.
- **6.25 m where w < 12.5 m** would finish the job, but see the time step below.

**Buffer 25 m** (two 12.5 m cells each side of the centreline). It covers the channel's half-width (≤ 12.5 m) plus
up to 12.5 m of line offset, so the channel links and the bank links on either side are all fine cells. On the
Vincentown inset the NHD line stays inside the creek all the way. 37.5 / 50 m buffers cost +39 k / +80 k more faces.

**Depth floor −4.5 m (the time step).** SFINCS uses one global time step, about 0.5·dx/√(g h). The nj2 limiter is
the 25 m Cape May Inlet channel at about 0.83 s (logged average on the 2.0 premier: 0.840 s).
- A 12.5 m cell stays at or above that up to h ≈ 5.5 m, i.e. bed −4.5 m with water at +1 m. Without the floor, 27
  inflow-path points fell below 0.83 s, all false "narrow" readings where a creek meets deep water (Second River at the Passaic, the
  Shark / Manasquan inlets, Arthur Kill, Christina mouth).
- **A 6.25 m cell drops below 0.83 s once the water is deeper than 1.4 m.** That is every flooding creek: above tide
  the depth used is bankfull + 1 m of overbank; in the tidal reach it is +1 m water. Hence ×1.42 for the inflow
  channels and ×3 for every channel.

**Width check.** On 29,859 above-tide samples where both exist, the NHD outline width is 0.87 × the Bieger width
(IQR 0.63–1.21), with no trend by size class. The curve is a fair stand-in where NHD has no outline, which is mostly
creeks under 10 km².

## The creeks that back up: width at and just below each source (user's question)

`inflow_widths.csv`; `xsections.csv` holds every profile.
- **Lidar**: profiles across the line at 0 / 100 / 250 / 500 / 1000 m below the source, on 1/9″ CUDEM (NJ coast,
  DE / PA), else NJ's 2014–19 10-ft lidar DEM. The water edge is the span within 0.3 m of the thalweg.
- **"Width used"** = the NHD outline, else lidar when it is under 2.5 × the curve, else the curve. Many Pine Barrens
  gauges sit just below a pond or in a flat swamp, where a lidar profile reads open water.
- **Peak Q** is the Sandy peak in `data/nj2_design/discharge/usgs_sandy_discharge_nj2_iv.nc` (after `area_scale`).
- **Today's cell** is the commonest cell size along the first km.

| source (USGS) | Sandy peak Q (m³/s) | DA (km²) | NHD outline w (m) | lidar water edge, median [range] (m) | Bieger w (m) | **width used (m)** | method | today's cell (m) | 25 m cells across |
|---|---|---|---|---|---|---|---|---|---|
| E Br Bass River (01410150) | 1.0 | 10 | — | 76 [54–>160] | 4 | **4** | curve (lidar: pond) | 100 | 0.2 |
| Spring Mill Branch (01483165) | 1.8 | 3 | — | 15 [7–23] | 4 | **4** | curve | 100 | 0.2 |
| Blackbird Creek (01483200) | 5.5 | 10 | — | 34 [6–91] | 5 | **5** | curve | 200 | 0.2 |
| Dove Nest Branch (01483170) | 3.2 | 9 | — | 23 [8–34] | 5 | **5** | curve | 100 | 0.2 |
| Shark River (01407705) | 15.4 | 23 | — | 5 [3–14] | 7 | **5** | lidar | 100 | 0.2 |
| Absecon Creek (01410500) | 2.3 | 31 | — | — [>160] | 7 | **7** | curve (lidar: pond) | 100 | 0.3 |
| Shellpot Creek (01477800) | 30.4 | 17 | — | — (no DEM) | 7 | **7** | curve | 200 | 0.3 |
| Cedar Creek (01408900) | 5.8 | 118 | 7 | 23 [10–>160] | 13 | **7** | NHD | 100 | 0.3 |
| N Br Metedeconk (01408120) | 7.2 | 76 | 7 | 9 [8–18] | 10 | **7** | NHD | 100 | 0.3 |
| Jumping Brook (01407760) | 2.5 | 13 | — | 7 [2–17] | 6 | **7** | lidar | 200 | 0.3 |
| W Br Wading River (01409810) | 19.2 | 217 | 7 | 13 [12–32] | 15 | **7** | NHD | 100 | 0.3 |
| Raccoon Creek (01477120) | 3.9 | 60 | 8 | 9 [8–12] | 8 | **8** | NHD | 200 | 0.3 |
| Beaverdam Br (Mispillion) (01484100) | 12.2 | 25 | — | — [17–>160] | 8 | **8** | curve | 100 | 0.3 |
| Mullica (01409400) | 7.3 | 108 | 8 | 85 [41–>160] | 15 | **8** | NHD | 100 | 0.3 |
| S Br Pennsauken (01467081) | 7.1 | 14 | 8 | 3 [3–7] | 6 | **8** | NHD | 100 | 0.3 |
| Cooper River (01467150) | 7.2 | 37 | 8 | 12 [7–55] | 8 | **8** | NHD | 100 | 0.3 |
| Salem River (01482500) | 6.1 | 45 | 8 | 5 [3–7] | 10 | **8** | NHD | 25 | 0.3 |
| Westecunk Creek (01409280) | 3.9 | 40 | — | 36 [3–>160] | 9 | **9** | curve (lidar: pond) | 100 | 0.4 |
| Tuckahoe (01411300) | 4.3 | 48 | — | — [>160] | 9 | **9** | curve (lidar: pond) | 100 | 0.4 |
| Silver Lake trib. (01483155) | 2.9 | 4 | — | 9 [8–13] | 4 | **9** | lidar | 100 | 0.4 |
| Deep Run (South River) (01406050) | 10.9 | 35 | 9 | 8 [8–22] | 8 | **9** | NHD | 200 | 0.4 |
| Mill Creek (Manahawkin) (01409210) | 5.1 | 51 | — | — [6–>160] | 9 | **9** | curve | 100 | 0.4 |
| Oyster Creek (01409095) | 4.2 | 24 | — | 10 [4–53] | 7 | **10** | lidar | 100 | 0.4 |
| S Br Metedeconk (01408151) | 3.7 | 75 | — | — [5–>160] | 10 | **10** | curve | 100 | 0.4 |
| **S Br Rancocas, Vincentown (01465850)** | **21.3** | 165 | **11** | **18 [13–39]** | **14** | **11** | NHD | **100** | **0.4** |
| Swimming River (01407500) | 9.9 | 127 | — | — [>160] | 11 | **11** | curve (below the reservoir) | 200 | 0.4 |
| Mantua Creek (01475001) | 15.8 | 28 | 11 | 12 [9–62] | 9 | **11** | NHD | 25 | 0.4 |
| Lawrence Brook (01405030) | 3.6 | 116 | — | 115 [29–>160] | 12 | **12** | curve (lidar: pond) | 200 | 0.5 |
| Cohansey (01412800) | 36.7 | 87 | — | 12 [8–58] | 11 | **12** | lidar | 100 | 0.5 |
| Second River (01392500) | 3.9 | 30 | 12 | 8 [4–9] | 13 | **12** | NHD | 200 | 0.5 |
| Manasquan (01408029) | 19.2 | 152 | 13 | 10 [7–18] | 12 | **13** | NHD | 100 | 0.5 |
| St Jones (01483700) | 28.0 | 83 | — | 13 [13–>160] | 11 | **13** | lidar | 100 | 0.5 |
| Red Clay Creek (01480015) | 95.7 | 134 | 14 | 8 [4–20] | 13 | **14** | NHD | 25 | 0.6 |
| Oswego River (01410000) | 13.1 | 183 | — | 38 [10–>160] | 15 | **15** | curve (lidar: pond) | 100 | 0.6 |
| Elizabeth River (01393450) | 8.8 | 44 | 15 | 17 [11–24] | 13 | **15** | NHD | 200 | 0.6 |
| Saddle River (01391500) | 6.2 | 138 | 15 | 19 [8–32] | 25 | **15** | NHD | 100 | 0.6 |
| Crosswicks Creek (01464500) | 32.4 | 252 | 15 | 7 [7–12] | 16 | **15** | NHD | 25 | 0.6 |
| Cobbs Creek (01475548) | 36.0 | 52 | 16 | 14 [13–19] | 9 | **16** | NHD | 200 | 0.6 |
| Great Egg Harbor (01411000) | 22.9 | 328 | 16 | 25 [11–34] | 19 | **16** | NHD | 100 | 0.6 |
| Christina (01478000) | 61.5 | 63 | 16 | 13 [4–46] | 12 | **16** | NHD | 25 | 0.6 |
| Toms River (01408500) | 15.0 | 315 | 16 | 18 [8–28] | 18 | **16** | NHD | 100 | 0.6 |
| Rahway (01395000) | 4.5 | 97 | 17 | 14 [13–17] | 21 | **17** | NHD | 200 | 0.7 |
| White Clay Creek (01479000) | 188.8 | 228 | 18 | 13 [12–18] | 17 | **18** | NHD | 25 | 0.7 |
| Neshaminy (01465500) | 91.8 | 567 | 18 | 55 [7–59] | 22 | **18** | NHD | 200 | 0.7 |
| Hackensack + Pascack (01377000, 01377500) | 2.6 + 1.7 | 150 + 79 | 21 | 13 [7–16] | 33 | **21** | NHD | 25 | 0.8 |
| Chester Creek (01477000) | 112.8 | 164 | 21 | 25 [16–27] | 14 | **21** | NHD | 25 | 0.8 |
| N Br Rancocas (01467000) | 23.2 | 358 | 24 | 27 [16–44] | 19 | **24** | NHD | 100 | 1.0 |
| Pennypack Creek (01467048) | 59.3 | 141 | 26 | 23 [19–33] | 13 | **26** | NHD | 25 | 1.0 |
| Maurice (01411500) | 20.4 | 423 | 36 | 73 [22–120] | 22 | **36** | NHD | 25 | 1.4 |
| Frankford Creek (01467087) | 88.6 | 79 | 38 | 40 [11–51] | 11 | **38** | NHD | 25 | 1.5 |
| Ridley Creek (01476480) | 85.2 | 91 | 38 | 18 [13–41] | 12 | **38** | NHD | 25 | 1.5 |

Wider than 50 m at the source: Oswego / Westecunk / Lawrence / St Jones by lidar (ponds), Brandywine 59, Passaic,
Raritan group 85, Poquessing 110, Delaware, Schuylkill.
- "25 m" in the cell column means the source already sits in the tidal 25 m band (Christina, Crosswicks, White Clay,
  Chester, …).
- Upstream, Crosswicks, Mantua and Salem are under 10 m and still only 0.3–0.6 of a 25 m cell.
- The lidar profiles disagree with the NHD outline where a gauge sits in a millpond (Mullica, Cedar) and where the
  10-ft DEM's water mask is wider than the creek. The NHD outline wins whenever it exists.

## Selected channels (variant A12, the rule)

`refine_rivers_A12.geojson`: 57 polygons, one per channel. Fields: `name` (`river_4_<channel>`),
`refinement_level` (4 = 12.5 m on the hydromt scale, base 200 m = 0), `zmin` / `zmax` ±100 (ungated: the corridor
and the depth floor are the gate), `why`, `channel`, `km`, `width_median_m`, `sources`.

Longest (km at 12.5 m, median width m): Mullica 13.8 (10), S Br Pennsauken 12.7 (8), Wading 11.3 (10), **S Br
Rancocas 10.5 (14)**, N Br Rancocas 10.1 (17), Metedeconk 9.4 (10), Manasquan 9.1 (13), Great Egg Harbor 8.9 (16),
Cedar 8.7 (8), Rahway 8.4 (18), Toms 7.3 (14), Raccoon 7.3 (10), Deep Run 7.2 (7), Christina 6.9 (17), Tuckahoe 6.9
(10), Elizabeth 6.3 (13), Saddle 5.8 (15), Cooper 5.1 (12), Salem 4.9 (12), Cobbs 4.4 (16), Jumping Brook, Shark,
Westecunk, Oyster, Crosswicks, S Br Metedeconk, Mantua, Shellpot, Mill, Bass, Chester, Blackbird, Oswego, Cohansey,
St Jones, Navesink, Neshaminy, Hackensack, Mispillion, Absecon, Deep Creek, Dans Bridge Br, White Clay, Darby, Lawrence,
Second, Pennypack, Ridley, Red Clay, South River and 7 short reaches (0.2–2 km, 2 of them unnamed DE branches).
`refine_rivers_A12p6.geojson` adds the 6.25 m tier (level 5, ±12.5 m, w < 12.5 m: 130 km). `refine_rivers_B12` /
`C12` hold the wider scopes below.

## Faces and runtime

Counted on the FROZEN nj2 mesh with hydromt's own rules, re-implemented read-only in `qtcount.py`:
- a cell is split when its square touches a polygon (`grid_in_polygon`);
- a split cell forces its four edge neighbours to its level (`find_lower_level_neighbors`, recursively).

Checks:
- The frozen mesh is reproduced exactly (5,181,372 faces; balancing adds 0).
- The 11-14 `capemay_ebb_12m` record (with its −6…+1 m gate on the coarse bed) gives 182,044 level-4 faces / +136.5 k,
  against the probe's 184,168 / +138 k.

**Runtime model** (`summarise.py`'s, on the measured 2.0 premier `nj2w_bed2012`, 11,182 s on 64 threads, average dt
0.840 s):
- Flow work (67 %: momentum, continuity, meteo, infiltration, structures, boundaries, wave maker) ∝ active faces ÷ dt.
- SnapWave + output (33 %) ∝ faces. This is conservative: most river corridors are probably outside the SnapWave
  footprint.

| variant | km at 12.5 m | km at 6.25 m | added faces | total | % | slowest new cell dt (s) | model dt (s) | runtime (h) | × |
|---|---|---|---|---|---|---|---|---|---|
| today (nj2) | — | — | 0 | 5,181,372 | — | — | 0.83 | 3.11 | 1.00 |
| A25: v4's 25 m rule on the inflow channels, no +3 m gate (halfway house) | (360 km at 25 m) | — | +45,624 | 5,226,996 | 0.9 | — | 0.83 | 3.14 | 1.01 |
| **A12: the rule (inflow channels, 12.5 m)** | **239** | — | **+138,438** | **5,319,810** | **2.7** | 0.92 | 0.83 | **3.21** | **1.03** |
| **A12+6: + 6.25 m where w < 12.5 m** | 239 | 130 | **+249,063** | 5,430,435 | 4.8 | **0.55** | **0.55** | **4.41** | **1.42** |
| A12, buffer 37.5 m | 239 | — | +177,399 | 5,358,771 | 3.4 | 0.92 | 0.83 | 3.23 | 1.04 |
| A12, buffer 50 m | 239 | — | +218,202 | 5,399,574 | 4.2 | 0.92 | 0.83 | 3.26 | 1.05 |
| B12: + every creek draining ≥ 10 km² (rain runoff, ungauged rivers) | 1,275 | — | +720,171 | 5,901,543 | 13.9 | 0.85 | 0.83 | 3.63 | 1.17 |
| C12: + every creek inside Sandy's MOTF extent | 1,307 | — | +676,089 | 5,857,461 | 13.0 | 0.85 | 0.83 | 3.59 | 1.16 |
| D12: + every tidal creek (bed < +1 m) | 1,492 | — | +769,818 | 5,951,190 | 14.9 | 0.85 | 0.83 | 3.66 | 1.18 |
| E12: every NHDPlus HR channel ≥ 2 km² | 3,114 | — | +1,800,699 | 6,982,071 | 34.8 | 0.85 | 0.83 | 4.41 | 1.42 |
| E12+6 | 3,114 | 2,452 | +3,671,580 | 8,852,952 | 70.9 | 0.43 | 0.43 | 9.45 | 3.04 |

About 30 % of A12's added faces are 25 / 50 / 100 m transition cells: today's 100–200 m cells around above-tide
creeks have to step down to 12.5 m one level at a time.

All `variants.csv`. The dt column is a per-face estimate, 0.5·dx/√(g h):
- tidal ground: h = 1 m − bed (min of the coarse bed within ±25 m);
- above tide: h = Bieger bankfull depth + 1 m, from a drainage area capped by the one the width implies.
  NHDPlus routes the Delaware's 17,500 km² down the D&R Canal into the Assunpink, and that capped-out reading is
  what first gave B / C / E a false 0.70 s.

It is a guess, not a measurement. The first run's `Average time step` checks it.

## Open choices for the user

1. **Scope.** A12 (inflow channels only; recommended: it is the failure we saw, and costs 3 %). Or add one of:
   - B (all creeks ≥ 10 km²: rain runoff and the ungauged rivers);
   - C (creeks Sandy flooded);
   - D (tidal creeks; the tidal reach is already 25 m where NHD maps an outline).

   Each costs +13–15 % faces and ~+16–18 % runtime. Surge comes over the marsh and its creeks together, so B, C and D
   buy less per face than A.
2. **6.25 m: recommend NO.** ×1.42 runtime for 130 km of creek, because SFINCS has one global time step. If a handful
   of sub-8 m creeks still back up at 12.5 m, revisit them one by one.
3. **Buffer**: 25 m recommended; 37.5 / 50 m cost +1 / +2 % runtime.
4. **Tidal vs above-tide.** The rule follows each inflow channel to open water, so it also refines the tidal part of
   these channels where it is under 25 m. Option: stop it at bed +1 m (MHHW). That is cheaper, but it leaves a 25 m
   cell on an 8–15 m creek in the tidal reach.
5. **Width source.** NHD outline first, else the Bieger curve. Lidar disagrees at ponds and swamps, so it is only a
   check here.
6. **Implementation.** A 5th level breaks `build_merged_subgrid_dep.py` (`LEVELS = (3, 2, 1, 0)`) and every
   `*_lev3.tif` reader (11-14 inlets README). The NHDPlus HR tiles live on scratch (`/scratch/tpj8/nhdplus_hr/`, 90-day
   purge), so copy them into `data/<new mesh>_design/` when the rule is adopted. That is not done here: `data/` is
   md5-guarded by running jobs.
7. Discharge-source placement (several Pine Barrens sources sit in or just below a pond) is unchanged by this. The
   rule refines from the source point down.

## Files (this dir)

| file | what |
|---|---|
| `fetch_nhdplus_hr.py`, `fetch_nhdplus_hr_areas.py` | NHDPlus HR flowlines with VAAs (TotDASqKm ≥ 2), NHDArea 460 / 336, NHDWaterbody 390 / 436 / 466 / 493, from the TNM REST service in 0.2° tiles → `/scratch/tpj8/nhdplus_hr/tiles/` (the S3 HU4 GDBs crawl at ~25 kB/s from Amarel) |
| `s1_network.py` | merge + clip to `data/region_nj2.geojson`; snap the 61 nj2 sources; trace downstream (DnHydroSeq) → `sources_snap.csv` |
| `s2_widths.py` | 12.5 m samples on 7,657 km of flowline: width, flags, coarse bed, today's cell size |
| `s3_xsections.py` | lidar cross-sections below each source → `xsections.csv` |
| `s4_select.py`, `qtcount.py` | the rule, polygons, face count, dt, runtime → `variants.csv`, `refine_rivers_*.geojson` |
| `s5_map.py` → `overview.png` | the overview map, with the Vincentown inset (today's cells + the 12.5 / 6.25 m bands) |
| `s6_inflow_table.py` → `inflow_widths.csv` | the table above |

Run order (compute node, ~15 min, < 4 GB):

```
PYTHONPATH=$PWD NJ_DOMAIN=nj2 python logs/refine_rivers_2026-12-01/s1_network.py
```

then `s2` → `s3` → `s4` → `s5` / `s6`.

Credits: USGS NHDPlus HR (public domain); Bieger, Rathjens, Allen & Arnold 2015, JAWRA 51(3) 842–858, Table 3.
